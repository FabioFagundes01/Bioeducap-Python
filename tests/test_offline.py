"""Uso offline: catalogo em disco, sincronizacao e cache de fotos."""
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bioeduca import config  # noqa: E402
from bioeduca.services import storage  # noqa: E402
from bioeduca.services.api import ApiError, BioEducaApi  # noqa: E402
from bioeduca.services.catalog import CACHE_FILE, Catalog  # noqa: E402
from bioeduca.services.image_cache import ImageCache  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"x" * 6000


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path):
    storage.set_root(tmp_path)
    yield tmp_path
    storage.set_root(None)


def plant_json(pid, name="Planta", imgs=("Folhas.jpg",)):
    return {"id": pid, "popular_name": name, "scientific_name": f"{name} sp.", "images": list(imgs),
            "additional_informations": {"Família": "FAM", "Origem": "Nativa"}, "updated_at": 5}


class Server:
    """Servidor falso: 2 paginas em /plants, descricoes em /plant-informations."""

    def __init__(self):
        self.calls, self.fail, self.plants = [], False, [plant_json("a1", "A"), plant_json("b2", "B"), plant_json("c3", "C")]

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.calls.append(req.url.path)
        if self.fail:
            raise httpx.ConnectError("sem rede")
        if req.url.path == "/plants":
            key = req.url.params.get("lastKey")
            if key is None:
                return httpx.Response(200, json={"hasMore": True, "lastKey": "b2", "data": self.plants[:2]})
            return httpx.Response(200, json={"hasMore": False, "data": self.plants[2:]})
        if req.url.path == "/plant-informations":
            return httpx.Response(200, json={"data": [
                {"field_name": "Origem", "order": 2, "description": "d-origem"},
                {"field_name": "Família", "order": 1, "description": "d-familia"}]})
        m = req.url.path.removeprefix("/plants/")
        found = next((p for p in self.plants if p["id"] == m), None)
        return httpx.Response(200, json=found) if found else httpx.Response(400, json={})


def make(server: Server):
    api = BioEducaApi(client=httpx.AsyncClient(base_url="https://api.test", transport=httpx.MockTransport(server)))
    return api, Catalog(api)


# ---------------- catalogo ----------------
async def test_refresh_junta_paginas_e_grava_no_disco():
    srv = Server(); api, cat = make(srv)
    assert await cat.refresh() is True
    assert [p.id for p in cat.plants] == ["a1", "b2", "c3"]
    assert [i.field_name for i in cat.infos] == ["Família", "Origem"]   # ordenado
    assert (storage.data_dir() / CACHE_FILE).exists()


async def test_abre_offline_com_dados_salvos():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    # "reabrir o app" sem internet
    srv.fail = True
    api2, cat2 = make(srv)
    assert cat2.load_cached() is True and len(cat2.plants) == 3
    assert cat2.descriptions["Família"] == "d-familia" and cat2.synced_at
    assert await cat2.refresh() is False                 # sem rede: nao apaga nada
    assert len(cat2.plants) == 3 and "conexão" in cat2.last_error.lower()


async def test_sem_cache_e_sem_rede():
    srv = Server(); srv.fail = True; api, cat = make(srv)
    assert cat.load_cached() is False and not cat.has_data
    assert await cat.refresh() is False and cat.last_error


async def test_servidor_devolve_lista_vazia_nao_apaga_cache():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    srv.plants = []
    assert await cat.refresh() is False
    assert len(cat.plants) == 3                          # mantem o que ja tinha


async def test_refresh_atualiza_e_remove_plantas_apagadas():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    srv.plants = [plant_json("a1", "A novo")]
    api._informations = None
    assert await cat.refresh() is True
    assert [p.popular_name for p in cat.plants] == ["A novo"]


@pytest.mark.parametrize("conteudo", ["", "não é json", "{", '{"version": 999}', '{"version": 1, "plants": "x"}',
                                      '{"version": 1, "plants": [], "infos": []}', "[]", "null"])
async def test_cache_corrompido_e_ignorado(conteudo):
    (storage.data_dir() / CACHE_FILE).write_text(conteudo, encoding="utf-8")
    srv = Server(); api, cat = make(srv)
    assert cat.load_cached() is False
    assert await cat.refresh() is True and len(cat.plants) == 3   # recupera sozinho


async def test_observadores_sao_avisados_e_erro_nao_derruba():
    srv = Server(); api, cat = make(srv)
    avisos = []
    cat.subscribe(lambda: avisos.append(cat.syncing))
    cat.subscribe(lambda: 1 / 0)                         # observador defeituoso
    await cat.refresh()
    assert avisos[0] is True and avisos[-1] is False


async def test_refresh_simultaneo_nao_duplica():
    import asyncio
    srv = Server()

    async def lento(req):          # simula latencia de rede real: as chamadas se sobrepoem
        await asyncio.sleep(0.05)
        return srv(req)

    api = BioEducaApi(client=httpx.AsyncClient(base_url="https://api.test", transport=httpx.MockTransport(lento)))
    cat = Catalog(api)
    r = await asyncio.gather(cat.refresh(), cat.refresh())
    assert sorted(r) == [False, True]
    assert srv.calls.count("/plant-informations") == 1


async def test_get_or_fetch_planta_nova_e_salva():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    srv.plants.append(plant_json("z9", "Nova"))
    assert (await cat.get_or_fetch("z9")).popular_name == "Nova"
    assert cat.get("z9") is not None
    # persistiu
    api2, cat2 = make(srv); cat2.load_cached()
    assert cat2.get("z9") is not None


async def test_get_or_fetch_offline_planta_nao_salva():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    srv.fail = True
    with pytest.raises(ApiError, match="não está salva"):
        await cat.get_or_fetch("naosalva")
    assert (await cat.get_or_fetch("a1")).id == "a1"       # as salvas abrem normalmente


async def test_modo_somente_dados_salvos_nao_faz_nenhuma_requisicao():
    srv = Server(); api, cat = make(srv)
    await cat.refresh()
    antes = len(srv.calls)
    api.offline_only = True
    assert await cat.refresh() is False
    with pytest.raises(ApiError, match="não está salva"):
        await cat.get_or_fetch("outra")
    assert len(srv.calls) == antes


def test_imagens_do_endpoint_completo_sao_resolvidas():
    from bioeduca.models import Plant
    p = Plant.from_json(plant_json("abc", imgs=("IndivÃ­duo adulto.jpg", "Fruto.JPG")))
    assert p.images == [f"{config.IMAGE_BASE_URL}/abc/individuo-adulto.jpg", f"{config.IMAGE_BASE_URL}/abc/fruto.jpg"]
    again = Plant.from_json(p.to_json())                   # ida e volta pelo cache e idempotente
    assert again == p


# ---------------- cache de fotos ----------------
def img_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)


async def test_foto_baixa_uma_vez_e_depois_vem_do_disco():
    calls = []

    def h(req):
        calls.append(str(req.url))
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    ic = ImageCache(img_client(h)); url = "https://x.test/a.jpg"
    assert await ic.get(url) == JPEG and ic.has(url)
    ic2 = ImageCache(img_client(h))                        # "reabrir o app"
    assert await ic2.get(url) == JPEG
    assert len(calls) == 1


async def test_foto_offline_so_do_disco():
    def h(req):
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    ic = ImageCache(img_client(h)); await ic.get("https://x.test/a.jpg")
    off = ImageCache(img_client(lambda r: (_ for _ in ()).throw(AssertionError("nao deveria usar a rede"))))
    off.offline_only = True
    assert await off.get("https://x.test/a.jpg") == JPEG   # salva: abre
    assert await off.get("https://x.test/b.jpg") is None   # nao salva: aviso, sem rede


@pytest.mark.parametrize("resp", [
    httpx.Response(403, content=b"<xml/>", headers={"content-type": "application/xml"}),
    httpx.Response(404, content=b"<html/>", headers={"content-type": "text/html"}),
    httpx.Response(200, content=b"<html>erro</html>", headers={"content-type": "text/html"}),
    httpx.Response(200, content=b"", headers={"content-type": "image/jpeg"}),
    httpx.Response(200, content=b"x" * (9 * 1024 * 1024), headers={"content-type": "image/jpeg"}),
])
async def test_respostas_ruins_nao_entram_no_cache(resp):
    ic = ImageCache(img_client(lambda r: resp)); url = "https://x.test/a.jpg"
    assert await ic.get(url) is None
    assert not ic.has(url) and ic.stats() == (0, 0)


async def test_foto_falha_de_rede_devolve_none():
    def h(req):
        raise httpx.ConnectError("x")

    assert await ImageCache(img_client(h)).get("https://x.test/a.jpg") is None


@pytest.mark.parametrize("url", ["http://x.test/a.jpg", "file:///etc/passwd", "ftp://x/a", "", "javascript:alert(1)"])
async def test_so_https(url):
    ic = ImageCache(img_client(lambda r: httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})))
    assert await ic.get(url) is None


async def test_prefetch_conta_e_pula_o_que_ja_existe():
    def h(req):
        if "ruim" in str(req.url):
            return httpx.Response(404, content=b"x", headers={"content-type": "text/html"})
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    ic = ImageCache(img_client(h)); prog = []
    urls = ["https://x.test/1.jpg", "https://x.test/2.jpg", "https://x.test/ruim.jpg", "https://x.test/1.jpg"]
    ok, fail = await ic.prefetch(urls, lambda d, t: prog.append((d, t)))
    assert (ok, fail) == (2, 1) and prog[-1] == (3, 3)
    assert ic.stats()[0] == 2
    assert await ic.prefetch(urls[:2]) == (0, 0)            # ja salvas: nada a baixar


async def test_clear_limpa_tudo():
    ic = ImageCache(img_client(lambda r: httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})))
    await ic.get("https://x.test/a.jpg"); await ic.get("https://x.test/b.jpg")
    assert ic.stats()[0] == 2
    ic.clear()
    assert ic.stats() == (0, 0) and not ic.has("https://x.test/a.jpg")


# ---------------- armazenamento ----------------
def test_escrita_atomica_nao_deixa_lixo():
    storage.write_json("x.json", {"a": 1})
    storage.write_json("x.json", {"a": 2})
    assert storage.read_json("x.json") == {"a": 2}
    assert not list(storage.data_dir().glob("*.tmp"))


def test_escrita_que_falha_nao_corrompe_o_arquivo_antigo():
    storage.write_json("x.json", {"ok": True})
    with pytest.raises(TypeError):
        storage.write_json("x.json", {"x": object()})        # nao serializavel
    assert storage.read_json("x.json") == {"ok": True}
    assert not list(storage.data_dir().glob("*.tmp"))


# ---------------- telas com dados reais (pegam erros de montagem de interface) ----------------
class FakePage:
    """Pagina falsa: guarda o que o app tentaria mostrar e executa as tarefas imediatamente."""
    def __init__(self):
        self.shown, self.width, self.height = [], 400, 800

    def show_dialog(self, d):
        self.shown.append(d)

    def pop_dialog(self):
        return self.shown.pop() if self.shown else None

    def run_task(self, fn, *a, **k):
        return None


def make_ui_app(plants):
    from types import SimpleNamespace
    from bioeduca.services.filters import Filters
    from bioeduca.models import Plant
    srv = Server(); srv.plants = plants
    api, cat = make(srv)
    cat.plants = [Plant.from_json(p) for p in plants]
    cat.synced_at = 1_700_000_000
    ic = ImageCache(img_client(lambda r: httpx.Response(404)))
    return SimpleNamespace(page=FakePage(), catalog=cat, images=ic, api=api, plant_filters=Filters(),
                           offline_only=False, is_dark=False, toast=lambda m: None,
                           set_offline_only=lambda v: None, set_dark=lambda v: None, open_url=None,
                           refresh_catalog=lambda: None, permissions=None)


def ui_plants():
    out = []
    for i, (n, fam, org, bio, grp, flor) in enumerate([
        ("Ipê", "BIGNONIACEAE", "Nativa", "Mata Atlântica, Cerrado", "Secundária", "jul.-ago."),
        ("Sequóia", "CUPRESSACEAE", "Exótica", "Floresta Temperada", "Pioneira", "nov.-mar."),
        ("Sem dados", "", "", "", "", ""),
    ]):
        info = {"Família": fam, "Origem": org, "Bioma": bio, "Grupo ecológico": grp, "Época de floração": flor}
        out.append({"id": f"p{i}", "popular_name": n, "scientific_name": f"{n} sp.", "images": ["Folhas.jpg"],
                    "additional_informations": {k: v for k, v in info.items() if v}})
    return out


def test_lista_renderiza_com_e_sem_filtros():
    from bioeduca.ui.plants import PlantsView
    app = make_ui_app(ui_plants())
    v = PlantsView(app)
    v._render()
    assert len(v._list.controls) == 3 and v._status.value == "3 plantas" and v._filter_btn.badge is None
    # liga filtros (era aqui que o Badge quebrava no celular)
    app.plant_filters.origins = {"Exótica"}; app.plant_filters.bloom = 11
    v._render()
    assert len(v._list.controls) == 1 and v._status.value == "1 de 3 plantas"
    assert v._filter_btn.badge is not None and v._clear_btn.visible
    # sem resultados
    app.plant_filters.origins = {"Nativa"}
    v._render()
    assert "Nenhuma planta" in str(v._body_slot.content.controls[0].content.controls[1].value)
    # limpar tudo
    v._clear_all(None)
    v._render()
    assert len(v._list.controls) == 3 and not app.plant_filters.is_active()


def test_lista_banner_offline_e_sem_dados():
    from bioeduca.ui.plants import PlantsView
    app = make_ui_app(ui_plants())
    app.catalog.last_error = "Sem conexão com o servidor."
    v = PlantsView(app); v._render()
    assert v._banner.visible and "salvos" in v._banner.content.content.controls[1].value
    # sem nenhum dado e sem rede: tela de erro com "tentar novamente"
    app2 = make_ui_app(ui_plants()); app2.catalog.plants = []; app2.catalog.last_error = "Sem conexão"
    app2.catalog.synced_at = None
    v2 = PlantsView(app2); v2._render()
    assert v2._body_slot.content is not None and not v2._banner.visible


def test_folha_de_filtros_monta_e_chips_alteram_o_estado():
    from bioeduca.ui.plants import PlantsView
    app = make_ui_app(ui_plants())
    v = PlantsView(app); v._render()
    v._open_filters(None)
    sheet = app.page.shown[-1]
    assert sheet is not None
    chips = []

    def walk(c):
        if hasattr(c, "on_select") and getattr(c, "on_select", None):
            chips.append(c)
        for attr in ("controls", "content"):
            child = getattr(c, attr, None)
            for x in (child if isinstance(child, list) else [child] if child is not None else []):
                walk(x)
    walk(sheet.content)
    assert len(chips) >= 2 + 12 + 12            # origens + 12 meses de floracao + 12 de frutificacao
    exotic = next(c for c in chips if "Exótica" in c.label.value)
    exotic.selected = True
    exotic.on_select(type("E", (), {"control": exotic})())
    assert app.plant_filters.origins == {"Exótica"} and len(v._list.controls) == 1


async def test_detalhe_carrega_secoes_e_erro_offline():
    from bioeduca.ui.plant_detail import PlantDetailView
    app = make_ui_app(ui_plants())
    from bioeduca.models import PlantInformation
    app.catalog.infos = [PlantInformation("Origem", 1, "d-origem"), PlantInformation("Família", 2, "d-fam")]
    d = PlantDetailView(app, "p0", "Ipê", None); d.update = lambda *a, **k: None
    await d._load()
    lv = d.controls[1]
    assert lv.controls[0].value == "Ipê" and len(lv.controls) == 3 + 5     # titulo, cientifico, fotos + 5 secoes da planta
    # planta que nao esta salva e sem rede
    app.api.offline_only = True
    d2 = PlantDetailView(app, "naoexiste", "X", None); d2.update = lambda *a, **k: None
    await d2._load()
    assert "não está salva" in str(d2.controls[1].content.controls[1].value)


def test_configuracoes_monta_com_e_sem_dados():
    from bioeduca.ui.configurations import ConfigurationsView
    app = make_ui_app(ui_plants())
    v = ConfigurationsView(app)
    assert "plantas salvas" in v._sync_sub.value and "fotos salvas" in v._photos_sub.value
    app2 = make_ui_app(ui_plants()); app2.catalog.plants = []; app2.catalog.synced_at = None
    v2 = ConfigurationsView(app2)
    assert "Ainda não" in v2._sync_sub.value

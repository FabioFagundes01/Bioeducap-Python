"""Testes do BioEduca: API (mock + servidor real), URLs de imagem, QR, modelos e telas."""
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import httpx
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bioeduca import config  # noqa: E402
from bioeduca.models import Plant, PlantInformation, PlantPreview  # noqa: E402
from bioeduca.services import qr  # noqa: E402
from bioeduca.services.api import (  # noqa: E402
    ApiError, BioEducaApi, PlantNotFound, is_valid_plant_id)
from bioeduca.services.images import fix_mojibake, rewrite_image_url, slug_name  # noqa: E402

GCS = "https://storage.googleapis.com/projeto-bioeduca-5a2f3.appspot.com/plants%2F{}/{}"


def mock_api(handler) -> BioEducaApi:
    return BioEducaApi(client=httpx.AsyncClient(
        base_url="https://api.test", transport=httpx.MockTransport(handler)))


# ---------------- validacao de id ----------------
@pytest.mark.parametrize("v", ["GUXtqmaDogOGPs0Hax2r", "abc_DEF-123", "a"])
def test_id_valido(v):
    assert is_valid_plant_id(v)


@pytest.mark.parametrize("v", ["", "../etc/passwd", "a/b", "a b", "x" * 65, "id?x=1", "http://evil", "a\nb", None])
def test_id_invalido(v):
    assert not is_valid_plant_id(v)


# ---------------- imagens ----------------
def test_mojibake():
    assert fix_mojibake("IndivÃ\xadduo") == "Indivíduo"
    assert fix_mojibake("Indivíduo") == "Indivíduo"  # ja correto: intacto
    assert fix_mojibake("Folhas") == "Folhas"


@pytest.mark.parametrize("name,expected", [
    ("IndivÃ­duo adulto.jpg", "individuo-adulto.jpg"),
    ("Indivíduo Adulto.jpeg", "individuo-adulto.jpg"),
    ("Fruto.JPG", "fruto.jpg"),
    ("Estróbilo Feminino.jpg", "estrobilo-feminino.jpg"),
    ("Podocarpus-lambertii-pollen-cones(1).jpg", "podocarpus-lambertii-pollen-cones-1.jpg"),
    ("Indivíduo_adulto.jpg", "individuo-adulto.jpg"),
    ("%C3%8Dndice.jpg", "indice.jpg"),
    ("???.jpg", "foto.jpg"),
])
def test_slug(name, expected):
    assert slug_name(name) == expected


def test_rewrite_url():
    u = rewrite_image_url(GCS.format("abc123", "IndivÃ­duo adulto.jpg"))
    assert u == f"{config.IMAGE_BASE_URL}/abc123/individuo-adulto.jpg"
    assert rewrite_image_url("https://outro.site/x.png") == "https://outro.site/x.png"


def test_rewrite_desligado(monkeypatch):
    monkeypatch.setattr(config, "IMAGE_BASE_URL", "")
    u = GCS.format("abc", "a.jpg")
    assert rewrite_image_url(u) == u


# ---------------- modelos ----------------
def test_modelos_toleram_campos_ausentes():
    assert PlantPreview.from_json({}).images == []
    assert Plant.from_json({"id": "1", "additional_informations": None}).additional_informations == {}
    assert PlantInformation.from_json({"order": None}).order == 0
    p = Plant.from_json({"id": "1", "images": [GCS.format("1", "Folhas.jpg")], "additional_informations": {"A": 1}})
    assert p.additional_informations == {"A": "1"} and p.images[0].endswith("/1/folhas.jpg")


# ---------------- API (mock) ----------------
@pytest.mark.asyncio
async def test_api_lista_e_cache():
    calls = []

    def h(req: httpx.Request):
        calls.append(req.url.path)
        if req.url.path == "/plants/preview":
            return httpx.Response(200, json={"hasMore": True, "lastKey": "k", "data": [
                {"id": "p1", "popular_name": "A", "scientific_name": "B", "images": []}]})
        if req.url.path == "/plants/p1":
            return httpx.Response(200, json={"id": "p1", "popular_name": "A", "scientific_name": "B",
                                             "images": [], "additional_informations": {"X": "y"}})
        if req.url.path == "/plant-informations":
            return httpx.Response(200, json={"data": [
                {"field_name": "B", "order": 2, "description": "d"}, {"field_name": "A", "order": 1, "description": "d"}]})
        return httpx.Response(404)

    api = mock_api(h)
    page = await api.list_plants()
    assert page.has_more and page.last_key == "k" and page.data[0].id == "p1"
    await api.get_plant("p1"); await api.get_plant("p1")
    assert calls.count("/plants/p1") == 1  # cache
    infos = await api.list_informations(); await api.list_informations()
    assert [i.field_name for i in infos] == ["A", "B"]  # ordenado
    assert calls.count("/plant-informations") == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("status,exc", [(400, PlantNotFound), (404, PlantNotFound), (500, ApiError), (503, ApiError)])
async def test_api_status(status, exc):
    api = mock_api(lambda r: httpx.Response(status, json={"code": "x"}))
    with pytest.raises(exc):
        await api.get_plant("abc")


@pytest.mark.asyncio
async def test_api_id_malicioso_nao_faz_requisicao():
    called = []
    api = mock_api(lambda r: called.append(r) or httpx.Response(200, json={}))
    with pytest.raises(PlantNotFound):
        await api.get_plant("../plants/preview")
    assert not called


@pytest.mark.asyncio
async def test_api_rede_cai_com_retry():
    n = {"c": 0}

    def h(req):
        n["c"] += 1
        raise httpx.ConnectError("sem rede")

    api = mock_api(h)
    with pytest.raises(ApiError, match="conexão"):
        await api.list_plants()
    assert n["c"] == 2  # 1 retry


@pytest.mark.asyncio
async def test_api_retry_recupera():
    n = {"c": 0}

    def h(req):
        n["c"] += 1
        if n["c"] == 1:
            raise httpx.ReadTimeout("t")
        return httpx.Response(200, json={"hasMore": False, "data": []})

    page = await mock_api(h).list_plants()
    assert page.data == [] and not page.has_more


@pytest.mark.asyncio
async def test_api_json_invalido():
    api = mock_api(lambda r: httpx.Response(200, content=b"<html>"))
    with pytest.raises(ApiError):
        await api.list_plants()


def test_https_obrigatorio(monkeypatch):
    import importlib
    monkeypatch.setenv("BIOEDUCA_API_URL", "http://inseguro.test")
    monkeypatch.delenv("BIOEDUCA_ALLOW_HTTP", raising=False)
    with pytest.raises(RuntimeError):
        importlib.reload(config)
    monkeypatch.delenv("BIOEDUCA_API_URL")
    importlib.reload(config)


# ---------------- QR ----------------
def _qr_jpeg(text, scale=8, border=40, angle=0, noise=0):
    img = cv2.QRCodeEncoder.create().encode(text)
    img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, border, border, border, border, cv2.BORDER_CONSTANT, value=255)
    if angle:
        h, w = img.shape
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        img = cv2.warpAffine(img, m, (w, h), borderValue=255)
    if noise:
        img = np.clip(img.astype(int) + np.random.randint(-noise, noise, img.shape), 0, 255).astype("uint8")
    return cv2.imencode(".jpg", img)[1].tobytes()


@pytest.mark.parametrize("kw", [{}, {"scale": 4}, {"scale": 20}, {"angle": 15}, {"noise": 40}])
def test_qr_le(kw):
    assert qr.decode_qr(_qr_jpeg("GUXtqmaDogOGPs0Hax2r", **kw)) == "GUXtqmaDogOGPs0Hax2r"


def test_qr_lixo_nao_quebra():
    assert qr.decode_qr(b"") is None
    assert qr.decode_qr(b"not an image") is None
    blank = cv2.imencode(".jpg", np.full((400, 400), 255, np.uint8))[1].tobytes()
    assert qr.decode_qr(blank) is None


def test_qr_de_outra_origem_e_rejeitado_pelo_validador():
    text = qr.decode_qr(_qr_jpeg("https://exemplo.com/promo?x=1"))
    assert text and not is_valid_plant_id(text)


def test_qr_imagem_grande_e_reduzida():
    assert qr.decode_qr(_qr_jpeg("sRa5yOonHa3mb2NqMGVL", scale=40, border=200)) == "sRa5yOonHa3mb2NqMGVL"


# ---------------- telas ----------------
def make_app():
    from bioeduca.services.catalog import Catalog
    from bioeduca.services.filters import Filters
    from bioeduca.services.image_cache import ImageCache
    api = BioEducaApi()
    return SimpleNamespace(is_dark=False, set_dark=lambda v: None, open_url=None, api=api,
                           catalog=Catalog(api), images=ImageCache(), plant_filters=Filters(),
                           offline_only=False, set_offline_only=lambda v: None,
                           permissions=None, toast=lambda m: None, page=None)


def test_telas_constroem():
    import flet as ft
    from bioeduca.ui import common
    from bioeduca.ui.configurations import ConfigurationsView
    from bioeduca.ui.home import HomeView
    from bioeduca.ui.plant_detail import PlantDetailView
    from bioeduca.ui.plants import PlantsView
    app = make_app()
    for v in (HomeView(app), PlantsView(app), PlantDetailView(app, "id", "N", None), ConfigurationsView(app)):
        assert v.controls
    pv = PlantsView(app)
    assert isinstance(pv._card(PlantPreview("1", "A", "B", ["https://x/y.jpg"])), ft.Control)
    assert isinstance(pv._card(PlantPreview("1", "A", "B", [])), ft.Control)  # sem foto
    common.CachedImage(app, "https://x/a.jpg", width=80, height=80)
    PlantDetailView(app, "id", "N", None)._carousel([])
    PlantDetailView(app, "id", "N", None)._carousel(["https://x/a.jpg"])
    common.empty("x"); common.loading(); common.unavailable(); common.unavailable(80)


# ---------------- servidor real (rede) ----------------
real = pytest.mark.skipif(os.environ.get("SKIP_NETWORK") == "1", reason="sem rede")


@real
@pytest.mark.asyncio
async def test_real_todas_as_plantas_e_detalhes():
    api = BioEducaApi()
    try:
        key, total, ids = None, 0, []
        while True:
            page = await api.list_plants(key)
            total += len(page.data); ids += [p.id for p in page.data]
            if not page.has_more:
                break
            key = page.last_key
        assert total >= 18 and len(set(ids)) == total  # sem duplicatas na paginacao
        infos = await api.list_informations()
        names = {i.field_name for i in infos}
        for pid in ids:
            plant = await api.get_plant(pid)
            assert plant.popular_name and plant.scientific_name and plant.images
            assert set(plant.additional_informations) <= names, f"campo sem descricao em {plant.popular_name}"
            assert all(u.startswith(config.IMAGE_BASE_URL) for u in plant.images)
    finally:
        await api.aclose()


@real
@pytest.mark.asyncio
async def test_real_id_inexistente():
    api = BioEducaApi()
    try:
        with pytest.raises(PlantNotFound):
            await api.get_plant("naoexiste123")
    finally:
        await api.aclose()


@real
@pytest.mark.asyncio
async def test_real_fotos_hospedadas_abrem():
    api = BioEducaApi()
    try:
        page = await api.list_plants()
        async with httpx.AsyncClient(timeout=30) as c:
            ok = 0
            for p in page.data:
                for u in p.images:
                    try:
                        r = await c.get(u)
                    except httpx.TimeoutException:
                        pytest.skip("rede instavel (timeout) - teste de rede ignorado")
                    if r.status_code == 200:
                        assert r.headers["content-type"].startswith("image/") and len(r.content) > 5000
                        ok += 1
            assert ok >= 20
    finally:
        await api.aclose()

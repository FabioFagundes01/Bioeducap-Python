"""Busca e filtros: texto, meses, biomas, grupos ecologicos."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bioeduca.models import Plant  # noqa: E402
from bioeduca.services import filters as F  # noqa: E402


def mk(pid, popular, sci, **info):
    return Plant(id=pid, popular_name=popular, scientific_name=sci, additional_informations=info)


PLANTS = [
    mk("1", "Ipê-rosa", "Handroanthus impetiginosus (Mart.) Mattos", **{
        "Família": "BIGNONIACEAE", "Origem": "Nativa", "Bioma": "Amazônia, Caatinga, Cerrado, Mata Atlântica",
        "Grupo ecológico": "Secundária", "Época de floração": "jul.-ago.", "Época de frutificação": "set.-out."}),
    mk("2", "Araçá-goiaba", "Psidium longipetiolatum", **{
        "Família": "MYRTACEAE", "Origem": "Nativa", "Bioma": "Mata Atlântica",
        "Grupo ecológico": "Secundária", "Época de floração": "nov.-dez.", "Época de frutificação": "fev.-mar."}),
    mk("3", "Sequóia", "Sequoia sempervirens", **{
        "Família": "CUPRESSACEAE", "Origem": "Exótica", "Bioma": "Floresta Temperada",
        "Época de floração": "nov.-mar.", "Época de frutificação": "set.-dez."}),
    mk("4", "Guabiroba", "Campomanesia xanthocarpa", **{
        "Família": "MYRTACEAE", "Origem": "Nativa", "Bioma": "Mata Atlântica e Pampa.",
        "Grupo ecológico": "Secundária à clímax", "Época de floração": "out.-nov."}),
    mk("5", "Sem dados", "Nada nada"),
]


def names(f):
    return [p.popular_name for p in F.apply(PLANTS, f)]


# ---------- texto ----------
@pytest.mark.parametrize("q,expected", [
    ("", ["Ipê-rosa", "Araçá-goiaba", "Sequóia", "Guabiroba", "Sem dados"]),
    ("ipe", ["Ipê-rosa"]),                      # nao acha 'longipetiolatum'
    ("IPÊ", ["Ipê-rosa"]),                      # maiuscula e acento
    ("ipe ros", ["Ipê-rosa"]),                  # varios termos (todos precisam casar)
    ("araca", ["Araçá-goiaba"]),
    ("psidium lon", ["Araçá-goiaba"]),          # nome cientifico
    ("myrtaceae", ["Araçá-goiaba", "Guabiroba"]),  # familia
    ("  sequoia  ", ["Sequóia"]),
    ("xyz", []),
    ("ipe zzz", []),
])
def test_busca(q, expected):
    assert names(F.Filters(query=q)) == expected


def test_busca_com_caracteres_especiais_nao_quebra():
    for q in ["(", "[a-", "\\", ".*", "%", "ç~´`", "a" * 500, "\n\t"]:
        F.apply(PLANTS, F.Filters(query=q))


# ---------- meses ----------
@pytest.mark.parametrize("text,expected", [
    ("jul.-ago.", {7, 8}),
    ("ago.-fev.", {8, 9, 10, 11, 12, 1, 2}),         # vira o ano
    ("dez-fev.", {12, 1, 2}),
    ("agosto a janeiro", {8, 9, 10, 11, 12, 1}),
    ("de março até maio", {3, 4, 5}),
    ("nov.", {11}),
    ("mar.", {3}),
    ("Amentilho (masculino) abr-jun. Estróbilo (feminino) set-nov.", {4, 5, 6, 9, 10, 11}),
    ("marrom e março", {3}),                          # 'marrom' nao e mes
    ("", set()),
    ("sem informação", set()),
])
def test_meses(text, expected):
    assert F.parse_months(text) == expected


def test_filtro_floresce_em():
    f = F.Filters(); f.bloom = 11
    assert names(f) == ["Araçá-goiaba", "Sequóia", "Guabiroba"]
    f.bloom = 7
    assert names(f) == ["Ipê-rosa"]
    f.bloom = 5
    assert names(f) == []


def test_filtro_frutifica_em():
    f = F.Filters(); f.fruit = 3
    assert names(f) == ["Araçá-goiaba"]


# ---------- categorias ----------
def test_origem():
    f = F.Filters(); f.origins = {"Exótica"}
    assert names(f) == ["Sequóia"]
    f.origins = {"Nativa", "Exótica"}  # OU dentro da categoria
    assert names(f) == ["Ipê-rosa", "Araçá-goiaba", "Sequóia", "Guabiroba"]


def test_bioma_divide_valores_compostos():
    assert F.biomes(PLANTS[0]) == ["Amazônia", "Caatinga", "Cerrado", "Mata Atlântica"]
    assert F.biomes(PLANTS[3]) == ["Mata Atlântica", "Pampa"]  # "X e Y." -> 2 biomas
    f = F.Filters(); f.biomes = {"Pampa"}
    assert names(f) == ["Guabiroba"]
    f.biomes = {"Mata Atlântica"}
    assert names(f) == ["Ipê-rosa", "Araçá-goiaba", "Guabiroba"]


@pytest.mark.parametrize("text,expected", [
    ("Pioneira", ["Pioneira"]),
    ("Secundária tardia", ["Secundária tardia"]),
    ("Secundária", ["Secundária"]),
    ("Secundária à clímax", ["Secundária", "Clímax"]),
    ("Espécie secundária longeva, mas de temperamento pioneiro.", ["Pioneira", "Secundária"]),
    ("Clímax exigente de luz", ["Clímax"]),
    ("", []),
])
def test_grupo_ecologico(text, expected):
    assert F.ecological_groups(mk("x", "a", "b", **{"Grupo ecológico": text})) == expected


# ---------- combinacoes ----------
def test_categorias_diferentes_combinam_com_E():
    f = F.Filters(); f.origins = {"Nativa"}; f.biomes = {"Mata Atlântica"}; f.bloom = 11
    assert names(f) == ["Araçá-goiaba", "Guabiroba"]
    f.query = "guab"
    assert names(f) == ["Guabiroba"]


def test_planta_sem_dados_some_com_qualquer_filtro_de_campo():
    f = F.Filters(); f.origins = {"Nativa"}
    assert "Sem dados" not in names(f)


def test_contagem_e_limpeza():
    f = F.Filters(query="x"); f.origins = {"Nativa"}; f.biomes = {"A", "B"}; f.bloom = 3
    assert f.active_count() == 4 and f.is_active()
    f.clear_filters()
    assert f.active_count() == 0 and f.is_active()      # a busca continua
    f.clear_all()
    assert not f.is_active()


def test_opcoes_com_contagem():
    o = F.options(PLANTS)
    assert ("Nativa", 3) in o["origins"] and ("Exótica", 1) in o["origins"]
    assert dict(o["biomes"])["Mata Atlântica"] == 3
    assert dict(o["families"])["MYRTACEAE"] == 2
    assert o["groups"] and all(isinstance(n, int) for _, n in o["groups"])


def test_campo_com_nome_diferente_de_acento_e_caixa():
    p = mk("1", "A", "B", **{"FAMILIA": "x"})
    assert F.info(p, "Família") == "x"

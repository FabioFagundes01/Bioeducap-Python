"""Busca e filtros do catalogo de plantas (logica pura, sem interface)."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from ..models import Plant

MONTH_LABELS = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
_MONTH_NAMES = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}
_MONTH_RE = re.compile(r"\b(" + "|".join(sorted(_MONTH_NAMES, key=len, reverse=True)) + r")\b")
_RANGE_SEP = re.compile(r"^\s*(?:-|a|ate)\s*$")  # "ago.-fev.", "agosto a janeiro"


def norm(s: str) -> str:
    """Minusculas, sem acentos e sem espacos extras (busca tolerante)."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def info(plant: Plant, field_name: str) -> str:
    """Valor de um campo informativo, ignorando acento/maiuscula no nome do campo."""
    want = norm(field_name)
    for k, v in plant.additional_informations.items():
        if norm(k) == want:
            return v
    return ""


# ---------------------------------------------------------------- valores derivados
def origin(plant: Plant) -> str:
    v = norm(info(plant, "Origem")).strip(" .")
    return {"nativa": "Nativa", "exotica": "Exótica"}.get(v, "")


def family(plant: Plant) -> str:
    return info(plant, "Família").strip(" .").upper()


def biomes(plant: Plant) -> list[str]:
    raw = info(plant, "Bioma")
    out: list[str] = []
    for tok in re.split(r",|;|/|\se\s", raw):
        tok = tok.strip(" .\n\t")
        if tok and tok not in out:
            out.append(tok[0].upper() + tok[1:])
    return out


def ecological_groups(plant: Plant) -> list[str]:
    t = norm(info(plant, "Grupo ecológico"))
    out = []
    if "pioneir" in t:  # pioneira / pioneiro
        out.append("Pioneira")
    if "secundaria tardia" in t:
        out.append("Secundária tardia")
    elif "secundaria" in t:
        out.append("Secundária")
    if "climax" in t:
        out.append("Clímax")
    return out


def parse_months(text: str) -> set[int]:
    """'ago.-fev.' -> {8,9,10,11,12,1,2}; aceita meses soltos e intervalos que viram o ano."""
    t = norm(text)
    found = [(m.group(1), m.start(), m.end()) for m in _MONTH_RE.finditer(t)]
    months: set[int] = set()
    i = 0
    while i < len(found):
        name, _, end = found[i]
        start_m = _MONTH_NAMES[name]
        if i + 1 < len(found) and _RANGE_SEP.match(t[end:found[i + 1][1]].replace(".", "")):
            end_m = _MONTH_NAMES[found[i + 1][0]]
            m = start_m
            while True:
                months.add(m)
                if m == end_m:
                    break
                m = m % 12 + 1
            i += 2
        else:
            months.add(start_m)
            i += 1
    return months


def bloom_months(plant: Plant) -> set[int]:
    return parse_months(info(plant, "Época de floração"))


def fruit_months(plant: Plant) -> set[int]:
    return parse_months(info(plant, "Época de frutificação"))


# ---------------------------------------------------------------- filtros
@dataclass
class Filters:
    query: str = ""
    origins: set[str] = field(default_factory=set)
    biomes: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    families: set[str] = field(default_factory=set)
    bloom: int | None = None   # mes (1-12)
    fruit: int | None = None

    def active_count(self) -> int:
        """Quantos filtros (sem contar a busca) estao ligados."""
        return (len(self.origins) + len(self.biomes) + len(self.groups) + len(self.families)
                + (self.bloom is not None) + (self.fruit is not None))

    def is_active(self) -> bool:
        return bool(self.query.strip()) or self.active_count() > 0

    def clear_filters(self) -> None:
        self.origins.clear(); self.biomes.clear(); self.groups.clear(); self.families.clear()
        self.bloom = self.fruit = None

    def clear_all(self) -> None:
        self.query = ""
        self.clear_filters()


def matches(plant: Plant, f: Filters) -> bool:
    tokens = re.findall(r"[a-z0-9]+", norm(f.query))
    if tokens:
        # cada termo precisa ser o INICIO de alguma palavra ("ipe" acha "Ipê-rosa", mas nao "longipetiolatum")
        words = re.findall(r"[a-z0-9]+", norm(" ".join([plant.popular_name, plant.scientific_name, family(plant)])))
        if not all(any(w.startswith(t) for w in words) for t in tokens):
            return False
    # dentro de cada categoria vale "OU"; entre categorias vale "E"
    if f.origins and origin(plant) not in f.origins:
        return False
    if f.biomes and not (set(biomes(plant)) & f.biomes):
        return False
    if f.groups and not (set(ecological_groups(plant)) & f.groups):
        return False
    if f.families and family(plant) not in f.families:
        return False
    if f.bloom is not None and f.bloom not in bloom_months(plant):
        return False
    if f.fruit is not None and f.fruit not in fruit_months(plant):
        return False
    return True


def apply(plants: list[Plant], f: Filters) -> list[Plant]:
    return [p for p in plants if matches(p, f)]


def options(plants: list[Plant]) -> dict[str, list[tuple[str, int]]]:
    """Opcoes disponiveis para cada filtro, com a quantidade de plantas (ordenadas)."""
    def count(getter) -> list[tuple[str, int]]:
        c: Counter[str] = Counter()
        for p in plants:
            vals = getter(p)
            for v in ([vals] if isinstance(vals, str) else vals):
                if v:
                    c[v] += 1
        return sorted(c.items(), key=lambda kv: (-kv[1], norm(kv[0])))

    return {
        "origins": count(origin),
        "biomes": count(biomes),
        "groups": count(ecological_groups),
        "families": count(family),
    }

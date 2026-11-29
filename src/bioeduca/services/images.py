"""URLs das fotos das plantas.

A API devolve URLs do bucket antigo do Google (hoje bloqueado por falta de faturamento) e com
o nome do arquivo com a codificacao corrompida ("IndivÃ­duo"). Aqui mapeamos cada URL para a
copia hospedada em IMAGE_BASE_URL, usando um nome "slug" estavel: <base>/<plant_id>/<slug>.jpg
"""
from __future__ import annotations

import os
import re
import unicodedata
from urllib.parse import unquote

from .. import config

_GCS_RE = re.compile(r"/plants%2F([A-Za-z0-9_-]+)/(.+)$")


def fix_mojibake(s: str) -> str:
    """'IndivÃ­duo' -> 'Indivíduo' (UTF-8 lido como latin-1/cp1252)."""
    for enc in ("cp1252", "latin-1"):
        try:
            return s.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return s


def slug_name(file_name: str) -> str:
    """Nome de arquivo -> slug ASCII minusculo, sempre com extensao .jpg."""
    stem = os.path.splitext(fix_mojibake(unquote(file_name)))[0]
    stem = unicodedata.normalize("NFKD", stem.replace("�", "i")).encode("ascii", "ignore").decode()
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-") or "foto"
    return f"{stem}.jpg"


def resolve_image(plant_id: str, value: str) -> str:
    """Converte o que a API devolve em URL utilizavel.

    - /plants/preview e /plants/:id devolvem URLs completas do bucket antigo (trocamos o host);
    - GET /plants devolve so o NOME do arquivo ("IndivÃ­duo adulto.jpg").
    """
    if value.startswith(("http://", "https://")):
        return rewrite_image_url(value)
    base = config.IMAGE_BASE_URL
    if not base or not plant_id:
        return value
    return f"{base}/{plant_id}/{slug_name(value)}"


def rewrite_image_url(url: str) -> str:
    base = config.IMAGE_BASE_URL
    m = _GCS_RE.search(url)
    if not base or not m:
        return url
    plant_id, name = m.group(1), m.group(2)
    return f"{base}/{plant_id}/{slug_name(name)}"

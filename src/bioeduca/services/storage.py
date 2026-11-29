"""Armazenamento local (dados salvos para uso offline).

No Android o Flet expoe a pasta privada do app em FLET_APP_STORAGE_DATA (persiste entre
atualizacoes e some ao desinstalar). Em desenvolvimento/testes usamos ~/.bioeduca.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

_override: Path | None = None


def set_root(path: str | Path | None) -> None:
    """Usado pelos testes para isolar o armazenamento."""
    global _override
    _override = Path(path) if path else None


def data_dir() -> Path:
    base = _override or Path(os.environ.get("FLET_APP_STORAGE_DATA") or (Path.home() / ".bioeduca" / "data"))
    p = base / "bioeduca"
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(name: str, default: Any = None) -> Any:
    try:
        return json.loads((data_dir() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default  # ausente ou corrompido: o app simplesmente rebaixa


def write_json(name: str, obj: Any) -> None:
    """Escrita atomica: nunca deixa um arquivo pela metade se o app for encerrado."""
    d = data_dir()
    fd, tmp = tempfile.mkstemp(dir=d, prefix=name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, d / name)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def delete(name: str) -> None:
    try:
        (data_dir() / name).unlink()
    except OSError:
        pass

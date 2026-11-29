"""Monta docs/plants/<id>/<slug>.jpg a partir da pasta com as fotos originais.

Uso:  python tools/build_images.py <pasta_com_subpastas_por_especie> [--out docs/plants]

- Le as plantas da API e casa cada uma com a subpasta pelo nome cientifico (2 primeiras palavras).
- Casa cada foto pelo nome (ignora maiusculas, acentos e extensao).
- Redimensiona (lado maior <= 1400 px), aplica rotacao EXIF e salva JPEG qualidade 82.
- Lista as plantas/fotos que NAO foram encontradas.
"""
import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

import httpx
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bioeduca.services.images import fix_mojibake, slug_name  # noqa: E402

API = "https://lcad.deinfo.uepg.br/bioeduca"
MAX_SIDE, QUALITY = 1400, 82


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", fix_mojibake(s).replace("�", "i")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


def species_key(s: str) -> str:
    return " ".join(norm(s).split()[:2])


def all_plants():
    c, last, out = httpx.Client(timeout=30), None, []
    while True:
        d = c.get(f"{API}/plants/preview", params={"perPage": 10, **({"lastKey": last} if last else {})}).json()
        out += d["data"]
        if not d["hasMore"]:
            return out
        last = d["lastKey"]


def convert(src: Path, dst: Path) -> None:
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=QUALITY, optimize=True, progressive=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", default="docs/plants")
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    folders: dict[str, Path] = {}
    for d in src.iterdir():
        if d.is_dir():
            folders.setdefault(species_key(d.name), d)

    done = total = 0
    missing_plants, missing_files = [], []
    for p in all_plants():
        folder = folders.get(species_key(p["scientific_name"]))
        if folder is None:
            missing_plants.append(p["scientific_name"])
            continue
        files = {norm(f.stem): f for f in folder.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")}
        for url in p["images"]:
            total += 1
            name = url.split("/")[-1]
            f = files.get(norm(os.path.splitext(name)[0]))
            if f is None:
                missing_files.append(f"{p['scientific_name']} -> {fix_mojibake(name)}")
                continue
            convert(f, out / p["id"] / slug_name(name))
            done += 1
    size = sum(f.stat().st_size for f in out.rglob("*.jpg")) / 1e6 if out.exists() else 0
    print(f"{done}/{total} fotos convertidas ({size:.1f} MB em {out})")
    print("Plantas SEM pasta de fotos:", *missing_plants, sep="\n  ") if missing_plants else None
    print("Fotos nao encontradas:", *missing_files, sep="\n  ") if missing_files else None
    return 0


sys.exit(main())

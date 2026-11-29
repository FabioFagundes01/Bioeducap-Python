"""Verifica se as fotos de todas as plantas estao acessiveis.

Uso:  python tools/check_images.py
Sai com codigo 0 se todas as imagens responderem 200, 1 caso contrario.
"""
import asyncio
import sys
from collections import Counter

import httpx
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bioeduca.services.images import rewrite_image_url  # noqa: E402

API = "https://lcad.deinfo.uepg.br/bioeduca"


async def all_plants(c: httpx.AsyncClient):
    last = None
    while True:
        params = {"perPage": 10, **({"lastKey": last} if last else {})}
        d = (await c.get(f"{API}/plants/preview", params=params)).json()
        for p in d["data"]:
            yield p
        if not d.get("hasMore"):
            return
        last = d["lastKey"]


async def main() -> int:
    status = Counter()
    bad = []
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
        async for p in all_plants(c):
            for url in p["images"]:
                url = rewrite_image_url(url)  # mesma troca de URL que o app faz
                r = await c.head(url)
                status[r.status_code] += 1
                if r.status_code != 200:
                    bad.append((p["popular_name"], r.status_code, url))
    print("Resultado por status HTTP:", dict(status))
    for name, code, url in bad[:5]:
        print(f"  {code}  {name}  {url}")
    if bad:
        r = await httpx.AsyncClient().get(bad[0][2])
        print("\nMotivo informado pelo Google:\n", r.text[:300])
    return 0 if not bad else 1


sys.exit(asyncio.run(main()))

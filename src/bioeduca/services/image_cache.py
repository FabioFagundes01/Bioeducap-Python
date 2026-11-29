"""Cache de fotos em disco: depois de vistas (ou baixadas em Configuracoes) abrem sem internet."""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Callable

import httpx

from .. import config
from . import storage

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # recusa arquivos absurdos


class ImageCache:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client or httpx.AsyncClient(
            timeout=config.REQUEST_TIMEOUT, follow_redirects=True
        )
        self.offline_only = False
        self._mem: dict[str, bytes] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    # --- caminhos ------------------------------------------------------
    @staticmethod
    def _root() -> Path:
        p = storage.data_dir() / "images"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _path(self, url: str) -> Path:
        return self._root() / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".img")

    def has(self, url: str) -> bool:
        return url in self._mem or self._path(url).exists()

    # --- leitura -------------------------------------------------------
    async def get(self, url: str) -> bytes | None:
        """Bytes da foto (disco -> rede). None se indisponivel; nunca levanta excecao."""
        if not url.startswith("https://"):
            return None  # so HTTPS
        if url in self._mem:
            return self._mem[url]
        path = self._path(url)
        try:
            if path.exists():
                data = path.read_bytes()
                if data:
                    return self._remember(url, data)
        except OSError:
            pass
        if self.offline_only:
            return None
        try:
            r = await self._client.get(url)
        except httpx.HTTPError:
            return None
        ctype = r.headers.get("content-type", "")
        if (r.status_code != 200 or not ctype.startswith("image/")
                or not r.content or len(r.content) > MAX_IMAGE_BYTES):
            return None  # paginas de erro (403/404) nunca entram no cache
        try:
            path.write_bytes(r.content)
        except OSError:
            pass  # sem espaco: entrega mesmo assim
        return self._remember(url, r.content)

    def _remember(self, url: str, data: bytes) -> bytes:
        if len(self._mem) >= 24:
            self._mem.pop(next(iter(self._mem)))
        self._mem[url] = data
        return data

    # --- gestao --------------------------------------------------------
    def stats(self) -> tuple[int, int]:
        """(quantidade de fotos salvas, bytes ocupados)."""
        files = list(self._root().glob("*.img"))
        return len(files), sum(f.stat().st_size for f in files)

    def clear(self) -> None:
        self._mem.clear()
        for f in self._root().glob("*.img"):
            try:
                f.unlink()
            except OSError:
                pass

    async def prefetch(
        self, urls: list[str], progress: Callable[[int, int], None] | None = None, concurrency: int = 4
    ) -> tuple[int, int]:
        """Baixa as fotos que faltam. Devolve (ok, falhas)."""
        todo = [u for u in dict.fromkeys(urls) if not self._path(u).exists()]
        done = ok = 0
        sem = asyncio.Semaphore(concurrency)

        async def one(u: str) -> None:
            nonlocal done, ok
            async with sem:
                data = await self.get(u)
            done += 1
            ok += data is not None
            if progress:
                progress(done, len(todo))

        await asyncio.gather(*(one(u) for u in todo))
        return ok, len(todo) - ok

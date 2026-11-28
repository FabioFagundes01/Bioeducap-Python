"""Cliente da API BioEduca (async, com cache em memoria)."""
from __future__ import annotations

import asyncio
import re
from urllib.parse import quote

import httpx

from ..config import API_BASE_URL, PAGE_SIZE, REQUEST_TIMEOUT
from ..models import Plant, PlantInformation, PlantPage, PlantPreview

# O QR Code so deve conter o id da planta; validamos antes de montar a URL
# para nao permitir que um QR malicioso altere o caminho da requisicao.
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class ApiError(Exception):
    pass


class PlantNotFound(ApiError):
    pass


def is_valid_plant_id(value: str) -> bool:
    return bool(_ID_RE.match(value or ""))


class BioEducaApi:
    def __init__(self, base_url: str = API_BASE_URL, client: httpx.AsyncClient | None = None):
        self._client = client or httpx.AsyncClient(
            base_url=base_url, timeout=REQUEST_TIMEOUT, follow_redirects=False
        )
        self._plants: dict[str, Plant] = {}
        self._informations: list[PlantInformation] | None = None

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, **params) -> dict:
        q = {k: v for k, v in params.items() if v is not None}
        for attempt in (1, 2):  # 1 nova tentativa em falha transitoria de rede
            try:
                r = await self._client.get(path, params=q)
                break
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise ApiError("Sem conexão com o servidor.") from e
                await asyncio.sleep(0.8)
        if r.status_code in (400, 404):
            raise PlantNotFound(path)
        if r.status_code != 200:
            raise ApiError(f"Erro do servidor ({r.status_code}).")
        try:
            return r.json()
        except ValueError as e:
            raise ApiError("Resposta inválida do servidor.") from e

    async def list_plants(self, last_key: str | None = None, per_page: int = PAGE_SIZE) -> PlantPage:
        d = await self._get("/plants/preview", perPage=per_page, lastKey=last_key)
        return PlantPage(
            data=[PlantPreview.from_json(x) for x in d.get("data", [])],
            has_more=bool(d.get("hasMore")),
            last_key=d.get("lastKey"),
        )

    async def get_plant(self, plant_id: str) -> Plant:
        if not is_valid_plant_id(plant_id):
            raise PlantNotFound(plant_id)
        if plant_id not in self._plants:
            d = await self._get(f"/plants/{quote(plant_id, safe='')}")
            self._plants[plant_id] = Plant.from_json(d)
        return self._plants[plant_id]

    async def list_informations(self) -> list[PlantInformation]:
        if self._informations is None:
            d = await self._get("/plant-informations")
            self._informations = sorted(
                (PlantInformation.from_json(x) for x in d.get("data", [])),
                key=lambda i: i.order,
            )
        return self._informations

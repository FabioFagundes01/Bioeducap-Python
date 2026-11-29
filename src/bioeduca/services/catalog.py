"""Catalogo de plantas com cache em disco (funciona sem internet depois da 1a sincronizacao)."""
from __future__ import annotations

import asyncio
import time
from typing import Callable

from ..models import Plant, PlantInformation
from . import storage
from .api import ApiError, BioEducaApi

CACHE_FILE = "catalog.json"
CACHE_VERSION = 1


class Catalog:
    def __init__(self, api: BioEducaApi):
        self.api = api
        self.plants: list[Plant] = []
        self.infos: list[PlantInformation] = []
        self.synced_at: float | None = None
        self.syncing = False
        self.last_error: str | None = None
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []

    # --- observadores (a lista de plantas se atualiza sozinha) ---------
    def subscribe(self, cb: Callable[[], None]) -> None:
        if cb not in self._listeners:
            self._listeners.append(cb)

    def unsubscribe(self, cb: Callable[[], None]) -> None:
        if cb in self._listeners:
            self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:
                pass  # um observador quebrado nao pode derrubar a sincronizacao

    # --- consulta ------------------------------------------------------
    @property
    def has_data(self) -> bool:
        return bool(self.plants)

    def get(self, plant_id: str) -> Plant | None:
        return next((p for p in self.plants if p.id == plant_id), None)

    @property
    def descriptions(self) -> dict[str, str]:
        return {i.field_name: i.description for i in self.infos}

    @property
    def order(self) -> dict[str, int]:
        return {i.field_name: i.order for i in self.infos}

    def all_image_urls(self) -> list[str]:
        return [u for p in self.plants for u in p.images]

    # --- disco ---------------------------------------------------------
    def load_cached(self) -> bool:
        data = storage.read_json(CACHE_FILE)
        if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
            return False
        try:
            plants = [Plant.from_json(d) for d in data.get("plants", [])]
            infos = [PlantInformation.from_json(d) for d in data.get("infos", [])]
        except (TypeError, ValueError, AttributeError):
            return False  # cache corrompido: ignora e sincroniza de novo
        if not plants:
            return False
        self.plants, self.infos = plants, infos
        self.synced_at = data.get("synced_at")
        self._notify()
        return True

    def _save(self) -> None:
        storage.write_json(CACHE_FILE, {
            "version": CACHE_VERSION,
            "synced_at": self.synced_at,
            "plants": [p.to_json() for p in self.plants],
            "infos": [i.to_json() for i in self.infos],
        })

    def clear_disk(self) -> None:
        storage.delete(CACHE_FILE)

    # --- rede ----------------------------------------------------------
    async def refresh(self) -> bool:
        """Sincroniza com o servidor. Em falha mantem os dados salvos e devolve False."""
        if self._lock.locked():
            return False
        async with self._lock:
            self.syncing, self.last_error = True, None
            self._notify()
            try:
                plants = await self.api.list_all_plants()
                infos = await self.api.list_informations_fresh()
                if not plants:
                    raise ApiError("O servidor não devolveu plantas.")
                self.plants = plants
                self.infos = sorted(infos, key=lambda i: i.order)
                self.synced_at = time.time()
                try:
                    self._save()
                except OSError:
                    pass  # sem espaco/permissao: segue funcionando em memoria
                return True
            except ApiError as e:
                self.last_error = str(e)
                return False
            finally:
                self.syncing = False
                self._notify()

    async def get_or_fetch(self, plant_id: str) -> Plant:
        """Planta do catalogo; se for nova (ex.: QR de planta recem-cadastrada) busca no servidor."""
        found = self.get(plant_id)
        if found:
            return found
        try:
            plant = await self.api.get_plant(plant_id)
        except ApiError as e:
            if self.api.offline_only or "conexão" in str(e).lower():
                raise ApiError("Sem conexão e esta planta não está salva neste aparelho.") from e
            raise
        self.plants.append(plant)
        try:
            self._save()
        except OSError:
            pass
        self._notify()
        return plant

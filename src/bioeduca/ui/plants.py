from __future__ import annotations

import flet as ft

from .. import config
from ..services.api import ApiError
from .common import empty, loading, thumb


class PlantsView(ft.Column):
    def __init__(self, app):
        super().__init__(expand=True)
        self.app = app
        self._last_key: str | None = None
        self._has_more = False
        self._list = ft.ListView(expand=True, spacing=12, padding=ft.Padding.symmetric(vertical=12))
        self.controls = [loading()]

    def did_mount(self) -> None:
        self.app.page.run_task(self._load_first)

    async def _load_first(self) -> None:
        try:
            await self._fetch()
        except ApiError as e:
            self.controls = [empty(str(e), ft.Icons.WIFI_OFF), ft.TextButton("Tentar novamente", on_click=self._retry)]
            self.update()
            return
        self.controls = [self._list] if self._list.controls else [empty("Não há plantas para listar")]
        self.update()

    async def _retry(self, e) -> None:
        self.controls = [loading()]
        self.update()
        await self._load_first()

    async def _fetch(self) -> None:
        page = await self.app.api.list_plants(self._last_key)
        self._last_key, self._has_more = page.last_key, page.has_more
        if self._list.controls and getattr(self._list.controls[-1], "data", None) == "more":
            self._list.controls.pop()
        for p in page.data:
            self._list.controls.append(self._card(p))
        if self._has_more:
            self._list.controls.append(
                ft.Container(
                    ft.TextButton("Carregar mais", on_click=self._load_more),
                    alignment=ft.Alignment.CENTER,
                    data="more",
                )
            )

    async def _load_more(self, e) -> None:
        try:
            await self._fetch()
        except ApiError as err:
            self.app.toast(str(err))
        self.update()

    def _card(self, p) -> ft.Control:
        async def open_plant(_):
            await self.app.show_plant(p.id, p.popular_name)

        return ft.Card(
            ft.Container(
                ft.Row(
                    [
                        thumb(p.images[0], 80)
                        if p.images
                        else ft.Icon(ft.Icons.LOCAL_FLORIST, size=80, color=config.LIGHT_GRAY),
                        ft.Column(
                            [
                                ft.Text(p.popular_name, size=20, weight=ft.FontWeight.BOLD, color=config.PRIMARY),
                                ft.Text(p.scientific_name, italic=True),
                            ],
                            expand=True,
                            spacing=2,
                        ),
                    ],
                    spacing=12,
                ),
                padding=10,
                ink=True,
                on_click=open_plant,
            )
        )

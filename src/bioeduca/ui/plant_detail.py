from __future__ import annotations

import flet as ft

from .. import config
from ..services.api import ApiError, PlantNotFound
from .common import CachedImage, empty, loading, unavailable


class PlantDetailView(ft.Column):
    def __init__(self, app, plant_id: str, popular_name: str, back):
        super().__init__(expand=True)
        self.app, self.plant_id, self.popular_name, self.back = app, plant_id, popular_name, back
        self.controls = [self._top_bar(), loading()]

    def _top_bar(self) -> ft.Control:
        async def go_back(_):
            await self.back()

        return ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, tooltip="Voltar")])

    def did_mount(self) -> None:
        self.app.page.run_task(self._load)

    async def _load(self) -> None:
        try:
            plant = await self.app.catalog.get_or_fetch(self.plant_id)
        except PlantNotFound:
            self.controls = [self._top_bar(), empty(f"Não foi possível encontrar a planta {self.popular_name}")]
            self.update()
            return
        except ApiError as e:
            self.controls = [self._top_bar(), empty(str(e), ft.Icons.WIFI_OFF)]
            self.update()
            return

        descriptions, order = self.app.catalog.descriptions, self.app.catalog.order
        sections = sorted(plant.additional_informations.items(), key=lambda kv: order.get(kv[0], 0))

        tiles = [
            ft.Card(
                ft.ExpansionTile(
                    title=ft.Text(name, weight=ft.FontWeight.BOLD, color=config.PRIMARY),
                    subtitle=ft.Text(value),
                    icon_color=config.PRIMARY,
                    controls=[
                        ft.Container(
                            ft.Text(descriptions.get(name) or f"Não foi possível encontrar dados sobre {value}"),
                            padding=ft.Padding.only(left=16, right=16, bottom=12),
                        )
                    ],
                )
            )
            for name, value in sections
        ]

        self.controls = [
            self._top_bar(),
            ft.ListView(
                expand=True,
                spacing=12,
                controls=[
                    ft.Text(plant.popular_name, size=24, weight=ft.FontWeight.BOLD, color=config.PRIMARY),
                    ft.Text(plant.scientific_name, size=16, italic=True),
                    self._carousel(plant.images),
                    *tiles,
                ],
            ),
        ]
        self.update()

    def _carousel(self, images: list[str]) -> ft.Control:
        if not images:
            return ft.Container(height=0)

        def open_zoom(url):
            async def handler(_):
                page = self.app.page
                width = min((page.width or 360) - 32, 700)
                height = (page.height or 640) * 0.7
                data = await self.app.images.get(url)  # ja esta em cache: abre na hora
                image = (ft.Image(src=data, fit=ft.BoxFit.CONTAIN) if data
                         else unavailable())
                page.show_dialog(
                    ft.AlertDialog(
                        content=ft.Container(
                            ft.InteractiveViewer(image, min_scale=1, max_scale=5),
                            width=width,
                            height=height,
                        ),
                        actions=[ft.TextButton("Fechar", on_click=lambda _: page.pop_dialog())],
                        content_padding=0,
                        inset_padding=16,
                    )
                )

            return handler

        return ft.Row(
            [
                CachedImage(
                    self.app, u, height=250, fit=ft.BoxFit.CONTAIN,
                    label="Foto da planta (toque para ampliar)", on_click=open_zoom(u),
                )
                for u in images
            ],
            scroll=ft.ScrollMode.AUTO,
            height=250,
        )

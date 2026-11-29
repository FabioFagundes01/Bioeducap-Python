from __future__ import annotations

import asyncio
import datetime
import time

import flet as ft

from .. import config
from ..services import filters as F
from .common import CachedImage, empty, loading


def _ago(ts: float | None) -> str:
    if not ts:
        return ""
    return datetime.datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")


class PlantsView(ft.Column):
    """Lista de plantas com busca e filtros. Funciona sem internet com os dados salvos."""

    def __init__(self, app):
        super().__init__(expand=True, spacing=8)
        self.app = app
        self.catalog = app.catalog
        self.filters: F.Filters = app.plant_filters  # sobrevive a trocar de aba
        self._list = ft.ListView(expand=True, spacing=12, padding=ft.Padding.symmetric(vertical=8))
        self._status = ft.Text("", size=12, color=config.LIGHT_GRAY)
        self._progress = ft.ProgressBar(visible=False, color=config.PRIMARY)
        self._banner = ft.Container(visible=False)
        self._sheet_refresh = None
        self._debounce: asyncio.Task | None = None
        # botao "x" compacto: so aparece quando ha texto (um IconButton padrao de 48px deixava a barra alta)
        self._clear_x = ft.IconButton(
            ft.Icons.CLOSE, icon_size=18, width=32, height=32, padding=0,
            tooltip="Limpar busca", on_click=self._clear_search, visible=bool(self.filters.query),
        )
        self._search = ft.TextField(
            hint_text="Buscar plantas",
            prefix_icon=ft.Icons.SEARCH,
            value=self.filters.query,
            height=44,
            text_size=15,
            text_vertical_align=ft.VerticalAlignment.CENTER,  # texto alinhado ao centro da lupa
            content_padding=ft.Padding.symmetric(horizontal=8, vertical=0),
            border_radius=22,
            border_width=1,
            on_change=self._on_search,
            on_submit=lambda e: None,
            suffix=self._clear_x,
        )
        self._filter_btn = ft.IconButton(ft.Icons.TUNE, tooltip="Filtros", on_click=self._open_filters)
        self._clear_btn = ft.TextButton("Limpar", on_click=self._clear_all, visible=False)
        self._body_slot = ft.Container(expand=True)
        self.controls = [
            ft.Row([ft.Container(self._search, expand=True), self._filter_btn], spacing=4),
            ft.Row([self._status, self._clear_btn], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            self._progress,
            self._banner,
            self._body_slot,
        ]

    # --- ciclo de vida -------------------------------------------------
    def did_mount(self) -> None:
        self.catalog.subscribe(self._on_catalog_change)
        self._render()

    def will_unmount(self) -> None:
        self.catalog.unsubscribe(self._on_catalog_change)

    def _on_catalog_change(self) -> None:
        try:
            self._render()
        except Exception:
            pass  # a tela pode ter sido fechada durante a sincronizacao

    # --- renderizacao --------------------------------------------------
    def _render(self) -> None:
        cat = self.catalog
        self._progress.visible = cat.syncing
        if not cat.has_data:
            if cat.syncing or (cat.last_error is None and cat.synced_at is None):
                self._body_slot.content = loading()
            else:
                self._body_slot.content = ft.Column(
                    [empty(cat.last_error or "Não foi possível carregar as plantas.", ft.Icons.WIFI_OFF),
                     ft.TextButton("Tentar novamente", on_click=self._retry)],
                    expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
            self._status.value = ""
            self._banner.visible = False
            self._safe_update()
            return

        shown = F.apply(cat.plants, self.filters)
        total = len(cat.plants)
        self._status.value = (f"{len(shown)} de {total} plantas" if self.filters.is_active() else f"{total} plantas")
        self._clear_btn.visible = self.filters.is_active()
        n = self.filters.active_count()
        self._filter_btn.badge = ft.Badge(label=str(n)) if n else None
        self._filter_btn.icon_color = config.PRIMARY if n else None
        self._banner.visible = bool(cat.last_error)
        if cat.last_error:
            when = _ago(cat.synced_at)
            self._banner.content = ft.Container(
                ft.Row([
                    ft.Icon(ft.Icons.CLOUD_OFF, size=18, color=config.LIGHT_GRAY),
                    ft.Text(f"Mostrando dados salvos{' de ' + when if when else ''}.", size=12, expand=True),
                    ft.TextButton("Atualizar", on_click=self._retry),
                ], spacing=8),
                padding=ft.Padding.symmetric(horizontal=8),
                border_radius=8,
                bgcolor=ft.Colors.with_opacity(0.08, config.LIGHT_GRAY),
            )

        self._list.controls = [self._card(p) for p in shown]
        if shown:
            self._body_slot.content = self._list
        else:
            self._body_slot.content = ft.Column(
                [empty("Nenhuma planta encontrada com esses critérios.", ft.Icons.SEARCH_OFF),
                 ft.TextButton("Limpar busca e filtros", on_click=self._clear_all)],
                expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        self._safe_update()
        if self._sheet_refresh:
            self._sheet_refresh()

    def _safe_update(self) -> None:
        try:
            self.update()
        except Exception:
            pass

    def _card(self, p) -> ft.Control:
        async def open_plant(_):
            await self.app.show_plant(p.id, p.popular_name)

        thumb = (CachedImage(self.app, p.images[0], width=80, height=80, radius=8, cache_width=240)
                 if p.images else ft.Icon(ft.Icons.LOCAL_FLORIST, size=80, color=config.LIGHT_GRAY))
        return ft.Card(
            ft.Container(
                ft.Row(
                    [
                        thumb,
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

    # --- busca ---------------------------------------------------------
    def _on_search(self, e) -> None:
        self.filters.query = self._search.value or ""
        self._clear_x.visible = bool(self.filters.query)
        try:
            self._clear_x.update()
        except Exception:
            pass  # ainda nao esta na tela
        if self._debounce:
            self._debounce.cancel()
        self._debounce = self.app.page.run_task(self._debounced_render)

    async def _debounced_render(self) -> None:
        try:
            await asyncio.sleep(0.25)
        except asyncio.CancelledError:
            return
        self._render()

    def _clear_search(self, e) -> None:
        self._search.value = ""
        self.filters.query = ""
        self._safe_field_update()
        self._render()

    def _clear_all(self, e) -> None:
        self.filters.clear_all()
        self._search.value = ""
        self._safe_field_update()
        self._render()

    def _safe_field_update(self) -> None:
        self._clear_x.visible = bool(self.filters.query)
        try:
            self._search.update()
        except Exception:
            pass  # campo ainda nao esta na tela (ex.: tela sendo trocada)

    async def _retry(self, e) -> None:
        await self.app.refresh_catalog()

    # --- folha de filtros ----------------------------------------------
    def _open_filters(self, e) -> None:
        opts = F.options(self.catalog.plants)
        f = self.filters

        def chip(label: str, count: int | None, selected: bool, on_toggle) -> ft.Chip:
            text = f"{label} ({count})" if count is not None else label
            return ft.Chip(
                label=ft.Text(text),
                selected=selected,
                show_checkmark=True,
                selected_color=ft.Colors.with_opacity(0.25, config.PRIMARY),
                on_select=lambda ev: (on_toggle(ev.control.selected), self._render()),
            )

        def multi(title: str, items: list[tuple[str, int]], chosen: set[str]):
            def toggle_for(value):
                def _t(selected):
                    chosen.add(value) if selected else chosen.discard(value)
                return _t
            return [
                ft.Text(title, weight=ft.FontWeight.BOLD),
                ft.Row([chip(v, n, v in chosen, toggle_for(v)) for v, n in items], wrap=True, spacing=8, run_spacing=8),
            ]

        def months(title: str, attr: str):
            current = getattr(f, attr)

            def make(m):
                def _t(selected):
                    setattr(f, attr, m if selected else None)
                    # so um mes por vez: desmarca os demais chips da mesma secao
                    for c in row.controls:
                        c.selected = (c.data == getattr(f, attr))
                    sheet_content.update()
                return _t

            row = ft.Row(wrap=True, spacing=8, run_spacing=8)
            for i, lab in enumerate(F.MONTH_LABELS, start=1):
                c = chip(lab, None, current == i, make(i))
                c.data = i
                row.controls.append(c)
            return [ft.Text(title, weight=ft.FontWeight.BOLD), row]

        sections: list[ft.Control] = []
        if opts["origins"]:
            sections += multi("Origem", opts["origins"], f.origins)
        if opts["biomes"]:
            sections += multi("Bioma", opts["biomes"], f.biomes)
        if opts["groups"]:
            sections += multi("Grupo ecológico", opts["groups"], f.groups)
        if opts["families"]:
            sections += multi("Família", opts["families"], f.families)
        sections += months("Floresce em", "bloom")
        sections += months("Frutifica em", "fruit")

        def reset(_):
            f.clear_filters()
            self.app.page.pop_dialog()
            self._render()
            self._open_filters(None)

        sheet_content = ft.Column(
            [
                ft.Row([
                    ft.Text("Filtros", size=20, weight=ft.FontWeight.BOLD),
                    ft.TextButton("Limpar filtros", on_click=reset),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                *sections,
                ft.FilledButton("Ver plantas", on_click=lambda _: self.app.page.pop_dialog(),
                                style=ft.ButtonStyle(bgcolor=config.PRIMARY, color=ft.Colors.WHITE)),
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
        )
        self._sheet_refresh = None
        self.app.page.show_dialog(
            ft.BottomSheet(
                content=ft.Container(sheet_content, padding=16),
                scrollable=True,
                show_drag_handle=True,
                on_dismiss=lambda _: setattr(self, "_sheet_refresh", None),
            )
        )

from __future__ import annotations

import datetime

import flet as ft

from .. import config


def _fmt_mb(b: int) -> str:
    return f"{b / 1_048_576:.1f} MB"


class ConfigurationsView(ft.Column):
    def __init__(self, app):
        super().__init__(expand=True, spacing=4, scroll=ft.ScrollMode.AUTO)
        self.app = app
        self._busy = False

        def toggle(e):
            app.set_dark(e.control.value)

        async def privacy(_):
            await app.open_url(config.PRIVACY_POLICY_URL)

        switch = ft.Switch(value=app.is_dark, on_change=toggle, active_color=config.PRIMARY)

        def toggle_row(_):
            switch.value = not switch.value
            switch.update()
            app.set_dark(switch.value)

        # --- uso offline ---
        self._offline_switch = ft.Switch(
            value=app.offline_only, active_color=config.PRIMARY, on_change=self._on_offline_toggle)
        self._photos_sub = ft.Text("")
        self._sync_sub = ft.Text("")
        self._progress = ft.ProgressBar(visible=False, value=0, color=config.PRIMARY)
        self._refresh_texts()

        self.controls = [
            ft.ListTile(title=ft.Text("Habilitar tema escuro"), trailing=switch, on_click=toggle_row),
            ft.Divider(),
            ft.Container(ft.Text("Uso offline", weight=ft.FontWeight.BOLD, color=config.PRIMARY),
                         padding=ft.Padding.only(left=16, top=4)),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.AIRPLANEMODE_ACTIVE_OUTLINED),
                title=ft.Text("Usar apenas dados salvos"),
                subtitle=ft.Text("Não usa a internet. Mostra só o que já foi salvo neste aparelho."),
                trailing=self._offline_switch,
                on_click=lambda _: self._set_offline(not self._offline_switch.value),
            ),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.SYNC),
                title=ft.Text("Atualizar plantas agora"),
                subtitle=self._sync_sub,
                on_click=self._sync_now,
            ),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.DOWNLOAD_FOR_OFFLINE_OUTLINED),
                title=ft.Text("Baixar todas as fotos"),
                subtitle=self._photos_sub,
                on_click=self._download_photos,
            ),
            ft.Container(self._progress, padding=ft.Padding.symmetric(horizontal=16)),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.DELETE_OUTLINE),
                title=ft.Text("Apagar dados salvos"),
                subtitle=ft.Text("Remove as plantas e fotos guardadas neste aparelho."),
                on_click=self._confirm_clear,
            ),
            ft.Divider(),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.PRIVACY_TIP_OUTLINED),
                title=ft.Text("Política de privacidade"),
                on_click=privacy,
            ),
            ft.ListTile(
                leading=ft.Icon(ft.Icons.INFO_OUTLINE),
                title=ft.Text(f"{config.APP_NAME} versão {config.APP_VERSION}"),
                subtitle=ft.Text("Projeto BioEduca – UEPG"),
            ),
        ]

    # --- textos dinamicos ----------------------------------------------
    def _refresh_texts(self) -> None:
        cat, images = self.app.catalog, self.app.images
        urls = cat.all_image_urls()
        saved = sum(1 for u in urls if images.has(u))
        _, size = images.stats()
        self._photos_sub.value = (
            f"{saved} de {len(urls)} fotos salvas ({_fmt_mb(size)}). Toque para baixar as que faltam."
            if urls else "Abra a lista de plantas com internet para começar."
        )
        if cat.synced_at:
            when = datetime.datetime.fromtimestamp(cat.synced_at).strftime("%d/%m/%Y às %H:%M")
            self._sync_sub.value = f"{len(cat.plants)} plantas salvas. Última atualização: {when}."
        else:
            self._sync_sub.value = "Ainda não sincronizado."

    def _safe_update(self) -> None:
        try:
            self.update()
        except Exception:
            pass

    # --- acoes ---------------------------------------------------------
    def _on_offline_toggle(self, e) -> None:
        self._set_offline(e.control.value)

    def _set_offline(self, value: bool) -> None:
        self._offline_switch.value = value
        self._offline_switch.update()
        self.app.set_offline_only(value)
        self.app.toast("Usando apenas dados salvos." if value else "Internet liberada.")

    async def _sync_now(self, e) -> None:
        if self.app.offline_only:
            self.app.toast("Desative \"Usar apenas dados salvos\" para atualizar.")
            return
        self.app.toast("Atualizando...")
        ok = await self.app.refresh_catalog()
        self.app.toast("Plantas atualizadas." if ok else (self.app.catalog.last_error or "Não foi possível atualizar."))
        self._refresh_texts()
        self._safe_update()

    async def _download_photos(self, e) -> None:
        if self._busy:
            return
        if self.app.offline_only:
            self.app.toast("Desative \"Usar apenas dados salvos\" para baixar.")
            return
        urls = self.app.catalog.all_image_urls()
        if not urls:
            self.app.toast("Sincronize as plantas primeiro.")
            return
        self._busy = True
        self._progress.visible, self._progress.value = True, 0
        self._safe_update()

        def on_progress(done: int, total: int) -> None:
            self._progress.value = done / total if total else 1
            self._photos_sub.value = f"Baixando... {done} de {total}"
            self._safe_update()

        ok, fail = await self.app.images.prefetch(urls, on_progress)
        self._busy = False
        self._progress.visible = False
        self._refresh_texts()
        self._safe_update()
        self.app.toast("Fotos salvas para uso offline." if not fail else f"{ok} fotos baixadas; {fail} indisponíveis.")

    async def _confirm_clear(self, e) -> None:
        page = self.app.page

        def do_clear(_):
            page.pop_dialog()
            self.app.images.clear()
            self.app.catalog.clear_disk()
            self._refresh_texts()
            self._safe_update()
            self.app.toast("Dados salvos apagados.")

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Apagar dados salvos?"),
                content=ft.Text(
                    "As fotos e as plantas guardadas neste aparelho serão removidas. "
                    "Sem internet o app não terá o que mostrar até sincronizar de novo."
                ),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                    ft.TextButton("Apagar", on_click=do_clear),
                ],
            )
        )

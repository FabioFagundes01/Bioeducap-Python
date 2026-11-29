from __future__ import annotations

import flet as ft

from .. import config


class ConfigurationsView(ft.Column):
    def __init__(self, app):
        super().__init__(expand=True, spacing=8)
        self.app = app

        def toggle(e):
            app.set_dark(e.control.value)

        async def privacy(_):
            await app.open_url(config.PRIVACY_POLICY_URL)

        switch = ft.Switch(value=app.is_dark, on_change=toggle, active_color=config.PRIMARY)

        def toggle_row(_):
            switch.value = not switch.value
            switch.update()
            app.set_dark(switch.value)

        self.controls = [
            ft.ListTile(title=ft.Text("Habilitar tema escuro"), trailing=switch, on_click=toggle_row),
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

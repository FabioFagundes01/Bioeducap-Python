from __future__ import annotations

import asyncio

import flet as ft
import flet_camera as fc
import flet_permission_handler as ph

from .. import config
from ..services import qr
from ..services.api import ApiError, PlantNotFound, is_valid_plant_id
from .common import loading


class HomeView(ft.Column):
    def __init__(self, app):
        super().__init__(expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        self.app = app
        self._scanning = False
        self._busy = False
        self._camera: fc.Camera | None = None
        self._flash = False
        self._descriptions: list[fc.CameraDescription] = []
        self._cam_index = 0
        self._render_idle()

    # --- tela inicial --------------------------------------------------
    def _render_idle(self) -> None:
        # Layout adaptavel: em paisagem/telas baixas o logo encolhe e a coluna rola,
        # entao o botao de escanear nunca fica escondido atras da barra inferior.
        page = getattr(self.app, "page", None)
        avail = ((getattr(page, "height", None) or 800) - 150)  # barra inferior + margens
        fixed = 30 + 56 + 48 + 40  # titulo + botao + botao de texto + espacos
        logo_h = max(110, min(260, (avail - fixed) * 0.6))
        gap = max(12, avail - fixed - logo_h)
        self.scroll = ft.ScrollMode.AUTO
        self.controls = [
            ft.Text("BioEduca", size=30, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
            ft.Image(src="logo.png", height=logo_h, fit=ft.BoxFit.CONTAIN, semantics_label="Logotipo BioEduca"),
            ft.Container(height=gap),
            ft.FilledButton(
                "Escanear código QR",
                icon=ft.Icons.QR_CODE,
                on_click=self._start_scan,
                style=ft.ButtonStyle(bgcolor=config.PRIMARY, color=ft.Colors.WHITE),
            ),
            ft.TextButton("Digitar o código manualmente", on_click=self._manual_dialog),
        ]

    # --- escaneamento --------------------------------------------------
    async def _start_scan(self, e) -> None:
        # A permissao so e pedida quando o usuario toca em "Escanear" (requisito da Play Store).
        status = await self.app.permissions.request(ph.Permission.CAMERA)
        if status != ph.PermissionStatus.GRANTED:
            self.app.page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text("Câmera necessária"),
                    content=ft.Text(
                        "A câmera é usada somente para ler o código QR da planta. "
                        "Nenhuma imagem é gravada ou enviada. Você também pode digitar o código manualmente."
                    ),
                    actions=[
                        ft.TextButton("Abrir configurações", on_click=self._open_settings),
                        ft.TextButton("Digitar código", on_click=self._manual_from_dialog),
                        ft.TextButton("Fechar", on_click=lambda _: self.app.page.pop_dialog()),
                    ],
                )
            )
            return
        if not qr.is_available():
            self.app.toast("Leitor de QR indisponível neste dispositivo. Digite o código.")
            await self._manual_dialog(None)
            return

        self._camera = fc.Camera(expand=True, content=self._camera_overlay())
        self.scroll = None
        self.controls = [
            ft.Container(self._camera, expand=True, border_radius=12, clip_behavior=ft.ClipBehavior.HARD_EDGE)
        ]
        self.update()
        try:
            self._descriptions = await self._camera.get_available_cameras()
            if not self._descriptions:
                raise RuntimeError("sem câmera")
            await self._init_camera()
        except Exception:
            await self._stop_scan()
            self.app.toast("Não foi possível abrir a câmera.")
            return
        self._scanning = True
        self.app.page.run_task(self._scan_loop)

    def _camera_overlay(self) -> ft.Control:
        def btn(icon, handler, tip):
            return ft.IconButton(
                icon,
                tooltip=tip,
                icon_color=ft.Colors.WHITE,
                bgcolor=ft.Colors.with_opacity(0.45, ft.Colors.BLACK),
                on_click=handler,
            )

        return ft.Stack(
            [
                ft.Container(btn(ft.Icons.CLOSE, self._on_close_click, "Fechar câmera"), left=10, top=10),
                ft.Container(
                    ft.Column(
                        [
                            btn(ft.Icons.FLASH_ON, self._toggle_flash, "Lanterna"),
                            btn(ft.Icons.CAMERA_ALT, self._switch_camera, "Trocar câmera"),
                        ],
                        spacing=12,
                    ),
                    right=10,
                    top=10,
                ),
                ft.Container(
                    ft.Text(
                        "Aponte a câmera para o código QR",
                        color=ft.Colors.WHITE,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    bottom=24,
                    left=0,
                    right=0,
                    alignment=ft.Alignment.CENTER,
                ),
            ]
        )

    async def _init_camera(self) -> None:
        desc = self._descriptions[self._cam_index % len(self._descriptions)]
        # enable_audio=False: o app nao precisa (nem solicita) o microfone.
        await self._camera.initialize(desc, fc.ResolutionPreset.MEDIUM, enable_audio=False)

    async def _scan_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while self._scanning and self._camera is not None:
            try:
                data = await self._camera.take_picture()
                text = await loop.run_in_executor(None, qr.decode_qr, data) if data else None
            except Exception:
                text = None
            if text and not self._busy:
                await self._handle_code(text.strip())
            await asyncio.sleep(0.4)

    async def _handle_code(self, code: str) -> None:
        if not is_valid_plant_id(code):
            return  # QR de outra origem: ignora e continua escaneando
        self._busy = True
        try:
            plant = await self.app.catalog.get_or_fetch(code)
        except PlantNotFound:
            self.app.toast("Planta não encontrada para este código.")
            await asyncio.sleep(1.5)
            self._busy = False
            return
        except ApiError as e:
            self.app.toast(str(e))
            await asyncio.sleep(1.5)
            self._busy = False
            return
        await self._stop_scan()
        await self.app.show_plant(plant.id, plant.popular_name, back=self.app.show_home)

    def on_resize(self) -> None:
        """Chamado pelo app quando a tela muda de tamanho/orientacao (so reflui a tela inicial)."""
        if not self._scanning and self._camera is None:
            self._render_idle()
            self.update()

    async def _stop_scan(self) -> None:
        self._scanning = False
        self._busy = False
        self._camera = None
        self._render_idle()
        try:
            self.update()
        except Exception:
            pass

    async def _on_close_click(self, e) -> None:
        await self._stop_scan()

    async def _toggle_flash(self, e) -> None:
        if self._camera:
            self._flash = not self._flash
            await self._camera.set_flash_mode(fc.FlashMode.TORCH if self._flash else fc.FlashMode.OFF)

    async def _switch_camera(self, e) -> None:
        if self._camera and self._descriptions:
            self._cam_index += 1
            await self._init_camera()

    async def _open_settings(self, e) -> None:
        self.app.page.pop_dialog()
        await self.app.permissions.open_app_settings()

    async def _manual_from_dialog(self, e) -> None:
        self.app.page.pop_dialog()
        await self._manual_dialog(None)

    # --- entrada manual (alternativa sem camera) -----------------------
    async def _manual_dialog(self, e) -> None:
        field = ft.TextField(label="Código da planta", autofocus=True, max_length=64)

        async def submit(_):
            code = (field.value or "").strip()
            if not is_valid_plant_id(code):
                field.error = "Código inválido"
                field.update()
                return
            self.app.page.pop_dialog()
            try:
                plant = await self.app.catalog.get_or_fetch(code)
            except PlantNotFound:
                self.app.toast("Planta não encontrada para este código.")
                return
            except ApiError as err:
                self.app.toast(str(err))
                return
            await self.app.show_plant(plant.id, plant.popular_name, back=self.app.show_home)

        field.on_submit = submit
        self.app.page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Digitar código"),
                content=field,
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda _: self.app.page.pop_dialog()),
                    ft.FilledButton("Buscar", on_click=submit),
                ],
            )
        )

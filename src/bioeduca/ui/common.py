import flet as ft

from .. import config


def loading() -> ft.Control:
    return ft.Container(ft.ProgressRing(color=config.PRIMARY), alignment=ft.Alignment.CENTER, expand=True)


def empty(text: str, icon=ft.Icons.SENTIMENT_DISSATISFIED) -> ft.Control:
    return ft.Container(
        ft.Column(
            [
                ft.Icon(icon, size=56, color=config.LIGHT_GRAY),
                ft.Text(text, text_align=ft.TextAlign.CENTER, color=config.LIGHT_GRAY),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
        expand=True,
        padding=24,
    )


def unavailable(size: float | None = None) -> ft.Control:
    """Aviso discreto quando a foto nao pode ser carregada (sem internet e nao salva, ou ausente)."""
    compact = size is not None and size < 120
    icon = ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED_OUTLINED, color=config.LIGHT_GRAY, size=28 if compact else 40)
    if compact:
        return ft.Container(icon, alignment=ft.Alignment.CENTER)
    return ft.Container(
        ft.Column(
            [icon, ft.Text("Foto não disponível", size=12, color=config.LIGHT_GRAY)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=4,
        ),
        alignment=ft.Alignment.CENTER,
    )


class CachedImage(ft.Container):
    """Foto carregada pelo cache em disco (abre sem internet se ja foi vista/baixada)."""

    def __init__(self, app, url: str, *, width=None, height=None, fit=ft.BoxFit.COVER,
                 radius: float = 0, label: str = "Foto da planta", on_click=None, cache_width=None):
        super().__init__(
            width=width,
            height=height,
            border_radius=radius,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            on_click=on_click,
            alignment=ft.Alignment.CENTER,
        )
        self._app, self._url, self._fit, self._label, self._cache_width = app, url, fit, label, cache_width
        self._img_w, self._img_h = width, height
        self.content = ft.ProgressRing(width=20, height=20, stroke_width=2, color=config.LIGHT_GRAY)
        if width is None:
            self.width = height  # espaco reservado enquanto carrega
        self._reserved_width = width is None

    def did_mount(self) -> None:
        self.page.run_task(self._load)

    async def _load(self) -> None:
        data = await self._app.images.get(self._url)
        if data:
            if self._reserved_width:
                self.width = None
            self.content = ft.Image(
                src=data,
                width=self._img_w,
                height=self._img_h,
                fit=self._fit,
                semantics_label=self._label,
                cache_width=self._cache_width,
                error_content=unavailable(self._img_h),
            )
        else:
            self.content = unavailable(self._img_h)
        try:
            self.update()
        except Exception:
            pass  # a tela ja foi fechada

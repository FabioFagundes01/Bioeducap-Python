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


def thumb(url: str, size: float = 72) -> ft.Control:
    return ft.Image(
        src=url,
        width=size,
        height=size,
        fit=ft.BoxFit.COVER,
        border_radius=8,
        cache_width=int(size * 3),  # decodifica em tamanho reduzido: menos memoria
        semantics_label="Foto da planta",
        error_content=ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED, color=config.LIGHT_GRAY),
    )

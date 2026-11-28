import flet as ft

from bioeduca.app import BioEducaApp


async def main(page: ft.Page) -> None:
    await BioEducaApp(page).start()


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")

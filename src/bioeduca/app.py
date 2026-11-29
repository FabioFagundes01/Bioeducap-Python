"""Shell do app: tema, navegacao inferior e roteamento entre telas."""
from __future__ import annotations

import flet as ft
import flet_permission_handler as ph

from . import config
from .services.api import BioEducaApi
from .services.catalog import Catalog
from .services.filters import Filters
from .services.image_cache import ImageCache
from .ui.configurations import ConfigurationsView
from .ui.home import HomeView
from .ui.plant_detail import PlantDetailView
from .ui.plants import PlantsView


class BioEducaApp:
    TAB_HOME, TAB_PLANTS, TAB_SETTINGS = 0, 1, 2

    def __init__(self, page: ft.Page):
        self.page = page
        self.api = BioEducaApi()
        self.catalog = Catalog(self.api)
        self.images = ImageCache()
        self.plant_filters = Filters()  # busca/filtros sobrevivem a trocar de aba
        self.offline_only = False
        self.permissions = ph.PermissionHandler()
        self.url_launcher = ft.UrlLauncher()
        self.prefs = ft.SharedPreferences()
        self.body = ft.Container(expand=True, padding=12)
        self.nav = ft.NavigationBar(
            selected_index=0,
            on_change=self._on_nav,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.HOME_OUTLINED, selected_icon=ft.Icons.HOME, label="Início"),
                ft.NavigationBarDestination(icon=ft.Icons.LOCAL_FLORIST_OUTLINED, selected_icon=ft.Icons.LOCAL_FLORIST, label="Plantas"),
                ft.NavigationBarDestination(icon=ft.Icons.SETTINGS_OUTLINED, selected_icon=ft.Icons.SETTINGS, label="Configurações"),
            ],
        )

    async def start(self) -> None:
        page = self.page
        page.title = config.APP_NAME
        page.padding = 0
        page.theme = ft.Theme(color_scheme_seed=config.PRIMARY)
        page.dark_theme = ft.Theme(color_scheme_seed=config.PRIMARY, color_scheme=ft.ColorScheme(surface=config.DARK_BG))
        page.theme_mode = ft.ThemeMode.LIGHT
        page.services.extend([self.permissions, self.url_launcher, self.prefs])
        try:
            if await self.prefs.get("dark_mode"):
                page.theme_mode = ft.ThemeMode.DARK
        except Exception:
            pass  # preferencia e opcional
        self._apply_bg()
        page.navigation_bar = self.nav
        page.on_resize = self._on_resize  # rotacao da tela
        page.on_view_pop = self._on_view_pop  # botao Voltar do Android / gesto de voltar
        page.add(ft.SafeArea(self.body, expand=True))
        await self.show_home()
        page.run_task(self._bootstrap)  # carrega dados salvos e sincroniza sem travar a abertura

    async def _bootstrap(self) -> None:
        try:
            self.set_offline_only(bool(await self.prefs.get("offline_only")), persist=False)
        except Exception:
            pass
        self.catalog.load_cached()  # dados salvos: a lista abre mesmo sem internet
        await self.refresh_catalog()

    async def refresh_catalog(self) -> bool:
        if self.offline_only:
            return False
        return await self.catalog.refresh()

    def set_offline_only(self, value: bool, persist: bool = True) -> None:
        self.offline_only = value
        self.api.offline_only = value
        self.images.offline_only = value
        if persist:
            self.page.run_task(self._save_pref, "offline_only", value)
        if not value:
            self.page.run_task(self.refresh_catalog)

    async def _save_pref(self, key: str, value) -> None:
        try:
            await self.prefs.set(key, value)
        except Exception:
            pass

    # --- navegacao -----------------------------------------------------
    async def _on_nav(self, e) -> None:
        idx = self.nav.selected_index
        await {
            self.TAB_HOME: self.show_home,
            self.TAB_PLANTS: self.show_plants,
            self.TAB_SETTINGS: self.show_settings,
        }[idx]()

    def _set(self, control: ft.Control) -> None:
        self.body.content = control
        self.page.update()

    async def show_home(self) -> None:
        self.nav.selected_index = self.TAB_HOME
        self._set(HomeView(self))

    async def show_plants(self) -> None:
        self.nav.selected_index = self.TAB_PLANTS
        self._set(PlantsView(self))

    async def show_settings(self) -> None:
        self.nav.selected_index = self.TAB_SETTINGS
        self._set(ConfigurationsView(self))

    async def show_plant(self, plant_id: str, popular_name: str = "", back=None) -> None:
        """Abre o detalhe numa tela empilhada: o Voltar do sistema retorna a tela anterior."""
        detail = PlantDetailView(self, plant_id, popular_name, self.pop_view)
        self.page.views.append(
            ft.View(route=f"/plant/{plant_id}", padding=12, controls=[ft.SafeArea(detail, expand=True)])
        )
        self.page.update()

    async def pop_view(self) -> None:
        if len(self.page.views) > 1:
            self.page.views.pop()
            self.page.update()

    def _on_resize(self, e) -> None:
        view = self.body.content
        if isinstance(view, HomeView):
            view.on_resize()

    async def _on_view_pop(self, e) -> None:
        await self.pop_view()

    # --- utilidades ----------------------------------------------------
    async def open_url(self, url: str) -> None:
        await self.url_launcher.launch_url(url)

    def toast(self, message: str) -> None:
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))

    def _apply_bg(self) -> None:
        self.page.bgcolor = config.DARK_BG if self.is_dark else None

    def set_dark(self, enabled: bool) -> None:
        self.page.theme_mode = ft.ThemeMode.DARK if enabled else ft.ThemeMode.LIGHT
        self._apply_bg()
        self.page.update()
        self.page.run_task(self._save_dark, enabled)

    async def _save_dark(self, enabled: bool) -> None:
        try:
            await self.prefs.set("dark_mode", enabled)
        except Exception:
            pass

    @property
    def is_dark(self) -> bool:
        return self.page.theme_mode == ft.ThemeMode.DARK

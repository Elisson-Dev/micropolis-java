# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Janela principal e controlador central da interface gráfica em Pygame do
Micropolis (``MainWindow``).

Implementa ``Micropolis.Listener`` e ``EarthquakeListener`` (padrão *Observer*),
coordena o laço principal de eventos/renderização/simulação do Pygame, gerencia
menus suspensos (incluindo troca dinâmica de idioma), barra de ferramentas,
mapa interativo com zoom/pan/preview, minimapa com overlays, painéis de
demanda/mensagens/notificações/avaliação/gráficos, diálogos modais e áudio via
``pygame.mixer.Sound`` com cache (sem vazamento de canais de áudio).
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pygame

import micropolisj
from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.disaster import Disaster
from micropolisj.engine.earthquake_listener import EarthquakeListener
from micropolisj.engine.game_level import GameLevel
from micropolisj.engine.map_state import MapState
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.sound import Sound
from micropolisj.engine.speed import Speed
from micropolisj.engine.tool_result import ToolResult
from micropolisj.engine.tool_stroke import ToolStroke

from .budget_dialog import BudgetDialog
from .demand_indicator import DemandIndicator
from .evaluation_pane import EvaluationPane
from .graphs_pane import GraphsPane
from .messages_pane import MessagesPane
from .micropolis_drawing_area import MicropolisDrawingArea
from .new_city_dialog import NewCityDialog
from .notification_pane import NotificationPane
from .overlay_map_view import OverlayMapView
from .resources import (
    SUPPORTED_LANGUAGES,
    i18n,
    load_resource_image,
)
from .ui_widgets import (
    COLOR_ACCENT,
    COLOR_ACCENT_LIGHT,
    COLOR_BG,
    COLOR_BORDER_BLACK,
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_PANEL_DARK,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    FileDialogResult,
    PygameFileDialog,
    draw_bevel_rect,
    draw_button,
    get_font,
    wrap_text,
)


@dataclass
class _MenuItem:
    """Representa um item (ou separador) em um menu suspenso da barra superior."""

    label: str
    action: Optional[Callable[[], None]] = None
    checked: Optional[bool] = None
    enabled: bool = True
    separator: bool = False


class _EarthquakeStepper:
    """Controla os 40 passos da animação de tremor durante um terremoto."""

    def __init__(self, drawing_area: MicropolisDrawingArea) -> None:
        self.drawing_area = drawing_area
        self.count: int = MicropolisDrawingArea.SHAKE_STEPS

    def one_step(self) -> None:
        self.count = (self.count + 1) % MicropolisDrawingArea.SHAKE_STEPS
        self.drawing_area.shake(self.count)


class MainWindow(Micropolis.Listener, EarthquakeListener):
    """
    Controlador principal da janela Pygame do Micropolis.

    Mantém execução *single-threaded* previsível no loop principal do Pygame
    (sem *race conditions* entre simulação e renderização).
    """

    EXTENSION: str = ".cty"
    ZOOM_LEVELS: Tuple[int, ...] = (8, 16, 32)
    DEFAULT_WINDOW_SIZE: Tuple[int, int] = (1240, 760)
    MENU_BAR_H: int = 26
    TOOLBAR_W: int = 114
    SIDE_PANEL_W: int = 376

    # Ordem das 16 ferramentas na grade lateral (2 colunas x 8 linhas)
    TOOLBAR_TOOLS: Tuple[MicropolisTool, ...] = (
        MicropolisTool.BULLDOZER,
        MicropolisTool.WIRE,
        MicropolisTool.ROADS,
        MicropolisTool.RAIL,
        MicropolisTool.RESIDENTIAL,
        MicropolisTool.COMMERCIAL,
        MicropolisTool.INDUSTRIAL,
        MicropolisTool.PARK,
        MicropolisTool.FIRE,
        MicropolisTool.POLICE,
        MicropolisTool.STADIUM,
        MicropolisTool.SEAPORT,
        MicropolisTool.POWERPLANT,
        MicropolisTool.NUCLEAR,
        MicropolisTool.AIRPORT,
        MicropolisTool.QUERY,
    )

    def __init__(
        self,
        engine: Optional[Micropolis] = None,
        screen: Optional[pygame.Surface] = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        self._audio_available: bool = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._audio_available = True
        except pygame.error:
            self._audio_available = False

        if screen is not None:
            self.screen = screen
        else:
            self.screen = pygame.display.set_mode(
                self.DEFAULT_WINDOW_SIZE, pygame.RESIZABLE
            )

        app_icon = load_resource_image("micropolism.png", alpha=True)
        if app_icon is not None:
            try:
                pygame.display.set_icon(app_icon)
            except pygame.error:
                pass

        self.running: bool = True
        self.engine: Micropolis = engine if engine is not None else Micropolis()
        self.current_file: Optional[Path] = None
        self.do_sounds: bool = bool(i18n.load_prefs().get("sounds", True))
        self.dirty1: bool = False
        self.dirty2: bool = False
        self.auto_budget_pending: bool = False

        # Cache de efeitos sonoros (evita abrir novas linhas de áudio a cada som)
        self._sound_cache: Dict[Sound, Optional[pygame.mixer.Sound]] = {}

        # Componentes principais da interface
        self.drawing_area: MicropolisDrawingArea = MicropolisDrawingArea(self.engine)
        self.map_view: OverlayMapView = OverlayMapView(self.engine)
        self.map_view.connect_view(self.drawing_area)
        self.demand_ind: DemandIndicator = DemandIndicator(self.engine)
        self.messages_pane: MessagesPane = MessagesPane()
        self.notification_pane: NotificationPane = NotificationPane(self.engine)
        self.evaluation_pane: EvaluationPane = EvaluationPane(self.engine)
        self.graphs_pane: GraphsPane = GraphsPane(self.engine)

        # Estado de ferramentas e interação no mapa
        self.current_tool: Optional[MicropolisTool] = MicropolisTool.ROADS
        self.tool_stroke: Optional[ToolStroke] = None
        self._last_tile_x: int = -1
        self._last_tile_y: int = -1

        # Controle de temporização da simulação e terremoto
        self._last_sim_ms: int = pygame.time.get_ticks()
        self._last_shake_ms: int = 0
        self._current_earthquake: Optional[_EarthquakeStepper] = None

        # Diálogos modais ativos
        self._new_city_dialog: Optional[NewCityDialog] = None
        self._budget_dialog: Optional[BudgetDialog] = None
        self._file_dialog: Optional[PygameFileDialog] = None
        self._about_visible: bool = False
        self._about_close_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)

        # Menus suspensos
        self._open_menu: Optional[str] = None
        self._menu_header_rects: Dict[str, pygame.Rect] = {}
        self._menu_dropdown_rects: List[Tuple[pygame.Rect, _MenuItem]] = []
        self._map_popup_kind: Optional[str] = None  # "zones" ou "overlays"
        self._zones_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._overlays_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._map_popup_items: List[Tuple[pygame.Rect, MapState]] = []
        self._tool_btn_rects: Dict[MicropolisTool, pygame.Rect] = {}
        self._map_viewport_rect: pygame.Rect = pygame.Rect(0, 0, 640, 640)

        # Registra ouvintes no motor inicial
        self.engine.add_listener(self)
        self.engine.add_earthquake_listener(self)
        self.update_title()

    # -----------------------------------------------------------------------
    # Motor e ciclo de vida
    # -----------------------------------------------------------------------

    def get_engine(self) -> Micropolis:
        return self.engine

    def set_engine(self, new_engine: Micropolis) -> None:
        assert new_engine is not None
        if self.engine is not None:
            self.engine.remove_listener(self)
            self.engine.remove_earthquake_listener(self)

        self.engine = new_engine
        self.engine.add_listener(self)
        self.engine.add_earthquake_listener(self)

        self.drawing_area.set_engine(self.engine)
        self.map_view.set_engine(self.engine)
        self.demand_ind.set_engine(self.engine)
        self.evaluation_pane.set_engine(self.engine)
        self.graphs_pane.set_engine(self.engine)
        self.notification_pane.visible = False
        self.messages_pane.clear()
        self.tool_stroke = None
        self.drawing_area.set_tool_preview(None)
        self._current_earthquake = None
        self.update_title()

    def make_clean(self) -> None:
        self.dirty1 = False
        self.dirty2 = False

    def update_title(self) -> None:
        g = i18n.gui
        if self.current_file is not None:
            title = g.get("main.caption_named_city", "{0} - MicropolisPy").replace(
                "{0}", self.current_file.name
            )
        else:
            title = g.get("main.caption_unnamed_city", "MicropolisPy")
        pygame.display.set_caption(title)

    # -----------------------------------------------------------------------
    # Idioma em tempo de execução
    # -----------------------------------------------------------------------

    def set_language(self, lang_code: str) -> None:
        """Altera o idioma da interface em tempo de execução e persiste a escolha."""
        normalized = (lang_code or "").strip()
        i18n.save_prefs({"language": normalized})
        i18n.apply_language(normalized)
        self.update_title()

    # -----------------------------------------------------------------------
    # Ações de menu e diálogos
    # -----------------------------------------------------------------------

    def do_new_city(self, is_first_time: bool = False) -> None:
        """Abre o diálogo modal de criação/escolha de nova cidade."""
        self._open_menu = None
        self._new_city_dialog = NewCityDialog(
            show_cancel_option=not is_first_time,
            on_start_playing=self._on_new_city_started,
            on_request_load=self._on_load_from_welcome,
            on_cancel=self._on_new_city_cancelled,
            on_quit=self._request_quit,
        )

    def _on_new_city_started(self, new_engine: Micropolis, file_path: Optional[Path]) -> None:
        self._new_city_dialog = None
        self.current_file = file_path
        self.set_engine(new_engine)
        self.make_clean()

    def _on_new_city_cancelled(self) -> None:
        self._new_city_dialog = None

    def _on_load_from_welcome(self) -> None:
        self.open_load_dialog(close_welcome_on_success=True)

    def open_load_dialog(self, close_welcome_on_success: bool = False) -> None:
        self._open_menu = None

        def _done(res: FileDialogResult) -> None:
            self._file_dialog = None
            if res.accepted and res.path is not None:
                try:
                    new_eng = Micropolis()
                    new_eng.load(res.path)
                    if close_welcome_on_success:
                        self._new_city_dialog = None
                    self.current_file = res.path
                    self.set_engine(new_eng)
                    self.make_clean()
                except Exception as exc:
                    self.messages_pane.append_message_text(f"Erro ao abrir: {exc}")

        self._file_dialog = PygameFileDialog(
            title=i18n.gui.get("menu.game.load"),
            mode="open",
            initial_dir=self.current_file.parent if self.current_file else Path.cwd(),
            extension=self.EXTENSION,
            on_done=_done,
        )

    def save_city(self) -> None:
        self._open_menu = None
        if self.current_file is None:
            self.save_city_as()
            return
        try:
            self.engine.save(self.current_file)
            self.make_clean()
            self.update_title()
        except Exception as exc:
            self.messages_pane.append_message_text(f"Erro ao salvar: {exc}")

    def save_city_as(self) -> None:
        self._open_menu = None

        def _done(res: FileDialogResult) -> None:
            self._file_dialog = None
            if res.accepted and res.path is not None:
                try:
                    self.engine.save(res.path)
                    self.current_file = res.path
                    self.make_clean()
                    self.update_title()
                except Exception as exc:
                    self.messages_pane.append_message_text(f"Erro ao salvar: {exc}")

        self._file_dialog = PygameFileDialog(
            title=i18n.gui.get("menu.game.save_as"),
            mode="save",
            initial_dir=self.current_file.parent if self.current_file else Path.cwd(),
            initial_name=self.current_file.name if self.current_file else "city.cty",
            extension=self.EXTENSION,
            on_done=_done,
        )

    def show_budget_window(self, is_end_of_year: bool = False) -> None:
        self._open_menu = None
        self._budget_dialog = BudgetDialog(self.engine, on_close=self._on_budget_closed)

    def _on_budget_closed(self) -> None:
        self._budget_dialog = None

    def show_auto_budget(self) -> None:
        if self.tool_stroke is None:
            self.show_budget_window(True)
        else:
            self.auto_budget_pending = True

    def do_zoom(self, direction: int, anchor_screen: Optional[Tuple[int, int]] = None) -> None:
        """Alterna o nível de zoom entre 8x8, 16x16 e 32x32 mantendo o foco sob o mouse."""
        cur = self.drawing_area.get_tile_size()
        idx = self.ZOOM_LEVELS.index(cur) if cur in self.ZOOM_LEVELS else 1
        new_idx = max(0, min(len(self.ZOOM_LEVELS) - 1, idx + (1 if direction > 0 else -1)))
        new_size = self.ZOOM_LEVELS[new_idx]
        if new_size == cur:
            return

        if anchor_screen is None:
            anchor_screen = self._map_viewport_rect.center

        rel_x = anchor_screen[0] - self._map_viewport_rect.x
        rel_y = anchor_screen[1] - self._map_viewport_rect.y
        world_tile_x = (self.drawing_area.scroll_x + rel_x) / cur
        world_tile_y = (self.drawing_area.scroll_y + rel_y) / cur

        self.drawing_area.select_tile_size(new_size)
        self.drawing_area.set_scroll(
            int(world_tile_x * new_size - rel_x),
            int(world_tile_y * new_size - rel_y),
        )

    def invoke_disaster(self, disaster: Disaster) -> None:
        self._open_menu = None
        self.dirty1 = True
        if disaster == Disaster.FIRE:
            self.engine.make_fire()
        elif disaster == Disaster.FLOOD:
            self.engine.make_flood()
        elif disaster == Disaster.MONSTER:
            self.engine.make_monster()
        elif disaster == Disaster.MELTDOWN:
            if not self.engine.make_meltdown():
                self.messages_pane.append_city_message(MicropolisMessage.NO_NUCLEAR_PLANTS)
        elif disaster == Disaster.TORNADO:
            self.engine.make_tornado()
        elif disaster == Disaster.EARTHQUAKE:
            self.engine.make_earthquake()

    def launch_translation_tool(self) -> None:
        self._open_menu = None
        try:
            subprocess.Popen([sys.executable, "-m", "micropolisj.util.translation_tool"])
        except Exception as exc:
            self.messages_pane.append_message_text(f"Erro ao abrir TranslationTool: {exc}")

    def _request_quit(self) -> None:
        self.running = False

    # -----------------------------------------------------------------------
    # Ferramentas e interação com o mapa
    # -----------------------------------------------------------------------

    def select_tool(self, tool: MicropolisTool) -> None:
        self.current_tool = tool
        self.tool_stroke = None
        self.drawing_area.set_tool_preview(None)

    def do_query_tool(self, xpos: int, ypos: int) -> None:
        if not self.engine.test_bounds(xpos, ypos):
            return
        zs = self.engine.query_zone_status(xpos, ypos)
        self.notification_pane.show_zone_status(self.engine, xpos, ypos, zs)

    def _preview_tool(self) -> None:
        if self.tool_stroke is None or self.current_tool is None:
            return
        self.drawing_area.set_tool_cursor_for_tool(
            self.tool_stroke.get_bounds(), self.current_tool
        )
        self.drawing_area.set_tool_preview(self.tool_stroke.get_preview())

    def _show_tool_result(self, loc: CityLocation, result: ToolResult) -> None:
        if result == ToolResult.SUCCESS:
            self.city_sound(
                Sound.BULLDOZE if self.current_tool == MicropolisTool.BULLDOZER else Sound.BUILD,
                loc,
            )
            self.dirty1 = True
        elif result == ToolResult.NONE:
            pass
        elif result == ToolResult.UH_OH:
            self.messages_pane.append_city_message(MicropolisMessage.BULLDOZE_FIRST)
            self.city_sound(Sound.UHUH, loc)
        elif result == ToolResult.INSUFFICIENT_FUNDS:
            self.messages_pane.append_city_message(MicropolisMessage.INSUFFICIENT_FUNDS)
            self.city_sound(Sound.SORRY, loc)

    def _on_map_mouse_down(self, pos: Tuple[int, int], button: int) -> None:
        if button == 2:
            self.drawing_area.start_drag(pos[0], pos[1])
            return
        loc = self.drawing_area.screen_to_city_location(pos[0], pos[1])
        if button == 3:
            self.do_query_tool(loc.x, loc.y)
            return
        if button != 1 or self.current_tool is None:
            return

        if self.current_tool == MicropolisTool.QUERY:
            self.do_query_tool(loc.x, loc.y)
            self.tool_stroke = None
        else:
            self.tool_stroke = self.current_tool.begin_stroke(self.engine, loc.x, loc.y)
            self._preview_tool()
        self._last_tile_x = loc.x
        self._last_tile_y = loc.y

    def _on_map_mouse_move(self, pos: Tuple[int, int], buttons: Tuple[int, int, int]) -> None:
        if self.drawing_area.dragging:
            self.drawing_area.continue_drag(pos[0], pos[1])
            return

        if not self._map_viewport_rect.collidepoint(pos):
            if self.tool_stroke is None:
                self.drawing_area.set_tool_cursor(None)
            return

        loc = self.drawing_area.screen_to_city_location(pos[0], pos[1])
        if buttons[0] and self.current_tool is not None:
            if loc.x != self._last_tile_x or loc.y != self._last_tile_y:
                if self.tool_stroke is not None:
                    self.tool_stroke.drag_to(loc.x, loc.y)
                    self._preview_tool()
                elif self.current_tool == MicropolisTool.QUERY:
                    self.do_query_tool(loc.x, loc.y)
                self._last_tile_x = loc.x
                self._last_tile_y = loc.y
        else:
            self._update_hover_cursor(pos)

    def _update_hover_cursor(self, pos: Tuple[int, int]) -> None:
        if (
            self.current_tool is None
            or self.current_tool == MicropolisTool.QUERY
            or not self._map_viewport_rect.collidepoint(pos)
        ):
            self.drawing_area.set_tool_cursor(None)
            return
        loc = self.drawing_area.screen_to_city_location(pos[0], pos[1])
        x, y = loc.x, loc.y
        w = self.current_tool.get_width()
        h = self.current_tool.get_height()
        if w >= 3:
            x -= 1
        if h >= 3:
            y -= 1
        self.drawing_area.set_tool_cursor_for_tool(CityRect(x, y, w, h), self.current_tool)

    def _on_map_mouse_up(self, pos: Tuple[int, int], button: int) -> None:
        if button == 2:
            self.drawing_area.end_drag()
            return
        if button == 1 and self.tool_stroke is not None:
            self.drawing_area.set_tool_preview(None)
            loc = self.tool_stroke.get_location()
            tr = self.tool_stroke.apply()
            self._show_tool_result(loc, tr)
            self.tool_stroke = None
            self._update_hover_cursor(pos)
            if self.auto_budget_pending:
                self.auto_budget_pending = False
                self.show_budget_window(True)

    # -----------------------------------------------------------------------
    # Menus suspensos
    # -----------------------------------------------------------------------

    def _get_menu_definitions(self) -> List[Tuple[str, str, List[_MenuItem]]]:
        g = i18n.gui
        e = self.engine

        game_items = [
            _MenuItem(g.get("menu.game.new"), lambda: self.do_new_city(False)),
            _MenuItem(g.get("menu.game.load"), lambda: self.open_load_dialog(False)),
            _MenuItem(g.get("menu.game.save"), self.save_city),
            _MenuItem(g.get("menu.game.save_as"), self.save_city_as),
            _MenuItem("", separator=True),
            _MenuItem(g.get("menu.game.exit"), self._request_quit),
        ]

        options_items: List[_MenuItem] = [
            _MenuItem(g.get("menu.options.auto_budget"), e.toggle_auto_budget, checked=e.auto_budget),
            _MenuItem(g.get("menu.options.auto_bulldoze"), e.toggle_auto_bulldoze, checked=e.auto_bulldoze),
            _MenuItem(g.get("menu.options.disasters"), e.toggle_disasters, checked=not e.no_disasters),
            _MenuItem(g.get("menu.options.sound"), self._toggle_sound, checked=self.do_sounds),
            _MenuItem("", separator=True),
            _MenuItem(g.get("menu.options.zoom_in"), lambda: self.do_zoom(1)),
            _MenuItem(g.get("menu.options.zoom_out"), lambda: self.do_zoom(-1)),
            _MenuItem("", separator=True),
        ]
        for lev in range(GameLevel.MIN_LEVEL, GameLevel.MAX_LEVEL + 1):
            options_items.append(
                _MenuItem(
                    f"{g.get('menu.difficulty')}: {g.get(f'menu.difficulty.{lev}')}",
                    lambda lv=lev: e.set_game_level(lv),
                    checked=(e.game_level == lev),
                )
            )

        lang_items: List[_MenuItem] = [
            _MenuItem(
                g.get("menu.language.default"),
                lambda: self.set_language(""),
                checked=(i18n.current_language_code == ""),
            ),
            _MenuItem("", separator=True),
        ]
        for opt in SUPPORTED_LANGUAGES:
            lang_items.append(
                _MenuItem(
                    opt.display_name,
                    lambda c=opt.code: self.set_language(c),
                    checked=(i18n.current_language_code.lower() == opt.code.lower()),
                )
            )

        disasters_items = [
            _MenuItem(g.get(f"menu.disasters.{d.name}"), lambda dis=d: self.invoke_disaster(dis))
            for d in Disaster
        ]

        speed_order = (Speed.SUPER_FAST, Speed.FAST, Speed.NORMAL, Speed.SLOW, Speed.PAUSED)
        speed_items = [
            _MenuItem(
                g.get(f"menu.speed.{sp.name}"),
                lambda s=sp: e.set_speed(s),
                checked=(e.sim_speed == sp),
            )
            for sp in speed_order
        ]

        windows_items = [
            _MenuItem(g.get("menu.windows.budget"), lambda: self.show_budget_window(False)),
            _MenuItem(
                g.get("menu.windows.evaluation"),
                self._toggle_evaluation,
                checked=self.evaluation_pane.visible,
            ),
            _MenuItem(
                g.get("menu.windows.graph"),
                self._toggle_graphs,
                checked=self.graphs_pane.visible,
            ),
        ]

        help_items = [
            _MenuItem(g.get("menu.help.launch-translation-tool"), self.launch_translation_tool),
            _MenuItem(g.get("menu.help.about"), self._show_about),
        ]

        return [
            ("game", g.get("menu.game"), game_items),
            ("options", g.get("menu.options"), options_items),
            ("language", g.get("menu.language"), lang_items),
            ("disasters", g.get("menu.disasters"), disasters_items),
            ("speed", g.get("menu.speed"), speed_items),
            ("windows", g.get("menu.windows"), windows_items),
            ("help", g.get("menu.help"), help_items),
        ]

    def _toggle_sound(self) -> None:
        self.do_sounds = not self.do_sounds
        i18n.save_prefs({"sounds": self.do_sounds})

    def _toggle_evaluation(self) -> None:
        self.evaluation_pane.visible = not self.evaluation_pane.visible

    def _toggle_graphs(self) -> None:
        self.graphs_pane.visible = not self.graphs_pane.visible

    def _show_about(self) -> None:
        self._open_menu = None
        self._about_visible = True

    # -----------------------------------------------------------------------
    # Eventos e atualização periódica
    # -----------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Processa um único evento da fila Pygame."""
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.VIDEORESIZE:
            w = max(860, event.w)
            h = max(600, event.h)
            self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
            return

        # Diálogos modais têm prioridade absoluta sobre eventos
        if self._file_dialog is not None and self._file_dialog.visible:
            self._file_dialog.handle_event(event)
            return
        if self._budget_dialog is not None and self._budget_dialog.visible:
            self._budget_dialog.handle_event(event)
            return
        if self._new_city_dialog is not None and self._new_city_dialog.visible:
            self._new_city_dialog.handle_event(event)
            return
        if self._about_visible:
            if (
                (event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN))
                or (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                    and self._about_close_rect.collidepoint(event.pos)
                )
            ):
                self._about_visible = False
            return

        # Menu suspenso aberto intercepta cliques
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            # Clique em item de menu aberto
            if self._open_menu is not None:
                for rect, item in self._menu_dropdown_rects:
                    if rect.collidepoint(pos) and not item.separator and item.enabled:
                        self._open_menu = None
                        if item.action is not None:
                            item.action()
                        return

            # Clique na barra de menus
            for mkey, mrect in self._menu_header_rects.items():
                if mrect.collidepoint(pos):
                    self._open_menu = None if self._open_menu == mkey else mkey
                    self._map_popup_kind = None
                    return
            if self._open_menu is not None:
                self._open_menu = None

            # Popup Zonas / Camadas do minimapa
            if self._map_popup_kind is not None:
                for prect, mstate in self._map_popup_items:
                    if prect.collidepoint(pos):
                        self.map_view.set_map_state(mstate)
                        self._map_popup_kind = None
                        return
                self._map_popup_kind = None

            if self._zones_btn_rect.collidepoint(pos):
                self._map_popup_kind = "zones"
                return
            if self._overlays_btn_rect.collidepoint(pos):
                self._map_popup_kind = "overlays"
                return

            # Barra lateral de ferramentas
            for tool, trect in self._tool_btn_rects.items():
                if trect.collidepoint(pos):
                    self.select_tool(tool)
                    return

        # Painéis retráteis inferiores e laterais
        if self.notification_pane.handle_event(event):
            return
        if self.evaluation_pane.handle_event(event):
            return
        if self.graphs_pane.handle_event(event):
            return
        if self.map_view.handle_event(event):
            return
        if self.messages_pane.handle_event(event):
            return

        # Eventos de teclado globais
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.tool_stroke is not None:
                    self.tool_stroke = None
                    self.drawing_area.set_tool_preview(None)
                    self.drawing_area.set_tool_cursor(None)
                else:
                    self.notification_pane.visible = False
                    self._open_menu = None
                    self._map_popup_kind = None
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.do_zoom(1)
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.do_zoom(-1)
            elif event.key == pygame.K_SPACE:
                if self.engine.sim_speed == Speed.PAUSED:
                    self.engine.set_speed(Speed.NORMAL)
                else:
                    self.engine.set_speed(Speed.PAUSED)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.drawing_area.pan(-self.drawing_area.tile_width * 3, 0)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.drawing_area.pan(self.drawing_area.tile_width * 3, 0)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.drawing_area.pan(0, -self.drawing_area.tile_height * 3)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.drawing_area.pan(0, self.drawing_area.tile_height * 3)
            return

        # Interação com o mapa principal
        if event.type == pygame.MOUSEWHEEL:
            if self._map_viewport_rect.collidepoint(pygame.mouse.get_pos()):
                self.do_zoom(1 if event.y > 0 else -1, pygame.mouse.get_pos())
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if self._map_viewport_rect.collidepoint(event.pos):
                self._on_map_mouse_down(event.pos, event.button)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._on_map_mouse_up(event.pos, event.button)
        elif event.type == pygame.MOUSEMOTION:
            self._on_map_mouse_move(event.pos, event.buttons)

    def update(self, now_ms: Optional[int] = None) -> None:
        """Avança o relógio de piscamento, tremor de terremoto e passos da simulação."""
        if now_ms is None:
            now_ms = pygame.time.get_ticks()

        self.drawing_area.update_blink(now_ms)

        # Pausa a simulação enquanto diálogos modais estiverem abertos
        if (
            (self._new_city_dialog is not None and self._new_city_dialog.visible)
            or (self._budget_dialog is not None and self._budget_dialog.visible)
            or (self._file_dialog is not None and self._file_dialog.visible)
            or self._about_visible
        ):
            self._last_sim_ms = now_ms
            return

        if self.engine.sim_speed == Speed.PAUSED:
            self._last_sim_ms = now_ms
            return

        # Durante um terremoto, anima o tremor da tela por ~3s
        if self._current_earthquake is not None:
            interval = 3000 // MicropolisDrawingArea.SHAKE_STEPS
            if now_ms - self._last_shake_ms >= interval:
                self._last_shake_ms = now_ms
                self._current_earthquake.one_step()
                if self._current_earthquake.count == 0:
                    self._current_earthquake = None
            return

        delay = self.engine.sim_speed.animation_delay
        steps = self.engine.sim_speed.sim_steps_per_update
        if now_ms - self._last_sim_ms >= delay:
            self._last_sim_ms = now_ms
            for _ in range(steps):
                self.engine.animate()
                if not self.engine.auto_budget and self.engine.is_budget_time():
                    self.show_auto_budget()
                    return
            self.dirty2 = True

    # -----------------------------------------------------------------------
    # Renderização completa do frame
    # -----------------------------------------------------------------------

    def render(self) -> None:
        """Desenha toda a interface gráfica do Micropolis no buffer da janela Pygame."""
        sw, sh = self.screen.get_size()
        self.screen.fill(COLOR_BG)

        # 1. Calcula retângulos de layout principais
        content_top = self.MENU_BAR_H
        content_h = max(200, sh - content_top)

        toolbar_rect = pygame.Rect(0, content_top, self.TOOLBAR_W, content_h)
        side_rect = pygame.Rect(sw - self.SIDE_PANEL_W, content_top, self.SIDE_PANEL_W, content_h)

        center_x = toolbar_rect.right
        center_w = max(200, side_rect.left - center_x)

        eval_h = 240 if self.evaluation_pane.visible else 0
        graph_h = 220 if self.graphs_pane.visible else 0
        bottom_panels_h = eval_h + graph_h
        map_h = max(120, content_h - bottom_panels_h)
        self._map_viewport_rect = pygame.Rect(center_x, content_top, center_w, map_h)

        # 2. Mapa principal
        self.drawing_area.draw(self.screen, self._map_viewport_rect)
        pygame.draw.rect(self.screen, COLOR_BORDER_DARK, self._map_viewport_rect, 1)

        # 3. Painéis inferiores opcionais (Gráficos / Avaliação)
        panel_y = self._map_viewport_rect.bottom
        if self.graphs_pane.visible:
            self.graphs_pane.draw(self.screen, pygame.Rect(center_x, panel_y, center_w, graph_h))
            panel_y += graph_h
        if self.evaluation_pane.visible:
            self.evaluation_pane.draw(self.screen, pygame.Rect(center_x, panel_y, center_w, eval_h))

        # 4. Barra lateral esquerda de ferramentas
        self._draw_toolbar(toolbar_rect)

        # 5. Painel lateral direito (status, demanda RCI, minimapa, mensagens/notificações)
        self._draw_side_panel(side_rect)

        # 6. Barra de menus superior e dropdown ativo
        self._draw_menu_bar(sw)

        # 7. Popup do minimapa (Zonas / Camadas)
        self._draw_map_popup()

        # 8. Diálogos modais (sempre por cima de tudo)
        if self._new_city_dialog is not None and self._new_city_dialog.visible:
            self._new_city_dialog.draw(self.screen)
        if self._budget_dialog is not None and self._budget_dialog.visible:
            self._budget_dialog.draw(self.screen)
        if self._file_dialog is not None and self._file_dialog.visible:
            self._file_dialog.draw(self.screen)
        if self._about_visible:
            self._draw_about_dialog()

    def _draw_toolbar(self, rect: pygame.Rect) -> None:
        draw_bevel_rect(self.screen, rect, COLOR_PANEL, raised=True)
        g = i18n.gui
        font_sm = get_font(11, bold=True)
        font_cost = get_font(12)

        y = rect.y + 8
        self._tool_btn_rects.clear()
        btn_w = 46
        btn_h = 34
        gap_x = 6
        gap_y = 5
        start_x = rect.x + (rect.width - (btn_w * 2 + gap_x)) // 2

        for idx, tool in enumerate(self.TOOLBAR_TOOLS):
            col = idx % 2
            row = idx // 2
            r = pygame.Rect(start_x + col * (btn_w + gap_x), y + row * (btn_h + gap_y), btn_w, btn_h)
            self._tool_btn_rects[tool] = r
            is_sel = tool == self.current_tool
            icon_key = f"tool.{tool.name}.selected_icon" if is_sel else f"tool.{tool.name}.icon"
            icon = load_resource_image(g.get(icon_key), alpha=True)
            draw_bevel_rect(
                self.screen,
                r,
                fill_color=COLOR_ACCENT_LIGHT if is_sel else COLOR_PANEL,
                raised=not is_sel,
            )
            if icon is not None:
                iw, ih = icon.get_size()
                scale = min((r.width - 4) / max(1, iw), (r.height - 4) / max(1, ih))
                dw, dh = max(1, int(iw * scale)), max(1, int(ih * scale))
                scaled = pygame.transform.smoothscale(icon, (dw, dh))
                self.screen.blit(scaled, (r.centerx - dw // 2, r.centery - dh // 2))
            else:
                lbl = font_sm.render(tool.name[:4], True, COLOR_TEXT)
                self.screen.blit(lbl, (r.centerx - lbl.get_width() // 2, r.centery - lbl.get_height() // 2))
            if is_sel:
                pygame.draw.rect(self.screen, COLOR_ACCENT, r, 2)

        # Nome e custo da ferramenta selecionada
        info_y = y + 8 * (btn_h + gap_y) + 10
        if self.current_tool is not None:
            tname = g.get(f"tool.{self.current_tool.name}.name", self.current_tool.name)
            for ln in wrap_text(tname, font_sm, rect.width - 8):
                ts = font_sm.render(ln, True, COLOR_TEXT)
                self.screen.blit(ts, (rect.centerx - ts.get_width() // 2, info_y))
                info_y += 14
            cost = self.current_tool.get_tool_cost()
            if cost != 0:
                cs = font_cost.render(i18n.format_funds(cost), True, COLOR_ACCENT)
                self.screen.blit(cs, (rect.centerx - cs.get_width() // 2, info_y + 2))

    def _draw_side_panel(self, rect: pygame.Rect) -> None:
        draw_bevel_rect(self.screen, rect, COLOR_PANEL, raised=True)
        g = i18n.gui
        font = get_font(12)
        bold = get_font(12, bold=True)

        # Cabeçalho: indicador de demanda RCI à esquerda + Data / Fundos / População à direita
        x0 = rect.x + 8
        y0 = rect.y + 8
        dem_r = self.demand_ind.draw(self.screen, (x0, y0))

        stats_x = dem_r.right + 12
        val_x = rect.right - 10
        rows = [
            (g.get("main.date_label"), i18n.format_game_date(self.engine.city_time)),
            (g.get("main.funds_label"), i18n.format_funds(self.engine.budget.total_funds)),
            (g.get("main.population_label"), i18n.format_number(self.engine.get_city_population())),
        ]
        sy = y0
        for lbl, val in rows:
            self.screen.blit(font.render(lbl, True, COLOR_TEXT), (stats_x, sy))
            vs = bold.render(val, True, COLOR_TEXT)
            self.screen.blit(vs, (val_x - vs.get_width(), sy))
            sy += 17

        # Barra de controle do minimapa (Zonas / Camadas / Legenda)
        bar_y = max(dem_r.bottom, sy) + 8
        self._zones_btn_rect = pygame.Rect(x0, bar_y, 82, 22)
        self._overlays_btn_rect = pygame.Rect(x0 + 88, bar_y, 92, 22)
        draw_button(self.screen, self._zones_btn_rect, f"{g.get('menu.zones')} v", font)
        draw_button(self.screen, self._overlays_btn_rect, f"{g.get('menu.overlays')} v", font)

        # Legenda de imagem do overlay ativo, se houver
        leg_key = f"legend_image.{self.map_view.get_map_state().name}"
        if g.contains(leg_key):
            leg_img = load_resource_image(g.get(leg_key), alpha=True)
            if leg_img is not None:
                self.screen.blit(leg_img, (rect.right - leg_img.get_width() - 8, bar_y + 2))
        else:
            mode_lbl = font.render(self.map_view.get_map_state().name, True, COLOR_TEXT_MUTED)
            self.screen.blit(mode_lbl, (rect.right - mode_lbl.get_width() - 8, bar_y + 4))

        # Minimapa 360x300
        map_y = bar_y + 28
        map_x = rect.centerx - (self.map_view.get_preferred_size()[0] // 2)
        map_r = self.map_view.draw(self.screen, (map_x, map_y))

        # Área inferior do painel lateral: NotificationPane (se visível) ou MessagesPane
        lower_y = map_r.bottom + 8
        lower_h = max(80, rect.bottom - lower_y - 8)
        lower_rect = pygame.Rect(x0, lower_y, rect.width - 16, lower_h)
        if self.notification_pane.visible:
            self.notification_pane.draw(self.screen, lower_rect)
        else:
            self.messages_pane.draw(self.screen, lower_rect)

    def _draw_menu_bar(self, sw: int) -> None:
        bar_rect = pygame.Rect(0, 0, sw, self.MENU_BAR_H)
        draw_bevel_rect(self.screen, bar_rect, COLOR_PANEL, raised=True)
        font = get_font(13)

        menus = self._get_menu_definitions()
        self._menu_header_rects.clear()
        self._menu_dropdown_rects.clear()

        mx = 6
        open_items: Optional[List[_MenuItem]] = None
        open_x: int = 0
        for mkey, mlabel, mitems in menus:
            tw = font.size(mlabel)[0] + 18
            r = pygame.Rect(mx, 2, tw, self.MENU_BAR_H - 4)
            self._menu_header_rects[mkey] = r
            if self._open_menu == mkey:
                pygame.draw.rect(self.screen, COLOR_ACCENT, r)
                ts = font.render(mlabel, True, (255, 255, 255))
                open_items = mitems
                open_x = r.x
            else:
                ts = font.render(mlabel, True, COLOR_TEXT)
            self.screen.blit(ts, (r.x + 9, r.y + 3))
            mx += tw + 2

        # Indicador compacto de velocidade/zoom no canto direito da barra de menus
        spd_name = i18n.gui.get(f"menu.speed.{self.engine.sim_speed.name}")
        status = f"{spd_name}  |  Zoom: {self.drawing_area.get_tile_size()}px"
        st_surf = font.render(status, True, COLOR_TEXT_MUTED)
        self.screen.blit(st_surf, (sw - st_surf.get_width() - 10, 5))

        # Desenha dropdown aberto por cima de tudo
        if open_items is not None:
            item_h = 22
            sep_h = 7
            max_w = max(170, max((font.size(it.label)[0] + 38 for it in open_items if not it.separator), default=170))
            total_h = sum(sep_h if it.separator else item_h for it in open_items) + 6
            drop_rect = pygame.Rect(min(open_x, sw - max_w - 4), self.MENU_BAR_H, max_w, total_h)
            draw_bevel_rect(self.screen, drop_rect, COLOR_PANEL, raised=True)
            pygame.draw.rect(self.screen, COLOR_BORDER_BLACK, drop_rect, 1)

            iy = drop_rect.y + 3
            mpos = pygame.mouse.get_pos()
            for it in open_items:
                if it.separator:
                    pygame.draw.line(
                        self.screen, COLOR_BORDER_DARK, (drop_rect.x + 6, iy + 3), (drop_rect.right - 6, iy + 3), 1
                    )
                    iy += sep_h
                    continue
                ir = pygame.Rect(drop_rect.x + 2, iy, drop_rect.width - 4, item_h)
                self._menu_dropdown_rects.append((ir, it))
                hovered = ir.collidepoint(mpos) and it.enabled
                if hovered:
                    pygame.draw.rect(self.screen, COLOR_ACCENT, ir)
                fg = (255, 255, 255) if hovered else (COLOR_TEXT if it.enabled else COLOR_TEXT_MUTED)
                if it.checked is not None:
                    mark = "[x]" if it.checked else "[ ]"
                    self.screen.blit(font.render(mark, True, fg), (ir.x + 6, ir.y + 3))
                    tx = ir.x + 30
                else:
                    tx = ir.x + 10
                self.screen.blit(font.render(it.label, True, fg), (tx, ir.y + 3))
                iy += item_h

    def _draw_map_popup(self) -> None:
        self._map_popup_items.clear()
        if self._map_popup_kind is None:
            return
        g = i18n.gui
        font = get_font(12)
        if self._map_popup_kind == "zones":
            states = [
                MapState.ALL,
                MapState.RESIDENTIAL,
                MapState.COMMERCIAL,
                MapState.INDUSTRIAL,
                MapState.TRANSPORT,
            ]
            prefix = "menu.zones."
            anchor = self._zones_btn_rect
        else:
            states = [
                MapState.POPDEN_OVERLAY,
                MapState.GROWTHRATE_OVERLAY,
                MapState.LANDVALUE_OVERLAY,
                MapState.CRIME_OVERLAY,
                MapState.POLLUTE_OVERLAY,
                MapState.TRAFFIC_OVERLAY,
                MapState.POWER_OVERLAY,
                MapState.FIRE_OVERLAY,
                MapState.POLICE_OVERLAY,
            ]
            prefix = "menu.overlays."
            anchor = self._overlays_btn_rect

        labels = [(st, g.get(f"{prefix}{st.name}", st.name)) for st in states]
        w = max(165, max(font.size(lbl)[0] + 32 for _, lbl in labels))
        item_h = 22
        h = len(labels) * item_h + 6
        px = min(anchor.x, self.screen.get_width() - w - 4)
        popup_rect = pygame.Rect(px, anchor.bottom + 1, w, h)
        draw_bevel_rect(self.screen, popup_rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(self.screen, COLOR_BORDER_BLACK, popup_rect, 1)

        cur_state = self.map_view.get_map_state()
        mpos = pygame.mouse.get_pos()
        iy = popup_rect.y + 3
        for st, lbl in labels:
            ir = pygame.Rect(popup_rect.x + 2, iy, popup_rect.width - 4, item_h)
            self._map_popup_items.append((ir, st))
            hovered = ir.collidepoint(mpos)
            if hovered:
                pygame.draw.rect(self.screen, COLOR_ACCENT, ir)
            fg = (255, 255, 255) if hovered else COLOR_TEXT
            mark = "*" if st == cur_state else " "
            self.screen.blit(font.render(f"{mark} {lbl}", True, fg), (ir.x + 8, ir.y + 3))
            iy += item_h

    def _draw_about_dialog(self) -> None:
        sw, sh = self.screen.get_size()
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        self.screen.blit(overlay, (0, 0))

        rect = pygame.Rect(0, 0, 460, 270)
        rect.center = (sw // 2, sh // 2)
        draw_bevel_rect(self.screen, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(self.screen, COLOR_BORDER_BLACK, rect, 1)

        g = i18n.gui
        title_rect = pygame.Rect(rect.x + 2, rect.y + 2, rect.width - 4, 26)
        pygame.draw.rect(self.screen, COLOR_ACCENT, title_rect)
        t_surf = get_font(14, bold=True).render(g.get("main.about_caption"), True, (255, 255, 255))
        self.screen.blit(t_surf, (title_rect.x + 10, title_rect.y + 4))

        font = get_font(12)
        py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        pg_ver = pygame.version.ver
        ver_str = f"MicropolisPy {micropolisj.__version__} (Python {py_ver}, Pygame {pg_ver})"
        y = title_rect.bottom + 14
        self.screen.blit(get_font(13, bold=True).render(ver_str, True, COLOR_TEXT), (rect.x + 16, y))
        y += 26

        body = i18n.strip_html(g.get("main.about_text", "MicropolisJ Python/Pygame port (GPLv3)"))
        for line in wrap_text(body, font, rect.width - 32):
            self.screen.blit(font.render(line, True, COLOR_TEXT), (rect.x + 16, y))
            y += 17

        self._about_close_rect = pygame.Rect(rect.centerx - 50, rect.bottom - 38, 100, 26)
        draw_button(self.screen, self._about_close_rect, g.get("main.error_close", "OK"), font)

    # -----------------------------------------------------------------------
    # Loop principal do Pygame
    # -----------------------------------------------------------------------

    def run(self, show_welcome: bool = True) -> None:
        """Executa o loop principal da aplicação Pygame até o usuário encerrar."""
        if show_welcome:
            self.do_new_city(True)

        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            self.update()
            self.render()
            pygame.display.flip()
            clock.tick(60)

        pygame.quit()

    # -----------------------------------------------------------------------
    # Implementação de Micropolis.Listener e EarthquakeListener
    # -----------------------------------------------------------------------

    def city_message(self, message: MicropolisMessage, loc: Optional[CityLocation]) -> None:
        self.messages_pane.append_city_message(message)
        if message.use_notification_pane:
            if loc is not None:
                self.notification_pane.show_message(self.engine, message, loc.x, loc.y)
            else:
                self.notification_pane.show_message(
                    self.engine, message, self.engine.center_mass_x, self.engine.center_mass_y
                )

    def city_sound(self, sound: Sound, loc: CityLocation) -> None:
        if not self.do_sounds or not self._audio_available:
            return
        if sound not in self._sound_cache:
            wav_path = sound.get_audio_file()
            if wav_path is not None and wav_path.is_file():
                try:
                    self._sound_cache[sound] = pygame.mixer.Sound(str(wav_path))
                except pygame.error:
                    self._sound_cache[sound] = None
            else:
                self._sound_cache[sound] = None
        snd = self._sound_cache.get(sound)
        if snd is not None:
            try:
                snd.play()
            except pygame.error:
                pass

    def census_changed(self) -> None:
        pass

    def demand_changed(self) -> None:
        pass

    def evaluation_changed(self) -> None:
        pass

    def funds_changed(self) -> None:
        pass

    def options_changed(self) -> None:
        pass

    def earthquake_started(self) -> None:
        self._current_earthquake = _EarthquakeStepper(self.drawing_area)
        self._last_shake_ms = pygame.time.get_ticks()

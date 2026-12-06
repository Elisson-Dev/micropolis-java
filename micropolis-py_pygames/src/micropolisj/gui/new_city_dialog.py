# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Diálogo modal de criação/seleção de nova cidade em Pygame.

Exibe pré-visualização em tempo real do terreno via ``OverlayMapView``, mantém
duas pilhas de histórico (``previous_maps`` e ``next_maps``) para navegar por
mapas gerados via ``MapGenerator``, permite escolher o nível de dificuldade
(``GameLevel``) ou carregar um arquivo ``.cty``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional

import pygame

from micropolisj.engine.game_level import GameLevel
from micropolisj.engine.map_generator import MapGenerator
from micropolisj.engine.micropolis import Micropolis

from .overlay_map_view import OverlayMapView
from .resources import i18n
from .ui_widgets import (
    COLOR_ACCENT,
    COLOR_BORDER_BLACK,
    COLOR_PANEL,
    draw_bevel_rect,
    draw_button,
    draw_radio,
    get_font,
)


class NewCityDialog:
    """Janela modal em Pygame para gerar/escolher mapa inicial ou abrir ``.cty``."""

    def __init__(
        self,
        show_cancel_option: bool,
        on_start_playing: Callable[[Micropolis, Optional[Path]], None],
        on_request_load: Callable[[], None],
        on_cancel: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self.show_cancel_option: bool = show_cancel_option
        self.on_start_playing = on_start_playing
        self.on_request_load = on_request_load
        self.on_cancel = on_cancel
        self.on_quit = on_quit
        self.visible: bool = True

        self.previous_maps: List[Micropolis] = []
        self.next_maps: List[Micropolis] = []
        self.selected_level: int = GameLevel.MIN_LEVEL

        self.engine: Micropolis = Micropolis()
        MapGenerator(self.engine).generate_new_city()
        self.map_pane: OverlayMapView = OverlayMapView(self.engine)

        self.rect: pygame.Rect = pygame.Rect(0, 0, 560, 410)
        self._level_rects: Dict[int, pygame.Rect] = {}
        self._btn_prev = pygame.Rect(0, 0, 0, 0)
        self._btn_play = pygame.Rect(0, 0, 0, 0)
        self._btn_next = pygame.Rect(0, 0, 0, 0)
        self._btn_load = pygame.Rect(0, 0, 0, 0)
        self._btn_cancel_quit = pygame.Rect(0, 0, 0, 0)

    def _on_previous_map(self) -> None:
        if not self.previous_maps:
            return
        self.next_maps.append(self.engine)
        self.engine = self.previous_maps.pop()
        self.map_pane.set_engine(self.engine)

    def _on_next_map(self) -> None:
        if not self.next_maps:
            m = Micropolis()
            MapGenerator(m).generate_new_city()
            self.next_maps.append(m)
        self.previous_maps.append(self.engine)
        self.engine = self.next_maps.pop()
        self.map_pane.set_engine(self.engine)

    def _on_play(self) -> None:
        self.engine.set_game_level(self.selected_level)
        self.engine.set_funds(GameLevel.get_starting_funds(self.selected_level))
        self.visible = False
        self.on_start_playing(self.engine, None)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.show_cancel_option:
                    self.visible = False
                    self.on_cancel()
                else:
                    self.on_quit()
                return True
            if event.key == pygame.K_RETURN:
                self._on_play()
                return True
            if event.key == pygame.K_RIGHT:
                self._on_next_map()
                return True
            if event.key == pygame.K_LEFT:
                self._on_previous_map()
                return True
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            for lev, r in self._level_rects.items():
                if r.collidepoint(pos):
                    self.selected_level = lev
                    return True
            if self._btn_prev.collidepoint(pos) and self.previous_maps:
                self._on_previous_map()
                return True
            if self._btn_play.collidepoint(pos):
                self._on_play()
                return True
            if self._btn_next.collidepoint(pos):
                self._on_next_map()
                return True
            if self._btn_load.collidepoint(pos):
                self.on_request_load()
                return True
            if self._btn_cancel_quit.collidepoint(pos):
                if self.show_cancel_option:
                    self.visible = False
                    self.on_cancel()
                else:
                    self.on_quit()
                return True
            return True

        return True

    def draw(self, surface: pygame.Surface) -> None:
        if not self.visible:
            return

        sw, sh = surface.get_size()
        self.rect.center = (sw // 2, sh // 2)

        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        surface.blit(overlay, (0, 0))

        draw_bevel_rect(surface, self.rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_BLACK, self.rect, 1)

        g = i18n.gui
        title_font = get_font(14, bold=True)
        font = get_font(13)

        title_rect = pygame.Rect(self.rect.x + 2, self.rect.y + 2, self.rect.width - 4, 26)
        pygame.draw.rect(surface, COLOR_ACCENT, title_rect)
        t_surf = title_font.render(g.get("welcome.caption"), True, (255, 255, 255))
        surface.blit(t_surf, (title_rect.x + 10, title_rect.y + 4))

        # Minimapa de pré-visualização (360x300) à esquerda
        map_pos = (self.rect.x + 18, title_rect.bottom + 14)
        map_r = self.map_pane.draw(surface, map_pos)

        # Opções de dificuldade à direita do minimapa
        col_x = map_r.right + 18
        col_y = map_r.y + 85
        self._level_rects.clear()
        for lev in range(GameLevel.MIN_LEVEL, GameLevel.MAX_LEVEL + 1):
            r = pygame.Rect(col_x, col_y, 145, 28)
            self._level_rects[lev] = r
            draw_radio(
                surface,
                r,
                g.get(f"menu.difficulty.{lev}"),
                selected=(self.selected_level == lev),
                font=font,
            )
            col_y += 34

        # Barra inferior de botões
        btn_y = self.rect.bottom - 42
        btn_h = 28
        labels = [
            ("prev", g.get("welcome.previous_map"), bool(self.previous_maps)),
            ("play", g.get("welcome.play_this_map"), True),
            ("next", g.get("welcome.next_map"), True),
            ("load", g.get("welcome.load_city"), True),
            (
                "end",
                g.get("welcome.cancel") if self.show_cancel_option else g.get("welcome.quit"),
                True,
            ),
        ]
        # Distribui larguras proporcionais
        widths = [max(78, font.size(lbl)[0] + 18) for _, lbl, _ in labels]
        total_w = sum(widths) + (len(widths) - 1) * 8
        bx = self.rect.centerx - total_w // 2
        for (key, lbl, enabled), bw in zip(labels, widths):
            r = pygame.Rect(bx, btn_y, bw, btn_h)
            draw_button(surface, r, lbl, font, enabled=enabled)
            if key == "prev":
                self._btn_prev = r
            elif key == "play":
                self._btn_play = r
            elif key == "next":
                self._btn_next = r
            elif key == "load":
                self._btn_load = r
            elif key == "end":
                self._btn_cancel_quit = r
            bx += bw + 8

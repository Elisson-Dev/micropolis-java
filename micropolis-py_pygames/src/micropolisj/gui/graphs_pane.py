# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Painel de gráficos históricos (10 anos e 120 anos) em Pygame, renderizando até
seis séries simultâneas (Residencial, Comercial, Industrial, Dinheiro, Crime e
Poluição) com antialiasing e legendas empilhadas sem sobreposição.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Tuple

import pygame

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound

from .color_parser import parse_color
from .resources import i18n, load_resource_image
from .ui_widgets import (
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_TEXT,
    draw_bevel_rect,
    draw_button,
    get_font,
)


class GraphsPane(Micropolis.Listener):
    """Painel retrátil de gráficos históricos em Pygame."""

    class TimePeriod(Enum):
        TEN_YEARS = "TEN_YEARS"
        ONETWENTY_YEARS = "ONETWENTY_YEARS"

    class GraphData(Enum):
        RESPOP = "RESPOP"
        COMPOP = "COMPOP"
        INDPOP = "INDPOP"
        MONEY = "MONEY"
        CRIME = "CRIME"
        POLLUTION = "POLLUTION"

    LEFT_MARGIN = 6
    RIGHT_MARGIN = 6
    TOP_MARGIN = 4
    BOTTOM_MARGIN = 6
    LEGEND_PADDING = 8

    def __init__(self, engine: Micropolis) -> None:
        self.engine: Optional[Micropolis] = None
        self.visible: bool = False
        self.time_period: GraphsPane.TimePeriod = GraphsPane.TimePeriod.TEN_YEARS
        self.selected: Dict[GraphsPane.GraphData, bool] = {
            gd: (gd in (GraphsPane.GraphData.MONEY, GraphsPane.GraphData.POLLUTION))
            for gd in GraphsPane.GraphData
        }
        self.rect: pygame.Rect = pygame.Rect(0, 0, 560, 230)
        self._dismiss_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._ten_yr_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._120_yr_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._series_rects: Dict[GraphsPane.GraphData, pygame.Rect] = {}
        self.set_engine(engine)

    def set_engine(self, new_engine: Optional[Micropolis]) -> None:
        if self.engine is not None:
            self.engine.remove_listener(self)
        self.engine = new_engine
        if self.engine is not None:
            self.engine.add_listener(self)

    def get_history_value(self, graph: GraphData, pos: int) -> int:
        assert self.engine is not None
        h = self.engine.history
        if graph == GraphsPane.GraphData.RESPOP:
            return h.res[pos]
        if graph == GraphsPane.GraphData.COMPOP:
            return h.com[pos]
        if graph == GraphsPane.GraphData.INDPOP:
            return h.ind[pos]
        if graph == GraphsPane.GraphData.MONEY:
            return h.money[pos]
        if graph == GraphsPane.GraphData.CRIME:
            return h.crime[pos]
        if graph == GraphsPane.GraphData.POLLUTION:
            return h.pollution[pos]
        return 0

    def get_history_max(self) -> int:
        mx = 0
        for gd in GraphsPane.GraphData:
            for pos in range(240):
                val = self.get_history_value(gd, pos)
                if val > mx:
                    mx = val
        return mx

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._dismiss_rect.collidepoint(pos):
                self.visible = False
                return True
            if self._ten_yr_rect.collidepoint(pos):
                self.time_period = GraphsPane.TimePeriod.TEN_YEARS
                return True
            if self._120_yr_rect.collidepoint(pos):
                self.time_period = GraphsPane.TimePeriod.ONETWENTY_YEARS
                return True
            for gd, r in self._series_rects.items():
                if r.collidepoint(pos):
                    self.selected[gd] = not self.selected[gd]
                    return True
            if self.rect.collidepoint(pos):
                return True
        return False

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if not self.visible or self.engine is None:
            return
        self.rect = rect
        draw_bevel_rect(surface, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_DARK, rect, 1)

        g = i18n.gui
        font = get_font(12)

        # Botão fechar
        self._dismiss_rect = pygame.Rect(rect.x + 8, rect.bottom - 30, rect.width - 16, 24)
        draw_button(surface, self._dismiss_rect, g.get("dismiss_graph"), font)

        # Barra de ferramentas lateral esquerda (10 anos / 120 anos + grade 2x3 de séries)
        tools_x = rect.x + 8
        tools_y = rect.y + 8
        tools_w = 128

        self._ten_yr_rect = pygame.Rect(tools_x, tools_y, tools_w, 24)
        draw_button(
            surface,
            self._ten_yr_rect,
            g.get("ten_years"),
            font,
            selected=(self.time_period == GraphsPane.TimePeriod.TEN_YEARS),
        )
        self._120_yr_rect = pygame.Rect(tools_x, tools_y + 28, tools_w, 24)
        draw_button(
            surface,
            self._120_yr_rect,
            g.get("onetwenty_years"),
            font,
            selected=(self.time_period == GraphsPane.TimePeriod.ONETWENTY_YEARS),
        )

        # Grade 2x3 de ícones de séries (grres.png, grcom.png, ...)
        grid_order = [
            (GraphsPane.GraphData.RESPOP, 0, 0),
            (GraphsPane.GraphData.COMPOP, 0, 1),
            (GraphsPane.GraphData.INDPOP, 0, 2),
            (GraphsPane.GraphData.MONEY, 1, 0),
            (GraphsPane.GraphData.CRIME, 1, 1),
            (GraphsPane.GraphData.POLLUTION, 1, 2),
        ]
        self._series_rects.clear()
        btn_w = 60
        btn_h = 34
        grid_top = tools_y + 58
        for gd, col_i, row_i in grid_order:
            r = pygame.Rect(tools_x + col_i * (btn_w + 4), grid_top + row_i * (btn_h + 4), btn_w, btn_h)
            self._series_rects[gd] = r
            is_sel = self.selected[gd]
            key = f"graph_button.{gd.name}.selected" if is_sel else f"graph_button.{gd.name}"
            icon = load_resource_image(g.get(key))
            if icon is not None:
                scaled = pygame.transform.smoothscale(icon, (r.width, r.height))
                surface.blit(scaled, r.topleft)
            else:
                draw_button(surface, r, g.get(f"graph_label.{gd.name}")[:6], font, selected=is_sel)

        # Área de plotagem à direita
        plot_rect = pygame.Rect(
            tools_x + tools_w + 8,
            rect.y + 8,
            max(120, rect.right - (tools_x + tools_w + 16)),
            max(80, self._dismiss_rect.top - rect.y - 14),
        )
        self._draw_graph_area(surface, plot_rect)

    def _draw_graph_area(self, surface: pygame.Surface, area: pygame.Rect) -> None:
        assert self.engine is not None
        draw_bevel_rect(surface, area, fill_color=(255, 255, 255), raised=False)

        g = i18n.gui
        font = get_font(12)
        fh = font.get_height()

        max_label_w = max(font.size(g.get(f"graph_label.{gd.name}"))[0] for gd in GraphsPane.GraphData)

        left_edge = area.x + self.LEFT_MARGIN
        top_edge = area.y + self.TOP_MARGIN + fh * 2
        bottom_edge = area.bottom - self.BOTTOM_MARGIN
        right_edge = area.right - self.RIGHT_MARGIN - max_label_w - self.LEGEND_PADDING
        if right_edge <= left_edge + 20 or bottom_edge <= top_edge + 10:
            return

        # Linhas horizontais superior e inferior
        pygame.draw.line(surface, (0, 0, 0), (left_edge, top_edge), (right_edge, top_edge), 1)
        pygame.draw.line(surface, (0, 0, 0), (left_edge, bottom_edge), (right_edge, bottom_edge), 1)

        is_120 = self.time_period == GraphsPane.TimePeriod.ONETWENTY_YEARS
        unit_period = 12 * Micropolis.CENSUSRATE if is_120 else Micropolis.CENSUSRATE
        hash_period = 10 * unit_period if is_120 else 12 * unit_period
        start_time = ((self.engine.history.city_time // unit_period) - 119) * unit_period

        x_interval = (right_edge - left_edge) / 120.0
        for i in range(120):
            t = start_time + i * unit_period
            if t % hash_period == 0:
                year = 1900 + int(t / (12 * Micropolis.CENSUSRATE))
                num_hashes = int(t / hash_period)
                x = int(round(left_edge + i * x_interval))
                y_lbl = area.y + self.TOP_MARGIN + (fh if (num_hashes % 2 == 0) else 0)
                yr_surf = font.render(str(year), True, (40, 40, 40))
                surface.blit(yr_surf, (x - yr_surf.get_width() // 2, y_lbl))
                pygame.draw.line(surface, (180, 180, 180), (x, top_edge), (x, bottom_edge), 1)

        h_end = 239 if is_120 else 119
        scale = max(256.0, float(self.get_history_max()))
        paths: Dict[GraphsPane.GraphData, List[Tuple[int, int]]] = {}

        for gd in GraphsPane.GraphData:
            if self.selected[gd]:
                pts: List[Tuple[int, int]] = []
                for i in range(120):
                    xp = int(round(left_edge + i * x_interval))
                    yp = int(round(bottom_edge - self.get_history_value(gd, h_end - i) * (bottom_edge - top_edge) / scale))
                    pts.append((xp, yp))
                paths[gd] = pts

        # Ordena curvas pela coordenada Y final (de baixo para cima) para empilhar legendas
        ordered = sorted(paths.keys(), key=lambda gd: paths[gd][-1][1], reverse=True)
        lbottom = bottom_edge
        for gd in ordered:
            label_str = g.get(f"graph_label.{gd.name}")
            col_rgba = parse_color(g.get(f"graph_color.{gd.name}", "#000000"))
            col = col_rgba[:3]
            pts = paths[gd]
            if len(pts) >= 2:
                pygame.draw.lines(surface, col, False, pts, 2)

            lx = right_edge + self.LEGEND_PADDING
            ly = min(lbottom - fh, pts[-1][1] - fh // 2)
            lbottom = ly
            # Contorno sutil na cor da linha + texto preto
            shadow = font.render(label_str, True, col)
            surface.blit(shadow, (lx - 1, ly))
            surface.blit(shadow, (lx, ly - 1))
            txt = font.render(label_str, True, COLOR_TEXT)
            surface.blit(txt, (lx, ly))

    # Implementação de Micropolis.Listener
    def census_changed(self) -> None:
        pass

    def city_message(self, message: MicropolisMessage, loc: Optional[CityLocation]) -> None:
        pass

    def city_sound(self, sound: Sound, loc: CityLocation) -> None:
        pass

    def demand_changed(self) -> None:
        pass

    def evaluation_changed(self) -> None:
        pass

    def funds_changed(self) -> None:
        pass

    def options_changed(self) -> None:
        pass

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Painel retrátil de notificações contextuais e inspeção de zonas (Query Tool)
em Pygame, incorporando um recorte ao vivo de 160x160 pixels do mapa.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import pygame

from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.zone_status import ZoneStatus

from .color_parser import parse_color
from .micropolis_drawing_area import MicropolisDrawingArea
from .resources import i18n
from .ui_widgets import (
    COLOR_BORDER_BLACK,
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_TEXT,
    draw_bevel_rect,
    draw_button,
    get_font,
    wrap_text,
)


class NotificationPane:
    """
    Exibe notificações narrativas importantes da cidade (``show_message``) ou
    o relatório tabular de consulta de zona (``show_zone_status``) acompanhado
    de uma miniatura ao vivo de 160x160 pixels centrada no tile do evento.
    """

    VIEWPORT_W: int = 160
    VIEWPORT_H: int = 160
    QUERY_COLOR: Tuple[int, int, int] = (255, 165, 0)

    def __init__(self, engine: Micropolis) -> None:
        self.visible: bool = False
        self.map_view: MicropolisDrawingArea = MicropolisDrawingArea(engine)
        self.focus_x: int = 0
        self.focus_y: int = 0
        self.header_text: str = ""
        self.header_color: Tuple[int, int, int] = self.QUERY_COLOR
        self.detail_text: Optional[str] = None
        self.status_rows: List[Tuple[str, str]] = []
        self.rect: pygame.Rect = pygame.Rect(0, 0, 360, 224)
        self._dismiss_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)

    def _set_picture(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        self.map_view.set_engine(engine)
        self.focus_x = xpos
        self.focus_y = ypos

    def show_message(
        self, engine: Micropolis, msg: MicropolisMessage, xpos: int, ypos: int
    ) -> None:
        """Exibe uma notificação narrativa com título colorido, texto e recorte do mapa."""
        self._set_picture(engine, xpos, ypos)
        m = i18n.messages
        self.header_text = m.get(f"{msg.name}.title", msg.name)
        col_str = m.get(f"{msg.name}.color", "#ffff00")
        try:
            self.header_color = parse_color(col_str)[:3]
        except ValueError:
            self.header_color = (255, 220, 80)
        self.detail_text = i18n.strip_html(m.get(f"{msg.name}.detail", ""))
        self.status_rows = []
        self.visible = True

    def show_zone_status(
        self, engine: Micropolis, xpos: int, ypos: int, zone: ZoneStatus
    ) -> None:
        """Exibe o relatório da ferramenta de consulta (Query Tool) para o tile clicado."""
        self._set_picture(engine, xpos, ypos)
        g = i18n.gui
        s = i18n.status
        self.header_text = g.get("notification.query_hdr")
        self.header_color = self.QUERY_COLOR
        self.detail_text = None

        building_str = s.get(f"zone.{zone.building}", "") if zone.building != -1 else ""
        self.status_rows = [
            (g.get("notification.zone_lbl"), building_str),
            (g.get("notification.density_lbl"), s.get(f"status.{zone.pop_density}", "")),
            (g.get("notification.value_lbl"), s.get(f"status.{zone.land_value}", "")),
            (g.get("notification.crime_lbl"), s.get(f"status.{zone.crime_level}", "")),
            (g.get("notification.pollution_lbl"), s.get(f"status.{zone.pollution}", "")),
            (g.get("notification.growth_lbl"), s.get(f"status.{zone.growth_rate}", "")),
        ]
        self.visible = True

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._dismiss_rect.collidepoint(event.pos):
                self.visible = False
                return True
            if self.rect.collidepoint(event.pos):
                return True
        return False

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if not self.visible:
            return
        self.rect = rect
        draw_bevel_rect(surface, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_DARK, rect, 1)

        # Barra de cabeçalho colorida
        hdr_rect = pygame.Rect(rect.x + 2, rect.y + 2, rect.width - 4, 24)
        pygame.draw.rect(surface, self.header_color, hdr_rect)
        pygame.draw.rect(surface, COLOR_BORDER_DARK, hdr_rect, 1)
        hdr_font = get_font(13, bold=True)
        h_surf = hdr_font.render(self.header_text, True, COLOR_TEXT)
        surface.blit(h_surf, (hdr_rect.centerx - h_surf.get_width() // 2, hdr_rect.y + 4))

        # Miniatura ao vivo de 160x160 pixels à esquerda
        vp_rect = pygame.Rect(rect.x + 8, hdr_rect.bottom + 8, self.VIEWPORT_W, self.VIEWPORT_H)
        tile_r = self.map_view.get_tile_bounds(self.focus_x, self.focus_y)
        sx = tile_r.centerx - self.VIEWPORT_W // 2
        sy = tile_r.centery - self.VIEWPORT_H // 2
        self.map_view.draw(surface, vp_rect, scroll_x=sx, scroll_y=sy, show_cursor=False)
        pygame.draw.rect(surface, COLOR_BORDER_BLACK, vp_rect, 1)

        # Conteúdo textual ou tabular à direita
        info_x = vp_rect.right + 10
        info_w = max(80, rect.right - info_x - 8)
        info_y = vp_rect.y
        font = get_font(12)
        bold_font = get_font(12, bold=True)

        if self.detail_text is not None:
            for line in wrap_text(self.detail_text, font, info_w):
                surface.blit(font.render(line, True, COLOR_TEXT), (info_x, info_y))
                info_y += font.get_height() + 2
        else:
            for lbl, val in self.status_rows:
                surface.blit(bold_font.render(lbl, True, COLOR_TEXT), (info_x, info_y))
                val_x = info_x + 88
                surface.blit(font.render(val, True, COLOR_TEXT), (val_x, info_y))
                info_y += 22

        # Botão inferior Dispensar
        self._dismiss_rect = pygame.Rect(rect.x + 8, rect.bottom - 30, rect.width - 16, 24)
        draw_button(surface, self._dismiss_rect, i18n.gui.get("notification.dismiss"), font)

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Área principal de renderização interativa do mapa da cidade em Pygame.

Implementa ``MapListener`` e suporta:
- Recorte pelo viewport visível (renderiza apenas os tiles visíveis na tela);
- Níveis de zoom 8x8, 16x16 e 32x32 via cache Flyweight ``TileImages``;
- Piscamento de zonas sem energia (``LIGHTNINGBOLT``) a cada 500 ms;
- Pré-visualização de ferramentas (``ToolPreview``) e moldura 3D do cursor;
- Renderização de sprites animados (trens, navios, aviões, helicópteros, monstro, tornado, explosões);
- Rolagem (panning) com botão do meio do mouse e efeito senoidal de terremoto.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import pygame

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.map_listener import MapListener
from micropolisj.engine.map_state import MapState
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.tile_constants import CLEAR, LIGHTNINGBOLT, is_zone_center
from micropolisj.engine.tool_preview import ToolPreview

from .color_parser import RGBA, parse_color
from .resources import i18n
from .tile_images import TileImages
from .ui_widgets import get_font


@dataclass
class ToolCursor:
    """Descreve a área em tiles e cores da moldura do cursor da ferramenta ativa."""

    rect: CityRect
    border_color: RGBA
    fill_color: Optional[RGBA] = None


class MicropolisDrawingArea(MapListener):
    """Área de desenho e viewport rolável do mapa da cidade em Pygame."""

    DEFAULT_TILE_SIZE: int = 16
    SHAKE_STEPS: int = 40
    BLINK_INTERVAL_MS: int = 500

    def __init__(self, engine: Micropolis) -> None:
        self.engine: Micropolis = engine
        self.blink_unpowered_zones: bool = True
        self.blink: bool = False
        self._last_blink_ms: int = 0

        self.tool_cursor: Optional[ToolCursor] = None
        self.tool_preview: Optional[ToolPreview] = None
        self.shake_step: int = 0

        self.tile_images: TileImages = TileImages.get_instance(self.DEFAULT_TILE_SIZE)
        self.tile_width: int = self.tile_images.tile_width
        self.tile_height: int = self.tile_images.tile_height

        # Posição da câmera (canto superior esquerdo do viewport em pixels do mapa)
        self.scroll_x: int = 0
        self.scroll_y: int = 0
        self.viewport_rect: pygame.Rect = pygame.Rect(0, 0, 640, 640)

        # Estado de arraste (panning com botão do meio)
        self.dragging: bool = False
        self._drag_last_x: int = 0
        self._drag_last_y: int = 0

        self._viewport_callbacks: List[Callable[[], None]] = []
        self.engine.add_map_listener(self)

    def add_viewport_listener(self, callback: Callable[[], None]) -> None:
        self._viewport_callbacks.append(callback)

    def _notify_viewport_changed(self) -> None:
        for cb in self._viewport_callbacks:
            cb()

    def get_map_pixel_size(self) -> Tuple[int, int]:
        return (
            self.tile_width * self.engine.get_width(),
            self.tile_height * self.engine.get_height(),
        )

    def get_tile_size(self) -> int:
        return self.tile_width

    def select_tile_size(self, new_tile_size: int) -> None:
        """Altera o nível de zoom (8, 16 ou 32 px/tile) preservando a câmera válida."""
        self.tile_images = TileImages.get_instance(new_tile_size)
        self.tile_width = self.tile_images.tile_width
        self.tile_height = self.tile_images.tile_height
        self.clamp_scroll()
        self._notify_viewport_changed()

    def set_engine(self, new_engine: Micropolis) -> None:
        assert new_engine is not None
        if self.engine is not None:
            self.engine.remove_map_listener(self)
        self.engine = new_engine
        self.engine.add_map_listener(self)
        self.clamp_scroll()
        self._notify_viewport_changed()

    def clamp_scroll(self) -> None:
        """Garante que ``scroll_x`` e ``scroll_y`` permaneçam dentro dos limites do mapa."""
        map_w, map_h = self.get_map_pixel_size()
        max_x = max(0, map_w - self.viewport_rect.width)
        max_y = max(0, map_h - self.viewport_rect.height)
        self.scroll_x = max(0, min(self.scroll_x, max_x))
        self.scroll_y = max(0, min(self.scroll_y, max_y))

    def set_scroll(self, x: int, y: int) -> None:
        old_x, old_y = self.scroll_x, self.scroll_y
        self.scroll_x = int(x)
        self.scroll_y = int(y)
        self.clamp_scroll()
        if self.scroll_x != old_x or self.scroll_y != old_y:
            self._notify_viewport_changed()

    def pan(self, dx: int, dy: int) -> None:
        self.set_scroll(self.scroll_x + dx, self.scroll_y + dy)

    def center_on_tile(self, tile_x: int, tile_y: int) -> None:
        px = tile_x * self.tile_width + self.tile_width // 2 - self.viewport_rect.width // 2
        py = tile_y * self.tile_height + self.tile_height // 2 - self.viewport_rect.height // 2
        self.set_scroll(px, py)

    def get_view_rect(self) -> pygame.Rect:
        """Retorna o retângulo visível em coordenadas do mapa (pixels)."""
        return pygame.Rect(
            self.scroll_x,
            self.scroll_y,
            self.viewport_rect.width,
            self.viewport_rect.height,
        )

    def screen_to_city_location(self, screen_x: int, screen_y: int) -> CityLocation:
        """Converte coordenadas de tela (janela Pygame) para coordenadas de tile no mapa."""
        map_x = (screen_x - self.viewport_rect.x) + self.scroll_x
        map_y = (screen_y - self.viewport_rect.y) + self.scroll_y
        return CityLocation(map_x // self.tile_width, map_y // self.tile_height)

    def get_tile_bounds(self, xpos: int, ypos: int) -> pygame.Rect:
        return pygame.Rect(
            xpos * self.tile_width,
            ypos * self.tile_height,
            self.tile_width,
            self.tile_height,
        )

    def start_drag(self, x: int, y: int) -> None:
        self.dragging = True
        self._drag_last_x = x
        self._drag_last_y = y

    def continue_drag(self, x: int, y: int) -> None:
        if not self.dragging:
            return
        dx = x - self._drag_last_x
        dy = y - self._drag_last_y
        self._drag_last_x = x
        self._drag_last_y = y
        self.pan(-dx, -dy)

    def end_drag(self) -> None:
        self.dragging = False

    def set_tool_cursor_for_tool(self, new_rect: CityRect, tool: MicropolisTool) -> None:
        g = i18n.gui
        border_key = f"tool.{tool.name}.border"
        bg_key = f"tool.{tool.name}.bgcolor"
        border_str = g.get(border_key) if g.contains(border_key) else g.get("tool.*.border", "#bf7900")
        bg_str = g.get(bg_key) if g.contains(bg_key) else g.get("tool.*.bgcolor", "rgba(0,0,0,0)")
        self.tool_cursor = ToolCursor(
            rect=new_rect,
            border_color=parse_color(border_str),
            fill_color=parse_color(bg_str),
        )

    def set_tool_cursor(self, new_cursor: Optional[ToolCursor]) -> None:
        self.tool_cursor = new_cursor

    def set_tool_preview(self, new_preview: Optional[ToolPreview]) -> None:
        self.tool_preview = new_preview

    def shake(self, step: int) -> None:
        self.shake_step = step

    def get_shake_modifier(self, row: int) -> int:
        return int(round(4.0 * math.sin((self.shake_step + row // 2) / 2.0)))

    def update_blink(self, now_ms: int) -> None:
        """Alterna o piscamento de zonas sem energia a cada 500 ms."""
        if now_ms - self._last_blink_ms >= self.BLINK_INTERVAL_MS:
            self.blink = not self.blink
            self._last_blink_ms = now_ms

    def draw(
        self,
        surface: pygame.Surface,
        viewport_rect: pygame.Rect,
        scroll_x: Optional[int] = None,
        scroll_y: Optional[int] = None,
        show_cursor: bool = True,
    ) -> None:
        """
        Renderiza a porção visível do mapa, sprites e cursor dentro de ``viewport_rect``.

        Quando ``scroll_x`` e ``scroll_y`` são passados explicitamente (como na
        miniatura de ``NotificationPane``), usa essas coordenadas sem alterar a
        câmera principal.
        """
        if scroll_x is None or scroll_y is None:
            self.viewport_rect = viewport_rect
            self.clamp_scroll()
            sx = self.scroll_x
            sy = self.scroll_y
        else:
            sx = scroll_x
            sy = scroll_y

        prev_clip = surface.get_clip()
        surface.set_clip(viewport_rect)
        surface.fill((30, 30, 30), viewport_rect)

        tw = self.tile_width
        th = self.tile_height
        width = self.engine.get_width()
        height = self.engine.get_height()

        min_x = max(0, sx // tw)
        min_y = max(0, sy // th)
        max_x = min(width, 1 + (sx + viewport_rect.width - 1) // tw)
        max_y = min(height, 1 + (sy + viewport_rect.height - 1) // th)

        vx = viewport_rect.x - sx
        vy = viewport_rect.y - sy
        get_tile_img = self.tile_images.get_tile_image
        preview = self.tool_preview

        # Camada 1: tiles visíveis (+ piscamento de falta de energia e ToolPreview)
        for y in range(min_y, max_y):
            shake_dx = self.get_shake_modifier(y) if self.shake_step != 0 else 0
            py = vy + y * th
            for x in range(min_x, max_x):
                cell = self.engine.get_tile(x, y)
                if (
                    self.blink_unpowered_zones
                    and self.blink
                    and is_zone_center(cell)
                    and not self.engine.is_tile_powered(x, y)
                ):
                    cell = LIGHTNINGBOLT

                if preview is not None:
                    c = preview.get_tile(x, y)
                    if c != CLEAR:
                        cell = c

                surface.blit(get_tile_img(cell), (vx + x * tw + shake_dx, py))

        # Camada 2: sprites móveis ativos
        for sprite in self.engine.all_sprites():
            if sprite.is_visible():
                self._draw_sprite(surface, sprite, vx, vy)

        # Camada 3: moldura 3D do cursor da ferramenta
        if show_cursor and self.tool_cursor is not None:
            self._draw_tool_cursor(surface, self.tool_cursor, vx, vy)

        surface.set_clip(prev_clip)

    def _draw_sprite(
        self, surface: pygame.Surface, sprite: Sprite, vx: int, vy: int
    ) -> None:
        px = vx + int((sprite.x + sprite.offx) * self.tile_width / 16)
        py = vy + int((sprite.y + sprite.offy) * self.tile_height / 16)
        img = self.tile_images.get_sprite_image(sprite.kind, sprite.frame - 1)
        if img is not None:
            surface.blit(img, (px, py))
        else:
            pygame.draw.rect(surface, (220, 0, 0), pygame.Rect(px, py, 16, 16))
            txt = get_font(10).render(str(sprite.frame - 1), True, (255, 255, 255))
            surface.blit(txt, (px + 2, py + 2))

    def _draw_tool_cursor(
        self, surface: pygame.Surface, cursor: ToolCursor, vx: int, vy: int
    ) -> None:
        tw = self.tile_width
        th = self.tile_height
        x0 = vx + cursor.rect.x * tw
        x1 = vx + (cursor.rect.x + cursor.rect.width) * tw
        y0 = vy + cursor.rect.y * th
        y1 = vy + (cursor.rect.y + cursor.rect.height) * th

        # Contorno de alto contraste preto e branco
        pygame.draw.rect(surface, (0, 0, 0), (x0 - 1, y0 - 1, x1 - (x0 - 1), 1))
        pygame.draw.rect(surface, (0, 0, 0), (x0 - 1, y0, 1, y1 - y0))
        pygame.draw.rect(surface, (0, 0, 0), (x0 - 3, y1 + 3, x1 + 4 - (x0 - 3), 1))
        pygame.draw.rect(surface, (0, 0, 0), (x1 + 3, y0 - 3, 1, y1 + 3 - (y0 - 3)))

        pygame.draw.rect(surface, (255, 255, 255), (x0 - 4, y0 - 4, x1 + 4 - (x0 - 4), 1))
        pygame.draw.rect(surface, (255, 255, 255), (x0 - 4, y0 - 3, 1, (y1 + 4) - (y0 - 3)))
        pygame.draw.rect(surface, (255, 255, 255), (x0 - 1, y1, x1 + 1 - (x0 - 1), 1))
        pygame.draw.rect(surface, (255, 255, 255), (x1, y0 - 1, 1, y1 - (y0 - 1)))

        # Borda principal de 2 px na cor da ferramenta
        bcol = cursor.border_color[:3]
        pygame.draw.rect(surface, bcol, (x0 - 3, y0 - 3, x1 + 1 - (x0 - 3), 2))
        pygame.draw.rect(surface, bcol, (x1 + 1, y0 - 3, 2, y1 + 1 - (y0 - 3)))
        pygame.draw.rect(surface, bcol, (x0 - 1, y1 + 1, x1 + 3 - (x0 - 1), 2))
        pygame.draw.rect(surface, bcol, (x0 - 3, y0 - 1, 2, y1 + 3 - (y0 - 1)))

        # Preenchimento semitransparente opcional
        if cursor.fill_color is not None and cursor.fill_color[3] > 0:
            w = max(1, x1 - x0)
            h = max(1, y1 - y0)
            fill_surf = pygame.Surface((w, h), pygame.SRCALPHA)
            fill_surf.fill(cursor.fill_color)
            surface.blit(fill_surf, (x0, y0))

    # Implementação de MapListener (Pygame redesenha continuamente a cada frame)
    def map_overlay_data_changed(self, overlay_data_type: MapState) -> None:
        pass

    def sprite_moved(self, sprite: Sprite) -> None:
        pass

    def tile_changed(self, xpos: int, ypos: int) -> None:
        pass

    def whole_map_changed(self) -> None:
        self.clamp_scroll()
        self._notify_viewport_changed()

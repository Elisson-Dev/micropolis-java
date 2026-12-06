# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Minimapa panorâmico (3x3 px/tile) com filtros temáticos, overlays de mapa de
calor e sincronização bidirecional de câmera com ``MicropolisDrawingArea``.
"""

from __future__ import annotations

from typing import List, Optional, Set, Tuple

import pygame

from micropolisj.engine.map_listener import MapListener
from micropolisj.engine.map_state import MapState
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.tile_constants import (
    CLEAR,
    DIRT,
    LOMASK,
    PWRBIT,
    is_commercial_zone,
    is_conductive,
    is_constructed,
    is_industrial_zone,
    is_rail_any,
    is_residential_zone_any,
    is_road_any,
    is_zone_any,
    is_zone_center,
)

from .micropolis_drawing_area import MicropolisDrawingArea
from .resources import get_tilesheet_path

RGB = Tuple[int, int, int]


class OverlayMapView(MapListener):
    """
    Minimapa panorâmico em Pygame (3x3 pixels por tile) que implementa
    ``MapListener`` e mantém um buffer ``pygame.Surface`` atualizado de forma
    incremental para alto desempenho.
    """

    TILE_WIDTH: int = 3
    TILE_HEIGHT: int = 3

    VAL_LOW: RGB = (0xBF, 0xBF, 0xBF)
    VAL_MEDIUM: RGB = (0xFF, 0xFF, 0x00)
    VAL_HIGH: RGB = (0xFF, 0x7F, 0x00)
    VAL_VERYHIGH: RGB = (0xFF, 0x00, 0x00)

    VAL_PLUS: RGB = (0x00, 0x7F, 0x00)
    VAL_VERYPLUS: RGB = (0x00, 0xE6, 0x00)
    VAL_MINUS: RGB = (0xFF, 0x7F, 0x00)
    VAL_VERYMINUS: RGB = (0xFF, 0xFF, 0x00)

    UNPOWERED: RGB = (0x66, 0x66, 0xE6)
    POWERED: RGB = (0xFF, 0x00, 0x00)
    CONDUCTIVE: RGB = (0xBF, 0xBF, 0xBF)

    _small_tiles: Optional[List[pygame.Surface]] = None

    def __init__(self, engine: Micropolis) -> None:
        self.engine: Micropolis = engine
        self.map_state: MapState = MapState.ALL
        self.views: List[MicropolisDrawingArea] = []
        self.rect: pygame.Rect = pygame.Rect(
            0, 0, engine.get_width() * self.TILE_WIDTH, engine.get_height() * self.TILE_HEIGHT
        )
        self._dragging: bool = False
        self._buffer: Optional[pygame.Surface] = None
        self._dirty_all: bool = True
        self._dirty_tiles: Set[Tuple[int, int]] = set()
        self.set_engine(engine)

    @classmethod
    def _get_small_tiles(cls) -> List[pygame.Surface]:
        if cls._small_tiles is None:
            sheet_path = get_tilesheet_path(3)
            if not sheet_path.is_file():
                from micropolisj.build_tool.make_tiles import MakeTiles
                from micropolisj.engine.properties_io import get_project_root

                root = get_project_root()
                maker = MakeTiles(tile_size=3, source_dir=root / "graphics")
                maker.generate_from_recipe(root / "graphics" / "tiles.rc", sheet_path.parent)

            ref = pygame.image.load(str(sheet_path))
            has_display = pygame.display.get_surface() is not None
            if has_display:
                ref = ref.convert()
            count = ref.get_height() // cls.TILE_HEIGHT
            tiles: List[pygame.Surface] = []
            for i in range(count):
                s = pygame.Surface((cls.TILE_WIDTH, cls.TILE_HEIGHT))
                s.blit(ref, (0, 0), pygame.Rect(0, i * cls.TILE_HEIGHT, cls.TILE_WIDTH, cls.TILE_HEIGHT))
                if has_display:
                    s = s.convert()
                tiles.append(s)
            cls._small_tiles = tiles
        return cls._small_tiles

    def get_preferred_size(self) -> Tuple[int, int]:
        return (
            self.engine.get_width() * self.TILE_WIDTH,
            self.engine.get_height() * self.TILE_HEIGHT,
        )

    def get_engine(self) -> Micropolis:
        return self.engine

    def set_engine(self, new_engine: Micropolis) -> None:
        if self.engine is not None:
            self.engine.remove_map_listener(self)
        self.engine = new_engine
        self.engine.add_map_listener(self)
        self._buffer = None
        self._dirty_all = True
        self._dirty_tiles.clear()
        self.engine.calculate_center_mass()
        self.drag_view_to_city_center()

    def get_map_state(self) -> MapState:
        return self.map_state

    def set_map_state(self, new_state: MapState) -> None:
        if self.map_state != new_state:
            self.map_state = new_state
            self._dirty_all = True

    def connect_view(self, view: MicropolisDrawingArea) -> None:
        """Vincula uma ``MicropolisDrawingArea`` para sincronização mútua de viewport."""
        if view not in self.views:
            self.views.append(view)

    @classmethod
    def get_ci(cls, x: int) -> Optional[RGB]:
        if x < 50:
            return None
        if x < 100:
            return cls.VAL_LOW
        if x < 150:
            return cls.VAL_MEDIUM
        if x < 200:
            return cls.VAL_HIGH
        return cls.VAL_VERYHIGH

    @classmethod
    def get_ci_rog(cls, x: int) -> Optional[RGB]:
        if x > 100:
            return cls.VAL_VERYPLUS
        if x > 20:
            return cls.VAL_PLUS
        if x < -100:
            return cls.VAL_VERYMINUS
        if x < -20:
            return cls.VAL_MINUS
        return None

    def _paint_tile_to_buffer(self, buf: pygame.Surface, small_tiles: List[pygame.Surface], x: int, y: int) -> None:
        px = x * self.TILE_WIDTH
        py = y * self.TILE_HEIGHT
        tile = self.engine.get_tile(x, y)
        ms = self.map_state

        if ms == MapState.RESIDENTIAL:
            if is_zone_any(tile) and not is_residential_zone_any(tile):
                tile = DIRT
        elif ms == MapState.COMMERCIAL:
            if is_zone_any(tile) and not is_commercial_zone(tile):
                tile = DIRT
        elif ms == MapState.INDUSTRIAL:
            if is_zone_any(tile) and not is_industrial_zone(tile):
                tile = DIRT
        elif ms == MapState.POWER_OVERLAY:
            raw = self.engine.get_tile_raw(x, y)
            tid = raw & LOMASK
            if tid <= 63:
                tile = tid
            elif is_zone_center(tid):
                col = self.POWERED if (raw & PWRBIT) != 0 else self.UNPOWERED
                buf.fill(col, pygame.Rect(px, py, self.TILE_WIDTH, self.TILE_HEIGHT))
                return
            elif is_conductive(tid):
                buf.fill(self.CONDUCTIVE, pygame.Rect(px, py, self.TILE_WIDTH, self.TILE_HEIGHT))
                return
            else:
                tile = DIRT
        elif ms in (MapState.TRANSPORT, MapState.TRAFFIC_OVERLAY):
            if is_constructed(tile) and not is_road_any(tile) and not is_rail_any(tile):
                tile = DIRT
            if ms == MapState.TRAFFIC_OVERLAY:
                col = self.get_ci(self.engine.get_traffic_density(x, y))
                if col is not None:
                    buf.fill(col, pygame.Rect(px, py, self.TILE_WIDTH, self.TILE_HEIGHT))
                    return
        elif ms == MapState.LANDVALUE_OVERLAY:
            col = self.get_ci(self.engine.get_land_value(x, y))
            if col is not None:
                buf.fill(col, pygame.Rect(px, py, self.TILE_WIDTH, self.TILE_HEIGHT))
                return

        if tile != CLEAR and tile >= 0:
            buf.blit(small_tiles[tile % len(small_tiles)], (px, py))

    def _ensure_buffer(self) -> pygame.Surface:
        w, h = self.get_preferred_size()
        if self._buffer is None or self._buffer.get_size() != (w, h):
            self._buffer = pygame.Surface((w, h))
            self._dirty_all = True

        small_tiles = self._get_small_tiles()
        if self._dirty_all:
            ew = self.engine.get_width()
            eh = self.engine.get_height()
            for y in range(eh):
                for x in range(ew):
                    self._paint_tile_to_buffer(self._buffer, small_tiles, x, y)
            self._dirty_all = False
            self._dirty_tiles.clear()
        elif self._dirty_tiles:
            for x, y in list(self._dirty_tiles):
                if self.engine.test_bounds(x, y):
                    self._paint_tile_to_buffer(self._buffer, small_tiles, x, y)
            self._dirty_tiles.clear()

        return self._buffer

    def _draw_coarse_overlay(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        ms = self.map_state
        if ms == MapState.POLICE_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.police_map_effect, 24, self.get_ci)
        elif ms == MapState.FIRE_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.fire_rate, 24, self.get_ci)
        elif ms == MapState.CRIME_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.crime_mem, 6, self.get_ci)
        elif ms == MapState.POLLUTE_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.pollution_mem, 6, lambda v: self.get_ci(10 + v))
        elif ms == MapState.GROWTHRATE_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.rate_og_mem, 24, self.get_ci_rog)
        elif ms == MapState.POPDEN_OVERLAY:
            self._draw_grid(surface, ox, oy, self.engine.pop_density, 6, self.get_ci)

    @staticmethod
    def _draw_grid(
        surface: pygame.Surface,
        ox: int,
        oy: int,
        matrix: List[List[int]],
        cell_px: int,
        color_fn,
    ) -> None:
        for y, row in enumerate(matrix):
            for x, val in enumerate(row):
                col = color_fn(val)
                if col is not None:
                    pygame.draw.rect(
                        surface,
                        col,
                        pygame.Rect(ox + x * cell_px, oy + y * cell_px, cell_px, cell_px),
                    )

    def draw(self, surface: pygame.Surface, pos: Tuple[int, int]) -> pygame.Rect:
        """Renderiza o minimapa, o overlay ativo e a moldura de viewport em ``pos``."""
        buf = self._ensure_buffer()
        ox, oy = pos
        self.rect = pygame.Rect(ox, oy, buf.get_width(), buf.get_height())

        prev_clip = surface.get_clip()
        surface.set_clip(self.rect)
        surface.blit(buf, (ox, oy))
        self._draw_coarse_overlay(surface, ox, oy)

        # Desenha o indicador de viewport das visualizações conectadas
        for view in self.views:
            vr = view.get_view_rect()
            ts = max(1, view.get_tile_size())
            rx = ox + vr.x * 3 // ts
            ry = oy + vr.y * 3 // ts
            rw = vr.width * 3 // ts
            rh = vr.height * 3 // ts
            pygame.draw.rect(surface, (255, 255, 255), pygame.Rect(rx - 2, ry - 2, rw + 3, rh + 3), 1)
            pygame.draw.rect(surface, (0, 0, 0), pygame.Rect(rx, ry, rw + 3, rh + 3), 1)
            pygame.draw.rect(surface, (255, 255, 0), pygame.Rect(rx - 1, ry - 1, rw + 3, rh + 3), 1)

        surface.set_clip(prev_clip)
        pygame.draw.rect(surface, (40, 40, 40), self.rect, 1)
        return self.rect

    def drag_view_to(self, local_x: int, local_y: int) -> None:
        """Centraliza a câmera do mapa principal conectado no ponto clicado no minimapa."""
        if not self.views:
            return
        view = self.views[0]
        ts = view.get_tile_size()
        vw = view.viewport_rect.width
        vh = view.viewport_rect.height
        nx = local_x * ts // 3 - vw // 2
        ny = local_y * ts // 3 - vh // 2
        view.set_scroll(nx, ny)

    def drag_view_to_city_center(self) -> None:
        self.drag_view_to(
            self.TILE_WIDTH * self.engine.center_mass_x + 1,
            self.TILE_HEIGHT * self.engine.center_mass_y + 1,
        )

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._dragging = True
                self.drag_view_to(event.pos[0] - self.rect.x, event.pos[1] - self.rect.y)
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging = False
        elif event.type == pygame.MOUSEMOTION and self._dragging:
            if self.rect.collidepoint(event.pos):
                self.drag_view_to(event.pos[0] - self.rect.x, event.pos[1] - self.rect.y)
                return True
        return False

    # Implementação de MapListener
    def map_overlay_data_changed(self, overlay_data_type: MapState) -> None:
        if self.map_state in (
            MapState.POWER_OVERLAY,
            MapState.TRAFFIC_OVERLAY,
            MapState.LANDVALUE_OVERLAY,
        ):
            self._dirty_all = True

    def sprite_moved(self, sprite: Sprite) -> None:
        pass

    def tile_changed(self, xpos: int, ypos: int) -> None:
        self._dirty_tiles.add((xpos, ypos))

    def whole_map_changed(self) -> None:
        self._dirty_all = True
        self._dirty_tiles.clear()
        self.engine.calculate_center_mass()
        self.drag_view_to_city_center()

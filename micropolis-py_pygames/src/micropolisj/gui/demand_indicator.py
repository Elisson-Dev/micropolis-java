# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Indicador gráfico de demanda RCI (Residencial, Comercial e Industrial) em Pygame,
inscrito como observador (``Micropolis.Listener``) do motor de simulação.
"""

from __future__ import annotations

from typing import Optional

import pygame

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound

from .resources import load_resource_image


class DemandIndicator(Micropolis.Listener):
    """
    Componente Pygame que renderiza a moldura clássica ``demandg.png`` e
    sobrepõe as três barras verticais de demanda R/C/I:
    - Verde: Residencial (R);
    - Azul: Comercial (C);
    - Amarela: Industrial (I).
    """

    UPPER_EDGE: int = 19
    LOWER_EDGE: int = 28
    MAX_LENGTH: int = 16
    RES_LEFT: int = 8
    COM_LEFT: int = 17
    IND_LEFT: int = 26
    BAR_WIDTH: int = 6

    def __init__(self, engine: Optional[Micropolis] = None) -> None:
        self.engine: Optional[Micropolis] = None
        self.dirty: bool = True
        self._bg: Optional[pygame.Surface] = None
        if engine is not None:
            self.set_engine(engine)

    def _get_bg(self) -> pygame.Surface:
        if self._bg is None:
            img = load_resource_image("demandg.png", alpha=False)
            if img is None:
                img = pygame.Surface((39, 47))
                img.fill((192, 192, 192))
            self._bg = img
        return self._bg

    def get_size(self) -> tuple[int, int]:
        bg = self._get_bg()
        return bg.get_size()

    def set_engine(self, new_engine: Optional[Micropolis]) -> None:
        """Associa este indicador a um novo motor ``Micropolis``."""
        if self.engine is not None:
            self.engine.remove_listener(self)
        self.engine = new_engine
        if self.engine is not None:
            self.engine.add_listener(self)
        self.dirty = True

    def draw(self, surface: pygame.Surface, pos: tuple[int, int]) -> pygame.Rect:
        """Renderiza o medidor RCI em ``surface`` na posição ``pos = (x, y)``."""
        bg = self._get_bg()
        x0, y0 = pos
        rect = pygame.Rect(x0, y0, bg.get_width(), bg.get_height())
        surface.blit(bg, (x0, y0))

        if self.engine is None:
            self.dirty = False
            return rect

        res_valve = self.engine.get_res_valve()
        ry0 = self.LOWER_EDGE if res_valve <= 0 else self.UPPER_EDGE
        ry1 = ry0 - int(res_valve / 100)
        ry1 = max(ry0 - self.MAX_LENGTH, min(ry0 + self.MAX_LENGTH, ry1))

        com_valve = self.engine.get_com_valve()
        cy0 = self.LOWER_EDGE if com_valve <= 0 else self.UPPER_EDGE
        cy1 = cy0 - int(com_valve / 100)
        cy1 = max(cy0 - self.MAX_LENGTH, min(cy0 + self.MAX_LENGTH, cy1))

        ind_valve = self.engine.get_ind_valve()
        iy0 = self.LOWER_EDGE if ind_valve <= 0 else self.UPPER_EDGE
        iy1 = iy0 - int(ind_valve / 100)
        iy1 = max(iy0 - self.MAX_LENGTH, min(iy0 + self.MAX_LENGTH, iy1))

        self._draw_bar(surface, x0 + self.RES_LEFT, y0, ry0, ry1, (0, 220, 0))
        self._draw_bar(surface, x0 + self.COM_LEFT, y0, cy0, cy1, (0, 80, 255))
        self._draw_bar(surface, x0 + self.IND_LEFT, y0, iy0, iy1, (245, 220, 0))

        self.dirty = False
        return rect

    def _draw_bar(
        self,
        surface: pygame.Surface,
        x: int,
        y_off: int,
        y0: int,
        y1: int,
        color: tuple[int, int, int],
    ) -> None:
        if y0 == y1:
            return
        r = pygame.Rect(x, y_off + min(y0, y1), self.BAR_WIDTH, abs(y1 - y0))
        pygame.draw.rect(surface, color, r)
        pygame.draw.rect(surface, (0, 0, 0), r, 1)

    # Implementação de Micropolis.Listener
    def demand_changed(self) -> None:
        self.dirty = True

    def city_message(self, message: MicropolisMessage, loc: Optional[CityLocation]) -> None:
        pass

    def city_sound(self, sound: Sound, loc: CityLocation) -> None:
        pass

    def census_changed(self) -> None:
        pass

    def evaluation_changed(self) -> None:
        pass

    def funds_changed(self) -> None:
        pass

    def options_changed(self) -> None:
        pass

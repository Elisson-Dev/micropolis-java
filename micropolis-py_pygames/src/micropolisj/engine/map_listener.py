# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Interface Observer para notificações de alterações do mapa e sprites."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .map_state import MapState
    from .sprite import Sprite


class MapListener(ABC):
    """
    Ouvinte (padrão *Observer*) notificado pelo motor ``Micropolis`` sempre que
    tiles, overlays ou sprites são atualizados.
    """

    @abstractmethod
    def map_overlay_data_changed(self, overlay_data_type: MapState) -> None:
        """Invocado quando uma camada de overlay (crime, poluição, etc.) é recalculada."""

    @abstractmethod
    def sprite_moved(self, sprite: Sprite) -> None:
        """Invocado quando um sprite móvel altera posição ou quadro de animação."""

    @abstractmethod
    def tile_changed(self, xpos: int, ypos: int) -> None:
        """Invocado quando um único tile ``(xpos, ypos)`` do mapa muda."""

    @abstractmethod
    def whole_map_changed(self) -> None:
        """Invocado quando o mapa inteiro é substituído (novo mapa ou carga de arquivo)."""

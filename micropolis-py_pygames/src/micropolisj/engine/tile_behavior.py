# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Classe base abstrata para o comportamento de simulação de um tile (Template Method + Strategy)."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .micropolis import Micropolis


class TileBehavior(ABC):
    """
    Combina os padrões **Template Method** (``process_tile``) e **Strategy**
    (``apply``) para encapsular regras de simulação específicas de cada família
    de tiles (zonas, usinas, fogo, estradas, enchentes etc.).
    """

    def __init__(self, city: Micropolis) -> None:
        self.city: Micropolis = city
        self.prng: random.Random = city.prng
        self.xpos: int = 0
        self.ypos: int = 0
        self.tile: int = 0

    def process_tile(self, xpos: int, ypos: int) -> None:
        """Prepara o contexto da célula ``(xpos, ypos)`` e delega para ``apply()``."""
        self.xpos = xpos
        self.ypos = ypos
        self.tile = self.city.get_tile(xpos, ypos)
        self.apply()

    @abstractmethod
    def apply(self) -> None:
        """Executa a lógica específica de simulação para o tile atual."""

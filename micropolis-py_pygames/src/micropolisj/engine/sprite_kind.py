# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração dos tipos de sprites móveis/animados da simulação."""

from __future__ import annotations

from enum import Enum


class SpriteKind(Enum):
    """
    Identifica cada tipo de entidade móvel (``object_id``) e sua quantidade de
    quadros válidos (``1..num_frames``; ``frame == 0`` indica sprite inativo).
    """

    TRA = (1, 5)  # Trem
    COP = (2, 8)  # Helicóptero
    AIR = (3, 11)  # Avião
    SHI = (4, 8)  # Navio
    GOD = (5, 16)  # Monstro
    TOR = (6, 3)  # Tornado
    EXP = (7, 6)  # Explosão
    BUS = (8, 4)  # Ônibus (legado)

    def __init__(self, object_id: int, num_frames: int) -> None:
        self.object_id: int = object_id
        self.num_frames: int = num_frames

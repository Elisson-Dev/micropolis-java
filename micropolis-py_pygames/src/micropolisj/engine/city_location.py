# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Coordenada ``(x, y)`` de um tile no mapa da cidade."""

from __future__ import annotations


class CityLocation:
    """
    Representa um par de coordenadas ``(x, y)`` de um tile específico no mapa.

    - ``x``: coluna do tile (valores crescentes avançam para Leste/direita);
    - ``y``: linha do tile (valores crescentes avançam para Sul/baixo).

    Mantém o motor independente de classes gráficas do Pygame.
    """

    def __init__(self, x: int, y: int) -> None:
        self.x: int = int(x)
        self.y: int = int(y)

    def __hash__(self) -> int:
        return self.x * 33 + self.y

    def __eq__(self, other: object) -> bool:
        if isinstance(other, CityLocation):
            return self.x == other.x and self.y == other.y
        return False

    def __str__(self) -> str:
        return f"({self.x},{self.y})"

    def __repr__(self) -> str:
        return f"CityLocation({self.x}, {self.y})"

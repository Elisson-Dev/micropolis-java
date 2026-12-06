# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Área retangular no espaço de coordenadas (em tiles) da cidade."""

from __future__ import annotations


class CityRect:
    """
    Representa uma área retangular no espaço de coordenadas (em tiles) da cidade.

    Funcionalmente equivalente a ``pygame.Rect``, mas mantida independente no
    pacote ``engine`` para evitar acoplamento do núcleo de simulação ao Pygame.
    """

    def __init__(self, x: int = 0, y: int = 0, width: int = 0, height: int = 0) -> None:
        self.x: int = int(x)
        self.y: int = int(y)
        self.width: int = int(width)
        self.height: int = int(height)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, CityRect):
            return (
                self.x == other.x
                and self.y == other.y
                and self.width == other.width
                and self.height == other.height
            )
        return False

    def __str__(self) -> str:
        return f"[{self.x},{self.y},{self.width}x{self.height}]"

    def __repr__(self) -> str:
        return f"CityRect({self.x}, {self.y}, {self.width}, {self.height})"

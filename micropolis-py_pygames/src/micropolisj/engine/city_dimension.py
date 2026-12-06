# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Encapsula largura e altura, em número de tiles, de uma seção retangular da
cidade ou de uma edificação do Micropolis.
"""

from __future__ import annotations


class CityDimension:
    """
    Encapsula a largura (``width``) e a altura (``height``), em número de tiles,
    de uma seção retangular de uma cidade ou de uma edificação (por exemplo,
    uma zona residencial ``3x3`` ou um estádio ``4x4``).

    Mantém o núcleo de simulação independente de tipos gráficos do Pygame.
    """

    def __init__(self, width: int, height: int) -> None:
        """Constrói um objeto de dimensão com largura e altura em tiles."""
        self.width: int = int(width)
        self.height: int = int(height)

    def __hash__(self) -> int:
        """Calcula o hash combinando largura e altura de forma consistente com ``__eq__``."""
        return self.width * 33 + self.height

    def __eq__(self, other: object) -> bool:
        """Compara igualdade estrutural entre duas instâncias de ``CityDimension``."""
        if isinstance(other, CityDimension):
            return self.width == other.width and self.height == other.height
        return False

    def __str__(self) -> str:
        """Retorna a dimensão formatada como ``LARGURAxALTURA`` (ex.: ``3x3``)."""
        return f"{self.width}x{self.height}"

    def __repr__(self) -> str:
        return f"CityDimension({self.width}, {self.height})"

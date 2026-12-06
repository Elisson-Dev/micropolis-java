# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Utilitário de conversão de strings de cor (``#RRGGBB`` e ``rgba(r,g,b,a)``) em
tuplas RGBA compatíveis com o Pygame.
"""

from __future__ import annotations

import math
from typing import Tuple


RGBA = Tuple[int, int, int, int]


class ColorParser:
    """
    Converte representações textuais de cor provenientes dos arquivos de
    internacionalização (``GuiStrings``, ``CityMessages``) em tuplas
    ``(r, g, b, a)`` para renderização em superfícies Pygame.

    Formatos suportados:
    - Hexadecimal RGB de 6 dígitos: ``#RRGGBB`` (alfa = 255);
    - Funcional RGBA: ``rgba(r,g,b,a)`` com alfa normalizado entre ``0.0`` e ``1.0``.
    """

    @staticmethod
    def parse_color(color_str: str) -> RGBA:
        """Interpreta ``color_str`` e retorna uma tupla ``(r, g, b, a)`` em ``0..255``."""
        s = color_str.strip()
        if s.startswith("#") and len(s) == 7:
            val = int(s[1:], 16)
            return ((val >> 16) & 0xFF, (val >> 8) & 0xFF, val & 0xFF, 255)
        if s.startswith("rgba(") and s.endswith(")"):
            parts = s[5:-1].split(",")
            r = int(parts[0].strip())
            g = int(parts[1].strip())
            b = int(parts[2].strip())
            aa = float(parts[3].strip())
            a = max(0, min(255, math.floor(aa * 256.0)))
            return (r, g, b, a)
        raise ValueError(f"Formato de cor inválido: {color_str!r}")


def parse_color(color_str: str) -> RGBA:
    """Atalho funcional para ``ColorParser.parse_color(color_str)``."""
    return ColorParser.parse_color(color_str)

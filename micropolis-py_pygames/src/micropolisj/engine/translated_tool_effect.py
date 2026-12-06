# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Decorator/Adapter de coordenadas sobre ``ToolEffectIfc`` (``TranslatedToolEffect``).
"""

from __future__ import annotations

from .sound import Sound
from .tool_effect_ifc import ToolEffectIfc
from .tool_result import ToolResult


class TranslatedToolEffect(ToolEffectIfc):
    """
    Implementação do padrão **Decorator / Adapter de coordenadas** sobre
    ``ToolEffectIfc``.

    Envolve um ``ToolEffectIfc`` base e traduz todas as operações espaciais
    (``get_tile``, ``set_tile`` e ``make_sound``) somando um deslocamento fixo
    ``(dx, dy)``, enquanto repassa diretamente operações não espaciais
    (``spend`` e ``tool_result``).

    Esse recurso simplifica drasticamente o código das ferramentas: cada
    algoritmo local (como ``ToolStroke.apply_zone``, ``ToolStroke._fix_single``,
    ``Bulldozer.doze_zone`` ou ``RoadLikeTool._lay_road``) pode assumir que está
    operando sempre em torno de ``(0, 0)``, além de permitir composições em
    cascata — por exemplo, deslocar do centro de uma zona para seu canto
    superior esquerdo via ``TranslatedToolEffect(eff, -1, -1)``.
    """

    def __init__(self, base: ToolEffectIfc, dx: int, dy: int) -> None:
        """
        Cria uma visão transladada de ``base`` cuja origem local ``(0, 0)``
        corresponde à posição ``(dx, dy)`` em ``base``.
        """
        self.base: ToolEffectIfc = base
        self.dx: int = dx
        self.dy: int = dy

    def get_tile(self, x: int, y: int) -> int:
        """Lê o tile na posição transladada ``(x + dx, y + dy)``."""
        return self.base.get_tile(x + self.dx, y + self.dy)

    def make_sound(self, x: int, y: int, sound: Sound) -> None:
        """Agenda um efeito sonoro na posição transladada ``(x + dx, y + dy)``."""
        self.base.make_sound(x + self.dx, y + self.dy, sound)

    def set_tile(self, x: int, y: int, tile_value: int) -> None:
        """Registra ``tile_value`` na posição transladada ``(x + dx, y + dy)``."""
        self.base.set_tile(x + self.dx, y + self.dy, tile_value)

    def spend(self, amount: int) -> None:
        """Repassa o acúmulo de custo diretamente ao efeito base."""
        self.base.spend(amount)

    def tool_result(self, tr: ToolResult) -> None:
        """Repassa o código de resultado diretamente ao efeito base."""
        self.base.tool_result(tr)

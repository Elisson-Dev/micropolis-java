# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ferramenta para edifícios públicos e grandes estruturas únicas (``BuildingTool``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .micropolis_tool import MicropolisTool
from .tile_constants import (
    AIRPORT,
    FIRESTATION,
    NUCLEAR,
    POLICESTATION,
    PORT,
    POWERPLANT,
    STADIUM,
)
from .tool_effect_ifc import ToolEffectIfc
from .tool_stroke import ToolStroke

if TYPE_CHECKING:
    from .micropolis import Micropolis


class BuildingTool(ToolStroke):
    """
    Subclasse de ``ToolStroke`` dedicada à construção de edifícios públicos e
    grandes estruturas únicas (corpo de bombeiros, delegacia, usinas de energia,
    estádio, porto marítimo e aeroporto), instanciada pelo *Factory Method*
    ``MicropolisTool.begin_stroke``.

    Diferentemente das zonas residenciais, comerciais e industriais (que
    permitem "pintar" vários blocos em grade ao arrastar o mouse), um edifício
    especial é posicionado individualmente: por isso ``drag_to(xdest, ydest)``
    move a origem junto com o cursor, fazendo com que o arrasto apenas
    reposicione a pré-visualização da estrutura antes da confirmação.
    """

    def __init__(
        self,
        engine: Micropolis,
        tool: MicropolisTool,
        xpos: int,
        ypos: int,
    ) -> None:
        super().__init__(engine, tool, xpos, ypos)

    def drag_to(self, xdest: int, ydest: int) -> None:
        """
        Reposiciona tanto a origem quanto o destino do traço para
        ``(xdest, ydest)``, garantindo que apenas uma única unidade do edifício
        seja pré-visualizada e construída por operação.
        """
        self.xpos = xdest
        self.ypos = ydest
        self.xdest = xdest
        self.ydest = ydest

    def apply1(self, eff: ToolEffectIfc) -> bool:
        """
        Mapeia a ferramenta selecionada para a constante do tile central do
        edifício correspondente e delega a validação e construção para
        ``ToolStroke.apply_zone``.
        """
        if self.tool is MicropolisTool.FIRE:
            return self.apply_zone(eff, FIRESTATION)
        if self.tool is MicropolisTool.POLICE:
            return self.apply_zone(eff, POLICESTATION)
        if self.tool is MicropolisTool.POWERPLANT:
            return self.apply_zone(eff, POWERPLANT)
        if self.tool is MicropolisTool.STADIUM:
            return self.apply_zone(eff, STADIUM)
        if self.tool is MicropolisTool.SEAPORT:
            return self.apply_zone(eff, PORT)
        if self.tool is MicropolisTool.NUCLEAR:
            return self.apply_zone(eff, NUCLEAR)
        if self.tool is MicropolisTool.AIRPORT:
            return self.apply_zone(eff, AIRPORT)

        raise ValueError(f"Ferramenta inesperada em BuildingTool.apply1: {self.tool}")

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Enumeração das ferramentas de edição e consulta do mapa (``MicropolisTool``).
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from .tool_result import ToolResult

if TYPE_CHECKING:
    from .micropolis import Micropolis
    from .tool_stroke import ToolStroke


class MicropolisTool(Enum):
    """
    Enumera as ferramentas de construção, demolição e consulta que o jogador
    pode aplicar ao mapa da cidade.

    Esta enumeração atua como ponto de entrada do subsistema transacional de
    ferramentas e implementa o padrão **Factory Method** em
    ``begin_stroke(engine, xpos, ypos)``: a partir da constante da ferramenta
    selecionada, fabrica a instância concreta de ``ToolStroke`` adequada
    (``Bulldozer``, ``RoadLikeTool``, ``BuildingTool`` ou o ``ToolStroke``
    padrão para zonas e parques).

    Para aplicações pontuais (clique simples), basta invocar
    ``apply(engine, xpos, ypos)``. Para operações interativas com arrasto e
    pré-visualização na interface gráfica, deve-se iniciar um traço com
    ``begin_stroke(engine, xpos, ypos)``, atualizar o destino com
    ``ToolStroke.drag_to(x, y)``, consultar ``ToolStroke.get_preview()`` e
    confirmar com ``ToolStroke.apply()``.

    .. note::
       ``__new__`` atribui um ordinal único a ``_value_`` para cada constante,
       evitando que ferramentas com mesmo par ``(size, cost)`` (como
       ``RESIDENTIAL``, ``COMMERCIAL`` e ``INDUSTRIAL``) sejam tratadas como
       *aliases* pelo ``Enum`` do Python.
    """

    size: int
    cost: int

    def __new__(cls, size: int, cost: int) -> MicropolisTool:
        obj = object.__new__(cls)
        obj._value_ = len(cls.__members__)
        obj.size = size
        obj.cost = cost
        return obj

    BULLDOZER = (1, 1)
    WIRE = (1, 5)        # custo = 25 para fiação subaquática (sobre água)
    ROADS = (1, 10)      # custo = 50 para ponte (sobre água)
    RAIL = (1, 20)       # custo = 100 para túnel/trilho sobre água
    RESIDENTIAL = (3, 100)
    COMMERCIAL = (3, 100)
    INDUSTRIAL = (3, 100)
    FIRE = (3, 500)
    POLICE = (3, 500)
    STADIUM = (4, 5000)
    PARK = (1, 10)
    SEAPORT = (4, 3000)
    POWERPLANT = (4, 3000)
    NUCLEAR = (4, 5000)
    AIRPORT = (6, 10000)
    QUERY = (1, 0)

    def get_width(self) -> int:
        """Retorna a largura da ferramenta em tiles."""
        return self.size

    def get_height(self) -> int:
        """Retorna a altura da ferramenta em tiles (todas as ferramentas são quadradas)."""
        return self.get_width()

    def get_tool_cost(self) -> int:
        """
        Retorna o custo base exibido na interface gráfica quando a ferramenta é
        selecionada.

        Este valor não reflete necessariamente o custo final cobrado ao aplicar
        a ferramenta, pois taxas adicionais podem ser somadas para limpeza
        automática de terreno (auto-demolição) ou construção sobre/sob a água.
        """
        return self.cost

    def begin_stroke(self, engine: Micropolis, xpos: int, ypos: int) -> ToolStroke:
        """
        *Factory Method* que inicia um traço interativo (``ToolStroke``) para
        esta ferramenta na coordenada inicial ``(xpos, ypos)``.

        Seleciona a subclasse especializada responsável pelas regras de arrasto,
        validação e aplicação:
        - ``Bulldozer`` para demolição de terreno, estruturas e zonas multi-tile;
        - ``RoadLikeTool`` para redes lineares (fios, estradas e ferrovias);
        - ``BuildingTool`` para edifícios únicos que não se repetem ao arrastar;
        - ``ToolStroke`` padrão para zonas (R/C/I) em grade e parques.
        """
        if self is MicropolisTool.BULLDOZER:
            from .bulldozer import Bulldozer

            return Bulldozer(engine, xpos, ypos)

        if self in (MicropolisTool.WIRE, MicropolisTool.ROADS, MicropolisTool.RAIL):
            from .road_like_tool import RoadLikeTool

            return RoadLikeTool(engine, self, xpos, ypos)

        if self in (
            MicropolisTool.FIRE,
            MicropolisTool.POLICE,
            MicropolisTool.STADIUM,
            MicropolisTool.SEAPORT,
            MicropolisTool.POWERPLANT,
            MicropolisTool.NUCLEAR,
            MicropolisTool.AIRPORT,
        ):
            from .building_tool import BuildingTool

            return BuildingTool(engine, self, xpos, ypos)

        from .tool_stroke import ToolStroke

        return ToolStroke(engine, self, xpos, ypos)

    def apply(self, engine: Micropolis, xpos: int, ypos: int) -> ToolResult:
        """
        Atalho de conveniência para aplicar a ferramenta diretamente em um único
        ponto do mapa, sem etapa intermediária de arrasto ou pré-visualização.
        """
        return self.begin_stroke(engine, xpos, ypos).apply()

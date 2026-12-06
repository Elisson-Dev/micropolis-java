"""Ferramentas de construção, demolição e consulta do jogador."""

from __future__ import annotations

from enum import Enum, auto
from typing import TYPE_CHECKING

from micropolisj.engine.tool_result import ToolResult

if TYPE_CHECKING:  # evita import circular
    from micropolisj.engine.micropolis import Micropolis
    from micropolisj.engine.tool_stroke import ToolStroke


# Dimensão (size) e custo base (cost) de cada ferramenta.
_TOOL_SPECS = {
    "BULLDOZER": (1, 1),
    # custo = 25 para fiação subaquática (sobre água)
    "WIRE": (1, 5),
    # custo = 50 para ponte (sobre água)
    "ROADS": (1, 10),
    # custo = 100 para túnel/trilho sobre água
    "RAIL": (1, 20),
    "RESIDENTIAL": (3, 100),
    "COMMERCIAL": (3, 100),
    "INDUSTRIAL": (3, 100),
    "FIRE": (3, 500),
    "POLICE": (3, 500),
    "STADIUM": (4, 5000),
    "PARK": (1, 10),
    "SEAPORT": (4, 3000),
    "POWERPLANT": (4, 3000),
    "NUCLEAR": (4, 5000),
    "AIRPORT": (6, 10000),
    "QUERY": (1, 0),
}


class MicropolisTool(Enum):
    """Enumeração das ferramentas disponíveis.

    Implementa o padrão Factory Method em ``beginStroke``, escolhendo a
    subclasse concreta de ``ToolStroke`` adequada a cada ferramenta.
    """

    BULLDOZER = auto()
    WIRE = auto()
    ROADS = auto()
    RAIL = auto()
    RESIDENTIAL = auto()
    COMMERCIAL = auto()
    INDUSTRIAL = auto()
    FIRE = auto()
    POLICE = auto()
    STADIUM = auto()
    PARK = auto()
    SEAPORT = auto()
    POWERPLANT = auto()
    NUCLEAR = auto()
    AIRPORT = auto()
    QUERY = auto()

    def __init__(self, _value: int) -> None:
        # Dimensão quadrada (em tiles) da pegada básica da ferramenta.
        # Custo base exibido ao jogador (pode variar no apply).
        self.size, self.cost = _TOOL_SPECS[self.name]

    def getWidth(self) -> int:  # noqa: N802
        """Retorna a largura da ferramenta em tiles."""
        return self.size

    def getHeight(self) -> int:  # noqa: N802
        """Retorna a altura da ferramenta em tiles."""
        return self.getWidth()

    def beginStroke(  # noqa: N802
        self, engine: "Micropolis", xpos: int, ypos: int
    ) -> "ToolStroke":
        """Factory Method: cria o traço interativo adequado a esta ferramenta."""
        from micropolisj.engine.building_tool import BuildingTool
        from micropolisj.engine.bulldozer import Bulldozer
        from micropolisj.engine.road_like_tool import RoadLikeTool
        from micropolisj.engine.tool_stroke import ToolStroke

        if self == MicropolisTool.BULLDOZER:
            return Bulldozer(engine, xpos, ypos)

        if self in (MicropolisTool.WIRE, MicropolisTool.ROADS, MicropolisTool.RAIL):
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
            return BuildingTool(engine, self, xpos, ypos)

        return ToolStroke(engine, self, xpos, ypos)

    def apply(self, engine: "Micropolis", xpos: int, ypos: int) -> ToolResult:
        """Atalho para aplicar a ferramenta em um único ponto do mapa."""
        return self.beginStroke(engine, xpos, ypos).apply()

    def getToolCost(self) -> int:  # noqa: N802
        """Retorna o custo base exibido na interface gráfica."""
        return self.cost

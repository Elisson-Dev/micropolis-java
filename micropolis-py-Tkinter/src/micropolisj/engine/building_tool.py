"""Ferramenta de construção de edifícios públicos e grandes estruturas."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.tile_constants import (
    AIRPORT,
    FIRESTATION,
    NUCLEAR,
    POLICESTATION,
    PORT,
    POWERPLANT,
    STADIUM,
)
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_stroke import ToolStroke

if TYPE_CHECKING:  # evita import circular
    from micropolisj.engine.micropolis import Micropolis


class BuildingTool(ToolStroke):
    """Posiciona um único edifício por operação (o arrasto apenas o move)."""

    def __init__(
        self, engine: "Micropolis", tool: MicropolisTool, xpos: int, ypos: int
    ) -> None:
        super().__init__(engine, tool, xpos, ypos)

    def dragTo(self, xdest: int, ydest: int) -> None:  # noqa: N802
        """Reposiciona origem e destino para uma única unidade do edifício."""
        self.xpos = xdest
        self.ypos = ydest
        self.xdest = xdest
        self.ydest = ydest

    def apply1(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Mapeia a ferramenta ao tile central e delega para ``applyZone``."""
        if self.tool == MicropolisTool.FIRE:
            return self.applyZone(eff, FIRESTATION)

        if self.tool == MicropolisTool.POLICE:
            return self.applyZone(eff, POLICESTATION)

        if self.tool == MicropolisTool.POWERPLANT:
            return self.applyZone(eff, POWERPLANT)

        if self.tool == MicropolisTool.STADIUM:
            return self.applyZone(eff, STADIUM)

        if self.tool == MicropolisTool.SEAPORT:
            return self.applyZone(eff, PORT)

        if self.tool == MicropolisTool.NUCLEAR:
            return self.applyZone(eff, NUCLEAR)

        if self.tool == MicropolisTool.AIRPORT:
            return self.applyZone(eff, AIRPORT)

        # não esperado: apenas ferramentas de edifícios chegam aqui
        raise RuntimeError(f"unexpected tool: {self.tool}")

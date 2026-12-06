"""Efeito transacional que isola as alterações antes do commit no mapa."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sound import Sound
from micropolisj.engine.tile_constants import CLEAR
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_preview import ToolPreview
from micropolisj.engine.tool_result import ToolResult

if TYPE_CHECKING:  # evita import circular
    from micropolisj.engine.micropolis import Micropolis


class ToolEffect(ToolEffectIfc):
    """Buffer de escrita com leitura consistente e commit atômico."""

    def __init__(self, city: "Micropolis", xpos: int = 0, ypos: int = 0) -> None:
        self.city = city
        self.preview = ToolPreview()
        self.originX = xpos
        self.originY = ypos

    def getTile(self, dx: int, dy: int) -> int:  # noqa: N802
        c = self.preview.getTile(dx, dy)
        if c != CLEAR:
            return c

        if self.city.testBounds(self.originX + dx, self.originY + dy):
            return self.city.getTile(self.originX + dx, self.originY + dy)

        # Tiles fora dos limites da cidade são assumidos como tile #0 (DIRT).
        return 0

    def makeSound(self, dx: int, dy: int, sound: Sound) -> None:  # noqa: N802
        self.preview.makeSound(dx, dy, sound)

    def setTile(self, dx: int, dy: int, tileValue: int) -> None:  # noqa: N802
        self.preview.setTile(dx, dy, tileValue)

    def spend(self, amount: int) -> None:
        self.preview.spend(amount)

    def toolResult(self, tr: ToolResult) -> None:  # noqa: N802
        self.preview.toolResult = tr

    def apply(self) -> ToolResult:
        """Valida limites e fundos e confirma atomicamente as alterações."""
        if (
            self.originX - self.preview.offsetX < 0
            or self.originX - self.preview.offsetX + self.preview.getWidth()
            > self.city.getWidth()
            or self.originY - self.preview.offsetY < 0
            or self.originY - self.preview.offsetY + self.preview.getHeight()
            > self.city.getHeight()
        ):
            return ToolResult.UH_OH

        if self.city.budget.totalFunds < self.preview.cost:
            return ToolResult.INSUFFICIENT_FUNDS

        anyFound = False
        for y in range(len(self.preview.tiles)):
            for x in range(len(self.preview.tiles[y])):
                c = self.preview.tiles[y][x]
                if c != CLEAR:
                    self.city.setTile(
                        self.originX + x - self.preview.offsetX,
                        self.originY + y - self.preview.offsetY,
                        c & 0xFFFF,
                    )
                    anyFound = True

        for si in self.preview.sounds:
            self.city.makeSound(si.x, si.y, si.sound)

        if anyFound and self.preview.cost != 0:
            self.city.spend(self.preview.cost)
            return ToolResult.SUCCESS

        return self.preview.toolResult

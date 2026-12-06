"""Decorator que desloca as coordenadas de um ``ToolEffectIfc``."""

from __future__ import annotations

from micropolisj.engine.sound import Sound
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_result import ToolResult


class TranslatedToolEffect(ToolEffectIfc):
    """Soma um deslocamento fixo ``(dx, dy)`` às operações espaciais."""

    def __init__(self, base: ToolEffectIfc, dx: int, dy: int) -> None:
        self.base = base
        self.dx = dx
        self.dy = dy

    def getTile(self, x: int, y: int) -> int:  # noqa: N802
        return self.base.getTile(x + self.dx, y + self.dy)

    def makeSound(self, x: int, y: int, sound: Sound) -> None:  # noqa: N802
        self.base.makeSound(x + self.dx, y + self.dy, sound)

    def setTile(self, x: int, y: int, tileValue: int) -> None:  # noqa: N802
        self.base.setTile(x + self.dx, y + self.dy, tileValue)

    def spend(self, amount: int) -> None:
        self.base.spend(amount)

    def toolResult(self, tr: ToolResult) -> None:  # noqa: N802
        self.base.toolResult(tr)

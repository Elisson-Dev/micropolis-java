"""Buffer dinâmico das alterações propostas por uma ferramenta."""

from __future__ import annotations

from typing import List

from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.sound import Sound
from micropolisj.engine.tile_constants import CLEAR
from micropolisj.engine.tool_result import ToolResult


class ToolPreview:
    """Acumula tiles, custo, sons e resultado de uma transação.

    A matriz ``tiles`` cresce sob demanda em qualquer direção, mantendo o
    mapeamento ``tiles[offsetY + dy][offsetX + dx]``. Células intocadas
    permanecem com o sentinela ``CLEAR``.
    """

    class SoundInfo:
        """Associa um efeito sonoro à sua posição relativa."""

        def __init__(self, x: int, y: int, sound: Sound) -> None:
            self.x = x
            self.y = y
            self.sound = sound

    def __init__(self) -> None:
        self.offsetX = 0
        self.offsetY = 0
        self.tiles: List[List[int]] = []
        self.cost = 0
        self.toolResult = ToolResult.NONE
        self.sounds: List["ToolPreview.SoundInfo"] = []

    def getTile(self, dx: int, dy: int) -> int:  # noqa: N802
        if self.inRange(dx, dy):
            return self.tiles[self.offsetY + dy][self.offsetX + dx]
        return CLEAR

    def getBounds(self) -> CityRect:  # noqa: N802
        return CityRect(
            -self.offsetX,
            -self.offsetY,
            self.getWidth(),
            self.getHeight(),
        )

    def getWidth(self) -> int:  # noqa: N802
        return len(self.tiles[0]) if self.tiles else 0

    def getHeight(self) -> int:  # noqa: N802
        return len(self.tiles)

    def inRange(self, dx: int, dy: int) -> bool:  # noqa: N802
        return (
            self.offsetY + dy >= 0
            and self.offsetY + dy < self.getHeight()
            and self.offsetX + dx >= 0
            and self.offsetX + dx < self.getWidth()
        )

    def expandTo(self, dx: int, dy: int) -> None:  # noqa: N802
        """Garante que a matriz comporte ``(dx, dy)``, preenchendo com CLEAR."""
        # Primeiro tile gravado: cria matriz 1x1 centrada em (dx, dy)
        if not self.tiles:
            self.tiles = [[CLEAR]]
            self.offsetX = -dx
            self.offsetY = -dy
            return

        # Expande horizontalmente cada linha já existente conforme necessário
        for i in range(len(self.tiles)):
            A = self.tiles[i]
            if self.offsetX + dx >= len(A):
                # Expansão à direita
                newLen = self.offsetX + dx + 1
                self.tiles[i] = A + [CLEAR] * (newLen - len(A))
            elif self.offsetX + dx < 0:
                # Expansão à esquerda: desloca conteúdo existente para a direita
                addl = -(self.offsetX + dx)
                self.tiles[i] = [CLEAR] * addl + A

        # Atualiza offsetX apenas uma vez após expandir todas as linhas à esquerda
        if self.offsetX + dx < 0:
            self.offsetX += -(self.offsetX + dx)

        # Expande verticalmente (abaixo ou acima) mantendo a largura atualizada
        width = len(self.tiles[0])
        if self.offsetY + dy >= len(self.tiles):
            # Expansão para baixo
            newLen = self.offsetY + dy + 1
            for _ in range(newLen - len(self.tiles)):
                self.tiles.append([CLEAR] * width)
        elif self.offsetY + dy < 0:
            # Expansão para cima: desloca linhas existentes para baixo
            addl = -(self.offsetY + dy)
            self.tiles = [[CLEAR] * width for _ in range(addl)] + self.tiles
            self.offsetY += addl

    def makeSound(self, dx: int, dy: int, sound: Sound) -> None:  # noqa: N802
        self.sounds.append(ToolPreview.SoundInfo(dx, dy, sound))

    def setTile(self, dx: int, dy: int, tileValue: int) -> None:  # noqa: N802
        self.expandTo(dx, dy)
        self.tiles[self.offsetY + dy][self.offsetX + dx] = tileValue & 0xFFFF

    def spend(self, amount: int) -> None:
        self.cost += amount

    def setToolResult(self, tr: ToolResult) -> None:  # noqa: N802
        """Registra o resultado da transação.

        Em Java o campo e o método ``toolResult`` convivem em namespaces
        distintos. Em Python isso não é possível; o campo público continua se
        chamando ``toolResult`` (usado pela GUI) e o *setter* recebeu o nome
        ``setToolResult``.
        """
        self.toolResult = tr

"""Classe base para entidades móveis e animadas do mapa.

As coordenadas ``x`` e ``y`` usam unidades de 1/16 de tile. O ciclo de vida é
controlado por ``frame``: enquanto diferente de zero o sprite está visível;
atribuir ``frame = 0`` sinaliza ao motor que ele deve ser removido.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import (
    BRWH,
    BRWV,
    POWERBASE,
    RAILBASE,
    RIVER,
    RZB,
    TINYEXP,
    TREEBASE,
    TileConstants,
)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class Sprite(ABC):
    """Entidade móvel do mapa; subclasses implementam :meth:`moveImpl`."""

    #: Direção interna de deslocamento (interpretação depende da subclasse).
    dir: int

    def __init__(self, engine: "Micropolis", kind: SpriteKind) -> None:
        self.city = engine
        self.kind = kind

        self.offx = 0
        self.offy = 0
        self.width = 32
        self.height = 32

        self.frame = 0
        self.x = 0
        self.y = 0
        self.lastX = 0
        self.lastY = 0
        self.dir = 0

    def getChar(self, x: int, y: int) -> int:  # noqa: N802 (nome Java)
        """Retorna o tile sob a coordenada de sprite, ou ``-1`` fora do mapa."""
        # Java trunca a divisão em direção a zero.
        xpos = int(x / 16)
        ypos = int(y / 16)
        if self.city.testBounds(xpos, ypos):
            return self.city.getTile(xpos, ypos)
        return -1

    @abstractmethod
    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        """Executa a lógica de movimentação específica da subclasse."""
        raise NotImplementedError

    def move(self) -> None:
        """Registra a posição anterior, executa ``moveImpl`` e notifica o motor."""
        self.lastX = self.x
        self.lastY = self.y
        self.moveImpl()
        self.city.fireSpriteMoved(self)

    def isVisible(self) -> bool:  # noqa: N802 (nome Java)
        """Indica se o sprite está ativo (``frame`` diferente de zero)."""
        return self.frame != 0

    @staticmethod
    def getDir(orgX: int, orgY: int, desX: int, desY: int) -> int:  # noqa: N802
        """Calcula o rumo de 1 a 8 (N, NE, L, SE, S, SO, O, NO) entre dois pontos."""
        # Índices 1..12 mapeiam setores intermediários para as 8 direções.
        Gdtab = [0, 3, 2, 1, 3, 4, 5, 7, 6, 5, 7, 8, 1]
        dispX = desX - orgX
        dispY = desY - orgY

        # Seleciona o índice central (diagonal) do quadrante.
        z = (11 if dispY < 0 else 8) if dispX < 0 else (2 if dispY < 0 else 5)

        dispX = abs(dispX)
        dispY = abs(dispY)

        if dispX * 2 < dispY:
            z += 1
        elif dispY * 2 < dispX:
            z -= 1

        if 1 <= z <= 12:
            return Gdtab[z]
        assert False
        return 0

    @staticmethod
    def getDis(x0: int, y0: int, x1: int, y1: int) -> int:  # noqa: N802
        """Retorna a distância de Manhattan entre dois pontos."""
        return abs(x0 - x1) + abs(y0 - y1)

    def explodeSprite(self) -> None:  # noqa: N802 (nome Java)
        """Encerra o sprite, cria uma explosão e emite o relatório de desastre."""
        self.frame = 0

        self.city.makeExplosionAt(self.x, self.y)
        xpos = int(self.x / 16)
        ypos = int(self.y / 16)

        if self.kind == SpriteKind.AIR:
            self.city.crashLocation = CityLocation(xpos, ypos)
            self.city.sendMessageAt(MicropolisMessage.PLANECRASH_REPORT, xpos, ypos)
        elif self.kind == SpriteKind.SHI:
            self.city.crashLocation = CityLocation(xpos, ypos)
            self.city.sendMessageAt(MicropolisMessage.SHIPWRECK_REPORT, xpos, ypos)
        elif self.kind == SpriteKind.TRA or self.kind == SpriteKind.BUS:
            self.city.crashLocation = CityLocation(xpos, ypos)
            self.city.sendMessageAt(MicropolisMessage.TRAIN_CRASH_REPORT, xpos, ypos)
        elif self.kind == SpriteKind.COP:
            self.city.crashLocation = CityLocation(xpos, ypos)
            self.city.sendMessageAt(MicropolisMessage.COPTER_CRASH_REPORT, xpos, ypos)

        self.city.makeSound(xpos, ypos, Sound.EXPLOSION_HIGH)

    def checkSpriteCollision(self, otherSprite: "Sprite") -> bool:  # noqa: N802
        """Verifica se outro sprite visível está a menos de 30 subunidades."""
        if not self.isVisible():
            return False
        if not otherSprite.isVisible():
            return False
        return self.getDis(self.x, self.y, otherSprite.x, otherSprite.y) < 30

    def destroyTile(self, xpos: int, ypos: int) -> None:  # noqa: N802 (nome Java)
        """Destrói o que estiver no tile, convertendo em escombro ou rio."""
        if not self.city.testBounds(xpos, ypos):
            return

        t = self.city.getTile(xpos, ypos)

        # Terreno natural básico (abaixo de TREEBASE) não é destruído.
        if t >= TREEBASE:
            if TileConstants.isBridge(t):
                self.city.setTile(xpos, ypos, RIVER)
                return
            if not TileConstants.isCombustible(t):
                return
            if TileConstants.isZoneCenter(t):
                self.city.killZone(xpos, ypos, t)
                if t > RZB:
                    self.city.makeExplosion(xpos, ypos)
            if TileConstants.checkWet(t):
                self.city.setTile(xpos, ypos, RIVER)
            else:
                self.city.setTile(xpos, ypos, TINYEXP)

    @staticmethod
    def turnTo(p: int, d: int) -> int:  # noqa: N802 (nome Java)
        """Gira um passo de 45 graus de ``p`` em direção a ``d`` (ambos 1..8)."""
        if p == d:
            return p
        if p < d:
            if d - p < 4:
                p += 1
            else:
                p -= 1
        else:
            if p - d < 4:
                p -= 1
            else:
                p += 1
        if p > 8:
            return 1
        if p < 1:
            return 8
        return p

"""Sprite de explosão animada."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import DIRT, FIRE, TileConstants

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class ExplosionSprite(Sprite):
    """Animação estacionária de explosão que pode espalhar fogo ao redor."""

    def __init__(self, engine: "Micropolis", x: int, y: int) -> None:
        super().__init__(engine, SpriteKind.EXP)
        self.x = x
        self.y = y
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24
        self.frame = 1

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        # Avança um quadro a cada 2 ciclos de animação.
        if self.city.acycle % 2 == 0:
            if self.frame == 1:
                self.city.makeSound(int(self.x / 16), int(self.y / 16), Sound.EXPLOSION_HIGH)
                self.city.sendMessageAt(
                    MicropolisMessage.EXPLOSION_REPORT,
                    int(self.x / 16),
                    int(self.y / 16),
                )
            self.frame += 1

        # Após os 6 quadros, remove o sprite e espalha fogo em "X".
        if self.frame > 6:
            self.frame = 0

            xpos = int(self.x / 16)
            ypos = int(self.y / 16)
            self.startFire(xpos, ypos)
            self.startFire(xpos - 1, ypos - 1)
            self.startFire(xpos + 1, ypos - 1)
            self.startFire(xpos - 1, ypos + 1)
            self.startFire(xpos + 1, ypos + 1)
            return

    def startFire(self, xpos: int, ypos: int) -> None:  # noqa: N802 (nome Java)
        """Tenta iniciar um foco de incêndio no tile indicado."""
        if not self.city.testBounds(xpos, ypos):
            return

        t = self.city.getTile(xpos, ypos)
        if not TileConstants.isCombustible(t) and t != DIRT:
            return
        if TileConstants.isZoneCenter(t):
            return
        # Escolhe aleatoriamente um dos 4 quadros iniciais de fogo.
        self.city.setTile(xpos, ypos, FIRE + self.city.PRNG.nextInt(4))

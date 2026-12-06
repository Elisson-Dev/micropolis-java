"""Sprite do tornado."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class TornadoSprite(Sprite):
    """Tornado que se desloca de forma errática e destrói o que encontra."""

    #: Vetores de deslocamento aleatório por tick (em 1/16 de tile).
    CDx = [2, 3, 2, 0, -2, -3]
    CDy = [-2, 0, 2, 3, 2, 0]

    def __init__(self, engine: "Micropolis", xpos: int, ypos: int) -> None:
        super().__init__(engine, SpriteKind.TOR)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        # offy = -40 alinha a ponta inferior do funil ao ponto de impacto.
        self.offx = -24
        self.offy = -40

        self.frame = 1
        self.count = 200
        self.flag = False

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        z = self.frame

        if z == 2:
            # Alterna ciclicamente os quadros: 1 -> 2 -> 3 -> 2 -> 1.
            if self.flag:
                z = 3
            else:
                z = 1
        else:
            # Guarda se veio do quadro 1 (indo para 3) ou do 3 (voltando para 1).
            self.flag = z == 1
            z = 2

        if self.count > 0:
            self.count -= 1

        self.frame = z

        # Explode qualquer veículo atingido pelo tornado.
        for s in list(self.city.sprites):
            if self.checkSpriteCollision(s) and s.kind in (
                SpriteKind.AIR,
                SpriteKind.COP,
                SpriteKind.SHI,
                SpriteKind.TRA,
            ):
                s.explodeSprite()

        # Sorteia um dos 6 vetores para gerar trajetória errática.
        zz = self.city.PRNG.nextInt(len(self.CDx))
        self.x += self.CDx[zz]
        self.y += self.CDy[zz]

        if not self.city.testBounds(int(self.x / 16), int(self.y / 16)):
            # Saiu dos limites do mapa: encerra o sprite.
            self.frame = 0
            return

        if self.count == 0 and self.city.PRNG.nextInt(501) == 0:
            # Dissipação antecipada após o tempo mínimo de vida.
            self.frame = 0
            return

        # Destrói o tile sob a base do funil.
        self.destroyTile(int(self.x / 16), int(self.y / 16))

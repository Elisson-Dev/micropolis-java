"""Sprite do avião comercial."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class AirplaneSprite(Sprite):
    """Avião que decola do aeroporto e sobrevoa pontos aleatórios do mapa."""

    #: Deslocamento por tick em 1/16 de tile para cada quadro (1..11).
    CDx = [0, 0, 6, 8, 6, 0, -6, -8, -6, 8, 8, 8]
    CDy = [0, -8, -6, 0, 6, 8, 6, 0, -6, 0, 0, 0]

    def __init__(self, engine: "Micropolis", xpos: int, ypos: int) -> None:
        super().__init__(engine, SpriteKind.AIR)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24

        self.destX = self.x
        self.destY = self.y
        if xpos > engine.getWidth() - 20:
            # Sem espaço a leste do aeroporto: inicia voando para oeste.
            self.destX = self.x - 200
            self.frame = 7
        else:
            # Há espaço a leste: inicia a sequência de decolagem.
            self.destX = self.x + 200
            self.frame = 11

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        z = self.frame

        # A cada 5 ciclos avança a decolagem ou corrige suavemente o rumo.
        if self.city.acycle % 5 == 0:
            if z > 8:
                z -= 1
                if z < 9:
                    z = 3
                self.frame = z
            else:
                d = self.getDir(self.x, self.y, self.destX, self.destY)
                z = self.turnTo(z, d)
                self.frame = z

        # Ao chegar perto do destino, sorteia um novo ponto no mapa.
        if self.getDis(self.x, self.y, self.destX, self.destY) < 50:
            self.destX = self.city.PRNG.nextInt(self.city.getWidth()) * 16 + 8
            self.destY = self.city.PRNG.nextInt(self.city.getHeight()) * 16 + 8

        # Verifica colisão aérea com outros aviões ou helicópteros.
        if not self.city.noDisasters:
            explode = False
            for s in list(self.city.sprites):
                if (
                    s is not self
                    and (s.kind == SpriteKind.AIR or s.kind == SpriteKind.COP)
                    and self.checkSpriteCollision(s)
                ):
                    s.explodeSprite()
                    explode = True
            if explode:
                self.explodeSprite()

        self.x += self.CDx[z]
        self.y += self.CDy[z]

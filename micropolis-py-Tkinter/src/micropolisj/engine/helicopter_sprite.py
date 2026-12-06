"""Sprite do helicóptero de monitoramento."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class HelicopterSprite(Sprite):
    """Helicóptero que patrulha a cidade e persegue desastres ativos."""

    #: Deslocamento por tick em 1/16 de tile para as 8 direções.
    CDx = [0, 0, 3, 5, 3, 0, -3, -5, -3]
    CDy = [0, -5, -3, 0, 3, 5, 3, 0, -3]
    #: Intervalo em ticks de ``acycle`` para checar congestionamento.
    SOUND_FREQ = 200

    def __init__(self, engine: "Micropolis", xpos: int, ypos: int) -> None:
        super().__init__(engine, SpriteKind.COP)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 32
        self.height = 32
        self.offx = -16
        self.offy = -16

        self.destX = self.city.PRNG.nextInt(self.city.getWidth()) * 16 + 8
        self.destY = self.city.PRNG.nextInt(self.city.getHeight()) * 16 + 8

        self.origX = self.x
        self.origY = self.y
        self.count = 1500
        self.frame = 5

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        if self.count > 0:
            self.count -= 1

        if self.count == 0:
            # Persegue monstros e tornados ativos; sem desastres, retorna à origem.
            if self.city.hasSprite(SpriteKind.GOD):
                monster = self.city.getSprite(SpriteKind.GOD)
                self.destX = monster.x
                self.destY = monster.y
            elif self.city.hasSprite(SpriteKind.TOR):
                tornado = self.city.getSprite(SpriteKind.TOR)
                self.destX = tornado.x
                self.destY = tornado.y
            else:
                self.destX = self.origX
                self.destY = self.origY

            if self.getDis(self.x, self.y, self.origX, self.origY) < 30:
                # Chegou de volta ao aeroporto: pousa e remove o sprite.
                self.frame = 0
                return

        if self.city.acycle % self.SOUND_FREQ == 0:
            # Reporta tráfego pesado sob a posição atual.
            xpos = int(self.x / 16)
            ypos = int(self.y / 16)

            if (
                self.city.getTrafficDensity(xpos, ypos) > 170
                and self.city.PRNG.nextInt(8) == 0
            ):
                self.city.sendMessageAt(
                    MicropolisMessage.HEAVY_TRAFFIC_REPORT, xpos, ypos
                )
                self.city.makeSound(xpos, ypos, Sound.HEAVYTRAFFIC)

        # A cada 3 ciclos, gira gradualmente em direção ao destino.
        z = self.frame
        if self.city.acycle % 3 == 0:
            d = self.getDir(self.x, self.y, self.destX, self.destY)
            z = self.turnTo(z, d)
            self.frame = z

        self.x += self.CDx[z]
        self.y += self.CDy[z]

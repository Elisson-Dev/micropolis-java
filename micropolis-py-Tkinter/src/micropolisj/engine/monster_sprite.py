"""Sprite do monstro gigante (Godzilla)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sound import Sound
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import RIVER

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class MonsterSprite(Sprite):
    """Monstro que marcha até a maior poluição, retorna e destrói o caminho."""

    #: Deslocamento por tick para cada direção básica (0..3) e giro (4).
    Gx = [2, 2, -2, -2, 0]
    Gy = [-2, 2, 2, -2, 0]

    #: Transições diagonal -> cardeal.
    ND1 = [0, 1, 2, 3]
    ND2 = [1, 2, 3, 0]
    #: Transições cardeal -> diagonal.
    nn1 = [2, 5, 8, 11]
    nn2 = [11, 2, 5, 8]

    def __init__(self, engine: "Micropolis", xpos: int, ypos: int) -> None:
        super().__init__(engine, SpriteKind.GOD)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24

        self.origX = self.x
        self.origY = self.y

        # Escolhe a diagonal inicial apontando para o centro do mapa.
        if xpos > self.city.getWidth() // 2:
            self.frame = 10 if ypos > self.city.getHeight() // 2 else 7
        else:
            self.frame = 1 if ypos > self.city.getHeight() // 2 else 4

        self.count = 1000
        p = self.city.getLocationOfMaxPollution()
        self.destX = p.x * 16 + 8
        self.destY = p.y * 16 + 8
        self.flag = False
        self.step = 1
        self.soundCount = 0

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        if self.frame == 0:
            return

        if self.soundCount > 0:
            self.soundCount -= 1

        d = (self.frame - 1) // 3  # direção básica (0..3 = diagonais; 4 = giro)
        z = (self.frame - 1) % 3  # índice do passo na caminhada

        if d < 4:
            # Caminhando em uma das 4 diagonais.
            assert self.step == -1 or self.step == 1
            # Alterna os quadros da passada (0 -> 1 -> 2 -> 1 -> 0).
            if z == 2:
                self.step = -1
            if z == 0:
                self.step = 1
            z += self.step

            if self.getDis(self.x, self.y, self.destX, self.destY) < 60:
                # Chegou ao destino atual.
                if not self.flag:
                    # Destino era o foco de poluição: inicia o retorno.
                    self.flag = True
                    self.destX = self.origX
                    self.destY = self.origY
                else:
                    # Destino era a origem: remove o sprite.
                    self.frame = 0
                    return

            c = self.getDir(self.x, self.y, self.destX, self.destY)
            c = (c - 1) // 2  # rosa dos ventos (1..8) -> quadrante (0..3)
            assert 0 <= c < 4

            # Se o destino está em outro quadrante, pode iniciar um giro cardeal.
            if c != d and self.city.PRNG.nextInt(11) == 0:
                if self.city.PRNG.nextInt(2) == 0:
                    z = self.ND1[d]
                else:
                    z = self.ND2[d]
                d = 4  # estado de transição/giro (quadros 13..16)

                if self.soundCount == 0:
                    self.city.makeSound(
                        int(self.x / 16), int(self.y / 16), Sound.MONSTER
                    )
                    self.soundCount = 50 + self.city.PRNG.nextInt(101)
        else:
            # Em estado de transição cardeal (quadros 13..16).
            assert 13 <= self.frame <= 16

            z2 = (self.frame - 13) % 4

            if self.city.PRNG.nextInt(4) == 0:
                if self.city.PRNG.nextInt(2) == 0:
                    newFrame = self.nn1[z2]
                else:
                    newFrame = self.nn2[z2]
                d = (newFrame - 1) // 3
                z = (newFrame - 1) % 3

                assert d < 4
            else:
                d = 4

        # Reconstrói o número do quadro (1..16) a partir de d e z.
        self.frame = ((d * 3) + z) + 1

        assert 1 <= self.frame <= 16

        # Aplica o deslocamento correspondente à direção atual.
        self.x += self.Gx[d]
        self.y += self.Gy[d]

        if self.count > 0:
            self.count -= 1

        # Remove o monstro ao sair dos limites do mapa.
        # (a condição legada sobre RIVER é mantida desativada, como no Java)
        c = self.getChar(self.x, self.y)
        if c == -1 or (c == RIVER and self.count != 0 and False):
            self.frame = 0

        # Destrói qualquer veículo atingido pelo monstro.
        for s in list(self.city.sprites):
            if self.checkSpriteCollision(s) and s.kind in (
                SpriteKind.AIR,
                SpriteKind.COP,
                SpriteKind.SHI,
                SpriteKind.TRA,
            ):
                s.explodeSprite()

        # Esmaga o tile sob a posição atual do monstro.
        self.destroyTile(int(self.x / 16), int(self.y / 16))

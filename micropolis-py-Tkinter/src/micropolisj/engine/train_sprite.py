"""Sprite do trem de passageiros."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import (
    LASTRAIL,
    RAILBASE,
    RAILHPOWERV,
    RAILVPOWERH,
)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class TrainSprite(Sprite):
    """Trem que percorre aleatoriamente a malha ferroviária da cidade."""

    #: Deslocamento de 1 tile para consultar o vizinho em cada direção (N, L, S, O).
    Cx = [0, 16, 0, -16]
    Cy = [-16, 0, 16, 0]
    #: Velocidade por tick (4 ticks = 1 tile): 0=N, 1=L, 2=S, 3=O, 4=parado.
    Dx = [0, 4, 0, -4, 0]
    Dy = [-4, 0, 4, 0, 0]
    #: Quadro padrão de exibição para cada direção.
    TrainPic2 = [1, 2, 1, 2, 5]

    #: Deslocamento até o centro do trilho dentro de um tile.
    TRA_GROOVE_X = 8
    TRA_GROOVE_Y = 8

    FRAME_NORTHSOUTH = 1
    FRAME_EASTWEST = 2
    FRAME_NW_SE = 3
    FRAME_SW_NE = 4
    FRAME_UNDERWATER = 5

    DIR_NORTH = 0
    DIR_EAST = 1
    DIR_SOUTH = 2
    DIR_WEST = 3
    DIR_NONE = 4  # parado

    def __init__(self, engine: "Micropolis", xpos: int, ypos: int) -> None:
        super().__init__(engine, SpriteKind.TRA)
        self.x = xpos * 16 + self.TRA_GROOVE_X
        self.y = ypos * 16 + self.TRA_GROOVE_Y
        self.offx = -16
        self.offy = -16
        self.dir = self.DIR_NONE  # parado

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        # Após exibir um quadro diagonal por 1 tick, restaura o quadro alinhado.
        if self.frame == 3 or self.frame == 4:
            self.frame = self.TrainPic2[self.dir]

        # Move 1/4 de tile (4 subunidades) na direção atual.
        self.x += self.Dx[self.dir]
        self.y += self.Dy[self.dir]
        if self.city.acycle % 4 == 0:
            # Realinha ao centro exato da célula.
            self.x = int(self.x / 16) * 16 + self.TRA_GROOVE_X
            self.y = int(self.y / 16) * 16 + self.TRA_GROOVE_Y
            # Testa as 4 direções a partir de um sorteio aleatório.
            d1 = self.city.PRNG.nextInt(4)
            for z in range(d1, d1 + 4):
                d2 = z % 4
                if self.dir != self.DIR_NONE:
                    # Em movimento: evita inverter imediatamente o sentido.
                    if d2 == (self.dir + 2) % 4:
                        continue

                c = self.getChar(self.x + self.Cx[d2], self.y + self.Cy[d2])
                if (
                    (RAILBASE <= c <= LASTRAIL)
                    or c == RAILVPOWERH
                    or c == RAILHPOWERV
                ):
                    if self.dir != d2 and self.dir != self.DIR_NONE:
                        # Curva de 90 graus: escolhe o quadro diagonal correto.
                        if self.dir + d2 == 3:
                            self.frame = self.FRAME_NW_SE
                        else:
                            self.frame = self.FRAME_SW_NE
                    else:
                        self.frame = self.TrainPic2[d2]

                    if c == RAILBASE or c == RAILBASE + 1:
                        # Trilho sobre água (ponte ferroviária).
                        self.frame = self.FRAME_UNDERWATER
                    self.dir = d2
                    return

            if self.dir == self.DIR_NONE:
                # Parado e sem trilho adjacente: remove o trem.
                self.frame = 0
                return
            # Fim de linha: para por um ciclo para inverter na próxima decisão.
            self.dir = self.DIR_NONE

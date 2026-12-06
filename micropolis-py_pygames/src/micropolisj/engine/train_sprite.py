# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do trem de passageiros (``TrainSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sprite import Sprite
from .sprite_kind import SpriteKind
from .tile_constants import LASTRAIL, RAILBASE, RAILHPOWERV, RAILVPOWERH

if TYPE_CHECKING:
    from .micropolis import Micropolis


class TrainSprite(Sprite):
    """
    Implementa o sprite do trem de passageiros (ferrovia urbana).

    O trem surge quando a cidade possui uma quantidade mínima de trilhos e
    percorre aleatoriamente a malha ferroviária disponível, evitando retornar
    imediatamente pelo trilho de origem, exceto em fins de linha.

    **Sistema de coordenadas e ciclo de vida:**
        A posição (``x``, ``y``) utiliza unidades de 1/16 de tile. O trem
        desloca-se 4 subunidades por tick (``Dx``/``Dy``), percorrendo exatamente
        1 tile (16 subunidades) a cada 4 ticks — momento em que
        ``acycle % 4 == 0`` realinha o trem ao centro da célula
        (``TRA_GROOVE_X``, ``TRA_GROOVE_Y``) e escolhe o próximo trilho
        adjacente. Seguindo o padrão Template Method (``Sprite.move()`` ->
        ``move_impl()``), o trem é removido (``frame = 0``) caso fique
        totalmente isolado sem trilhos vizinhos (ou se explodido por colisão com
        monstro ou tornado).

    **Direções e tabelas de deslocamento:**
        Diferentemente dos sprites de 8 rumos, o trem usa 4 direções cardeais
        (``0=N, 1=L, 2=S, 3=O``) mais o estado parado (``DIR_NONE = 4``).
        ``Cx``/``Cy`` medem um salto de 16 subunidades (1 tile) para sondar o
        próximo trilho, ``Dx``/``Dy`` definem a velocidade por tick e
        ``TRAIN_PIC2`` associa cada direção ao seu quadro padrão de exibição.
    """

    # Deslocamento de 1 tile inteiro (16 subunidades) para consultar o tile vizinho em cada direção (N, L, S, O)
    Cx: tuple[int, ...] = (0, 16, 0, -16)
    Cy: tuple[int, ...] = (-16, 0, 16, 0)
    # Velocidade por tick em 1/16 de tile (4 ticks = 1 tile): índices 0=N, 1=L, 2=S, 3=O, 4=parado
    Dx: tuple[int, ...] = (0, 4, 0, -4, 0)
    Dy: tuple[int, ...] = (-4, 0, 4, 0, 0)
    # Quadro de animação padrão para cada direção (N/S -> 1, L/O -> 2, parado/subaquático -> 5)
    TRAIN_PIC2: tuple[int, ...] = (1, 2, 1, 2, 5)

    # Deslocamento até o centro do trilho dentro de um tile (8/16 = metade do tile)
    TRA_GROOVE_X: int = 8
    TRA_GROOVE_Y: int = 8

    # Quadros de animação do trem
    FRAME_NORTHSOUTH: int = 1  # alinhado no eixo Norte-Sul
    FRAME_EASTWEST: int = 2    # alinhado no eixo Leste-Oeste
    FRAME_NW_SE: int = 3       # curva diagonal Noroeste-Sudeste
    FRAME_SW_NE: int = 4       # curva diagonal Sudoeste-Nordeste
    FRAME_UNDERWATER: int = 5  # ponte/túnel ferroviário sobre água

    # Direções cardeais e estado parado
    DIR_NORTH: int = 0
    DIR_EAST: int = 1
    DIR_SOUTH: int = 2
    DIR_WEST: int = 3
    DIR_NONE: int = 4  # parado

    def __init__(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        """
        Cria um trem posicionado no centro do trilho do tile informado,
        inicialmente parado (``dir = DIR_NONE``, ``frame = 0`` herdado de
        ``Sprite`` até o primeiro ciclo de decisão ``acycle % 4 == 0``).

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile inicial.
            ypos: coordenada vertical do tile inicial.
        """
        super().__init__(engine, SpriteKind.TRA)
        # Posiciona no centro do tile em coordenadas de 1/16 de tile
        self.x = xpos * 16 + self.TRA_GROOVE_X
        self.y = ypos * 16 + self.TRA_GROOVE_Y
        self.offx = -16
        self.offy = -16
        self.dir = self.DIR_NONE  # parado

    def move_impl(self) -> None:
        """
        Avança o trem ao longo dos trilhos e, a cada 4 ciclos, decide o próximo
        segmento ferroviário a seguir (gancho chamado por ``Sprite.move()``).
        """
        # Após exibir um quadro diagonal de curva por 1 tick, restaura o quadro alinhado à nova direção
        if self.frame in (self.FRAME_NW_SE, self.FRAME_SW_NE):
            self.frame = self.TRAIN_PIC2[self.dir]

        # Move 1/4 de tile (4 subunidades) na direção atual
        self.x += self.Dx[self.dir]
        self.y += self.Dy[self.dir]

        if self.city.acycle % 4 == 0:
            # Deve estar exatamente no centro da célula; caso contrário, corrige o alinhamento
            self.x = (self.x // 16) * 16 + self.TRA_GROOVE_X
            self.y = (self.y // 16) * 16 + self.TRA_GROOVE_Y

            # Testa as 4 direções cardeais em ordem circular a partir de um sorteio aleatório
            d1 = self.city.prng.randrange(4)
            for z in range(d1, d1 + 4):
                d2 = z % 4
                if self.dir != self.DIR_NONE:
                    # Em movimento: evita inverter imediatamente o sentido
                    if d2 == (self.dir + 2) % 4:
                        continue

                c = self.get_char(self.x + self.Cx[d2], self.y + self.Cy[d2])
                if (RAILBASE <= c <= LASTRAIL) or c in (RAILVPOWERH, RAILHPOWERV):
                    if self.dir != d2 and self.dir != self.DIR_NONE:
                        # Houve curva de 90 graus: seleciona o quadro diagonal correspondente
                        # (dir + d2 == 3 ocorre nos pares N<->O [0+3] e L<->S [1+2])
                        if self.dir + d2 == 3:
                            self.frame = self.FRAME_NW_SE
                        else:
                            self.frame = self.FRAME_SW_NE
                    else:
                        self.frame = self.TRAIN_PIC2[d2]

                    if c in (RAILBASE, RAILBASE + 1):
                        # Trilho sobre água (travessia subaquática/ponte ferroviária)
                        self.frame = self.FRAME_UNDERWATER

                    self.dir = d2
                    return

            if self.dir == self.DIR_NONE:
                # Mesmo parado (permitindo qualquer direção), não há trilho adjacente: remove o trem
                self.frame = 0
                return

            # Fim de linha: para por um ciclo para poder inverter o sentido na próxima decisão
            self.dir = self.DIR_NONE

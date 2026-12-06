# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do monstro gigante Godzilla (``MonsterSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sound import Sound
from .sprite import Sprite
from .sprite_kind import SpriteKind
from .tile_constants import RIVER

if TYPE_CHECKING:
    from .micropolis import Micropolis


class MonsterSprite(Sprite):
    """
    Implementa o sprite do monstro gigante (Godzilla), um dos desastres
    clássicos do Micropolis. O monstro surge na cidade, marcha em direção ao
    ponto de maior poluição, retorna depois ao ponto de origem e destrói tanto
    tiles quanto veículos encontrados pelo caminho.

    **Sistema de coordenadas e ciclo de vida:**
        A posição (``x``, ``y``), o destino (``dest_x``, ``dest_y``) e a origem
        (``orig_x``, ``orig_y``) usam unidades de 1/16 de tile. Seguindo o padrão
        Template Method (``Sprite.move()`` -> ``move_impl()``), o monstro se
        encerra definindo ``frame = 0`` ao retornar à origem ou ao sair dos
        limites do mapa.

    **Quadros e tabelas de direção/transição:**
        O monstro utiliza 16 quadros:
        - ``1..3``: nordeste (``d = 0``, passos ``z = 0, 1, 2``)
        - ``4..6``: sudeste (``d = 1``, passos ``z = 0, 1, 2``)
        - ``7..9``: sudoeste (``d = 2``, passos ``z = 0, 1, 2``)
        - ``10..12``: noroeste (``d = 3``, passos ``z = 0, 1, 2``)
        - ``13..16``: norte, leste, sul, oeste (``d = 4``, poses cardeais de giro)

        As tabelas ``Gx``/``Gy`` definem o deslocamento por direção,
        ``ND1``/``ND2`` mapeiam a entrada nas poses de giro e ``NN1``/``NN2``
        escolhem a nova diagonal ao retomar a marcha.

    **Colisões e destruição:**
        A cada passo, explode qualquer avião (``AIR``), helicóptero (``COP``),
        navio (``SHI``) ou trem (``TRA``) em alcance de colisão e esmaga o tile
        atual com ``destroy_tile()``.
    """

    # Deslocamentos por tick (em 1/16 de tile) indexados por direção básica d:
    #   d=0 (NE: +2,-2), d=1 (SE: +2,+2), d=2 (SO: -2,+2), d=3 (NO: -2,-2), d=4 (girando: parado)
    Gx: tuple[int, ...] = (2, 2, -2, -2, 0)
    Gy: tuple[int, ...] = (-2, 2, 2, -2, 0)

    # Tabelas de transição diagonal -> cardeal (para d = 0..3):
    #   ND1[d] e ND2[d] fornecem os dois índices cardeais z (0=N, 1=L, 2=S, 3=O) adjacentes à diagonal d
    ND1: tuple[int, ...] = (0, 1, 2, 3)
    ND2: tuple[int, ...] = (1, 2, 3, 0)

    # Tabelas de transição cardeal -> diagonal (para z2 = 0..3 -> N, L, S, O):
    #   NN1[z2] e NN2[z2] escolhem o quadro central (2=NE, 5=SE, 8=SO, 11=NO) de uma das diagonais vizinhas
    NN1: tuple[int, ...] = (2, 5, 8, 11)
    NN2: tuple[int, ...] = (11, 2, 5, 8)

    def __init__(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        """
        Cria o monstro no centro do tile indicado, orienta-o para o interior do
        mapa e define como primeiro destino o local de maior poluição da cidade.

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile de origem.
            ypos: coordenada vertical do tile de origem.
        """
        super().__init__(engine, SpriteKind.GOD)
        # Converte coordenada de tile para o centro da célula em 1/16 de tile
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24

        self.orig_x: int = self.x
        self.orig_y: int = self.y

        # Escolhe a direção diagonal inicial apontando para o centro do mapa conforme o quadrante de origem
        if xpos > self.city.get_width() // 2:
            self.frame = 10 if ypos > self.city.get_height() // 2 else 7
        else:
            self.frame = 1 if ypos > self.city.get_height() // 2 else 4

        self.count: int = 1000
        self.sound_count: int = 0
        p = self.city.get_location_of_max_pollution()
        self.dest_x: int = p.x * 16 + 8
        self.dest_y: int = p.y * 16 + 8
        self.flag: bool = False  # True quando já está retornando para a origem
        self.step: int = 1  # sentido pendular dos passos (+1 ou -1)

    def move_impl(self) -> None:
        """
        Executa um passo da marcha, animação, mudança de direção, colisões e
        destruição de tiles do monstro (gancho chamado por ``Sprite.move()``).
        """
        if self.frame == 0:
            return

        if self.sound_count > 0:
            self.sound_count -= 1

        d = (self.frame - 1) // 3  # direção básica (0..3 = diagonais; 4 = giro cardeal)
        z = (self.frame - 1) % 3   # índice do passo na caminhada (válido quando d < 4)

        if d < 4:  # caminhando em uma das 4 diagonais (pode iniciar giro para N, S, L ou O)
            assert self.step in (-1, 1)
            # Alterna os quadros da passada em vai-e-vem (0 -> 1 -> 2 -> 1 -> 0)
            if z == 2:
                self.step = -1
            if z == 0:
                self.step = 1
            z += self.step

            if self.get_dis(self.x, self.y, self.dest_x, self.dest_y) < 60:
                # Chegou ao destino atual
                if not self.flag:
                    # O destino era o centro de poluição; inicia a marcha de retorno para a origem
                    self.flag = True
                    self.dest_x = self.orig_x
                    self.dest_y = self.orig_y
                else:
                    # O destino era a origem (orig_x, orig_y); encerra e remove o sprite
                    self.frame = 0
                    return

            c = self.get_dir(self.x, self.y, self.dest_x, self.dest_y)
            c = (c - 1) // 2  # converte a rosa dos ventos (1..8) em um dos 4 quadrantes (0..3)
            assert 0 <= c < 4

            # Se o destino estiver em outro quadrante, sorteia a entrada em um quadro cardeal de giro
            if c != d and self.city.prng.randrange(11) == 0:
                # Escolhe aleatoriamente para qual direção cardeal adjacente girar
                if self.city.prng.randrange(2) == 0:
                    z = self.ND1[d]
                else:
                    z = self.ND2[d]
                d = 4  # estado de transição/giro (quadros 13..16)

                if self.sound_count == 0:
                    self.city.make_sound(self.x // 16, self.y // 16, Sound.MONSTER)
                    self.sound_count = 50 + self.city.prng.randrange(101)
        else:
            # Em estado de transição cardeal (quadros 13..16): aguarda chance de retomar marcha diagonal
            assert 13 <= self.frame <= 16

            z2 = (self.frame - 13) % 4

            if self.city.prng.randrange(4) == 0:
                if self.city.prng.randrange(2) == 0:
                    new_frame = self.NN1[z2]
                else:
                    new_frame = self.NN2[z2]
                d = (new_frame - 1) // 3
                z = (new_frame - 1) % 3
                assert d < 4
            else:
                d = 4

        # Reconstrói o número do quadro (1..16) a partir de d e z
        self.frame = ((d * 3) + z) + 1
        assert 1 <= self.frame <= 16

        # Aplica o deslocamento correspondente à direção atual (parado quando d == 4)
        self.x += self.Gx[d]
        self.y += self.Gy[d]

        if self.count > 0:
            self.count -= 1

        # Remove o monstro caso saia dos limites do mapa (condição legada sobre rio mantida desativada)
        c = self.get_char(self.x, self.y)
        if c == -1 or (c == RIVER and self.count != 0 and False):
            self.frame = 0  # encerra o monstro

        # Destrói qualquer veículo (avião, helicóptero, navio ou trem) atingido pelo monstro
        for s in self.city.all_sprites():
            if self.check_sprite_collision(s) and s.kind in (
                SpriteKind.AIR,
                SpriteKind.COP,
                SpriteKind.SHI,
                SpriteKind.TRA,
            ):
                s.explode_sprite()

        # Esmaga o tile do mapa sob a posição atual do monstro
        self.destroy_tile(self.x // 16, self.y // 16)

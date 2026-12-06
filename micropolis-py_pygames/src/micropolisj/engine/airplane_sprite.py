# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do avião comercial (``AirplaneSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sprite import Sprite
from .sprite_kind import SpriteKind

if TYPE_CHECKING:
    from .micropolis import Micropolis


class AirplaneSprite(Sprite):
    """
    Implementa o sprite do avião comercial.

    O avião surge quando a cidade possui um aeroporto ativo: primeiro realiza a
    animação de decolagem, depois sobrevoa pontos aleatórios do mapa e pode
    colidir no ar com outros aviões ou helicópteros (quando desastres estão
    habilitados).

    **Sistema de coordenadas e ciclo de vida:**
        A posição (``x``, ``y``) e o destino (``dest_x``, ``dest_y``) usam
        unidades de 1/16 de tile. Em caso de colisão aérea, ``explode_sprite()``
        define ``frame = 0``, removendo o avião da simulação e criando uma
        explosão no local.

    **Quadros e tabela de velocidades:**
        Os quadros ``1..8`` representam as 8 direções da rosa dos ventos
        (N, NE, L, SE, S, SO, O, NO) e os quadros ``9..11`` representam a
        sequência de decolagem rumo ao Leste. As tuplas ``CDx`` e ``CDy``
        definem o passo por tick em 1/16 de tile para cada quadro.
    """

    # Tabela de velocidade por quadro (em 1/16 de tile por tick):
    #   Índice 0: não utilizado
    #   Índices 1..8: voo normal nas 8 direções (1=N, 2=NE, 3=L, 4=SE, 5=S, 6=SO, 7=O, 8=NO)
    #                 (8 unidades nos eixos cardeais e 6x6 nas diagonais para manter velocidade uniforme)
    #   Índices 9..11: animação de decolagem avançando para Leste (+8 em X, 0 em Y)
    CDx: tuple[int, ...] = (0, 0, 6, 8, 6, 0, -6, -8, -6, 8, 8, 8)
    CDy: tuple[int, ...] = (0, -8, -6, 0, 6, 8, 6, 0, -6, 0, 0, 0)

    def __init__(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        """
        Cria um novo avião posicionado no centro do tile informado (geralmente
        um aeroporto) e define sua direção inicial de decolagem.

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile de origem.
            ypos: coordenada vertical do tile de origem.
        """
        super().__init__(engine, SpriteKind.AIR)
        # Posiciona no centro do tile (16 subunidades por tile + 8 de deslocamento central)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24

        self.dest_y: int = self.y
        if xpos > engine.get_width() - 20:
            # Não há espaço suficiente a leste do aeroporto para decolar; inicia voando para oeste
            self.dest_x: int = self.x - 200
            self.frame = 7
        else:
            # Espaço livre a leste: inicia a sequência de decolagem nos quadros 11 -> 10 -> 9 -> 3
            self.dest_x = self.x + 200
            self.frame = 11

    def move_impl(self) -> None:
        """
        Atualiza a orientação, o destino, as colisões aéreas e a posição do
        avião a cada tick da simulação (gancho chamado por ``Sprite.move()``).
        """
        z = self.frame

        # A cada 5 ciclos de animação, avança a decolagem ou corrige suavemente o rumo
        if self.city.acycle % 5 == 0:
            if z > 8:  # o avião ainda está decolando (quadros 11, 10, 9)
                z -= 1
                if z < 9:
                    z = 3  # concluiu a decolagem: assume voo nivelado para Leste
                self.frame = z
            else:  # segue gradualmente em direção ao destino atual
                d = self.get_dir(self.x, self.y, self.dest_x, self.dest_y)
                z = self.turn_to(z, d)
                self.frame = z

        # Ao chegar próximo ao destino (distância de Manhattan < 50), sorteia novo ponto no mapa
        if self.get_dis(self.x, self.y, self.dest_x, self.dest_y) < 50:
            self.dest_x = self.city.prng.randrange(self.city.get_width()) * 16 + 8
            self.dest_y = self.city.prng.randrange(self.city.get_height()) * 16 + 8

        # Se desastres estiverem ativados, verifica colisão com outros aviões ou helicópteros
        if not self.city.no_disasters:
            explode = False
            for s in self.city.all_sprites():
                if (
                    s is not self
                    and s.kind in (SpriteKind.AIR, SpriteKind.COP)
                    and self.check_sprite_collision(s)
                ):
                    s.explode_sprite()
                    explode = True
            if explode:
                self.explode_sprite()

        # Aplica o deslocamento correspondente ao quadro/direção atual
        self.x += self.CDx[z]
        self.y += self.CDy[z]

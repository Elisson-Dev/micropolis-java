# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do tornado (``TornadoSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sprite import Sprite
from .sprite_kind import SpriteKind

if TYPE_CHECKING:
    from .micropolis import Micropolis


class TornadoSprite(Sprite):
    """
    Implementa o sprite do tornado, um dos desastres naturais do Micropolis.

    O tornado se desloca de forma errática pelo mapa, destruindo construções sob
    sua base e explodindo quaisquer veículos alcançados pelo funil.

    **Sistema de coordenadas e ciclo de vida:**
        A posição (``x``, ``y``) usa unidades de 1/16 de tile e representa a
        ponta inferior do funil (por isso ``offy`` é ``-40``, deslocando o
        desenho para cima do ponto de impacto). Seguindo o padrão Template
        Method (``Sprite.move()`` -> ``move_impl()``), o tornado é removido
        (``frame = 0``) ao sair dos limites do mapa ou ao se dissipar
        aleatoriamente depois de esgotada sua duração mínima (``count``).

    **Tabela de deslocamento, colisões e destruição:**
        A cada tick, sorteia um dos 6 vetores de ``CDx``/``CDy``, explode
        aviões, helicópteros, navios e trens detectados por
        ``check_sprite_collision()`` e destrói o tile atual via
        ``destroy_tile()``.
    """

    # Tabela de 6 vetores de deslocamento aleatório por tick (em 1/16 de tile):
    #   0=(+2,-2) NE, 1=(+3,0) L, 2=(+2,+2) SE, 3=(0,+3) S, 4=(-2,+2) SO, 5=(-3,0) O.
    #   A ausência de vetores para Norte/Noroeste cria um leve deslocamento médio rumo ao Sul/Sudeste.
    CDx: tuple[int, ...] = (2, 3, 2, 0, -2, -3)
    CDy: tuple[int, ...] = (-2, 0, 2, 3, 2, 0)

    def __init__(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        """
        Cria um tornado centrado no tile informado, com duração mínima de 200 ticks.

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile inicial.
            ypos: coordenada vertical do tile inicial.
        """
        super().__init__(engine, SpriteKind.TOR)
        # Posiciona no centro do tile em coordenadas de 1/16 de tile
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        # offy = -40 alinha a ponta inferior do funil ao ponto (x, y) onde ocorre a destruição
        self.offx = -24
        self.offy = -40

        self.frame = 1
        self.flag: bool = False  # sentido da animação pendular (1 -> 2 -> 3 -> 2 -> 1)
        self.count: int = 200    # duração mínima garantida em ticks antes de permitir dissipação

    def move_impl(self) -> None:
        """
        Atualiza a animação giratória do tornado, explode veículos em colisão,
        desloca o funil aleatoriamente, verifica encerramento e destrói o tile
        atual (gancho chamado por ``Sprite.move()``).
        """
        z = self.frame

        if z == 2:
            # Alterna ciclicamente os quadros da animação: 1 -> 2 -> 3 -> 2 -> 1
            z = 3 if self.flag else 1
        else:
            # Guarda se veio do quadro 1 (avançando para 3) ou do quadro 3 (voltando para 1)
            self.flag = z == 1
            z = 2

        if self.count > 0:
            self.count -= 1

        self.frame = z

        # Explode qualquer avião, helicóptero, navio ou trem atingido pelo tornado
        for s in self.city.all_sprites():
            if self.check_sprite_collision(s) and s.kind in (
                SpriteKind.AIR,
                SpriteKind.COP,
                SpriteKind.SHI,
                SpriteKind.TRA,
            ):
                s.explode_sprite()

        # Sorteia um dos 6 vetores de movimento para gerar trajetória errática
        zz = self.city.prng.randrange(len(self.CDx))
        self.x += self.CDx[zz]
        self.y += self.CDy[zz]

        xpos = self.x // 16
        ypos = self.y // 16
        if not self.city.test_bounds(xpos, ypos):
            # Saiu dos limites do mapa: encerra e remove o sprite
            self.frame = 0
            return

        if self.count == 0 and self.city.prng.randrange(501) == 0:
            # Dissipação antecipada após cumprir o tempo mínimo de vida
            self.frame = 0
            return

        # Destrói o tile sob a base do funil
        self.destroy_tile(xpos, ypos)

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite de explosão animada (``ExplosionSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .micropolis_message import MicropolisMessage
from .sound import Sound
from .sprite import Sprite
from .sprite_kind import SpriteKind
from .tile_constants import DIRT, FIRE, is_combustible, is_zone_center

if TYPE_CHECKING:
    from .micropolis import Micropolis


class ExplosionSprite(Sprite):
    """
    Implementa o sprite de explosão animada.

    Uma explosão ocorre quando determinados sprites colidem (aviões,
    helicópteros, navios ou trens atingidos por desastres) ou quando uma zona da
    cidade é demolida por incêndio ou destruição.

    **Sistema de coordenadas:**
        Diferentemente de outros sprites cujos construtores recebem coordenadas de
        tile, ``ExplosionSprite`` recebe ``(x, y)`` diretamente em unidades de
        1/16 de tile, convertendo para índices de tile via ``x // 16`` e
        ``y // 16`` ao emitir sons, mensagens e focos de incêndio.

    **Ciclo de vida e Template Method:**
        A cada chamada de ``Sprite.move()``, o gancho ``move_impl()`` avança a
        animação estacionária pelos quadros ``1..6``. Ao ultrapassar o quadro
        ``6``, define ``frame = 0`` (removendo o sprite) e espalha fogo no tile
        central e nas quatro diagonais adjacentes por meio de ``start_fire()``.
    """

    def __init__(self, engine: Micropolis, x: int, y: int) -> None:
        """
        Cria um sprite de explosão centralizado na coordenada especificada.

        Args:
            engine: instância do motor da cidade.
            x: coordenada horizontal em unidades de 1/16 de tile.
            y: coordenada vertical em unidades de 1/16 de tile.
        """
        super().__init__(engine, SpriteKind.EXP)
        self.x = x
        self.y = y
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24
        self.frame = 1

    def move_impl(self) -> None:
        """
        Avança a animação da explosão sem deslocar o sprite (gancho chamado por
        ``Sprite.move()``). No primeiro quadro dispara som e relatório; ao
        concluir os 6 quadros, encerra o sprite (``frame = 0``) e inicia focos
        de incêndio ao redor em padrão de "X".
        """
        # Avança um quadro a cada 2 ciclos de animação para controlar a duração visual
        if self.city.acycle % 2 == 0:
            if self.frame == 1:
                xpos = self.x // 16
                ypos = self.y // 16
                self.city.make_sound(xpos, ypos, Sound.EXPLOSION_HIGH)
                self.city.send_message_at(
                    MicropolisMessage.EXPLOSION_REPORT, xpos, ypos
                )
            self.frame += 1

        # Após exibir os 6 quadros, remove o sprite e espalha fogo em padrão de "X"
        if self.frame > 6:
            self.frame = 0

            xpos = self.x // 16
            ypos = self.y // 16
            self.start_fire(xpos, ypos)
            self.start_fire(xpos - 1, ypos - 1)
            self.start_fire(xpos + 1, ypos - 1)
            self.start_fire(xpos - 1, ypos + 1)
            self.start_fire(xpos + 1, ypos + 1)
            return

    def start_fire(self, xpos: int, ypos: int) -> None:
        """
        Tenta iniciar um foco de incêndio no tile de mapa indicado.

        Só incendeia tiles dentro dos limites que sejam combustíveis ou terra
        limpa (``DIRT``), preservando centros de zona para não corromper sua
        estrutura.

        Args:
            xpos: coordenada horizontal do tile no mapa.
            ypos: coordenada vertical do tile no mapa.
        """
        if not self.city.test_bounds(xpos, ypos):
            return

        t = self.city.get_tile(xpos, ypos)
        if not is_combustible(t) and t != DIRT:
            return
        if is_zone_center(t):
            return
        # Escolhe aleatoriamente um dos 4 quadros iniciais de animação do fogo
        self.city.set_tile(xpos, ypos, FIRE + self.city.prng.randrange(4))

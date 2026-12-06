# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do helicóptero de monitoramento (``HelicopterSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .micropolis_message import MicropolisMessage
from .sound import Sound
from .sprite import Sprite
from .sprite_kind import SpriteKind

if TYPE_CHECKING:
    from .micropolis import Micropolis


class HelicopterSprite(Sprite):
    """
    Implementa o sprite do helicóptero de monitoramento.

    O helicóptero surge quando a cidade possui um aeroporto ativo. Ele sobrevoa
    a cidade reportando áreas com tráfego pesado e, ao esgotar seu tempo de
    patrulha (``count``), persegue monstros ou tornados ativos (ficando sujeito
    a colisões com eles ou com aviões) ou retorna ao aeroporto de origem para
    pousar.

    **Sistema de coordenadas e ciclo de vida:**
        Todas as posições (``x``, ``y``, ``dest_x``, ``dest_y``, ``orig_x``,
        ``orig_y``) estão em unidades de 1/16 de tile. Seguindo o padrão
        Template Method (``Sprite.move()`` -> ``move_impl()``), o helicóptero
        encerra seu ciclo definindo ``frame = 0`` ao pousar de volta no
        aeroporto (ou quando explodido por colisão com outro sprite).

    **Tabela de velocidades:**
        ``CDx`` e ``CDy`` mapeiam as 8 direções (quadros ``1..8``) para
        deslocamentos de 5 unidades nos eixos cardeais e 3x3 nas diagonais,
        tornando o helicóptero mais lento e manobrável do que o avião.
    """

    # Tabela de velocidade por direção (em 1/16 de tile por tick):
    #   Índice 0: não utilizado
    #   Índices 1..8: 1=N, 2=NE, 3=L, 4=SE, 5=S, 6=SO, 7=O, 8=NO
    CDx: tuple[int, ...] = (0, 0, 3, 5, 3, 0, -3, -5, -3)
    CDy: tuple[int, ...] = (0, -5, -3, 0, 3, 5, 3, 0, -3)

    # Intervalo em ticks de acycle para verificação de congestionamento sob o helicóptero
    SOUND_FREQ: int = 200

    def __init__(self, engine: Micropolis, xpos: int, ypos: int) -> None:
        """
        Cria um helicóptero no centro do tile de origem (aeroporto), sorteia um
        destino inicial e inicia a patrulha voltado para o Sul (``frame = 5``).

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile de origem.
            ypos: coordenada vertical do tile de origem.
        """
        super().__init__(engine, SpriteKind.COP)
        # Converte coordenada de tile para o centro da célula em 1/16 de tile
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 32
        self.height = 32
        self.offx = -16
        self.offy = -16

        self.dest_x: int = self.city.prng.randrange(self.city.get_width()) * 16 + 8
        self.dest_y: int = self.city.prng.randrange(self.city.get_height()) * 16 + 8

        self.orig_x: int = self.x
        self.orig_y: int = self.y
        self.count: int = 1500
        self.frame = 5

    def move_impl(self) -> None:
        """
        Atualiza o estado da patrulha, reporta tráfego intenso e move o
        helicóptero em direção ao seu alvo (gancho chamado por ``Sprite.move()``).
        """
        if self.count > 0:
            self.count -= 1

        if self.count == 0:
            # Atrai o helicóptero para monstros e tornados ativos para aumentar a chance de explosão dramática
            monster = self.city.get_sprite(SpriteKind.GOD)
            if monster is not None:
                self.dest_x = monster.x
                self.dest_y = monster.y
            else:
                tornado = self.city.get_sprite(SpriteKind.TOR)
                if tornado is not None:
                    self.dest_x = tornado.x
                    self.dest_y = tornado.y
                else:
                    # Sem desastres ativos: retorna ao aeroporto de origem
                    self.dest_x = self.orig_x
                    self.dest_y = self.orig_y

            if self.get_dis(self.x, self.y, self.orig_x, self.orig_y) < 30:
                # Chegou de volta ao aeroporto: pousa e remove o sprite da simulação
                self.frame = 0
                return

        if self.city.acycle % self.SOUND_FREQ == 0:
            # Envia relatório e efeito sonoro se estiver sobrevoando uma área com tráfego pesado
            xpos = self.x // 16
            ypos = self.y // 16

            if (
                self.city.get_traffic_density(xpos, ypos) > 170
                and self.city.prng.randrange(8) == 0
            ):
                self.city.send_message_at(
                    MicropolisMessage.HEAVY_TRAFFIC_REPORT, xpos, ypos
                )
                self.city.make_sound(xpos, ypos, Sound.HEAVYTRAFFIC)

        # A cada 3 ciclos, gira gradualmente em 45 graus na direção do destino
        z = self.frame
        if self.city.acycle % 3 == 0:
            d = self.get_dir(self.x, self.y, self.dest_x, self.dest_y)
            z = self.turn_to(z, d)
            self.frame = z

        # Desloca o helicóptero conforme o quadro/rumo atual
        self.x += self.CDx[z]
        self.y += self.CDy[z]

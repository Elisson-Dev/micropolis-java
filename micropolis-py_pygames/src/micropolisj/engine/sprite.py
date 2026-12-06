# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Classe base abstrata ``Sprite`` para todas as entidades móveis e animadas da
simulação (trem, helicóptero, avião, navio, monstro, tornado e explosão).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .city_location import CityLocation
from .micropolis_message import MicropolisMessage
from .sound import Sound
from .sprite_kind import SpriteKind
from .tile_constants import (
    RIVER,
    RZB,
    TINYEXP,
    TREEBASE,
    check_wet,
    is_bridge,
    is_combustible,
    is_zone_center,
)

if TYPE_CHECKING:
    from .micropolis import Micropolis


class Sprite(ABC):
    """
    Classe base abstrata que representa uma entidade móvel ou animada no mapa da
    cidade, como um tornado, um trem, um navio ou um avião. Pode existir qualquer
    quantidade de sprites simultâneos na cidade, e cada um tem a oportunidade de
    agir a cada tick da simulação.

    **Sistema de coordenadas (1/16 de tile):**
        As posições ``x`` e ``y`` são armazenadas em subunidades equivalentes a
        1/16 do tamanho de um tile do mapa (ou seja, cada tile ocupa um quadrado
        de 16x16 unidades, correspondendo a 16x16 pixels na escala padrão). Para
        converter uma coordenada de sprite em coordenada de tile, usa-se divisão
        piso por 16 (``x // 16``, ``y // 16``, equivalente ao deslocamento de
        bits ``>> 4`` do Micropolis original em C); o centro de um tile
        ``(xpos, ypos)`` situa-se em ``(xpos * 16 + 8, ypos * 16 + 8)``.

    **Ciclo de vida:**
        O atributo ``frame`` indica o quadro de animação atual
        (``1..kind.num_frames`` enquanto o sprite está ativo). Atribuir
        ``frame = 0`` torna ``is_visible()`` falso e sinaliza ao motor
        (``Micropolis.move_objects()``) que o sprite deve ser removido da
        simulação.

    **Padrão Template Method:**
        O método ``move()`` define o esqueleto da atualização por tick — salva a
        posição anterior (``last_x``, ``last_y``), invoca o gancho abstrato
        ``move_impl()`` implementado por cada subclasse e notifica os ouvintes da
        interface gráfica via ``Micropolis.fire_sprite_moved(self)``.

    **Direções, colisões e destruição:**
        Esta classe também fornece utilitários compartilhados para cálculo de
        rumo em 8 direções (``get_dir`` com a tabela ``_GDTAB``), rotação gradual
        (``turn_to``), distância de Manhattan (``get_dis``), detecção de colisões
        entre sprites (``check_sprite_collision``), explosões
        (``explode_sprite``) e destruição de tiles do mapa (``destroy_tile``).
    """

    # Tabela de mapeamento de setor (índices 1..12; índice 0 não utilizado) para direção (1..8):
    #   Quadrante NE (base z=2):  z=1 -> 3 (L),  z=2 -> 2 (NE), z=3 -> 1 (N)
    #   Quadrante SE (base z=5):  z=4 -> 3 (L),  z=5 -> 4 (SE), z=6 -> 5 (S)
    #   Quadrante SO (base z=8):  z=7 -> 7 (O),  z=8 -> 6 (SO), z=9 -> 5 (S)
    #   Quadrante NO (base z=11): z=10 -> 7 (O), z=11 -> 8 (NO), z=12 -> 1 (N)
    _GDTAB: tuple[int, ...] = (0, 3, 2, 1, 3, 4, 5, 7, 6, 5, 7, 8, 1)

    def __init__(self, engine: Micropolis, kind: SpriteKind) -> None:
        """
        Inicializa a parte comum de um sprite associando-o à cidade e ao seu tipo.

        Args:
            engine: instância do motor ``Micropolis``.
            kind: tipo do sprite sendo criado.
        """
        self.city: Micropolis = engine
        self.kind: SpriteKind = kind

        # Deslocamento (em subunidades/pixels) do ponto de desenho em relação a (x, y)
        self.offx: int = 0
        self.offy: int = 0
        # Dimensões visuais do sprite em unidades de 1/16 de tile (padrão: 32 = 2 tiles)
        self.width: int = 32
        self.height: int = 32

        # Quadro atual de animação (1..kind.num_frames); 0 marca o sprite para remoção
        self.frame: int = 0
        # Posição atual em unidades de 1/16 de tile
        self.x: int = 0
        self.y: int = 0

        # Posição anterior ao último movimento, usada para redesenho incremental
        self.last_x: int = 0
        self.last_y: int = 0

        # Direção interna de deslocamento, interpretada conforme cada subclasse
        self.dir: int = 0

    def get_char(self, x: int, y: int) -> int:
        """
        Consulta o código puro do tile do mapa localizado sob a coordenada de
        sprite informada (em unidades de 1/16 de tile).

        Usa divisão piso (``// 16``), garantindo que coordenadas negativas
        (ex.: ``-8`` ao sondar além da borda oeste/norte) resultem em índice
        negativo e falhem em ``test_bounds()``, em vez de serem truncadas para 0.

        Args:
            x: coordenada horizontal em 1/16 de tile.
            y: coordenada vertical em 1/16 de tile.

        Returns:
            ID puro do tile (já mascarado com ``LOMASK``) ou ``-1`` se fora do mapa.
        """
        xpos = x // 16
        ypos = y // 16
        if self.city.test_bounds(xpos, ypos):
            return self.city.get_tile(xpos, ypos)
        return -1

    @abstractmethod
    def move_impl(self) -> None:
        """
        Gancho do padrão Template Method sobrescrito por cada subclasse.

        Executa a lógica específica de movimentação, animação, colisão e interação
        com o terreno deste sprite. Definir ``self.frame = 0`` faz com que o
        sprite seja removido ao término do ciclo em ``Micropolis.move_objects()``.
        """

    def move(self) -> None:
        """
        Executa um passo de movimentação e animação deste sprite seguindo o padrão
        Template Method: registra a posição anterior, delega o comportamento a
        ``move_impl()`` e notifica os observadores sobre o deslocamento.
        """
        self.last_x = self.x
        self.last_y = self.y
        self.move_impl()
        self.city.fire_sprite_moved(self)

    def is_visible(self) -> bool:
        """
        Informa se este sprite ainda está visível e ativo na simulação.

        Returns:
            ``True`` se ``frame`` for diferente de zero; ``False`` caso contrário.
        """
        return self.frame != 0

    @classmethod
    def get_dir(cls, org_x: int, org_y: int, des_x: int, des_y: int) -> int:
        """
        Calcula a direção discreta (em 8 pontos da rosa dos ventos) de um ponto
        de origem até um ponto de destino, sem usar trigonometria nem ponto flutuante.

        Convenção de retorno:
        - ``1`` = Norte, ``2`` = Nordeste, ``3`` = Leste, ``4`` = Sudeste,
        - ``5`` = Sul, ``6`` = Sudoeste, ``7`` = Oeste, ``8`` = Noroeste.

        Args:
            org_x: coordenada X de origem.
            org_y: coordenada Y de origem.
            des_x: coordenada X de destino.
            des_y: coordenada Y de destino.

        Returns:
            Inteiro entre 1 e 8 representando o rumo até o destino.
        """
        disp_x = des_x - org_x
        disp_y = des_y - org_y

        # Seleciona o índice central (diagonal) do quadrante conforme os sinais de disp_x e disp_y
        if disp_x < 0:
            z = 11 if disp_y < 0 else 8
        else:
            z = 2 if disp_y < 0 else 5

        disp_x = abs(disp_x)
        disp_y = abs(disp_y)

        # Refina o quadrante: se um eixo for menos da metade do outro, desloca para o rumo cardeal vizinho
        if disp_x * 2 < disp_y:
            z += 1
        elif disp_y * 2 < disp_x:
            z -= 1

        if 1 <= z <= 12:
            return cls._GDTAB[z]
        raise AssertionError(f"Índice de direção inválido em get_dir: {z}")

    @staticmethod
    def get_dis(x0: int, y0: int, x1: int, y1: int) -> int:
        """
        Calcula a distância de Manhattan (soma das diferenças absolutas em X e Y)
        entre dois pontos, usada para checagem de chegada e detecção de colisões.
        """
        return abs(x0 - x1) + abs(y0 - y1)

    def explode_sprite(self) -> None:
        """
        Encerra este sprite (``frame = 0``) e o substitui por um sprite de
        explosão na mesma posição, registrando ``crash_location``, emitindo a
        notícia apropriada ao tipo de veículo e reproduzindo o efeito sonoro.
        """
        # Marca este sprite como inativo para remoção no ciclo atual
        self.frame = 0

        self.city.make_explosion_at(self.x, self.y)
        xpos = self.x // 16
        ypos = self.y // 16

        # Envia o relatório de desastre correspondente ao tipo de sprite destruído
        if self.kind == SpriteKind.AIR:
            self.city.crash_location = CityLocation(xpos, ypos)
            self.city.send_message_at(MicropolisMessage.PLANECRASH_REPORT, xpos, ypos)
        elif self.kind == SpriteKind.SHI:
            self.city.crash_location = CityLocation(xpos, ypos)
            self.city.send_message_at(MicropolisMessage.SHIPWRECK_REPORT, xpos, ypos)
        elif self.kind in (SpriteKind.TRA, SpriteKind.BUS):
            self.city.crash_location = CityLocation(xpos, ypos)
            self.city.send_message_at(MicropolisMessage.TRAIN_CRASH_REPORT, xpos, ypos)
        elif self.kind == SpriteKind.COP:
            self.city.crash_location = CityLocation(xpos, ypos)
            self.city.send_message_at(MicropolisMessage.COPTER_CRASH_REPORT, xpos, ypos)

        self.city.make_sound(xpos, ypos, Sound.EXPLOSION_HIGH)

    def check_sprite_collision(self, other_sprite: Sprite) -> bool:
        """
        Verifica se outro sprite está dentro do alcance de colisão com este.

        Ambos os sprites precisam estar visíveis (``frame != 0``) e a distância
        de Manhattan entre suas posições deve ser menor que 30 unidades de 1/16
        de tile (pouco menos de 2 tiles).
        """
        if not self.is_visible():
            return False
        if not other_sprite.is_visible():
            return False

        return self.get_dis(self.x, self.y, other_sprite.x, other_sprite.y) < 30

    def destroy_tile(self, xpos: int, ypos: int) -> None:
        """
        Destrói o que estiver presente na célula de mapa especificada,
        substituindo-o por escombros/miniexplosão (``TINYEXP``) ou água
        (``RIVER``) conforme o tipo de terreno original.

        Args:
            xpos: coordenada horizontal do tile no mapa.
            ypos: coordenada vertical do tile no mapa.
        """
        if not self.city.test_bounds(xpos, ypos):
            return

        t = self.city.get_tile(xpos, ypos)

        # Tiles abaixo de TREEBASE representam terreno natural básico (terra/água) e não são destruídos
        if t >= TREEBASE:
            if is_bridge(t):
                # Pontes destruídas voltam a ser rio aberto
                self.city.set_tile(xpos, ypos, RIVER)
                return
            if not is_combustible(t):
                return  # não pode ser destruído
            if is_zone_center(t):
                # Centros de zona perdem sua população/status e zonas maiores disparam explosão
                self.city.kill_zone(xpos, ypos, t)
                if t > RZB:
                    self.city.make_explosion(xpos, ypos)
            if check_wet(t):
                # Estruturas sobre água (como fiação/trilhos sobre rio) revertem para água
                self.city.set_tile(xpos, ypos, RIVER)
            else:
                # Demais estruturas em terra viram escombros/fumaça de explosão
                self.city.set_tile(xpos, ypos, TINYEXP)

    @staticmethod
    def turn_to(p: int, d: int) -> int:
        """
        Rotaciona gradualmente um sprite em 45 graus por chamada, escolhendo
        sempre o menor arco circular entre as 8 direções (1 a 8, com fechamento
        cíclico entre 8 e 1).

        Args:
            p: orientação atual do sprite (1 a 8).
            d: orientação desejada (1 a 8).

        Returns:
            Nova orientação após um passo de rotação (1 a 8).
        """
        if p == d:
            return p
        if p < d:
            # Gira no sentido horário se a diferença for menor que meia volta (4 passos)
            if d - p < 4:
                p += 1
            else:
                p -= 1
        else:
            # Gira no sentido anti-horário se a diferença for menor que meia volta
            if p - d < 4:
                p -= 1
            else:
                p += 1

        # Garante o fechamento circular no intervalo [1, 8]
        if p > 8:
            return 1
        if p < 1:
            return 8
        return p

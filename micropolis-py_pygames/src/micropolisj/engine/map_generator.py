# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Gerador procedural de terrenos aleatórios para novas cidades (``MapGenerator``).

Combina geração de continente ou ilha, sistema fluvial largo/estreito com canal
navegável (``CHANNEL``), agrupamentos de lagos, *autotiling* de margens por
máscara de 4 bits e manchas orgânicas de florestas com suavização de bordas.
"""

from __future__ import annotations

import random
from enum import Enum
from typing import TYPE_CHECKING, List

from .tile_constants import (
    CHANNEL,
    DIRT,
    LOMASK,
    REDGE,
    RIVEDGE,
    RIVER,
    WOODS,
    WOODS_HIGH,
    WOODS_LOW,
    is_tree,
)

if TYPE_CHECKING:
    from .micropolis import Micropolis


class MapGenerator:
    """
    Gerador procedural de terrenos aleatórios para novas cidades do Micropolis.

    Pipeline de geração:
    1. **Base continental ou ilha** (``_clear_map`` / ``_make_naked_island``);
    2. **Sistema fluvial** (``_do_rivers``): dois ramos opostos de rio largo com
       ``CHANNEL`` no eixo central e um afluente estreito;
    3. **Lagos** (``_make_lakes``): agrupamentos de carimbos 6x6 e 9x9;
    4. **Suavização de margens** (``_smooth_river``): *autotiling* 4 bits de ``REDGE``;
    5. **Florestas** (``_do_trees``): passeios aleatórios em 8 direções seguidos de
       duas passadas de suavização (``_smooth_trees``).
    """

    class CreateIsland(Enum):
        """Políticas que controlam se o novo mapa será gerado como ilha."""

        NEVER = "NEVER"    # Nunca gera ilha (sempre terreno continental)
        ALWAYS = "ALWAYS"  # Sempre inicia o terreno a partir de uma ilha
        SELDOM = "SELDOM"  # 10% de chance de gerar ilha pura; 90% continente

    #: Matriz de carimbo 9x9 para rios largos (0=transparente, 2=RIVER, 3=REDGE, 4=CHANNEL).
    BR_MATRIX: tuple[tuple[int, ...], ...] = (
        (0, 0, 0, 3, 3, 3, 0, 0, 0),
        (0, 0, 3, 2, 2, 2, 3, 0, 0),
        (0, 3, 2, 2, 2, 2, 2, 3, 0),
        (3, 2, 2, 2, 2, 2, 2, 2, 3),
        (3, 2, 2, 2, 4, 2, 2, 2, 3),
        (3, 2, 2, 2, 2, 2, 2, 2, 3),
        (0, 3, 2, 2, 2, 2, 2, 3, 0),
        (0, 0, 3, 2, 2, 2, 3, 0, 0),
        (0, 0, 0, 3, 3, 3, 0, 0, 0),
    )

    #: Matriz de carimbo 6x6 para rios estreitos, lagos e detalhes costeiros.
    SR_MATRIX: tuple[tuple[int, ...], ...] = (
        (0, 0, 3, 3, 0, 0),
        (0, 3, 2, 2, 3, 0),
        (3, 2, 2, 2, 2, 3),
        (3, 2, 2, 2, 2, 3),
        (0, 3, 2, 2, 3, 0),
        (0, 0, 3, 3, 0, 0),
    )

    #: Tabela de consulta (máscara 4 bits: Oeste, Sul, Leste, Norte) para margens de rio.
    RED_TAB: tuple[int, ...] = (
        RIVEDGE + 8, RIVEDGE + 8, RIVEDGE + 12, RIVEDGE + 10,
        RIVEDGE + 0, RIVER,       RIVEDGE + 14, RIVEDGE + 12,
        RIVEDGE + 4, RIVEDGE + 6, RIVER,        RIVEDGE + 8,
        RIVEDGE + 2, RIVEDGE + 4, RIVEDGE + 0,  RIVER,
    )

    #: Deslocamentos X da rosa de 8 direções (N, NE, L, SE, S, SO, O, NO).
    DIRECTION_TABX: tuple[int, ...] = (0, 1, 1, 1, 0, -1, -1, -1)
    #: Deslocamentos Y da rosa de 8 direções (N, NE, L, SE, S, SO, O, NO).
    DIRECTION_TABY: tuple[int, ...] = (-1, -1, 0, 1, 1, 1, 0, -1)

    #: Deslocamentos X dos 4 vizinhos ortogonais usados no autotiling (Oeste, Sul, Leste, Norte).
    DX: tuple[int, ...] = (-1, 0, 1, 0)
    #: Deslocamentos Y dos 4 vizinhos ortogonais usados no autotiling (Oeste, Sul, Leste, Norte).
    DY: tuple[int, ...] = (0, 1, 0, -1)

    #: Tabela de consulta (máscara 4 bits) para suavização de bordas de floresta.
    TED_TAB: tuple[int, ...] = (
        0, 0, 0, 34,
        0, 0, 36, 35,
        0, 32, 0, 33,
        30, 31, 29, 37,
    )

    def __init__(self, engine: Micropolis) -> None:
        """Inicializa o gerador de mapas associado à instância do motor ``Micropolis``."""
        assert engine is not None
        self.engine: Micropolis = engine
        self.map: List[List[int]] = engine.map
        self.prng: random.Random = random.Random()

        #: Política atual de criação de ilhas (padrão: ``CreateIsland.SELDOM``).
        self.create_island: MapGenerator.CreateIsland = MapGenerator.CreateIsland.SELDOM
        #: Nível de geração de florestas (-1=aleatório, 0=nenhuma, >0=quantidade aproximada).
        self.tree_level: int = -1
        #: Nível de sinuosidade dos rios (-1=auto, 0=sem rios, >0=nível de curvas).
        self.curve_level: int = -1
        #: Nível de criação de lagos (-1=auto, 0=sem lagos, >0=proporcional à quantidade).
        self.lake_level: int = -1

        # Estado interno do cursor de desenho procedural
        self.x_start: int = 0
        self.y_start: int = 0
        self.map_x: int = 0
        self.map_y: int = 0
        self.dir: int = 0
        self.last_dir: int = 0

    def _get_width(self) -> int:
        return len(self.map[0])

    def _get_height(self) -> int:
        return len(self.map)

    def generate_new_city(self) -> None:
        """Gera um novo terreno aleatório sorteando uma semente de 64 bits."""
        seed = self.engine.DEFAULT_PRNG.getrandbits(64)
        self.generate_some_city(seed)

    def generate_some_city(self, seed: int) -> None:
        """
        Gera um terreno determinístico a partir da semente ``seed`` e notifica
        os observadores da interface que o mapa inteiro foi alterado.
        """
        self.generate_map(seed)
        self.engine.fire_whole_map_changed()

    def generate_map(self, seed: int) -> None:
        """
        Executa o pipeline completo de geração procedural do mapa a partir da
        semente ``seed``.
        """
        self.prng = random.Random(seed)

        if self.create_island == MapGenerator.CreateIsland.SELDOM:
            if self.prng.randrange(100) < 10:  # 10% de chance de gerar uma ilha pura
                self._make_island()
                return

        if self.create_island == MapGenerator.CreateIsland.ALWAYS:
            self._make_naked_island()
        else:
            self._clear_map()

        self._get_rand_start()

        if self.curve_level != 0:
            self._do_rivers()

        if self.lake_level != 0:
            self._make_lakes()

        self._smooth_river()

        if self.tree_level != 0:
            self._do_trees()

    def _make_island(self) -> None:
        """Gera uma ilha completa: litoral bruto, suavização de margens e florestas."""
        self._make_naked_island()
        self._smooth_river()
        self._do_trees()

    def _erand(self, limit: int) -> int:
        """
        Sorteia um inteiro em ``[0, limit - 1]`` com distribuição triangular
        enviesada para valores menores (mínimo de dois sorteios uniformes).
        """
        return min(self.prng.randrange(limit), self.prng.randrange(limit))

    def _make_naked_island(self) -> None:
        """
        Constrói o contorno bruto de uma ilha: preenche o mapa com água, define
        um núcleo retangular de terra afastado 5 tiles das bordas e esculpe as
        4 costas com carimbos grandes e pequenos de água.
        """
        island_radius = 18
        world_x = self._get_width()
        world_y = self._get_height()

        # Preenche todo o mapa inicialmente com água
        for y in range(world_y):
            row = self.map[y]
            for x in range(world_x):
                row[x] = RIVER

        # Define o núcleo retangular de terra afastado 5 tiles das bordas
        for y in range(5, world_y - 5):
            row = self.map[y]
            for x in range(5, world_x - 5):
                row[x] = DIRT

        # Esculpe recortes orgânicos nas costas Norte e Sul
        for x in range(0, world_x - 5, 2):
            self.map_x = x
            self.map_y = self._erand(island_radius + 1)
            self._b_riv_plop()
            self.map_y = (world_y - 10) - self._erand(island_radius + 1)
            self._b_riv_plop()
            self.map_y = 0
            self._s_riv_plop()
            self.map_y = world_y - 6
            self._s_riv_plop()

        # Esculpe recortes orgânicos nas costas Oeste e Leste
        for y in range(0, world_y - 5, 2):
            self.map_y = y
            self.map_x = self._erand(island_radius + 1)
            self._b_riv_plop()
            self.map_x = (world_x - 10) - self._erand(island_radius + 1)
            self._b_riv_plop()
            self.map_x = 0
            self._s_riv_plop()
            self.map_x = world_x - 6
            self._s_riv_plop()

    def _clear_map(self) -> None:
        """Preenche toda a matriz do mapa com terra limpa (``DIRT``)."""
        for y in range(len(self.map)):
            row = self.map[y]
            for x in range(len(row)):
                row[x] = DIRT

    def _get_rand_start(self) -> None:
        """Sorteia o ponto inicial interior ``(x_start, y_start)`` do sistema fluvial."""
        self.x_start = 40 + self.prng.randrange(self._get_width() - 79)
        self.y_start = 33 + self.prng.randrange(self._get_height() - 66)

        self.map_x = self.x_start
        self.map_y = self.y_start

    def _make_lakes(self) -> None:
        """Gera agrupamentos de lagos combinando carimbos 6x6 (80%) e 9x9 (20%)."""
        if self.lake_level < 0:
            lim1 = self.prng.randrange(11)
        else:
            lim1 = int(self.lake_level / 2)

        w_span = self._get_width() - 20
        h_span = self._get_height() - 19

        for _ in range(lim1):
            x = self.prng.randrange(w_span) + 10
            y = self.prng.randrange(h_span) + 10
            lim2 = self.prng.randrange(13) + 2

            for _ in range(lim2):
                self.map_x = x - 6 + self.prng.randrange(13)
                self.map_y = y - 6 + self.prng.randrange(13)

                if self.prng.randrange(5) != 0:
                    self._s_riv_plop()
                else:
                    self._b_riv_plop()

    def _do_rivers(self) -> None:
        """
        Traça dois ramos opostos de rio largo (``last_dir ^ 4`` gira 180 graus na
        rosa de 8 direções) e um afluente estreito partindo de ``(x_start, y_start)``.
        """
        self.dir = self.last_dir = self.prng.randrange(4)
        self._do_b_riv()

        self.map_x = self.x_start
        self.map_y = self.y_start
        self.dir = self.last_dir = self.last_dir ^ 4
        self._do_b_riv()

        self.map_x = self.x_start
        self.map_y = self.y_start
        self.last_dir = self.prng.randrange(4)
        self._do_s_riv()

    def _do_b_riv(self) -> None:
        """Traça um ramo de rio largo (carimbo 9x9) até alcançar a borda do mapa."""
        if self.curve_level < 0:
            r1 = 100
            r2 = 200
        else:
            r1 = self.curve_level + 10
            r2 = self.curve_level + 100

        while self.engine.test_bounds(self.map_x + 4, self.map_y + 4):
            self._b_riv_plop()
            if self.prng.randrange(r1 + 1) < 10:
                self.dir = self.last_dir
            else:
                if self.prng.randrange(r2 + 1) > 90:
                    self.dir += 1
                if self.prng.randrange(r2 + 1) > 90:
                    self.dir -= 1
            self._move_map(self.dir)

    def _do_s_riv(self) -> None:
        """Traça um afluente estreito (carimbo 6x6) até alcançar a borda do mapa."""
        if self.curve_level < 0:
            r1 = 100
            r2 = 200
        else:
            r1 = self.curve_level + 10
            r2 = self.curve_level + 100

        while self.engine.test_bounds(self.map_x + 3, self.map_y + 3):
            self._s_riv_plop()
            if self.prng.randrange(r1 + 1) < 10:
                self.dir = self.last_dir
            else:
                if self.prng.randrange(r2 + 1) > 90:
                    self.dir += 1
                if self.prng.randrange(r2 + 1) > 90:
                    self.dir -= 1
            self._move_map(self.dir)

    def _b_riv_plop(self) -> None:
        """Aplica o carimbo 9x9 ``BR_MATRIX`` na posição ``(map_x, map_y)``."""
        for x in range(9):
            for y in range(9):
                self._put_on_map(self.BR_MATRIX[y][x], x, y)

    def _s_riv_plop(self) -> None:
        """Aplica o carimbo 6x6 ``SR_MATRIX`` na posição ``(map_x, map_y)``."""
        for x in range(6):
            for y in range(6):
                self._put_on_map(self.SR_MATRIX[y][x], x, y)

    def _put_on_map(self, map_char: int, xoff: int, yoff: int) -> None:
        """
        Grava um tile de água/margem respeitando a precedência dos carimbos:
        ``CHANNEL`` nunca é sobrescrito, e ``RIVER`` só pode ser promovido para
        ``CHANNEL``.
        """
        if map_char == 0:
            return

        xloc = self.map_x + xoff
        yloc = self.map_y + yoff

        if not self.engine.test_bounds(xloc, yloc):
            return

        tmp = self.map[yloc][xloc]
        if tmp != DIRT:
            tmp &= LOMASK
            if tmp == RIVER and map_char != CHANNEL:
                return
            if tmp == CHANNEL:
                return
        self.map[yloc][xloc] = map_char

    def _smooth_river(self) -> None:
        """
        Aplica *autotiling* às margens provisórias ``REDGE`` usando ``RED_TAB``
        (máscara 4 bits dos vizinhos aquáticos) e varia a textura em 50% das
        margens resultantes.
        """
        for map_y in range(len(self.map)):
            for map_x in range(len(self.map[map_y])):
                if self.map[map_y][map_x] == REDGE:
                    bitindex = 0

                    # Monta máscara 4 bits verificando vizinhos em Oeste, Sul, Leste, Norte
                    for z in range(4):
                        bitindex <<= 1
                        xtem = map_x + self.DX[z]
                        ytem = map_y + self.DY[z]
                        if self.engine.test_bounds(xtem, ytem):
                            ntile = self.map[ytem][xtem] & LOMASK
                            if ntile != DIRT and (ntile < WOODS_LOW or ntile > WOODS_HIGH):
                                bitindex |= 1

                    temp = self.RED_TAB[bitindex & 15]
                    if temp != RIVER and self.prng.randrange(2) != 0:
                        temp += 1
                    self.map[map_y][map_x] = temp

    def _do_trees(self) -> None:
        """Lança múltiplos focos de floresta e executa duas passadas de suavização."""
        if self.tree_level < 0:
            amount = self.prng.randrange(101) + 50
        else:
            amount = self.tree_level + 3

        w = self._get_width()
        h = self._get_height()
        for _ in range(amount):
            xloc = self.prng.randrange(w)
            yloc = self.prng.randrange(h)
            self._tree_splash(xloc, yloc)

        self._smooth_trees()
        self._smooth_trees()

    def _tree_splash(self, xloc: int, yloc: int) -> None:
        """
        Cria uma mancha orgânica de floresta via passeio aleatório em 8 direções,
        plantando ``WOODS`` apenas sobre ``DIRT``.
        """
        if self.tree_level < 0:
            dis = self.prng.randrange(151) + 50
        else:
            dis = self.prng.randrange(101 + (self.tree_level * 2)) + 50

        self.map_x = xloc
        self.map_y = yloc

        for _ in range(dis):
            direction = self.prng.randrange(8)
            self._move_map(direction)

            if not self.engine.test_bounds(self.map_x, self.map_y):
                return

            if (self.map[self.map_y][self.map_x] & LOMASK) == DIRT:
                self.map[self.map_y][self.map_x] = WOODS

    def _move_map(self, direction: int) -> None:
        """Move ``(map_x, map_y)`` em 1 célula na direção normalizada módulo 8."""
        direction = direction & 7
        self.map_x += self.DIRECTION_TABX[direction]
        self.map_y += self.DIRECTION_TABY[direction]

    def _smooth_trees(self) -> None:
        """
        Suaviza bordas de floresta via ``TED_TAB``: remove árvores isoladas
        (convertendo-as em ``DIRT``) e alterna a variante gráfica das bordas em
        padrão xadrez (``temp -= 8`` quando ``(map_x + map_y) & 1``).
        """
        for map_y in range(len(self.map)):
            for map_x in range(len(self.map[map_y])):
                if is_tree(self.map[map_y][map_x] & LOMASK):
                    bitindex = 0
                    for z in range(4):
                        bitindex <<= 1
                        xtem = map_x + self.DX[z]
                        ytem = map_y + self.DY[z]
                        if self.engine.test_bounds(xtem, ytem) and is_tree(
                            self.map[ytem][xtem] & LOMASK
                        ):
                            bitindex |= 1

                    temp = self.TED_TAB[bitindex & 15]
                    if temp != 0:
                        if temp != WOODS:
                            # Alterna variante visual da borda da mata em padrão xadrez
                            if ((map_x + map_y) & 1) != 0:
                                temp -= 8
                        self.map[map_y][map_x] = temp
                    else:
                        # Remove árvore isolada convertendo-a em DIRT (0)
                        self.map[map_y][map_x] = temp

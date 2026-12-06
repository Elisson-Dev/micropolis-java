# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Simulador de busca de rotas e geração de tráfego urbano (``TrafficGen``).

A partir do centro de uma zona (residencial, comercial ou industrial), procura
vias transitáveis no perímetro 3x3 e executa uma caminhada aleatória direcionada
(*random walk*) com retrocesso simples via pilha até alcançar um destino
compatível ou esgotar o limite de passos (``MAX_TRAFFIC_DISTANCE``).
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from .city_location import CityLocation
from .tile_constants import (
    COMBASE,
    LASTPOWER,
    LASTRAIL,
    LHTHR,
    NUCLEAR,
    PORT,
    POWERBASE,
    ROADBASE,
)

if TYPE_CHECKING:
    from .micropolis import Micropolis


class TrafficGen:
    """
    Simulador de busca de rotas e geração de tráfego urbano do Micropolis.

    Quando uma viagem iniciada a partir de uma zona encontra uma zona de destino
    compatível dentro de ``MAX_TRAFFIC_DISTANCE`` passos, a densidade de tráfego
    rodoviário é incrementada em ``+50`` nos trechos de estrada amostrados na
    pilha ``positions``. O método ``find_perimeter_road()`` também é reutilizado
    por delegacias e corpos de bombeiros em ``MapScanner`` para verificar acesso
    viário.
    """

    class ZoneType(Enum):
        """
        Os três tipos principais de zonas urbanas (RCI) do Micropolis, usados
        para definir origem e destinos válidos na simulação de tráfego.
        """

        RESIDENTIAL = "RESIDENTIAL"  # Moradores em busca de comércio/emprego
        COMMERCIAL = "COMMERCIAL"    # Clientes e interação com áreas R/C/I
        INDUSTRIAL = "INDUSTRIAL"    # Conexão com residências e comércio

    #: Número máximo de passos permitidos em uma única tentativa de viagem.
    MAX_TRAFFIC_DISTANCE: int = 30

    #: Deslocamentos X das 12 células que formam o perímetro externo de uma zona 3x3.
    PERIM_X: tuple[int, ...] = (-1, 0, 1, 2, 2, 2, 1, 0, -1, -2, -2, -2)
    #: Deslocamentos Y das 12 células que formam o perímetro externo de uma zona 3x3.
    PERIM_Y: tuple[int, ...] = (-2, -2, -2, -1, 0, 1, 2, 2, 2, 1, 0, -1)

    #: Vetor de deslocamento X para as 4 direções cardeais (Norte, Leste, Sul, Oeste).
    DX: tuple[int, ...] = (0, 1, 0, -1)
    #: Vetor de deslocamento Y para as 4 direções cardeais (Norte, Leste, Sul, Oeste).
    DY: tuple[int, ...] = (-1, 0, 1, 0)

    def __init__(self, city: Micropolis) -> None:
        """Cria um gerador de tráfego associado ao motor da cidade."""
        self.city: Micropolis = city
        self.map_x: int = 0
        self.map_y: int = 0
        self.source_zone: Optional[TrafficGen.ZoneType] = None
        #: Direção proibida no próximo passo (oposta ao último deslocamento, evitando meia-volta).
        self.lastdir: int = 0
        #: Pilha de posições amostradas ao longo da rota (para retrocesso e registro de tráfego).
        self.positions: List[CityLocation] = []

    def make_traffic(self) -> int:
        """
        Executa uma simulação completa de viagem a partir de ``(map_x, map_y)``
        considerando ``source_zone``.

        Retorna:
            - ``1`` se encontrou via no perímetro e chegou a um destino válido
              (tráfego registrado);
            - ``0`` se encontrou via, mas não alcançou destino dentro do limite;
            - ``-1`` se não há estrada nem ferrovia no perímetro da zona.
        """
        if self.find_perimeter_road():
            if self.try_drive():
                # Sucesso: incrementa a densidade de tráfego ao longo da rota percorrida
                self.set_traffic_mem()
                return 1
            return 0
        # Nenhuma estrada ou ferrovia encontrada ao redor da zona
        return -1

    def set_traffic_mem(self) -> None:
        """
        Percorre a pilha ``positions`` gravada durante uma viagem bem-sucedida e
        adiciona ``50`` unidades de tráfego em cada tile de estrada visitado.

        Ferrovias permitem a passagem durante a busca de rota, mas apenas tiles
        rodoviários (``ROADBASE <= tile < POWERBASE``) acumulam congestionamento
        no mapa de tráfego.
        """
        while self.positions:
            pos = self.positions.pop()
            self.map_x = pos.x
            self.map_y = pos.y
            assert self.city.test_bounds(self.map_x, self.map_y)

            # Acumula tráfego apenas em estradas (exclui fios elétricos e ferrovias)
            tile = self.city.get_tile(self.map_x, self.map_y)
            if ROADBASE <= tile < POWERBASE:
                self.city.add_traffic(self.map_x, self.map_y, 50)

    def find_perimeter_road(self) -> bool:
        """
        Procura uma via transitável (estrada ou ferrovia) nas 12 células
        adjacentes às bordas de uma zona 3x3 centrada em ``(map_x, map_y)``.

        Caso encontre, move o cursor ``(map_x, map_y)`` para essa via inicial e
        retorna ``True``.
        """
        for z in range(12):
            tx = self.map_x + self.PERIM_X[z]
            ty = self.map_y + self.PERIM_Y[z]

            if self.road_test(tx, ty):
                self.map_x = tx
                self.map_y = ty
                return True
        return False

    def road_test(self, tx: int, ty: int) -> bool:
        """
        Verifica se ``(tx, ty)`` está dentro dos limites do mapa e contém um
        tile transitável por tráfego (estrada, ponte ou ferrovia).

        Tiles na faixa de linhas de energia puras (``POWERBASE <= c < LASTPOWER``)
        são explicitamente rejeitados.
        """
        if not self.city.test_bounds(tx, ty):
            return False

        c = self.city.get_tile(tx, ty)

        if c < ROADBASE:
            return False
        if c > LASTRAIL:
            return False
        if POWERBASE <= c < LASTPOWER:
            return False
        return True

    def try_drive(self) -> bool:
        """
        Tenta conduzir o veículo a partir da via inicial no perímetro até um
        destino compatível dentro de ``MAX_TRAFFIC_DISTANCE`` passos.

        Em becos sem saída, descarta o último marco da pilha ``positions`` e
        aplica penalidade de ``+3`` passos (além do incremento normal da iteração);
        se a pilha estiver vazia, encerra a tentativa sem sucesso.
        """
        # Valor sentinela (fora de 0..3) para não restringir a primeira escolha
        self.lastdir = 5
        self.positions.clear()

        # Usa while explícito para que a penalidade z += 3 afete o limite do laço
        z = 0
        while z < self.MAX_TRAFFIC_DISTANCE:
            if self.try_go(z):
                # Conseguiu avançar para um tile de via adjacente
                if self.drive_done():
                    # Destino compatível encontrado ao lado da via atual
                    return True
            else:
                # Beco sem saída: recua descartando a última posição salva
                if self.positions:
                    self.positions.pop()
                    z += 3
                else:
                    return False
            z += 1

        # Atingiu a distância máxima sem encontrar um destino válido
        return False

    def try_go(self, z: int) -> bool:
        """
        Tenta dar um passo em uma das 4 direções cardeais a partir de
        ``(map_x, map_y)``, iniciando por uma direção sorteada aleatoriamente e
        ignorando ``lastdir`` (sentido oposto ao movimento anterior).

        Em passos ímpares (``z % 2 == 1``), empilha a posição atual para
        subamostragem compatível com a resolução 2x2 do mapa de tráfego.
        """
        # Sorteia direção inicial aleatória (0=N, 1=L, 2=S, 3=O)
        rdir = self.city.prng.randrange(4)

        for d in range(rdir, rdir + 4):
            realdir = d % 4
            if realdir == self.lastdir:
                continue

            if self.road_test(self.map_x + self.DX[realdir], self.map_y + self.DY[realdir]):
                self.map_x += self.DX[realdir]
                self.map_y += self.DY[realdir]
                self.lastdir = (realdir + 2) % 4

                if z % 2 == 1:
                    # Salva a posição a cada dois movimentos (subamostragem da rota)
                    self.positions.append(CityLocation(self.map_x, self.map_y))

                return True

        return False

    def drive_done(self) -> bool:
        """
        Verifica se algum dos 4 tiles ortogonalmente adjacentes a ``(map_x, map_y)``
        pertence a uma zona de destino compatível com ``source_zone``:

        - ``RESIDENTIAL``: comércio, indústria, portos, aeroportos ou usinas
          (``COMBASE..NUCLEAR``);
        - ``COMMERCIAL``: residências, comércio, indústria ou transporte/serviços
          até o porto (``LHTHR..PORT``);
        - ``INDUSTRIAL``: residências ou zonas comerciais (``LHTHR..COMBASE``).
        """
        if self.source_zone == TrafficGen.ZoneType.RESIDENTIAL:
            low, high = COMBASE, NUCLEAR
        elif self.source_zone == TrafficGen.ZoneType.COMMERCIAL:
            low, high = LHTHR, PORT
        elif self.source_zone == TrafficGen.ZoneType.INDUSTRIAL:
            low, high = LHTHR, COMBASE
        else:
            raise AssertionError(f"Tipo de zona de origem inválido: {self.source_zone!r}")

        # Testa vizinho ao Norte
        if self.map_y > 0:
            tile = self.city.get_tile(self.map_x, self.map_y - 1)
            if low <= tile <= high:
                return True

        # Testa vizinho ao Leste
        if self.map_x + 1 < self.city.get_width():
            tile = self.city.get_tile(self.map_x + 1, self.map_y)
            if low <= tile <= high:
                return True

        # Testa vizinho ao Sul
        if self.map_y + 1 < self.city.get_height():
            tile = self.city.get_tile(self.map_x, self.map_y + 1)
            if low <= tile <= high:
                return True

        # Testa vizinho ao Oeste
        if self.map_x > 0:
            tile = self.city.get_tile(self.map_x - 1, self.map_y)
            if low <= tile <= high:
                return True

        return False


#: Alias conveniente para ``TrafficGen.ZoneType``.
ZoneType = TrafficGen.ZoneType

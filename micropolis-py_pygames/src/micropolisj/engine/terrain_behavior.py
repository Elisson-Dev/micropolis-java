# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Estratégia concreta de ``TileBehavior`` responsável por simular tiles de
terreno dinâmico, infraestrutura viária/ferroviária e efeitos de desastres
(``TerrainBehavior``).
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Sequence

from .sprite_kind import SpriteKind
from .tile_behavior import TileBehavior
from .tile_constants import (
    BRWH,
    BRWV,
    CHANNEL,
    DIRT,
    FIRE,
    FLOOD,
    HBRDG0,
    HBRDG1,
    HBRDG2,
    HBRDG3,
    HBRIDGE,
    HTRFBASE,
    IZB,
    LTRFBASE,
    RIVER,
    ROADBASE,
    RUBBLE,
    VBRDG0,
    VBRDG1,
    VBRDG2,
    VBRDG3,
    VBRIDGE,
    WOODS5,
    is_combustible,
    is_conductive,
    is_over_water,
    is_zone_center,
)

if TYPE_CHECKING:
    from .micropolis import Micropolis


class TerrainBehavior(TileBehavior):
    """
    Estratégia concreta de ``TileBehavior`` para células individuais que evoluem
    autonomamente durante a varredura periódica do mapa:

    - propagação e extinção de incêndios (``B.FIRE``);
    - avanço e recuo de enchentes (``B.FLOOD``);
    - decaimento lento de solo radioativo (``B.RADIOACTIVE``);
    - manutenção/deterioração de estradas, níveis visuais de tráfego e operação
      de pontes levadiças (``B.ROAD``);
    - manutenção/deterioração de ferrovias e geração de trens (``B.RAIL``);
    - assentamento de explosões animadas em entulho estático (``B.EXPLOSION``).
    """

    class B(Enum):
        """Enumeração das estratégias de terreno, vias e desastres."""

        FIRE = "FIRE"                # Incêndio ativo (alastramento e extinção)
        FLOOD = "FLOOD"              # Enchente (propagação e secagem gradual)
        RADIOACTIVE = "RADIOACTIVE"  # Solo radioativo (decaimento 1/4096)
        ROAD = "ROAD"                # Estrada/ponte (deterioração, ponte levadiça e tráfego)
        RAIL = "RAIL"                # Ferrovia (trens e deterioração)
        EXPLOSION = "EXPLOSION"      # Explosão / entulho animado -> entulho estático

    #: Bases de tiles rodoviários por nível visual de tráfego: livre, leve e pesado.
    TRAFFIC_DENSITY_TAB: tuple[int, ...] = (ROADBASE, LTRFBASE, HTRFBASE)

    def __init__(self, city: Micropolis, behavior: TerrainBehavior.B) -> None:
        """Constrói um comportamento de terreno vinculado à cidade e à regra ``behavior``."""
        super().__init__(city)
        self.behavior: TerrainBehavior.B = behavior

    def apply(self) -> None:
        """Despacha a simulação do tile atual para o método correspondente a ``self.behavior``."""
        b = self.behavior
        if b == TerrainBehavior.B.FIRE:
            self.do_fire()
        elif b == TerrainBehavior.B.FLOOD:
            self.do_flood()
        elif b == TerrainBehavior.B.RADIOACTIVE:
            self.do_radioactive_tile()
        elif b == TerrainBehavior.B.ROAD:
            self.do_road()
        elif b == TerrainBehavior.B.RAIL:
            self.do_rail()
        elif b == TerrainBehavior.B.EXPLOSION:
            self.do_explosion()
        else:
            assert False, f"Comportamento de terreno desconhecido: {b!r}"

    def do_fire(self) -> None:
        """
        Simula um tile em chamas (``B.FIRE``).

        Contabiliza o foco em ``city.fire_pop`` e, em 1 a cada 4 ativações:
        1. Tenta propagar o fogo para cada vizinho ortogonal combustível (1/8 por
           direção), destruindo zonas atingidas no centro e explodindo estruturas
           pesadas/industriais (``c > IZB``).
        2. Avalia a extinção do próprio foco em entulho (``RUBBLE``), acelerada
           pela cobertura local do corpo de bombeiros (``rate`` de 1 a 10).
        """
        self.city.fire_pop += 1

        # Atua em apenas 1 de cada 4 ciclos de ativação do tile
        if self.prng.randrange(4) != 0:
            return

        dx = (0, 1, 0, -1)
        dy = (-1, 0, 1, 0)

        # Tenta propagar o incêndio nas 4 direções cardeais
        for direction in range(4):
            if self.prng.randrange(8) == 0:
                xtem = self.xpos + dx[direction]
                ytem = self.ypos + dy[direction]
                if not self.city.test_bounds(xtem, ytem):
                    continue

                c = self.city.get_tile(xtem, ytem)
                if is_combustible(c):
                    if is_zone_center(c):
                        self.city.kill_zone(xtem, ytem, c)
                        if c > IZB:  # Zonas industriais/estruturas pesadas explodem ao queimar
                            self.city.make_explosion(xtem, ytem)
                    self.city.set_tile(xtem, ytem, FIRE + self.prng.randrange(4))

        # Velocidade de extinção conforme a cobertura local de bombeiros
        cov = self.city.get_fire_station_coverage(self.xpos, self.ypos)
        if cov > 100:
            rate = 1
        elif cov > 20:
            rate = 2
        elif cov != 0:
            rate = 3
        else:
            rate = 10

        if self.prng.randrange(rate + 1) == 0:
            self.city.set_tile(self.xpos, self.ypos, RUBBLE + self.prng.randrange(4))

    def do_flood(self) -> None:
        """
        Simula um tile alagado por enchente (``B.FLOOD``).

        Enquanto ``city.flood_cnt != 0``, a água tenta avançar sobre os 4 vizinhos
        ortogonais (1/8 de chance por direção) que sejam combustíveis, ``DIRT`` ou
        vegetação/entulho (``WOODS5 <= t < FLOOD``). Quando a enchente encerra,
        cada tile seca voltando a ``DIRT`` com chance de 1/16 por ativação.
        """
        dx = (0, 1, 0, -1)
        dy = (-1, 0, 1, 0)

        if self.city.flood_cnt != 0:
            for z in range(4):
                if self.prng.randrange(8) == 0:
                    xx = self.xpos + dx[z]
                    yy = self.ypos + dy[z]
                    if self.city.test_bounds(xx, yy):
                        t = self.city.get_tile(xx, yy)
                        if is_combustible(t) or t == DIRT or (WOODS5 <= t < FLOOD):
                            if is_zone_center(t):
                                self.city.kill_zone(xx, yy, t)
                            self.city.set_tile(xx, yy, FLOOD + self.prng.randrange(3))
        else:
            # Enchente encerrada: seca gradualmente voltando a terreno limpo
            if self.prng.randrange(16) == 0:
                self.city.set_tile(self.xpos, self.ypos, DIRT)

    def do_radioactive_tile(self) -> None:
        """
        Simula um tile contaminado por radiação (``B.RADIOACTIVE``), que decai
        lentamente de volta para ``DIRT`` com probabilidade de 1/4096 por ciclo.
        """
        if self.prng.randrange(4096) == 0:
            self.city.set_tile(self.xpos, self.ypos, DIRT)

    def do_road(self) -> None:
        """
        Simula um tile de estrada ou ponte rodoviária (``B.ROAD``):

        1. Contabiliza ``city.road_total`` e aplica deterioração quando o
           financiamento viário está baixo (``road_effect < 30``) em tiles não
           condutivos;
        2. Trata pontes rodoviárias (não combustíveis), somando custo extra de
           manutenção (``+4``) e acionando ``do_bridge()``;
        3. Atualiza a faixa visual de tráfego (livre, leve ou pesado) preservando
           os 4 bits inferiores de conectividade da via (``& 15``).
        """
        self.city.road_total += 1

        if self.city.road_effect < 30:
            # Estradas deteriorando-se por falta de verba de transporte
            if self.prng.randrange(512) == 0:
                if not is_conductive(self.tile):
                    if self.city.road_effect < self.prng.randrange(32):
                        if is_over_water(self.tile):
                            self.city.set_tile(self.xpos, self.ypos, RIVER)
                        else:
                            self.city.set_tile(
                                self.xpos, self.ypos, RUBBLE + self.prng.randrange(4)
                            )
                        return

        if not is_combustible(self.tile):  # Ponte rodoviária sobre água
            self.city.road_total += 4
            if self.do_bridge():
                return

        # Identifica a faixa atual de animação de tráfego exibida pelo tile
        if self.tile < LTRFBASE:
            tden = 0
        elif self.tile < HTRFBASE:
            tden = 1
        else:
            self.city.road_total += 1
            tden = 2

        # Mapeia a densidade numérica do mapa de tráfego para um dos 3 níveis visuais
        traffic_density = self.city.get_traffic_density(self.xpos, self.ypos)
        if traffic_density < 64:
            new_level = 0
        elif traffic_density < 192:
            new_level = 1
        else:
            new_level = 2

        assert 0 <= new_level < len(self.TRAFFIC_DENSITY_TAB)

        if tden != new_level:
            # Preserva a geometria/conexões da estrada (4 bits inferiores) ao mudar o tráfego
            z = ((self.tile - ROADBASE) & 15) + self.TRAFFIC_DENSITY_TAB[new_level]
            self.city.set_tile(self.xpos, self.ypos, z)

    def do_rail(self) -> None:
        """
        Simula um tile de ferrovia (``B.RAIL``): incrementa ``city.rail_total``,
        tenta gerar o sprite do trem e aplica deterioração se ``road_effect < 30``
        em trilhos que não conduzem energia elétrica.
        """
        self.city.rail_total += 1
        self.city.generate_train(self.xpos, self.ypos)

        if self.city.road_effect < 30:
            # Ferrovia deteriorando-se por baixo financiamento
            if self.prng.randrange(512) == 0:
                if not is_conductive(self.tile):
                    if self.city.road_effect < self.prng.randrange(32):
                        if is_over_water(self.tile):
                            self.city.set_tile(self.xpos, self.ypos, RIVER)
                        else:
                            self.city.set_tile(
                                self.xpos, self.ypos, RUBBLE + self.prng.randrange(4)
                            )

    def do_bridge(self) -> bool:
        """
        Controla a abertura e o fechamento de pontes levadiças rodoviárias sobre
        canais navegáveis (``CHANNEL``) conforme a proximidade de um navio
        (``SpriteKind.SHI``).

        Retorna ``True`` se a ponte levadiça estiver aberta (ou acabar de abrir)
        e ``False`` caso contrário.
        """
        # Coordenadas relativas e tabelas de tiles (aberta vs. fechada) para ponte horizontal
        h_dx = (-2, 2, -2, -1, 0, 1, 2)
        h_dy = (-1, -1, 0, 0, 0, 0, 0)
        h_br_tab = (HBRDG1, HBRDG3, HBRDG0, RIVER, BRWH, RIVER, HBRDG2)
        h_br_tab2 = (RIVER, RIVER, HBRIDGE, HBRIDGE, HBRIDGE, HBRIDGE, HBRIDGE)

        # Coordenadas relativas e tabelas de tiles (aberta vs. fechada) para ponte vertical
        v_dx = (0, 1, 0, 0, 0, 0, 1)
        v_dy = (-2, -2, -1, 0, 1, 2, 2)
        v_br_tab = (VBRDG0, VBRDG1, RIVER, BRWV, RIVER, VBRDG2, VBRDG3)
        v_br_tab2 = (VBRIDGE, RIVER, VBRIDGE, VBRIDGE, VBRIDGE, VBRIDGE, RIVER)

        if self.tile == BRWV:
            # Ponte vertical aberta
            if self.prng.randrange(4) == 0 and self.get_boat_dis() > 340 // 16:
                # Navio se afastou: fecha a ponte vertical
                self._apply_bridge_change(v_dx, v_dy, v_br_tab, v_br_tab2)
            return True
        if self.tile == BRWH:
            # Ponte horizontal aberta
            if self.prng.randrange(4) == 0 and self.get_boat_dis() > 340 // 16:
                # Navio se afastou: fecha a ponte horizontal
                self._apply_bridge_change(h_dx, h_dy, h_br_tab, h_br_tab2)
            return True

        # Ponte fechada: verifica se há um navio se aproximando para abrir passagem
        if self.get_boat_dis() < 300 // 16 and self.prng.randrange(8) == 0:
            if (self.tile & 1) != 0:
                # Ponte vertical: procura CHANNEL à direita (eixo navegável de rios largos)
                if self.xpos < self.city.get_width() - 1:
                    if self.city.get_tile(self.xpos + 1, self.ypos) == CHANNEL:
                        self._apply_bridge_change(v_dx, v_dy, v_br_tab2, v_br_tab)
                        return True
                return False
            # Ponte horizontal: procura CHANNEL imediatamente acima
            if self.ypos > 0:
                if self.city.get_tile(self.xpos, self.ypos - 1) == CHANNEL:
                    self._apply_bridge_change(h_dx, h_dy, h_br_tab2, h_br_tab)
                    return True
            return False

        return False

    def _apply_bridge_change(
        self,
        dx: Sequence[int],
        dy: Sequence[int],
        from_tab: Sequence[int],
        to_tab: Sequence[int],
    ) -> None:
        """
        Alterna os 7 tiles estruturais da ponte levadiça entre os estados aberto
        e fechado quando coincidem com ``from_tab`` ou ``CHANNEL``.
        """
        # FIXME: uma ponte fechada com tráfego sobre ela não é tratada corretamente
        # por esta sub-rotina, pois os tiles de tráfego diferem de from_tab.
        for z in range(7):
            x = self.xpos + dx[z]
            y = self.ypos + dy[z]
            if self.city.test_bounds(x, y):
                cur = self.city.get_tile(x, y)
                if cur == from_tab[z] or cur == CHANNEL:
                    self.city.set_tile(x, y, to_tab[z])

    def get_boat_dis(self) -> int:
        """
        Calcula a menor distância de Manhattan (em tiles) entre a célula atual e
        qualquer navio (``SpriteKind.SHI``) visível no mapa, ou ``99999`` se não
        houver navio ativo.
        """
        dist = 99999
        for s in self.city.sprites:
            if s.is_visible() and s.kind == SpriteKind.SHI:
                # Truncamento em direção a zero para manter consistência com coordenadas de subtile 1/16
                x = int(s.x / 16)
                y = int(s.y / 16)
                d = abs(self.xpos - x) + abs(self.ypos - y)
                if d < dist:
                    dist = d
        return dist

    def do_explosion(self) -> None:
        """
        Simula um tile de explosão / entulho animado (``B.EXPLOSION``),
        substituindo-o por uma variante aleatória de entulho estático (``RUBBLE``).
        """
        self.city.set_tile(self.xpos, self.ypos, RUBBLE + self.prng.randrange(4))

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Estratégia concreta de ``TileBehavior`` que processa zonas urbanas e grandes
edificações (R/C/I, usinas, serviços públicos, estádios, aeroportos, portos,
hospitais e igrejas) a partir do seu tile central (``MapScanner``).
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from .city_location import CityLocation
from .sprite_kind import SpriteKind
from .tile_behavior import TileBehavior
from .tile_constants import (
    AIRPORT,
    CHURCH,
    COMCLR,
    CZB,
    DIRT,
    FIRESTATION,
    FOOTBALLGAME1,
    FOOTBALLGAME2,
    FULLSTADIUM,
    HHTHR,
    HOSPITAL,
    HOUSE,
    INDCLR,
    IZB,
    LHTHR,
    LOMASK,
    NUCLEAR,
    POLICESTATION,
    PORT,
    POWERPLANT,
    RESCLR,
    RZB,
    STADIUM,
    commercial_zone_pop,
    get_zone_size_for,
    industrial_zone_pop,
    is_animated,
    is_indestructible,
    is_indestructible2,
    is_rail,
    is_residential_clear,
    is_road_any,
    is_zone_center,
    residential_zone_pop,
)
from .tiles import Tiles
from .traffic_gen import TrafficGen, ZoneType

if TYPE_CHECKING:
    from .micropolis import Micropolis


class MapScanner(TileBehavior):
    """
    Processador de zonas urbanas e grandes edificações parametrizado pelo enum
    interno ``B`` (padrão *Strategy* sobre ``TileBehavior``).

    Concentra:
    - sincronização e contagem de energia elétrica nas zonas;
    - operação de usinas a carvão e nucleares (incluindo risco de fusão nuclear);
    - cobertura de bombeiros/polícia, partidas em estádios e geração de aviões,
      helicópteros e navios em aeroportos e portos;
    - criação, reparo e remoção automática de hospitais e igrejas;
    - reparo gradual de danos parciais em edifícios (``repair_zone``);
    - crescimento e decaimento estocástico de zonas residenciais, comerciais e
      industriais segundo demanda (*valves*), tráfego, valor do terreno,
      poluição e energia.
    """

    class B(Enum):
        """Estratégias de simulação de zonas urbanas e grandes edificações."""

        RESIDENTIAL = "RESIDENTIAL"          # Zona residencial (lote livre ou prédio 3x3)
        HOSPITAL_CHURCH = "HOSPITAL_CHURCH"  # Hospital ou igreja sobre área residencial
        COMMERCIAL = "COMMERCIAL"            # Zona comercial (lote livre até arranha-céus)
        INDUSTRIAL = "INDUSTRIAL"            # Zona industrial (lote livre até complexos fabris)
        COAL = "COAL"                        # Usina termelétrica a carvão (4x4)
        NUCLEAR = "NUCLEAR"                  # Usina nuclear (4x4), sujeita a meltdown
        FIRESTATION = "FIRESTATION"          # Corpo de bombeiros (3x3)
        POLICESTATION = "POLICESTATION"      # Delegacia de polícia (3x3)
        STADIUM_EMPTY = "STADIUM_EMPTY"      # Estádio vazio (4x4)
        STADIUM_FULL = "STADIUM_FULL"        # Estádio cheio com partida ativa (4x4)
        AIRPORT = "AIRPORT"                  # Aeroporto (6x6)
        SEAPORT = "SEAPORT"                  # Porto marítimo (4x4)

    def __init__(self, city: Micropolis, behavior: MapScanner.B) -> None:
        """Constrói um processador de zona vinculado à cidade e à estratégia ``behavior``."""
        super().__init__(city)
        self.behavior: MapScanner.B = behavior
        self.traffic: TrafficGen = TrafficGen(city)

    def apply(self) -> None:
        """Despacha a ativação do tile central atual para o método da estratégia ``behavior``."""
        b = self.behavior
        if b == MapScanner.B.RESIDENTIAL:
            self.do_residential()
        elif b == MapScanner.B.HOSPITAL_CHURCH:
            self.do_hospital_church()
        elif b == MapScanner.B.COMMERCIAL:
            self.do_commercial()
        elif b == MapScanner.B.INDUSTRIAL:
            self.do_industrial()
        elif b == MapScanner.B.COAL:
            self.do_coal_power()
        elif b == MapScanner.B.NUCLEAR:
            self.do_nuclear_power()
        elif b == MapScanner.B.FIRESTATION:
            self.do_fire_station()
        elif b == MapScanner.B.POLICESTATION:
            self.do_police_station()
        elif b == MapScanner.B.STADIUM_EMPTY:
            self.do_stadium_empty()
        elif b == MapScanner.B.STADIUM_FULL:
            self.do_stadium_full()
        elif b == MapScanner.B.AIRPORT:
            self.do_airport()
        elif b == MapScanner.B.SEAPORT:
            self.do_seaport()
        else:
            assert False, f"Comportamento de zona desconhecido: {b!r}"

    # -----------------------------------------------------------------------
    # Energia elétrica e construção de zonas
    # -----------------------------------------------------------------------

    def check_zone_power(self) -> bool:
        """
        Atualiza o estado de energia da zona atual e incrementa
        ``powered_zone_count`` ou ``unpowered_zone_count`` no motor.
        """
        zone_pwr_flag = self.set_zone_power()
        if zone_pwr_flag:
            self.city.powered_zone_count += 1
        else:
            self.city.unpowered_zone_count += 1
        return zone_pwr_flag

    def set_zone_power(self) -> bool:
        """
        Sincroniza o bit ``PWRBIT`` do tile central com ``city.has_power``.

        Usinas (``NUCLEAR`` e ``POWERPLANT``) são sempre consideradas energizadas.
        Nas transições de estado, chama ``power_zone`` ou ``shutdown_zone`` para
        atualizar animações e sprites de toda a área da zona.
        """
        old_power = self.city.is_tile_powered(self.xpos, self.ypos)
        new_power = (
            self.tile == NUCLEAR
            or self.tile == POWERPLANT
            or self.city.has_power(self.xpos, self.ypos)
        )

        if new_power and not old_power:
            self.city.set_tile_power(self.xpos, self.ypos, True)
            zone_size = get_zone_size_for(self.tile)
            assert zone_size is not None
            self.city.power_zone(self.xpos, self.ypos, zone_size)
        elif not new_power and old_power:
            self.city.set_tile_power(self.xpos, self.ypos, False)
            zone_size = get_zone_size_for(self.tile)
            assert zone_size is not None
            self.city.shutdown_zone(self.xpos, self.ypos, zone_size)

        return new_power

    def zone_plop(self, base: int) -> bool:
        """
        Posiciona uma zona (normalmente 3x3) centrada em ``(xpos, ypos)`` a partir
        dos metadados ``TileSpec.BuildingInfo`` do tile chave ``base``.

        Retorna ``False`` sem alterar o mapa se alguma célula da pegada sair dos
        limites ou contiver tile indestrutível (enchente, radiação ou fogo).
        """
        assert is_zone_center(base)

        spec = Tiles.get(base)
        assert spec is not None
        bi = spec.get_building_info()
        assert bi is not None
        if bi is None:
            return False

        # Valida toda a pegada (width x height) antes de gravar qualquer célula
        for y in range(self.ypos - 1, self.ypos - 1 + bi.height):
            for x in range(self.xpos - 1, self.xpos - 1 + bi.width):
                if not self.city.test_bounds(x, y):
                    return False
                if is_indestructible2(self.city.get_tile(x, y)):
                    # Tile radioativo, em chamas ou inundado impede a construção
                    return False

        assert len(bi.members) == bi.width * bi.height
        i = 0
        for y in range(self.ypos - 1, self.ypos - 1 + bi.height):
            for x in range(self.xpos - 1, self.xpos - 1 + bi.width):
                self.city.set_tile(x, y, bi.members[i])
                i += 1

        # Atualiza o tile local após sobrescrever o centro da zona
        self.tile = self.city.get_tile(self.xpos, self.ypos)
        self.set_zone_power()
        return True

    # -----------------------------------------------------------------------
    # Usinas, serviços públicos e infraestrutura especial
    # -----------------------------------------------------------------------

    def do_coal_power(self) -> None:
        """Simula uma usina termelétrica a carvão (4x4)."""
        self.check_zone_power()
        self.city.coal_count += 1
        if (self.city.city_time % 8) == 0:
            self.repair_zone(POWERPLANT, 4)

        self.city.power_plants.append(CityLocation(self.xpos, self.ypos))

    def do_nuclear_power(self) -> None:
        """
        Simula uma usina nuclear (4x4), incluindo o sorteio de derretimento
        (*meltdown*) conforme ``city.MLTDWN_TAB[city.game_level]`` quando os
        desastres estão habilitados.
        """
        self.check_zone_power()
        if (
            not self.city.no_disasters
            and self.prng.randrange(self.city.MLTDWN_TAB[self.city.game_level] + 1) == 0
        ):
            self.city.do_meltdown(self.xpos, self.ypos)
            return

        self.city.nuclear_count += 1
        if (self.city.city_time % 8) == 0:
            self.repair_zone(NUCLEAR, 4)

        self.city.power_plants.append(CityLocation(self.xpos, self.ypos))

    def do_fire_station(self) -> None:
        """
        Simula um corpo de bombeiros (3x3), acumulando sua efetividade (reduzida
        pela metade sem energia e novamente sem estrada no perímetro) em
        ``city.fire_st_map`` (escala 1:8).
        """
        power_on = self.check_zone_power()
        self.city.fire_station_count += 1
        if (self.city.city_time % 8) == 0:
            self.repair_zone(FIRESTATION, 3)

        if power_on:
            z = self.city.fire_effect  # Energizada: efetividade integral do orçamento
        else:
            z = int(self.city.fire_effect / 2)  # Sem energia: metade da efetividade

        self.traffic.map_x = self.xpos
        self.traffic.map_y = self.ypos
        if not self.traffic.find_perimeter_road():
            z = int(z / 2)

        self.city.fire_st_map[self.ypos // 8][self.xpos // 8] += z

    def do_police_station(self) -> None:
        """
        Simula uma delegacia de polícia (3x3), acumulando sua efetividade em
        ``city.police_map`` (escala 1:8) com as mesmas penalidades por falta de
        energia elétrica ou de acesso viário no perímetro.
        """
        power_on = self.check_zone_power()
        self.city.police_count += 1
        if (self.city.city_time % 8) == 0:
            self.repair_zone(POLICESTATION, 3)

        if power_on:
            z = self.city.police_effect
        else:
            z = int(self.city.police_effect / 2)

        self.traffic.map_x = self.xpos
        self.traffic.map_y = self.ypos
        if not self.traffic.find_perimeter_road():
            z = int(z / 2)

        self.city.police_map[self.ypos // 8][self.xpos // 8] += z

    def do_stadium_empty(self) -> None:
        """
        Simula um estádio vazio (4x4): repara a cada 16 ciclos e, se energizado,
        inicia partidas a cada 32 ciclos (defasado por ``xpos + ypos``).
        """
        power_on = self.check_zone_power()
        self.city.stadium_count += 1
        if (self.city.city_time % 16) == 0:
            self.repair_zone(STADIUM, 4)

        if power_on:
            if ((self.city.city_time + self.xpos + self.ypos) % 32) == 0:
                self.draw_stadium(FULLSTADIUM)
                self.city.set_tile(self.xpos + 1, self.ypos, FOOTBALLGAME1)
                self.city.set_tile(self.xpos + 1, self.ypos + 1, FOOTBALLGAME2)

    def do_stadium_full(self) -> None:
        """Simula um estádio cheio (4x4), encerrando a partida após 8 ciclos."""
        self.check_zone_power()
        self.city.stadium_count += 1
        if ((self.city.city_time + self.xpos + self.ypos) % 8) == 0:
            self.draw_stadium(STADIUM)

    def do_airport(self) -> None:
        """
        Simula um aeroporto (6x6): repara a cada 8 ciclos e, quando energizado,
        tenta lançar um avião (1/6) e um helicóptero (1/13).
        """
        power_on = self.check_zone_power()
        self.city.airport_count += 1
        if (self.city.city_time % 8) == 0:
            self.repair_zone(AIRPORT, 6)

        if power_on:
            if self.prng.randrange(6) == 0:
                self.city.generate_plane(self.xpos, self.ypos)
            if self.prng.randrange(13) == 0:
                self.city.generate_copter(self.xpos, self.ypos)

    def do_seaport(self) -> None:
        """
        Simula um porto marítimo (4x4): repara a cada 16 ciclos e, se energizado
        e sem navio ativo, gera um novo navio.
        """
        power_on = self.check_zone_power()
        self.city.seaport_count += 1
        if (self.city.city_time % 16) == 0:
            self.repair_zone(PORT, 4)

        if power_on and not self.city.has_sprite(SpriteKind.SHI):
            self.city.generate_ship()

    def make_hospital(self) -> None:
        """
        Constrói automaticamente um hospital ou igreja sobre uma zona residencial
        vazia quando houver demanda (``need_hospital > 0`` ou ``need_church > 0``).
        """
        if self.city.need_hospital > 0:
            self.zone_plop(HOSPITAL)
            self.city.need_hospital = 0

        # FIXME: deveria ser 'elif' para evitar que uma igreja sobrescreva
        # imediatamente o hospital recém-criado (preservado por fidelidade).
        if self.city.need_church > 0:
            self.zone_plop(CHURCH)
            self.city.need_church = 0

    def do_hospital_church(self) -> None:
        """
        Simula hospital ou igreja (3x3): conta, repara a cada 16 ciclos e, em caso
        de excesso (``need_* == -1``), reverte para ``RESCLR`` com chance 1/21.
        """
        self.check_zone_power()
        if self.tile == HOSPITAL:
            self.city.hospital_count += 1
            if self.city.city_time % 16 == 0:
                self.repair_zone(HOSPITAL, 3)
            if self.city.need_hospital == -1:  # Excesso de hospitais na cidade
                if self.prng.randrange(21) == 0:
                    self.zone_plop(RESCLR)
        elif self.tile == CHURCH:
            self.city.church_count += 1
            if self.city.city_time % 16 == 0:
                self.repair_zone(CHURCH, 3)
            if self.city.need_church == -1:  # Excesso de igrejas na cidade
                if self.prng.randrange(21) == 0:
                    self.zone_plop(RESCLR)

    def repair_zone(self, zone_center: int, zone_size: int) -> None:
        """
        Regenera tiles periféricos danificados de uma zona quadrada
        ``zone_size x zone_size`` a partir do tile central preservado em ``(1, 1)``.

        Preserva o centro da zona, tiles animados e tiles indestrutíveis
        (entulho, radiação, fogo ou enchente).
        """
        # A partir do centro em (1, 1), obtém o ID do canto noroeste (0, 0)
        zone_base = zone_center - 1 - zone_size

        for y in range(zone_size):
            for x in range(zone_size):
                xx = self.xpos - 1 + x
                yy = self.ypos - 1 + y

                if self.city.test_bounds(xx, yy):
                    th_ch = self.city.get_tile(xx, yy)
                    if (
                        not is_zone_center(th_ch)
                        and not is_animated(th_ch)
                        and not is_indestructible(th_ch)
                    ):
                        self.city.set_tile(xx, yy, zone_base)
                zone_base += 1

    # -----------------------------------------------------------------------
    # Simulação de zonas R / C / I
    # -----------------------------------------------------------------------

    def do_commercial(self) -> None:
        """
        Simula uma zona comercial: contabiliza população, testa tráfego, rebaixa
        imediatamente se isolada (``traffic_good == -1``) e, em 1/8 dos ciclos,
        avalia crescimento ou decaimento estocástico conforme ``com_valve`` e
        atratividade local.
        """
        power_on = self.check_zone_power()
        self.city.com_zone_count += 1

        tpop = commercial_zone_pop(self.tile)
        self.city.com_pop += tpop

        if tpop > self.prng.randrange(6):
            traffic_good = self.make_traffic(ZoneType.COMMERCIAL)
        else:
            traffic_good = 1

        if traffic_good == -1:
            # Sem acesso viário no perímetro: decai um nível de densidade
            value = self.get_cr_value()
            self._do_commercial_out(tpop, value)
            return

        if self.prng.randrange(8) == 0:
            loc_valve = self.eval_commercial(traffic_good)
            zscore = self.city.com_valve + loc_valve

            if not power_on:
                zscore = -500

            # Crescimento estocástico: exige tráfego bem-sucedido e pontuação acima do limiar
            if (
                traffic_good != 0
                and zscore > -350
                and zscore - 26380 > (self.prng.randrange(0x10000) - 0x8000)
            ):
                value = self.get_cr_value()
                self._do_commercial_in(tpop, value)
                return

            # Decaimento estocástico quando a demanda combinada é baixa ou negativa
            if zscore < 350 and zscore + 26380 < (self.prng.randrange(0x10000) - 0x8000):
                value = self.get_cr_value()
                self._do_commercial_out(tpop, value)

    def do_industrial(self) -> None:
        """
        Simula uma zona industrial: análoga à comercial, mas independente do
        valor do terreno (usa variante visual ``0`` ou ``1``) e capaz de crescer
        mesmo quando ``traffic_good == 0`` (desde que exista estrada no perímetro).
        """
        power_on = self.check_zone_power()
        self.city.ind_zone_count += 1

        tpop = industrial_zone_pop(self.tile)
        self.city.ind_pop += tpop

        if tpop > self.prng.randrange(6):
            traffic_good = self.make_traffic(ZoneType.INDUSTRIAL)
        else:
            traffic_good = 1

        if traffic_good == -1:
            # Sem acesso rodoviário/ferroviário no perímetro: reduz atividade industrial
            self._do_industrial_out(tpop, self.prng.randrange(2))
            return

        if self.prng.randrange(8) == 0:
            loc_valve = self.eval_industrial(traffic_good)
            zscore = self.city.ind_valve + loc_valve

            if not power_on:
                zscore = -500

            if zscore > -350 and zscore - 26380 > (self.prng.randrange(0x10000) - 0x8000):
                value = self.prng.randrange(2)
                self._do_industrial_in(tpop, value)
                return

            if zscore < 350 and zscore + 26380 < (self.prng.randrange(0x10000) - 0x8000):
                value = self.prng.randrange(2)
                self._do_industrial_out(tpop, value)

    def do_residential(self) -> None:
        """
        Simula uma zona residencial: conta casinhas soltas em ``RESCLR`` ou
        população do prédio desenvolvido, testa tráfego e avalia crescimento
        (inclusive surgimento de hospital/igreja em lotes vazios) ou decaimento.
        """
        power_on = self.check_zone_power()
        self.city.res_zone_count += 1

        if self.tile == RESCLR:
            tpop = self.city.do_free_pop(self.xpos, self.ypos)
        else:
            tpop = residential_zone_pop(self.tile)

        self.city.res_pop += tpop

        if tpop > self.prng.randrange(36):
            traffic_good = self.make_traffic(ZoneType.RESIDENTIAL)
        else:
            traffic_good = 1

        if traffic_good == -1:
            # Sem estrada/ferrovia no perímetro: moradores abandonam a zona
            value = self.get_cr_value()
            self._do_residential_out(tpop, value)
            return

        if self.tile == RESCLR or self.prng.randrange(8) == 0:
            loc_valve = self.eval_residential(traffic_good)
            zscore = self.city.res_valve + loc_valve

            if not power_on:
                zscore = -500

            if zscore > -350 and zscore - 26380 > (self.prng.randrange(0x10000) - 0x8000):
                # Zona vazia com demanda positiva pode dar lugar a hospital ou igreja
                if tpop == 0 and self.prng.randrange(4) == 0:
                    self.make_hospital()
                    return

                value = self.get_cr_value()
                self._do_residential_in(tpop, value)
                return

            if zscore < 350 and zscore + 26380 < (self.prng.randrange(0x10000) - 0x8000):
                value = self.get_cr_value()
                self._do_residential_out(tpop, value)

    # -----------------------------------------------------------------------
    # Evolução, decaimento e avaliação local das zonas
    # -----------------------------------------------------------------------

    def eval_lot(self, x: int, y: int) -> int:
        """
        Avalia um lote 1x1 dentro de uma zona residencial aberta (``RESCLR``).

        Retorna ``-1`` se ocupado; caso livre, começa em ``1`` e soma ``+1`` por
        cada vizinho ortogonal que seja estrada ou ferrovia.
        """
        a_tile = self.city.get_tile(x, y)
        if a_tile != DIRT and not is_residential_clear(a_tile):
            return -1

        score = 1
        dx = (0, 1, 0, -1)
        dy = (-1, 0, 1, 0)
        for z in range(4):
            xx = x + dx[z]
            yy = y + dy[z]
            # Procura estrada ou ferrovia adjacente para bonificar o lote
            if self.city.test_bounds(xx, yy):
                tmp = self.city.get_tile(xx, yy)
                if is_road_any(tmp) or is_rail(tmp):
                    score += 1

        return score

    def _build_house(self, value: int) -> None:
        """Constrói uma casa 1x1 no lote periférico melhor pontuado por ``eval_lot``."""
        assert 0 <= value <= 3

        # Deslocamentos dos 8 lotes periféricos (índices 1..8) em torno do centro (0)
        ze_x = (0, -1, 0, 1, -1, 1, -1, 0, 1)
        ze_y = (0, -1, -1, -1, 0, 0, 1, 1, 1)

        best_loc = 0
        hscore = 0

        for z in range(1, 9):
            xx = self.xpos + ze_x[z]
            yy = self.ypos + ze_y[z]

            if self.city.test_bounds(xx, yy):
                score = self.eval_lot(xx, yy)

                if score != 0:
                    if score > hscore:
                        hscore = score
                        best_loc = z

                    # Desempate aleatório para variar a ordem visual de preenchimento
                    if score == hscore and self.prng.randrange(8) == 0:
                        best_loc = z

        if best_loc != 0:
            xx = self.xpos + ze_x[best_loc]
            yy = self.ypos + ze_y[best_loc]
            house_number = value * 3 + self.prng.randrange(3)
            assert 0 <= house_number < 12
            assert self.city.test_bounds(xx, yy)
            self.city.set_tile(xx, yy, HOUSE + house_number)

    def _do_commercial_in(self, pop: int, value: int) -> None:
        """Promove uma zona comercial em 1 nível (até 5) limitado pelo valor do terreno."""
        z = int(self.city.get_land_value(self.xpos, self.ypos) / 32)
        if pop > z:
            return

        if pop < 5:
            self.com_plop(pop, value)
            self.adjust_rog(8)

    def _do_industrial_in(self, pop: int, value: int) -> None:
        """Promove uma zona industrial em 1 nível (até 4)."""
        if pop < 4:
            self.ind_plop(pop, value)
            self.adjust_rog(8)

    def _do_residential_in(self, pop: int, value: int) -> None:
        """
        Promove uma zona residencial (bloqueada sob poluição > 128): constrói
        casas até 8, consolida no primeiro prédio 3x3 se densidade local > 64 e
        evolui o prédio até população 40.
        """
        assert 0 <= value <= 3

        z = self.city.pollution_mem[self.ypos // 2][self.xpos // 2]
        if z > 128:
            return

        if self.tile == RESCLR:
            if pop < 8:
                self._build_house(value)
                self.adjust_rog(1)
                return

            if self.city.get_population_density(self.xpos, self.ypos) > 64:
                self.residential_plop(0, value)
                self.adjust_rog(8)
                return
            return

        if pop < 40:
            self.residential_plop(int(pop / 8) - 1, value)
            self.adjust_rog(8)

    def com_plop(self, density: int, value: int) -> None:
        """Desenha a zona comercial correspondente a ``(density, value)``."""
        base = (value * 5 + density) * 9 + CZB
        self.zone_plop(base)

    def ind_plop(self, density: int, value: int) -> None:
        """Desenha a zona industrial correspondente a ``(density, value)``."""
        base = (value * 4 + density) * 9 + IZB
        self.zone_plop(base)

    def residential_plop(self, density: int, value: int) -> None:
        """Desenha o prédio residencial 3x3 correspondente a ``(density, value)``."""
        base = (value * 4 + density) * 9 + RZB
        self.zone_plop(base)

    def _do_commercial_out(self, pop: int, value: int) -> None:
        """Rebaixa uma zona comercial em 1 nível, revertendo a ``COMCLR`` em ``pop == 1``."""
        if pop > 1:
            self.com_plop(pop - 2, value)
            self.adjust_rog(-8)
        elif pop == 1:
            self.zone_plop(COMCLR)
            self.adjust_rog(-8)

    def _do_industrial_out(self, pop: int, value: int) -> None:
        """Rebaixa uma zona industrial em 1 nível, revertendo a ``INDCLR`` em ``pop == 1``."""
        if pop > 1:
            self.ind_plop(pop - 2, value)
            self.adjust_rog(-8)
        elif pop == 1:
            self.zone_plop(INDCLR)
            self.adjust_rog(-8)

    def _do_residential_out(self, pop: int, value: int) -> None:
        """
        Rebaixa gradualmente uma zona residencial: reduz o prédio 3x3 se ``pop > 16``,
        desmonta para ``RESCLR`` + 8 casas em ``pop == 16``, ou remove 1 casa em
        ``0 < pop < 16``.
        """
        assert 0 <= value < 4

        # Mapeamento de deslocamento de borda da grade 3x3 (ordem coluna-linha)
        brdr = (0, 3, 6, 1, 4, 7, 2, 5, 8)

        if pop == 0:
            return

        if pop > 16:
            # Rebaixa para um prédio residencial 3x3 de menor densidade
            self.residential_plop(int((pop - 24) / 8), value)
            self.adjust_rog(-8)
            return

        if pop == 16:
            # Rebaixa de prédio 3x3 para 8 casinhas individuais ao redor de RESCLR
            pwr = self.city.is_tile_powered(self.xpos, self.ypos)
            self.city.set_tile(self.xpos, self.ypos, RESCLR)
            self.city.set_tile_power(self.xpos, self.ypos, pwr)

            for x in range(self.xpos - 1, self.xpos + 2):
                for y in range(self.ypos - 1, self.ypos + 2):
                    if self.city.test_bounds(x, y):
                        if not (x == self.xpos and y == self.ypos):
                            house_number = value * 3 + self.prng.randrange(3)
                            self.city.set_tile(x, y, HOUSE + house_number)

            self.adjust_rog(-8)
            return

        if pop < 16:
            # Remove uma única casinha individual e restaura a borda vazia de RESCLR
            self.adjust_rog(-1)
            z = 0

            for x in range(self.xpos - 1, self.xpos + 2):
                for y in range(self.ypos - 1, self.ypos + 2):
                    if self.city.test_bounds(x, y):
                        loc = self.city.map[y][x] & LOMASK
                        if LHTHR <= loc <= HHTHR:
                            self.city.set_tile(x, y, brdr[z] + RESCLR - 4)
                            return
                    z += 1

    def eval_commercial(self, traf: int) -> int:
        """Avalia atratividade local comercial (``-3000`` sem tráfego, senão ``com_rate``)."""
        if traf < 0:
            return -3000
        return self.city.com_rate[self.ypos // 8][self.xpos // 8]

    def eval_industrial(self, traf: int) -> int:
        """Avalia atratividade local industrial (``-1000`` sem via, ``0`` caso contrário)."""
        return -1000 if traf < 0 else 0

    def eval_residential(self, traf: int) -> int:
        """
        Avalia atratividade local residencial em ``[-3000, +3000]`` a partir de
        ``valor_do_terreno - poluição``.
        """
        if traf < 0:
            return -3000

        value = self.city.get_land_value(self.xpos, self.ypos)
        value -= self.city.pollution_mem[self.ypos // 2][self.xpos // 2]

        if value < 0:
            value = 0  # Limita inferiormente em 0
        else:
            value *= 32

        if value > 6000:
            value = 6000  # Limita superiormente em 6000

        return value - 3000

    def get_cr_value(self) -> int:
        """
        Classifica a posição residencial/comercial em uma das 4 faixas de valor
        líquido do terreno (``0..3``), descontando a poluição local.
        """
        lval = self.city.get_land_value(self.xpos, self.ypos)
        lval -= self.city.pollution_mem[self.ypos // 2][self.xpos // 2]

        if lval < 30:
            return 0
        if lval < 80:
            return 1
        if lval < 150:
            return 2
        return 3

    def adjust_rog(self, amount: int) -> None:
        """Registra variação populacional recente na matriz ``rate_og_mem`` (escala 1:8)."""
        self.city.rate_og_mem[self.ypos // 8][self.xpos // 8] += 4 * amount

    def draw_stadium(self, zone_center: int) -> None:
        """Desenha os 16 tiles (grade 4x4) de um estádio e mantém seu centro energizado."""
        zone_base = zone_center - 1 - 4

        for y in range(4):
            for x in range(4):
                self.city.set_tile(self.xpos - 1 + x, self.ypos - 1 + y, zone_base)
                zone_base += 1
        self.city.set_tile_power(self.xpos, self.ypos, True)

    def make_traffic(self, zone_type: ZoneType) -> int:
        """Configura e dispara a simulação de rota de tráfego a partir de ``(xpos, ypos)``."""
        self.traffic.map_x = self.xpos
        self.traffic.map_y = self.ypos
        self.traffic.source_zone = zone_type
        return self.traffic.make_traffic()

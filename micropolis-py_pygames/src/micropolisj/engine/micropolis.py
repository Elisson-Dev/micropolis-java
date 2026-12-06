# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Motor principal de simulação urbana do Micropolis (``Micropolis``).

Centraliza todo o estado da cidade (mapa de tiles 1x1, redes de energia,
matrizes espaciais em escalas 2x2, 4x4 e 8x8, finanças, históricos, sprites
móveis e desastres) e coordena o ciclo de simulação em 16 fases.

A camada gráfica (Pygame) chama ``animate()`` periodicamente e se inscreve nos
eventos do motor pelo padrão *Observer* (``add_listener``, ``add_map_listener``,
``add_earthquake_listener``).
"""

from __future__ import annotations

import math
import random
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Dict, List, Optional, Union

from .budget_numbers import BudgetNumbers
from .city_budget import CityBudget
from .city_dimension import CityDimension
from .city_eval import CityEval
from .city_location import CityLocation
from .earthquake_listener import EarthquakeListener
from .game_level import GameLevel
from .map_listener import MapListener
from .map_state import MapState
from .micropolis_message import MicropolisMessage
from .sound import Sound
from .speed import Speed
from .sprite import Sprite
from .sprite_kind import SpriteKind
from .tile_behavior import TileBehavior
from .tile_constants import (
    ALLBITS,
    CHANNEL,
    COMBASE,
    DIRT,
    FIRE,
    FLOOD,
    HHTHR,
    INDBASE,
    LASTZONE,
    LHTHR,
    LOMASK,
    NUCLEAR,
    PORTBASE,
    POWERPLANT,
    PWRBIT,
    RADTILE,
    RESCLR,
    RIVER,
    RUBBLE,
    commercial_zone_pop,
    get_description_number,
    get_pollution_value,
    get_tile_behavior,
    get_zone_size_for,
    industrial_zone_pop,
    is_animated,
    is_arsonable,
    is_combustible,
    is_conductive,
    is_constructed,
    is_floodable,
    is_river_edge,
    is_vulnerable,
    is_zone_center,
    residential_zone_pop,
)
from .tiles import Tiles
from .tool_effect_ifc import ToolEffectIfc
from .zone_status import ZoneStatus


def _round_half_up(x: float) -> int:
    """Arredondamento metade-para-cima (``floor(x + 0.5)``), preservando as fórmulas originais do Micropolis."""
    return math.floor(x + 0.5)


def _trunc_div(a: int, b: int) -> int:
    """Divisão inteira com truncamento em direção a zero (em vez do piso ``//`` do Python para valores negativos)."""
    return int(a / b)


class Micropolis:
    """
    Motor principal da simulação urbana do Micropolis.

    Mantém matrizes em quatro resoluções espaciais:
    - **1x1**: ``map`` (tiles + ``PWRBIT``), ``power_map``;
    - **2x2**: ``land_value_mem``, ``pollution_mem``, ``crime_mem``,
      ``pop_density``, ``trf_density``;
    - **4x4**: ``terrain_mem``;
    - **8x8**: ``rate_og_mem``, ``fire_st_map``, ``fire_rate``, ``police_map``,
      ``police_map_effect``, ``com_rate``.
    """

    DEFAULT_PRNG: random.Random = random.Random()
    DEFAULT_WIDTH: int = 120
    DEFAULT_HEIGHT: int = 100

    VALVERATE: int = 2
    CENSUSRATE: int = 4
    TAXFREQ: int = 48

    POLICE_STATION_MAINTENANCE: int = 100
    FIRE_STATION_MAINTENANCE: int = 100

    TAX_TABLE: tuple[int, ...] = (
        200, 150, 120, 100, 80, 50, 30, 0, -10, -40, -100,
        -150, -200, -250, -300, -350, -400, -450, -500, -550, -600,
    )
    R_LEVELS: tuple[float, ...] = (0.7, 0.9, 1.2)
    F_LEVELS: tuple[float, ...] = (1.4, 1.2, 0.8)
    MLTDWN_TAB: tuple[int, ...] = (30000, 20000, 10000)

    class Listener(ABC):
        """
        Interface do padrão *Observer* para eventos gerais da cidade
        (mensagens, sons, censo, demanda, avaliação, finanças e opções).
        """

        @abstractmethod
        def city_message(
            self, message: MicropolisMessage, loc: Optional[CityLocation]
        ) -> None:
            """Disparado quando a cidade emite uma mensagem ou alerta ao prefeito."""

        @abstractmethod
        def city_sound(self, sound: Sound, loc: CityLocation) -> None:
            """Disparado quando um evento requer reprodução de efeito sonoro."""

        @abstractmethod
        def census_changed(self) -> None:
            """Disparado mensalmente após atualização do censo e gráficos históricos."""

        @abstractmethod
        def demand_changed(self) -> None:
            """Disparado quando as válvulas RCI (``res_valve``/``com_valve``/``ind_valve``) mudam."""

        @abstractmethod
        def evaluation_changed(self) -> None:
            """Disparado anualmente após ``evaluation.city_evaluation()``."""

        @abstractmethod
        def funds_changed(self) -> None:
            """Disparado sempre que o saldo financeiro da prefeitura muda."""

        @abstractmethod
        def options_changed(self) -> None:
            """Disparado quando velocidade, dificuldade ou flags de opções mudam."""

    class History:
        """
        Séries históricas de 10 anos (índices 0..119, mensal) e 120 anos
        (índices 120..239, anual) exibidas em ``GraphsPane`` e salvas em ``.cty``.
        """

        def __init__(self) -> None:
            self.city_time: int = 0
            self.res: List[int] = [0] * 240
            self.com: List[int] = [0] * 240
            self.ind: List[int] = [0] * 240
            self.money: List[int] = [0] * 240
            self.pollution: List[int] = [0] * 240
            self.crime: List[int] = [0] * 240
            self.res_max: int = 0
            self.com_max: int = 0
            self.ind_max: int = 0

    @dataclass
    class FinancialHistory:
        """Registro anual de fechamento financeiro exibido no histórico do orçamento."""

        city_time: int = 0
        total_funds: int = 0
        tax_income: int = 0
        operating_expenses: int = 0

    def __init__(
        self,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        prng: Optional[random.Random] = None,
    ) -> None:
        self.prng: random.Random = prng if prng is not None else self.DEFAULT_PRNG

        # Matrizes espaciais (alocadas em _init_maps)
        self.map: List[List[int]] = []
        self.power_map: List[List[bool]] = []
        self.land_value_mem: List[List[int]] = []
        self.pollution_mem: List[List[int]] = []
        self.crime_mem: List[List[int]] = []
        self.pop_density: List[List[int]] = []
        self.trf_density: List[List[int]] = []
        self.terrain_mem: List[List[int]] = []
        self.rate_og_mem: List[List[int]] = []
        self.fire_st_map: List[List[int]] = []
        self.fire_rate: List[List[int]] = []
        self.police_map: List[List[int]] = []
        self.police_map_effect: List[List[int]] = []
        self.com_rate: List[List[int]] = []

        # Finanças e opções
        self.budget: CityBudget = CityBudget(self)
        self.auto_bulldoze: bool = True
        self.auto_budget: bool = False
        self.sim_speed: Speed = Speed.NORMAL
        self.no_disasters: bool = False
        self.game_level: int = 0
        self.auto_go: bool = False

        # Contadores do censo
        self.powered_zone_count: int = 0
        self.unpowered_zone_count: int = 0
        self.road_total: int = 0
        self.rail_total: int = 0
        self.fire_pop: int = 0
        self.res_zone_count: int = 0
        self.com_zone_count: int = 0
        self.ind_zone_count: int = 0
        self.res_pop: int = 0
        self.com_pop: int = 0
        self.ind_pop: int = 0
        self.hospital_count: int = 0
        self.church_count: int = 0
        self.police_count: int = 0
        self.fire_station_count: int = 0
        self.stadium_count: int = 0
        self.coal_count: int = 0
        self.nuclear_count: int = 0
        self.seaport_count: int = 0
        self.airport_count: int = 0

        self.total_pop: int = 0
        self.last_city_pop: int = 0

        self.last_road_total: int = 0
        self.last_rail_total: int = 0
        self.last_total_pop: int = 0
        self.last_fire_station_count: int = 0
        self.last_police_count: int = 0

        # Coordenadas de máximos e centro de massa
        self.traffic_max_location_x: int = 0
        self.traffic_max_location_y: int = 0
        self.pollution_max_location_x: int = 0
        self.pollution_max_location_y: int = 0
        self.crime_max_location_x: int = 0
        self.crime_max_location_y: int = 0
        self.center_mass_x: int = 0
        self.center_mass_y: int = 0
        self.meltdown_location: Optional[CityLocation] = None
        self.crash_location: Optional[CityLocation] = None

        # Necessidades de equipamentos públicos e médias
        self.need_hospital: int = 0
        self.need_church: int = 0
        self.crime_average: int = 0
        self.pollution_average: int = 0
        self.land_value_average: int = 0
        self.traffic_average: int = 0

        # Válvulas RCI e tetos de crescimento
        self.res_valve: int = 0
        self.com_valve: int = 0
        self.ind_valve: int = 0
        self.res_cap: bool = False
        self.com_cap: bool = False
        self.ind_cap: bool = False
        self.crime_ramp: int = 0
        self.pollute_ramp: int = 0

        # Impostos, financiamento e eficiência
        self.city_tax: int = 7
        self.road_percent: float = 1.0
        self.police_percent: float = 1.0
        self.fire_percent: float = 1.0
        self.tax_effect: int = 7
        self.road_effect: int = 32
        self.police_effect: int = 1000
        self.fire_effect: int = 1000
        self.cash_flow: int = 0

        self.new_power: bool = False
        self.flood_cnt: int = 0
        self.flood_x: int = 0
        self.flood_y: int = 0

        # Relógio e ciclos
        self.city_time: int = 0
        self.scycle: int = 0
        self.fcycle: int = 0
        self.acycle: int = 0

        # Subsistema de avaliação, históricos, sprites e ouvintes
        self.evaluation: CityEval = CityEval(self)
        self.history: Micropolis.History = Micropolis.History()
        self.financial_history: List[Micropolis.FinancialHistory] = []
        self.sprites: List[Sprite] = []
        self.power_plants: List[CityLocation] = []

        self.listeners: List[Micropolis.Listener] = []
        self.map_listeners: List[MapListener] = []
        self.earthquake_listeners: List[EarthquakeListener] = []
        self.tile_behaviors: Dict[str, TileBehavior] = {}

        self._init_maps(width, height)
        self._init_tile_behaviors()

    def _init_maps(self, width: int, height: int) -> None:
        """Aloca todas as matrizes em escalas 1x1, 2x2, 4x4 e 8x8."""
        self.map = [[0] * width for _ in range(height)]
        self.power_map = [[False] * width for _ in range(height)]

        hx = (width + 1) // 2
        hy = (height + 1) // 2
        self.land_value_mem = [[0] * hx for _ in range(hy)]
        self.pollution_mem = [[0] * hx for _ in range(hy)]
        self.crime_mem = [[0] * hx for _ in range(hy)]
        self.pop_density = [[0] * hx for _ in range(hy)]
        self.trf_density = [[0] * hx for _ in range(hy)]

        qx = (width + 3) // 4
        qy = (height + 3) // 4
        self.terrain_mem = [[0] * qx for _ in range(qy)]

        smx = (width + 7) // 8
        smy = (height + 7) // 8
        self.rate_og_mem = [[0] * smx for _ in range(smy)]
        self.fire_st_map = [[0] * smx for _ in range(smy)]
        self.police_map = [[0] * smx for _ in range(smy)]
        self.police_map_effect = [[0] * smx for _ in range(smy)]
        self.fire_rate = [[0] * smx for _ in range(smy)]
        self.com_rate = [[0] * smx for _ in range(smy)]

        self.center_mass_x = hx
        self.center_mass_y = hy

    def _init_tile_behaviors(self) -> None:
        """Inicializa a tabela de despacho de comportamentos de tiles."""
        from .map_scanner import MapScanner
        from .terrain_behavior import TerrainBehavior

        self.tile_behaviors = {
            "FIRE": TerrainBehavior(self, TerrainBehavior.B.FIRE),
            "FLOOD": TerrainBehavior(self, TerrainBehavior.B.FLOOD),
            "RADIOACTIVE": TerrainBehavior(self, TerrainBehavior.B.RADIOACTIVE),
            "ROAD": TerrainBehavior(self, TerrainBehavior.B.ROAD),
            "RAIL": TerrainBehavior(self, TerrainBehavior.B.RAIL),
            "EXPLOSION": TerrainBehavior(self, TerrainBehavior.B.EXPLOSION),
            "RESIDENTIAL": MapScanner(self, MapScanner.B.RESIDENTIAL),
            "HOSPITAL_CHURCH": MapScanner(self, MapScanner.B.HOSPITAL_CHURCH),
            "COMMERCIAL": MapScanner(self, MapScanner.B.COMMERCIAL),
            "INDUSTRIAL": MapScanner(self, MapScanner.B.INDUSTRIAL),
            "COAL": MapScanner(self, MapScanner.B.COAL),
            "NUCLEAR": MapScanner(self, MapScanner.B.NUCLEAR),
            "FIRESTATION": MapScanner(self, MapScanner.B.FIRESTATION),
            "POLICESTATION": MapScanner(self, MapScanner.B.POLICESTATION),
            "STADIUM_EMPTY": MapScanner(self, MapScanner.B.STADIUM_EMPTY),
            "STADIUM_FULL": MapScanner(self, MapScanner.B.STADIUM_FULL),
            "AIRPORT": MapScanner(self, MapScanner.B.AIRPORT),
            "SEAPORT": MapScanner(self, MapScanner.B.SEAPORT),
        }

    # -----------------------------------------------------------------------
    # Finanças
    # -----------------------------------------------------------------------

    def spend(self, amount: int) -> None:
        """Debita (ou credita, se negativo) ``amount`` dos fundos da cidade."""
        self.budget.total_funds -= amount
        self.fire_funds_changed()

    # -----------------------------------------------------------------------
    # Padrão Observer (registro e disparo de eventos)
    # -----------------------------------------------------------------------

    def add_listener(self, listener: Micropolis.Listener) -> None:
        self.listeners.append(listener)

    def remove_listener(self, listener: Micropolis.Listener) -> None:
        if listener in self.listeners:
            self.listeners.remove(listener)

    def add_earthquake_listener(self, listener: EarthquakeListener) -> None:
        self.earthquake_listeners.append(listener)

    def remove_earthquake_listener(self, listener: EarthquakeListener) -> None:
        if listener in self.earthquake_listeners:
            self.earthquake_listeners.remove(listener)

    def add_map_listener(self, listener: MapListener) -> None:
        self.map_listeners.append(listener)

    def remove_map_listener(self, listener: MapListener) -> None:
        if listener in self.map_listeners:
            self.map_listeners.remove(listener)

    def fire_census_changed(self) -> None:
        for l in list(self.listeners):
            l.census_changed()

    def fire_city_message(
        self, message: MicropolisMessage, loc: Optional[CityLocation]
    ) -> None:
        for l in list(self.listeners):
            l.city_message(message, loc)

    def fire_city_sound(self, sound: Sound, loc: CityLocation) -> None:
        for l in list(self.listeners):
            l.city_sound(sound, loc)

    def fire_demand_changed(self) -> None:
        for l in list(self.listeners):
            l.demand_changed()

    def fire_earthquake_started(self) -> None:
        for l in list(self.earthquake_listeners):
            l.earthquake_started()

    def fire_evaluation_changed(self) -> None:
        for l in list(self.listeners):
            l.evaluation_changed()

    def fire_funds_changed(self) -> None:
        for l in list(self.listeners):
            l.funds_changed()

    def fire_map_overlay_data_changed(self, overlay_data_type: MapState) -> None:
        for l in list(self.map_listeners):
            l.map_overlay_data_changed(overlay_data_type)

    def fire_options_changed(self) -> None:
        for l in list(self.listeners):
            l.options_changed()

    def fire_sprite_moved(self, sprite: Sprite) -> None:
        for l in list(self.map_listeners):
            l.sprite_moved(sprite)

    def fire_tile_changed(self, xpos: int, ypos: int) -> None:
        for l in list(self.map_listeners):
            l.tile_changed(xpos, ypos)

    def fire_whole_map_changed(self) -> None:
        for l in list(self.map_listeners):
            l.whole_map_changed()

    # -----------------------------------------------------------------------
    # Acesso e manipulação de tiles
    # -----------------------------------------------------------------------

    def get_width(self) -> int:
        """Retorna a largura do mapa em tiles."""
        return len(self.map[0])

    def get_height(self) -> int:
        """Retorna a altura do mapa em tiles."""
        return len(self.map)

    def get_tile(self, xpos: int, ypos: int) -> int:
        """Retorna o ID puro do tile (mascarado com ``LOMASK``) em ``(xpos, ypos)``."""
        return self.map[ypos][xpos] & LOMASK

    def get_tile_raw(self, xpos: int, ypos: int) -> int:
        """Retorna o valor bruto de 16 bits (ID + flags como ``PWRBIT``)."""
        return self.map[ypos][xpos]

    def is_tile_dozeable_effect(self, eff: ToolEffectIfc) -> bool:
        """Verifica se o tile na origem de ``eff`` pode ser demolido individualmente."""
        my_tile = eff.get_tile(0, 0)
        ts = Tiles.get(my_tile)
        if ts is None:
            return False
        if ts.can_bulldoze:
            return True
        if ts.owner is not None:
            base_tile = eff.get_tile(-ts.owner_offset_x, -ts.owner_offset_y)
            return ts.owner.tile_number != base_tile
        return False

    def is_tile_dozeable(self, xpos: int, ypos: int) -> bool:
        """Verifica se o tile em ``(xpos, ypos)`` pode ser demolido individualmente."""
        from .tool_effect import ToolEffect

        return self.is_tile_dozeable_effect(ToolEffect(self, xpos, ypos))

    def is_tile_powered(self, xpos: int, ypos: int) -> bool:
        """Verifica se o bit ``PWRBIT`` está ativo no tile em ``(xpos, ypos)``."""
        return (self.get_tile_raw(xpos, ypos) & PWRBIT) == PWRBIT

    def set_tile(self, xpos: int, ypos: int, new_tile: int) -> None:
        """
        Define o tile em ``(xpos, ypos)`` (ID puro, limpando ``PWRBIT``) e
        notifica os ``MapListener``s caso o valor mude.
        """
        assert (new_tile & LOMASK) == new_tile, f"Tile inválido com flags: {new_tile}"
        if self.map[ypos][xpos] != new_tile:
            self.map[ypos][xpos] = new_tile
            self.fire_tile_changed(xpos, ypos)

    def set_tile_raw(self, xpos: int, ypos: int, raw_tile: int) -> None:
        """Define o valor bruto de 16 bits (ID + flags como ``PWRBIT``) e notifica."""
        raw_tile &= 0xFFFF
        if self.map[ypos][xpos] != raw_tile:
            self.map[ypos][xpos] = raw_tile
            self.fire_tile_changed(xpos, ypos)

    def set_tile_power(self, xpos: int, ypos: int, power: bool) -> None:
        """Liga ou desliga o bit ``PWRBIT`` em ``(xpos, ypos)`` preservando o ID."""
        self.map[ypos][xpos] = (self.map[ypos][xpos] & (~PWRBIT & 0xFFFF)) | (
            PWRBIT if power else 0
        )

    def test_bounds(self, xpos: int, ypos: int) -> bool:
        """Verifica se ``(xpos, ypos)`` está dentro dos limites do mapa."""
        return 0 <= xpos < self.get_width() and 0 <= ypos < self.get_height()

    def has_power(self, x: int, y: int) -> bool:
        """Consulta ``power_map`` para saber se ``(x, y)`` recebeu energia."""
        return self.power_map[y][x]

    # -----------------------------------------------------------------------
    # Loop de simulação em 16 fases
    # -----------------------------------------------------------------------

    def is_budget_time(self) -> bool:
        """Indica se o próximo tick de ``animate()`` fechará o orçamento anual."""
        return (
            self.city_time != 0
            and (self.city_time % self.TAXFREQ) == 0
            and ((self.fcycle + 1) % 16) == 10
            and ((self.acycle + 1) % 2) == 0
        )

    def step(self) -> None:
        """Avança um passo fino da simulação, executando a fase ``fcycle % 16``."""
        self.fcycle = (self.fcycle + 1) % 1024
        self.simulate(self.fcycle % 16)

    def clear_census(self) -> None:
        """Zera acumuladores do censo e mapas temporários de polícia/bombeiros."""
        self.powered_zone_count = 0
        self.unpowered_zone_count = 0
        self.fire_pop = 0
        self.road_total = 0
        self.rail_total = 0
        self.res_pop = 0
        self.com_pop = 0
        self.ind_pop = 0
        self.res_zone_count = 0
        self.com_zone_count = 0
        self.ind_zone_count = 0
        self.hospital_count = 0
        self.church_count = 0
        self.police_count = 0
        self.fire_station_count = 0
        self.stadium_count = 0
        self.coal_count = 0
        self.nuclear_count = 0
        self.seaport_count = 0
        self.airport_count = 0
        self.power_plants.clear()

        for y in range(len(self.fire_st_map)):
            row_f = self.fire_st_map[y]
            row_p = self.police_map[y]
            for x in range(len(row_f)):
                row_f[x] = 0
                row_p[x] = 0

    def simulate(self, mod16: int) -> None:
        """Executa uma das 16 fases (0..15) do ciclo completo de simulação urbana."""
        band = self.get_width() // 8

        if mod16 == 0:
            self.scycle = (self.scycle + 1) % 1024
            self.city_time += 1
            if self.scycle % 2 == 0:
                self.set_valves()
            self.clear_census()
        elif 1 <= mod16 <= 7:
            self.map_scan((mod16 - 1) * band, mod16 * band)
        elif mod16 == 8:
            self.map_scan(7 * band, self.get_width())
        elif mod16 == 9:
            if self.city_time % self.CENSUSRATE == 0:
                self.take_census()
                if self.city_time % (self.CENSUSRATE * 12) == 0:
                    self.take_census2()
                self.fire_census_changed()

            self.collect_tax_partial()

            if self.city_time % self.TAXFREQ == 0:
                self.collect_tax()
                self.evaluation.city_evaluation()
        elif mod16 == 10:
            if self.scycle % 5 == 0:
                self._dec_rog_mem()
            self._dec_traffic_mem()
            self.fire_map_overlay_data_changed(MapState.TRAFFIC_OVERLAY)
            self.fire_map_overlay_data_changed(MapState.TRANSPORT)
            self.fire_map_overlay_data_changed(MapState.ALL)
            self.fire_map_overlay_data_changed(MapState.RESIDENTIAL)
            self.fire_map_overlay_data_changed(MapState.COMMERCIAL)
            self.fire_map_overlay_data_changed(MapState.INDUSTRIAL)
            self.do_messages()
        elif mod16 == 11:
            self.power_scan()
            self.fire_map_overlay_data_changed(MapState.POWER_OVERLAY)
            self.new_power = True
        elif mod16 == 12:
            self.ptl_scan()
        elif mod16 == 13:
            self.crime_scan()
        elif mod16 == 14:
            self.pop_den_scan()
        elif mod16 == 15:
            self.fire_analysis()
            self.do_disasters()
        else:
            raise ValueError(f"Fase mod16 inválida: {mod16}")

    # -----------------------------------------------------------------------
    # Análises espaciais (densidade populacional, crime, PTL, fogo, energia)
    # -----------------------------------------------------------------------

    def _compute_pop_den(self, x: int, y: int, tile: int) -> int:
        if tile == RESCLR:
            return self.do_free_pop(x, y)
        if tile < COMBASE:
            return residential_zone_pop(tile)
        if tile < INDBASE:
            return commercial_zone_pop(tile) * 8
        if tile < PORTBASE:
            return industrial_zone_pop(tile) * 8
        return 0

    @staticmethod
    def _do_smooth(tem: List[List[int]]) -> List[List[int]]:
        """Filtro de difusão espacial clássico: soma célula + 4 vizinhos ortogonais, divide por 4."""
        h = len(tem)
        w = len(tem[0])
        tem2 = [[0] * w for _ in range(h)]
        for y in range(h):
            row = tem[y]
            out_row = tem2[y]
            for x in range(w):
                z = row[x]
                if x > 0:
                    z += row[x - 1]
                if x + 1 < w:
                    z += row[x + 1]
                if y > 0:
                    z += tem[y - 1][x]
                if y + 1 < h:
                    z += tem[y + 1][x]
                z //= 4
                if z > 255:
                    z = 255
                out_row[x] = z
        return tem2

    def calculate_center_mass(self) -> None:
        """Recalcula o centro de massa urbano delegando para ``pop_den_scan()``."""
        self.pop_den_scan()

    def pop_den_scan(self) -> None:
        """Calcula densidade populacional (2x2), centro de massa e ``com_rate`` (8x8)."""
        xtot = 0
        ytot = 0
        zone_count = 0
        width = self.get_width()
        height = self.get_height()
        hw = (width + 1) // 2
        hh = (height + 1) // 2
        tem = [[0] * hw for _ in range(hh)]

        for x in range(width):
            for y in range(height):
                tile = self.get_tile(x, y)
                if is_zone_center(tile):
                    den = self._compute_pop_den(x, y, tile) * 8
                    if den > 254:
                        den = 254
                    tem[y // 2][x // 2] = den
                    xtot += x
                    ytot += y
                    zone_count += 1

        tem = self._do_smooth(tem)
        tem = self._do_smooth(tem)
        tem = self._do_smooth(tem)

        for y in range(hh):
            for x in range(hw):
                self.pop_density[y][x] = 2 * tem[y][x]

        self._dist_int_market()

        if zone_count != 0:
            self.center_mass_x = xtot // zone_count
            self.center_mass_y = ytot // zone_count
        else:
            self.center_mass_x = hw
            self.center_mass_y = hh

        self.fire_map_overlay_data_changed(MapState.POPDEN_OVERLAY)
        self.fire_map_overlay_data_changed(MapState.GROWTHRATE_OVERLAY)

    def _dist_int_market(self) -> None:
        for y in range(len(self.com_rate)):
            for x in range(len(self.com_rate[y])):
                z = self.get_dis_cc(x * 4, y * 4)
                z //= 4
                self.com_rate[y][x] = 64 - z

    def _dec_rog_mem(self) -> None:
        for y in range(len(self.rate_og_mem)):
            row = self.rate_og_mem[y]
            for x in range(len(row)):
                z = row[x]
                if z == 0:
                    continue
                if z > 0:
                    row[x] = 200 if z > 200 else z - 1
                else:
                    row[x] = -200 if z < -200 else z + 1

    def _dec_traffic_mem(self) -> None:
        for y in range(len(self.trf_density)):
            row = self.trf_density[y]
            for x in range(len(row)):
                z = row[x]
                if z != 0:
                    if z > 200:
                        row[x] = z - 34
                    elif z > 24:
                        row[x] = z - 24
                    else:
                        row[x] = 0

    def crime_scan(self) -> None:
        """Recalcula cobertura policial (8x8) e mapa de criminalidade (2x2)."""
        self.police_map = self._smooth_fire_police_map(self.police_map)
        self.police_map = self._smooth_fire_police_map(self.police_map)
        self.police_map = self._smooth_fire_police_map(self.police_map)

        for sy in range(len(self.police_map)):
            for sx in range(len(self.police_map[sy])):
                self.police_map_effect[sy][sx] = self.police_map[sy][sx]

        count = 0
        total_sum = 0
        cmax = 0
        for hy in range(len(self.land_value_mem)):
            for hx in range(len(self.land_value_mem[hy])):
                val = self.land_value_mem[hy][hx]
                if val != 0:
                    count += 1
                    z = 128 - val + self.pop_density[hy][hx]
                    z = min(300, z)
                    z -= self.police_map[hy // 4][hx // 4]
                    z = max(0, min(250, z))
                    self.crime_mem[hy][hx] = z

                    total_sum += z
                    if z > cmax or (z == cmax and self.prng.randrange(4) == 0):
                        cmax = z
                        self.crime_max_location_x = hx * 2
                        self.crime_max_location_y = hy * 2
                else:
                    self.crime_mem[hy][hx] = 0

        self.crime_average = (total_sum // count) if count != 0 else 0
        self.fire_map_overlay_data_changed(MapState.POLICE_OVERLAY)

    def do_disasters(self) -> None:
        """Controla enchentes ativas e sorteia desastres aleatórios conforme ``game_level``."""
        if self.flood_cnt > 0:
            self.flood_cnt -= 1

        dis_chance = (480, 240, 60)
        if self.no_disasters:
            return

        if self.prng.randrange(dis_chance[self.game_level] + 1) != 0:
            return

        pick = self.prng.randrange(9)
        if pick in (0, 1):
            self.set_fire()
        elif pick in (2, 3):
            self.make_flood()
        elif pick == 4:
            pass
        elif pick == 5:
            self.make_tornado()
        elif pick == 6:
            self.make_earthquake()
        elif pick in (7, 8):
            if self.pollution_average > 60:
                self.make_monster()

    @staticmethod
    def _smooth_fire_police_map(omap: List[List[int]]) -> List[List[int]]:
        sm_x = len(omap[0])
        sm_y = len(omap)
        nmap = [[0] * sm_x for _ in range(sm_y)]
        for sy in range(sm_y):
            for sx in range(sm_x):
                edge = 0
                if sx > 0:
                    edge += omap[sy][sx - 1]
                if sx + 1 < sm_x:
                    edge += omap[sy][sx + 1]
                if sy > 0:
                    edge += omap[sy - 1][sx]
                if sy + 1 < sm_y:
                    edge += omap[sy + 1][sx]
                edge = edge // 4 + omap[sy][sx]
                nmap[sy][sx] = edge // 2
        return nmap

    def fire_analysis(self) -> None:
        """Suaviza cobertura de bombeiros em 3 passagens e atualiza ``fire_rate``."""
        self.fire_st_map = self._smooth_fire_police_map(self.fire_st_map)
        self.fire_st_map = self._smooth_fire_police_map(self.fire_st_map)
        self.fire_st_map = self._smooth_fire_police_map(self.fire_st_map)
        for sy in range(len(self.fire_st_map)):
            for sx in range(len(self.fire_st_map[sy])):
                self.fire_rate[sy][sx] = self.fire_st_map[sy][sx]
        self.fire_map_overlay_data_changed(MapState.FIRE_OVERLAY)

    def _test_for_cond(self, loc: CityLocation, direction: int) -> bool:
        xsave, ysave = loc.x, loc.y
        rv = False
        if self._move_power_location(loc, direction):
            t = self.get_tile(loc.x, loc.y)
            rv = (
                is_conductive(t)
                and t != NUCLEAR
                and t != POWERPLANT
                and not self.has_power(loc.x, loc.y)
            )
        loc.x, loc.y = xsave, ysave
        return rv

    def _move_power_location(self, loc: CityLocation, direction: int) -> bool:
        if direction == 0:  # Norte
            if loc.y > 0:
                loc.y -= 1
                return True
            return False
        if direction == 1:  # Leste
            if loc.x + 1 < self.get_width():
                loc.x += 1
                return True
            return False
        if direction == 2:  # Sul
            if loc.y + 1 < self.get_height():
                loc.y += 1
                return True
            return False
        if direction == 3:  # Oeste
            if loc.x > 0:
                loc.x -= 1
                return True
            return False
        if direction == 4:  # Sem deslocamento
            return True
        return False

    def power_scan(self) -> None:
        """
        Propaga energia elétrica (flood-fill iterativo por pilha) a partir das
        usinas em ``power_plants`` (carvão = 700 tiles, nuclear = 2000 tiles).
        """
        for row in self.power_map:
            for x in range(len(row)):
                row[x] = False

        max_power = self.coal_count * 700 + self.nuclear_count * 2000
        num_power = 0

        while self.power_plants:
            loc = self.power_plants.pop()
            a_dir = 4
            while True:
                num_power += 1
                if num_power > max_power:
                    self.send_message(MicropolisMessage.BROWNOUTS_REPORT)
                    return
                self._move_power_location(loc, a_dir)
                self.power_map[loc.y][loc.x] = True

                con_num = 0
                d = 0
                while d < 4 and con_num < 2:
                    if self._test_for_cond(loc, d):
                        con_num += 1
                        a_dir = d
                    d += 1

                if con_num > 1:
                    self.power_plants.append(CityLocation(loc.x, loc.y))

                if con_num == 0:
                    break

    def add_traffic(self, map_x: int, map_y: int, traffic: int) -> None:
        """Incrementa densidade de tráfego no bloco 2x2 e redireciona o helicóptero se > 240."""
        z = self.trf_density[map_y // 2][map_x // 2] + traffic
        if z > 240 and self.prng.randrange(6) == 0:
            z = 240
            self.traffic_max_location_x = map_x
            self.traffic_max_location_y = map_y
            copter = self.get_sprite(SpriteKind.COP)
            if copter is not None:
                copter.dest_x = map_x  # type: ignore[attr-defined]
                copter.dest_y = map_y  # type: ignore[attr-defined]
        self.trf_density[map_y // 2][map_x // 2] = z

    def get_fire_station_coverage(self, xpos: int, ypos: int) -> int:
        return self.fire_rate[ypos // 8][xpos // 8]

    def get_land_value(self, xpos: int, ypos: int) -> int:
        if self.test_bounds(xpos, ypos):
            return self.land_value_mem[ypos // 2][xpos // 2]
        return 0

    def get_traffic_density(self, xpos: int, ypos: int) -> int:
        if self.test_bounds(xpos, ypos):
            return self.trf_density[ypos // 2][xpos // 2]
        return 0

    def ptl_scan(self) -> None:
        """Varredura de Poluição, Terreno natural e Valor do Terreno (PTL)."""
        width = self.get_width()
        height = self.get_height()
        qx = (width + 3) // 4
        qy = (height + 3) // 4
        qtem = [[0] * qx for _ in range(qy)]

        land_value_total = 0
        land_value_count = 0

        hw = (width + 1) // 2
        hh = (height + 1) // 2
        tem = [[0] * hw for _ in range(hh)]

        for x in range(hw):
            for y in range(hh):
                plevel = 0
                lvflag = 0
                zx = 2 * x
                zy = 2 * y

                for mx in range(zx, min(zx + 2, width)):
                    for my in range(zy, min(zy + 2, height)):
                        tile = self.get_tile(mx, my)
                        if tile != DIRT:
                            if tile < RUBBLE:
                                qtem[y // 2][x // 2] += 15
                                continue
                            plevel += get_pollution_value(tile)
                            if is_constructed(tile):
                                lvflag += 1

                if plevel < 0:
                    plevel = 250
                if plevel > 255:
                    plevel = 255
                tem[y][x] = plevel

                if lvflag != 0:
                    dis = (34 - self.get_dis_cc(x, y)) * 4
                    dis += self.terrain_mem[y // 2][x // 2]
                    dis -= self.pollution_mem[y][x]
                    if self.crime_mem[y][x] > 190:
                        dis -= 20
                    dis = max(1, min(250, dis))
                    self.land_value_mem[y][x] = dis
                    land_value_total += dis
                    land_value_count += 1
                else:
                    self.land_value_mem[y][x] = 0

        self.land_value_average = (
            land_value_total // land_value_count if land_value_count != 0 else 0
        )

        tem = self._do_smooth(tem)
        tem = self._do_smooth(tem)

        pcount = 0
        ptotal = 0
        pmax = 0
        for x in range(hw):
            for y in range(hh):
                z = tem[y][x]
                self.pollution_mem[y][x] = z
                if z != 0:
                    pcount += 1
                    ptotal += z
                    if z > pmax or (z == pmax and self.prng.randrange(4) == 0):
                        pmax = z
                        self.pollution_max_location_x = 2 * x
                        self.pollution_max_location_y = 2 * y

        self.pollution_average = (ptotal // pcount) if pcount != 0 else 0
        self.terrain_mem = self._smooth_terrain(qtem)

        self.fire_map_overlay_data_changed(MapState.POLLUTE_OVERLAY)
        self.fire_map_overlay_data_changed(MapState.LANDVALUE_OVERLAY)

    def get_location_of_max_pollution(self) -> CityLocation:
        return CityLocation(self.pollution_max_location_x, self.pollution_max_location_y)

    def set_valves(self) -> None:
        """Recalcula as válvulas de demanda R/C/I e aplica impostos e travas urbanas."""
        norm_res_pop = self.res_pop / 8.0
        self.total_pop = int(norm_res_pop + self.com_pop + self.ind_pop)

        if norm_res_pop != 0.0:
            employment = (self.history.com[1] + self.history.ind[1]) / norm_res_pop
        else:
            employment = 1.0

        migration = norm_res_pop * (employment - 1.0)
        births = norm_res_pop * 0.02
        projected_res_pop = norm_res_pop + migration + births

        temp = float(self.history.com[1] + self.history.ind[1])
        labor_base = (self.history.res[1] / temp) if temp != 0.0 else 1.0
        labor_base = max(0.0, min(1.3, labor_base))

        internal_market = (norm_res_pop + self.com_pop + self.ind_pop) / 3.7
        projected_com_pop = internal_market * labor_base

        ind_mult = (1.2, 1.1, 0.98)[self.game_level]
        projected_ind_pop = max(5.0, self.ind_pop * labor_base * ind_mult)

        res_ratio = (projected_res_pop / norm_res_pop) if norm_res_pop != 0 else 1.3
        com_ratio = (projected_com_pop / self.com_pop) if self.com_pop != 0 else projected_com_pop
        ind_ratio = (projected_ind_pop / self.ind_pop) if self.ind_pop != 0 else projected_ind_pop

        res_ratio = min(2.0, res_ratio)
        com_ratio = min(2.0, com_ratio)
        ind_ratio = min(2.0, ind_ratio)

        z2 = min(20, max(0, self.tax_effect + self.game_level))
        tax_adj = self.TAX_TABLE[z2]

        res_ratio = (res_ratio - 1.0) * 600.0 + tax_adj
        com_ratio = (com_ratio - 1.0) * 600.0 + tax_adj
        ind_ratio = (ind_ratio - 1.0) * 600.0 + tax_adj

        self.res_valve = max(-2000, min(2000, self.res_valve + int(res_ratio)))
        self.com_valve = max(-1500, min(1500, self.com_valve + int(com_ratio)))
        self.ind_valve = max(-1500, min(1500, self.ind_valve + int(ind_ratio)))

        if self.res_cap and self.res_valve > 0:
            self.res_valve = 0
        if self.com_cap and self.com_valve > 0:
            self.com_valve = 0
        if self.ind_cap and self.ind_valve > 0:
            self.ind_valve = 0

        self.fire_demand_changed()

    @staticmethod
    def _smooth_terrain(qtem: List[List[int]]) -> List[List[int]]:
        qwx = len(qtem[0])
        qwy = len(qtem)
        mem = [[0] * qwx for _ in range(qwy)]
        for y in range(qwy):
            for x in range(qwx):
                z = 0
                if x > 0:
                    z += qtem[y][x - 1]
                if x + 1 < qwx:
                    z += qtem[y][x + 1]
                if y > 0:
                    z += qtem[y - 1][x]
                if y + 1 < qwy:
                    z += qtem[y + 1][x]
                mem[y][x] = z // 4 + qtem[y][x] // 2
        return mem

    def get_dis_cc(self, x: int, y: int) -> int:
        """Distância de Manhattan em escala 2x2 até o centro de massa (teto 32)."""
        xdis = abs(x - self.center_mass_x // 2)
        ydis = abs(y - self.center_mass_y // 2)
        return min(32, xdis + ydis)

    # -----------------------------------------------------------------------
    # Varredura de tiles
    # -----------------------------------------------------------------------

    def map_scan(self, x0: int, x1: int) -> None:
        height = self.get_height()
        for x in range(x0, x1):
            for y in range(height):
                self.map_scan_tile(x, y)

    def map_scan_tile(self, xpos: int, ypos: int) -> None:
        tile = self.get_tile(xpos, ypos)
        behavior_str = get_tile_behavior(tile)
        if behavior_str is None:
            return
        behavior = self.tile_behaviors.get(behavior_str)
        if behavior is not None:
            behavior.process_tile(xpos, ypos)
        else:
            raise ValueError(f"Comportamento desconhecido: {behavior_str}")

    # -----------------------------------------------------------------------
    # Sprites de transporte
    # -----------------------------------------------------------------------

    def generate_ship(self) -> None:
        from .ship_sprite import ShipSprite

        edge = self.prng.randrange(4)
        w = self.get_width()
        h = self.get_height()

        if edge == 0:
            for x in range(4, w - 2):
                if self.get_tile(x, 0) == CHANNEL:
                    self.make_ship_at(x, 0, ShipSprite.NORTH_EDGE)
                    return
        elif edge == 1:
            for y in range(1, h - 2):
                if self.get_tile(0, y) == CHANNEL:
                    self.make_ship_at(0, y, ShipSprite.EAST_EDGE)
                    return
        elif edge == 2:
            for x in range(4, w - 2):
                if self.get_tile(x, h - 1) == CHANNEL:
                    self.make_ship_at(x, h - 1, ShipSprite.SOUTH_EDGE)
                    return
        else:
            for y in range(1, h - 2):
                if self.get_tile(w - 1, y) == CHANNEL:
                    self.make_ship_at(w - 1, y, ShipSprite.EAST_EDGE)
                    return

    def get_sprite(self, kind: SpriteKind) -> Optional[Sprite]:
        for s in self.sprites:
            if s.kind == kind:
                return s
        return None

    def has_sprite(self, kind: SpriteKind) -> bool:
        return self.get_sprite(kind) is not None

    def make_ship_at(self, xpos: int, ypos: int, edge: int) -> None:
        from .ship_sprite import ShipSprite

        assert not self.has_sprite(SpriteKind.SHI)
        self.sprites.append(ShipSprite(self, xpos, ypos, edge))

    def generate_copter(self, xpos: int, ypos: int) -> None:
        from .helicopter_sprite import HelicopterSprite

        if not self.has_sprite(SpriteKind.COP):
            self.sprites.append(HelicopterSprite(self, xpos, ypos))

    def generate_plane(self, xpos: int, ypos: int) -> None:
        from .airplane_sprite import AirplaneSprite

        if not self.has_sprite(SpriteKind.AIR):
            self.sprites.append(AirplaneSprite(self, xpos, ypos))

    def generate_train(self, xpos: int, ypos: int) -> None:
        from .train_sprite import TrainSprite

        if (
            self.total_pop > 20
            and not self.has_sprite(SpriteKind.TRA)
            and self.prng.randrange(26) == 0
        ):
            self.sprites.append(TrainSprite(self, xpos, ypos))

    # -----------------------------------------------------------------------
    # Censo, impostos e orçamento
    # -----------------------------------------------------------------------

    def do_free_pop(self, xpos: int, ypos: int) -> int:
        count = 0
        for x in range(xpos - 1, xpos + 2):
            for y in range(ypos - 1, ypos + 2):
                if self.test_bounds(x, y):
                    loc = self.get_tile(x, y)
                    if LHTHR <= loc <= HHTHR:
                        count += 1
        return count

    def take_census(self) -> None:
        h = self.history
        res_max = 0
        com_max = 0
        ind_max = 0

        for i in range(118, -1, -1):
            if h.res[i] > res_max:
                res_max = h.res[i]
            if h.com[i] > com_max:
                com_max = h.com[i]
            if h.ind[i] > ind_max:
                ind_max = h.ind[i]

            h.res[i + 1] = h.res[i]
            h.com[i + 1] = h.com[i]
            h.ind[i + 1] = h.ind[i]
            h.crime[i + 1] = h.crime[i]
            h.pollution[i + 1] = h.pollution[i]
            h.money[i + 1] = h.money[i]

        h.res_max = res_max
        h.com_max = com_max
        h.ind_max = ind_max

        h.res[0] = self.res_pop // 8
        h.com[0] = self.com_pop
        h.ind[0] = self.ind_pop

        self.crime_ramp += _trunc_div(self.crime_average - self.crime_ramp, 4)
        h.crime[0] = min(255, self.crime_ramp)

        self.pollute_ramp += _trunc_div(self.pollution_average - self.pollute_ramp, 4)
        h.pollution[0] = min(255, self.pollute_ramp)

        money_scaled = _trunc_div(self.cash_flow, 20) + 128
        h.money[0] = max(0, min(255, money_scaled))
        h.city_time = self.city_time

        threshold = self.res_pop // 256
        if self.hospital_count < threshold:
            self.need_hospital = 1
        elif self.hospital_count > threshold:
            self.need_hospital = -1
        else:
            self.need_hospital = 0

        if self.church_count < threshold:
            self.need_church = 1
        elif self.church_count > threshold:
            self.need_church = -1
        else:
            self.need_church = 0

    def take_census2(self) -> None:
        h = self.history
        for i in range(238, 119, -1):
            h.res[i + 1] = h.res[i]
            h.com[i + 1] = h.com[i]
            h.ind[i + 1] = h.ind[i]
            h.crime[i + 1] = h.crime[i]
            h.pollution[i + 1] = h.pollution[i]
            h.money[i + 1] = h.money[i]

        h.res[120] = self.res_pop // 8
        h.com[120] = self.com_pop
        h.ind[120] = self.ind_pop
        h.crime[120] = h.crime[0]
        h.pollution[120] = h.pollution[0]
        h.money[120] = h.money[0]

    def collect_tax_partial(self) -> None:
        self.last_road_total = self.road_total
        self.last_rail_total = self.rail_total
        self.last_total_pop = self.total_pop
        self.last_fire_station_count = self.fire_station_count
        self.last_police_count = self.police_count

        b = self.generate_budget()

        self.budget.tax_fund += b.tax_income
        self.budget.road_fund_escrow -= b.road_funded
        self.budget.fire_fund_escrow -= b.fire_funded
        self.budget.police_fund_escrow -= b.police_funded

        self.tax_effect = b.tax_rate
        self.road_effect = (
            math.floor(32.0 * b.road_funded / b.road_request)
            if b.road_request != 0
            else 32
        )
        self.police_effect = (
            math.floor(1000.0 * b.police_funded / b.police_request)
            if b.police_request != 0
            else 1000
        )
        self.fire_effect = (
            math.floor(1000.0 * b.fire_funded / b.fire_request)
            if b.fire_request != 0
            else 1000
        )

    def collect_tax(self) -> None:
        revenue = _trunc_div(self.budget.tax_fund, self.TAXFREQ)
        expenses = _trunc_div(
            -(
                self.budget.road_fund_escrow
                + self.budget.fire_fund_escrow
                + self.budget.police_fund_escrow
            ),
            self.TAXFREQ,
        )

        hist = Micropolis.FinancialHistory(
            city_time=self.city_time,
            tax_income=revenue,
            operating_expenses=expenses,
        )

        self.cash_flow = revenue - expenses
        self.spend(-self.cash_flow)

        hist.total_funds = self.budget.total_funds
        self.financial_history.insert(0, hist)

        self.budget.tax_fund = 0
        self.budget.road_fund_escrow = 0
        self.budget.fire_fund_escrow = 0
        self.budget.police_fund_escrow = 0

    def generate_budget(self) -> BudgetNumbers:
        """
        Gera a previsão orçamentária anual priorizando despesas na ordem:
        1. Estradas/Ferrovias -> 2. Bombeiros -> 3. Polícia.
        """
        b = BudgetNumbers()
        b.tax_rate = max(0, self.city_tax)
        b.road_percent = max(0.0, self.road_percent)
        b.fire_percent = max(0.0, self.fire_percent)
        b.police_percent = max(0.0, self.police_percent)

        b.previous_balance = self.budget.total_funds
        b.tax_income = _round_half_up(
            _trunc_div(self.last_total_pop * self.land_value_average, 120)
            * b.tax_rate
            * self.F_LEVELS[self.game_level]
        )
        b.tax_income = max(0, b.tax_income)

        b.road_request = _round_half_up(
            (self.last_road_total + self.last_rail_total * 2) * self.R_LEVELS[self.game_level]
        )
        b.fire_request = self.FIRE_STATION_MAINTENANCE * self.last_fire_station_count
        b.police_request = self.POLICE_STATION_MAINTENANCE * self.last_police_count

        b.road_funded = _round_half_up(b.road_request * b.road_percent)
        b.fire_funded = _round_half_up(b.fire_request * b.fire_percent)
        b.police_funded = _round_half_up(b.police_request * b.police_percent)

        # Proteção contra saldo negativo (garante que a alocação de verba nunca fique abaixo de zero)
        yum_duckets = max(0, self.budget.total_funds + b.tax_income)

        if yum_duckets >= b.road_funded:
            yum_duckets -= b.road_funded
            if yum_duckets >= b.fire_funded:
                yum_duckets -= b.fire_funded
                if yum_duckets >= b.police_funded:
                    yum_duckets -= b.police_funded
                else:
                    b.police_funded = yum_duckets
                    b.police_percent = (
                        b.police_funded / b.police_request if b.police_request != 0 else 0.0
                    )
                    yum_duckets = 0
            else:
                b.fire_funded = yum_duckets
                b.fire_percent = (
                    b.fire_funded / b.fire_request if b.fire_request != 0 else 0.0
                )
                b.police_funded = 0
                b.police_percent = 0.0
                yum_duckets = 0
        else:
            b.road_funded = yum_duckets
            b.road_percent = (
                b.road_funded / b.road_request if b.road_request != 0 else 0.0
            )
            b.fire_funded = 0
            b.fire_percent = 0.0
            b.police_funded = 0
            b.police_percent = 0.0

        b.operating_expenses = b.road_funded + b.fire_funded + b.police_funded
        b.new_balance = b.previous_balance + b.tax_income - b.operating_expenses
        return b

    def get_population_density(self, xpos: int, ypos: int) -> int:
        return self.pop_density[ypos // 2][xpos // 2]

    # -----------------------------------------------------------------------
    # Desastres
    # -----------------------------------------------------------------------

    def do_meltdown(self, xpos: int, ypos: int) -> None:
        """Executa fusão nuclear na usina centrada em ``(xpos, ypos)``."""
        self.meltdown_location = CityLocation(xpos, ypos)

        self.make_explosion(xpos - 1, ypos - 1)
        self.make_explosion(xpos - 1, ypos + 2)
        self.make_explosion(xpos + 2, ypos - 1)
        self.make_explosion(xpos + 2, ypos + 2)

        for x in range(xpos - 1, xpos + 3):
            for y in range(ypos - 1, ypos + 3):
                if self.test_bounds(x, y):
                    self.set_tile(x, y, FIRE + self.prng.randrange(4))

        for _ in range(200):
            x = xpos - 20 + self.prng.randrange(41)
            y = ypos - 15 + self.prng.randrange(31)
            if not self.test_bounds(x, y):
                continue
            t = self.get_tile(x, y)
            if is_zone_center(t):
                continue
            if is_combustible(t) or t == DIRT:
                self.set_tile(x, y, RADTILE)

        self.clear_mes()
        self.send_message_at(MicropolisMessage.MELTDOWN_REPORT, xpos, ypos)

    def make_earthquake(self) -> None:
        self.make_sound(self.center_mass_x, self.center_mass_y, Sound.EXPLOSION_LOW)
        self.fire_earthquake_started()
        self.send_message_at(
            MicropolisMessage.EARTHQUAKE_REPORT, self.center_mass_x, self.center_mass_y
        )

        duration = self.prng.randrange(701) + 300
        w = self.get_width()
        h = self.get_height()
        for _ in range(duration):
            x = self.prng.randrange(w)
            y = self.prng.randrange(h)
            if is_vulnerable(self.get_tile(x, y)):
                if self.prng.randrange(4) != 0:
                    self.set_tile(x, y, RUBBLE + self.prng.randrange(4))
                else:
                    self.set_tile(x, y, FIRE + self.prng.randrange(8))

    def set_fire(self) -> None:
        x = self.prng.randrange(self.get_width())
        y = self.prng.randrange(self.get_height())
        t = self.get_tile(x, y)
        if is_arsonable(t):
            self.set_tile(x, y, FIRE + self.prng.randrange(8))
            self.crash_location = CityLocation(x, y)
            self.send_message_at(MicropolisMessage.FIRE_REPORT, x, y)

    def make_fire(self) -> None:
        w = self.get_width()
        h = self.get_height()
        for _ in range(40):
            x = self.prng.randrange(w)
            y = self.prng.randrange(h)
            tile = self.get_tile(x, y)
            if not is_zone_center(tile) and is_combustible(tile):
                if 21 < tile < LASTZONE:
                    self.set_tile(x, y, FIRE + self.prng.randrange(8))
                    self.send_message_at(MicropolisMessage.FIRE_REPORT, x, y)
                    return

    def make_meltdown(self) -> bool:
        candidates: List[CityLocation] = []
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                if self.get_tile(x, y) == NUCLEAR:
                    candidates.append(CityLocation(x, y))
        if not candidates:
            return False
        p = candidates[self.prng.randrange(len(candidates))]
        self.do_meltdown(p.x, p.y)
        return True

    def make_monster(self) -> None:
        monster = self.get_sprite(SpriteKind.GOD)
        if monster is not None:
            monster.sound_count = 1  # type: ignore[attr-defined]
            monster.count = 1000  # type: ignore[attr-defined]
            monster.flag = False  # type: ignore[attr-defined]
            monster.dest_x = self.pollution_max_location_x  # type: ignore[attr-defined]
            monster.dest_y = self.pollution_max_location_y  # type: ignore[attr-defined]
            return

        w = self.get_width()
        h = self.get_height()
        for _ in range(300):
            x = self.prng.randrange(max(1, w - 19)) + min(10, w // 2)
            y = self.prng.randrange(max(1, h - 9)) + min(5, h // 2)
            if self.test_bounds(x, y) and self.get_tile(x, y) == RIVER:
                self.make_monster_at(x, y)
                return
        self.make_monster_at(w // 2, h // 2)

    def make_monster_at(self, xpos: int, ypos: int) -> None:
        from .monster_sprite import MonsterSprite

        assert not self.has_sprite(SpriteKind.GOD)
        self.sprites.append(MonsterSprite(self, xpos, ypos))
        self.send_message_at(MicropolisMessage.MONSTER_REPORT, xpos, ypos)

    def make_tornado(self) -> None:
        from .tornado_sprite import TornadoSprite

        tornado = self.get_sprite(SpriteKind.TOR)
        if tornado is not None:
            tornado.count = 200  # type: ignore[attr-defined]
            return

        w = self.get_width()
        h = self.get_height()
        xpos = self.prng.randrange(max(1, w - 19)) + min(10, w // 2)
        ypos = self.prng.randrange(max(1, h - 19)) + min(10, h // 2)
        self.sprites.append(TornadoSprite(self, xpos, ypos))
        self.send_message_at(MicropolisMessage.TORNADO_REPORT, xpos, ypos)

    def make_flood(self) -> None:
        dx = (0, 1, 0, -1)
        dy = (-1, 0, 1, 0)
        w = self.get_width()
        h = self.get_height()
        for _ in range(300):
            x = self.prng.randrange(w)
            y = self.prng.randrange(h)
            if is_river_edge(self.get_tile(x, y)):
                for t in range(4):
                    xx = x + dx[t]
                    yy = y + dy[t]
                    if self.test_bounds(xx, yy):
                        c = self.get_tile(xx, yy)
                        if is_floodable(c):
                            self.set_tile(xx, yy, FLOOD)
                            self.flood_cnt = 30
                            self.send_message_at(MicropolisMessage.FLOOD_REPORT, xx, yy)
                            self.flood_x = xx
                            self.flood_y = yy
                            return

    # -----------------------------------------------------------------------
    # Persistência binária .cty (big-endian, 27.120 bytes + cabeçalho 128 B)
    # -----------------------------------------------------------------------

    @staticmethod
    def _read_exact(stream: BinaryIO, n: int) -> bytes:
        data = stream.read(n)
        if len(data) != n:
            raise EOFError(f"Fim inesperado de arquivo .cty (esperados {n} bytes, lidos {len(data)})")
        return data

    def _load_history_array(self, array: List[int], stream: BinaryIO) -> None:
        values = struct.unpack(">240h", self._read_exact(stream, 480))
        array[:] = list(values)

    def _write_history_array(self, array: List[int], stream: BinaryIO) -> None:
        clamped = [max(-32768, min(32767, int(v))) for v in array[:240]]
        stream.write(struct.pack(">240h", *clamped))

    def _load_misc(self, stream: BinaryIO) -> None:
        raw = self._read_exact(stream, 240)

        def s16(word_idx: int) -> int:
            return struct.unpack_from(">h", raw, word_idx * 2)[0]

        def s32(word_idx: int) -> int:
            return struct.unpack_from(">i", raw, word_idx * 2)[0]

        self.res_pop = s16(2)
        self.com_pop = s16(3)
        self.ind_pop = s16(4)
        self.res_valve = s16(5)
        self.com_valve = s16(6)
        self.ind_valve = s16(7)
        self.city_time = s32(8)
        self.crime_ramp = s16(10)
        self.pollute_ramp = s16(11)
        self.land_value_average = s16(12)
        self.crime_average = s16(13)
        self.pollution_average = s16(14)
        self.game_level = s16(15)
        self.evaluation.city_class = s16(16)
        self.evaluation.city_score = s16(17)

        self.budget.total_funds = s32(50)
        self.auto_bulldoze = s16(52) != 0
        self.auto_budget = s16(53) != 0
        self.auto_go = s16(54) != 0
        self.city_tax = s16(56)
        self.tax_effect = self.city_tax
        sim_speed_int = s16(57)
        self.sim_speed = Speed.from_ordinal(sim_speed_int) if 0 <= sim_speed_int <= 4 else Speed.NORMAL

        self.police_percent = s32(58) / 65536.0
        self.fire_percent = s32(60) / 65536.0
        self.road_percent = s32(62) / 65536.0

        # Sanitização defensiva
        if self.city_time < 0:
            self.city_time = 0
        if not (0 <= self.city_tax <= 20):
            self.city_tax = 7
        if not (0 <= self.game_level <= 2):
            self.game_level = 0
        if not (0 <= self.evaluation.city_class <= 5):
            self.evaluation.city_class = 0
        if not (1 <= self.evaluation.city_score <= 999):
            self.evaluation.city_score = 500

        self.res_cap = False
        self.com_cap = False
        self.ind_cap = False

    def _write_misc(self, stream: BinaryIO) -> None:
        buf = bytearray(240)

        def w16(word_idx: int, val: int) -> None:
            struct.pack_into(">h", buf, word_idx * 2, max(-32768, min(32767, int(val))))

        def w32(word_idx: int, val: int) -> None:
            struct.pack_into(">i", buf, word_idx * 2, max(-2147483648, min(2147483647, int(val))))

        w16(2, self.res_pop)
        w16(3, self.com_pop)
        w16(4, self.ind_pop)
        w16(5, self.res_valve)
        w16(6, self.com_valve)
        w16(7, self.ind_valve)
        w32(8, self.city_time)
        w16(10, self.crime_ramp)
        w16(11, self.pollute_ramp)
        w16(12, self.land_value_average)
        w16(13, self.crime_average)
        w16(14, self.pollution_average)
        w16(15, self.game_level)
        w16(16, self.evaluation.city_class)
        w16(17, self.evaluation.city_score)
        w32(50, self.budget.total_funds)
        w16(52, 1 if self.auto_bulldoze else 0)
        w16(53, 1 if self.auto_budget else 0)
        w16(54, 1 if self.auto_go else 0)
        w16(55, 1)  # userSoundOn
        w16(56, self.city_tax)
        w16(57, self.sim_speed.ordinal)
        w32(58, int(self.police_percent * 65536))
        w32(60, int(self.fire_percent * 65536))
        w32(62, int(self.road_percent * 65536))

        stream.write(buf)

    def _load_map(self, stream: BinaryIO) -> None:
        raw = self._read_exact(stream, self.DEFAULT_WIDTH * self.DEFAULT_HEIGHT * 2)
        words = struct.unpack(f">{self.DEFAULT_WIDTH * self.DEFAULT_HEIGHT}H", raw)
        idx = 0
        clear_mask = ~(1024 | 2048 | 4096 | 8192 | 16384) & 0xFFFF
        for x in range(self.DEFAULT_WIDTH):
            for y in range(self.DEFAULT_HEIGHT):
                self.map[y][x] = words[idx] & clear_mask
                idx += 1

    def _write_map(self, stream: BinaryIO) -> None:
        words: List[int] = []
        for x in range(self.DEFAULT_WIDTH):
            for y in range(self.DEFAULT_HEIGHT):
                z = self.map[y][x]
                tile_id = z & LOMASK
                if is_conductive(tile_id):
                    z |= 16384  # CONDBIT
                if is_combustible(tile_id):
                    z |= 8192   # BURNBIT
                if self.is_tile_dozeable(x, y):
                    z |= 4096   # BULLBIT
                if is_animated(tile_id):
                    z |= 2048   # ANIMBIT
                if is_zone_center(tile_id):
                    z |= 1024   # ZONEBIT
                words.append(z & 0xFFFF)
        stream.write(struct.pack(f">{len(words)}H", *words))

    def check_power_map(self) -> None:
        """Localiza usinas no mapa e reconstrói ``power_map`` imediatamente."""
        self.coal_count = 0
        self.nuclear_count = 0
        self.power_plants.clear()
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                tile = self.get_tile(x, y)
                if tile == NUCLEAR:
                    self.nuclear_count += 1
                    self.power_plants.append(CityLocation(x, y))
                elif tile == POWERPLANT:
                    self.coal_count += 1
                    self.power_plants.append(CityLocation(x, y))
        self.power_scan()
        self.new_power = True

    def load(self, path: Union[str, Path]) -> None:
        """Carrega cidade salva no formato ``.cty`` (detectando cabeçalho extra de 128 B)."""
        p = Path(path)
        size = p.stat().st_size
        with p.open("rb") as fh:
            if size > 27120:
                self._read_exact(fh, 128)
            self.load_stream(fh)

    def load_stream(self, stream: BinaryIO) -> None:
        """Carrega os 27.120 bytes do formato ``.cty`` a partir de um fluxo binário."""
        self._load_history_array(self.history.res, stream)
        self._load_history_array(self.history.com, stream)
        self._load_history_array(self.history.ind, stream)
        self._load_history_array(self.history.crime, stream)
        self._load_history_array(self.history.pollution, stream)
        self._load_history_array(self.history.money, stream)
        self._load_misc(stream)
        self._load_map(stream)

        self.sprites.clear()
        self.check_power_map()
        self.fire_whole_map_changed()
        self.fire_demand_changed()
        self.fire_funds_changed()

    def save(self, path: Union[str, Path]) -> None:
        """Salva a cidade atual em arquivo binário ``.cty``."""
        p = Path(path)
        with p.open("wb") as fh:
            self.save_stream(fh)

    def save_stream(self, stream: BinaryIO) -> None:
        """Serializa a cidade no formato ``.cty`` para um fluxo binário."""
        self._write_history_array(self.history.res, stream)
        self._write_history_array(self.history.com, stream)
        self._write_history_array(self.history.ind, stream)
        self._write_history_array(self.history.crime, stream)
        self._write_history_array(self.history.pollution, stream)
        self._write_history_array(self.history.money, stream)
        self._write_misc(stream)
        self._write_map(stream)

    # -----------------------------------------------------------------------
    # Opções, loop animate(), sprites e animação de tiles
    # -----------------------------------------------------------------------

    def toggle_auto_budget(self) -> None:
        self.auto_budget = not self.auto_budget
        self.fire_options_changed()

    def toggle_auto_bulldoze(self) -> None:
        self.auto_bulldoze = not self.auto_bulldoze
        self.fire_options_changed()

    def toggle_disasters(self) -> None:
        self.no_disasters = not self.no_disasters
        self.fire_options_changed()

    def set_speed(self, new_speed: Speed) -> None:
        self.sim_speed = new_speed
        self.fire_options_changed()

    def animate(self) -> None:
        """Avança 1 tick de animação; em quadros pares executa 1 passo de simulação."""
        self.acycle = (self.acycle + 1) % 960
        if self.acycle % 2 == 0:
            self.step()
        self.move_objects()
        self.animate_tiles()

    def all_sprites(self) -> List[Sprite]:
        return list(self.sprites)

    def move_objects(self) -> None:
        for sprite in self.all_sprites():
            sprite.move()
            if sprite.frame == 0 and sprite in self.sprites:
                self.sprites.remove(sprite)

    def animate_tiles(self) -> None:
        """Avança em 1 quadro todos os tiles que possuem ``spec.anim_next``."""
        anim_table = Tiles.get_anim_next_table()
        if not anim_table:
            return
        lomask = LOMASK
        allbits = ALLBITS
        has_listeners = bool(self.map_listeners)
        for y, row in enumerate(self.map):
            for x, tile_value in enumerate(row):
                next_id = anim_table.get(tile_value & lomask)
                if next_id is not None:
                    new_raw = next_id | (tile_value & allbits)
                    if row[x] != new_raw:
                        row[x] = new_raw
                        if has_listeners:
                            self.fire_tile_changed(x, y)

    def get_city_population(self) -> int:
        return self.last_city_pop

    def make_sound(self, x: int, y: int, sound: Sound) -> None:
        self.fire_city_sound(sound, CityLocation(x, y))

    # -----------------------------------------------------------------------
    # Ciclo de vida de zonas e explosões
    # -----------------------------------------------------------------------

    def kill_zone(self, xpos: int, ypos: int, zone_tile: int) -> None:
        self.rate_og_mem[ypos // 8][xpos // 8] -= 20
        assert is_zone_center(zone_tile)
        dim = get_zone_size_for(zone_tile)
        assert dim is not None and dim.width >= 3 and dim.height >= 3
        self.shutdown_zone(xpos, ypos, dim)

    def power_zone(self, xpos: int, ypos: int, zone_size: CityDimension) -> None:
        assert zone_size.width >= 3 and zone_size.height >= 3
        for dx in range(zone_size.width):
            for dy in range(zone_size.height):
                x = xpos - 1 + dx
                y = ypos - 1 + dy
                if not self.test_bounds(x, y):
                    continue
                tile = self.get_tile_raw(x, y)
                ts = Tiles.get(tile & LOMASK)
                if ts is not None and ts.on_power is not None:
                    self.set_tile_raw(x, y, ts.on_power.tile_number | (tile & ALLBITS))

    def shutdown_zone(self, xpos: int, ypos: int, zone_size: CityDimension) -> None:
        assert zone_size.width >= 3 and zone_size.height >= 3
        for dx in range(zone_size.width):
            for dy in range(zone_size.height):
                x = xpos - 1 + dx
                y = ypos - 1 + dy
                if not self.test_bounds(x, y):
                    continue
                tile = self.get_tile_raw(x, y)
                ts = Tiles.get(tile & LOMASK)
                if ts is not None and ts.on_shutdown is not None:
                    self.set_tile_raw(x, y, ts.on_shutdown.tile_number | (tile & ALLBITS))

    def make_explosion(self, xpos: int, ypos: int) -> None:
        self.make_explosion_at(xpos * 16 + 8, ypos * 16 + 8)

    def make_explosion_at(self, x: int, y: int) -> None:
        from .explosion_sprite import ExplosionSprite

        self.sprites.append(ExplosionSprite(self, x, y))

    # -----------------------------------------------------------------------
    # Marcos populacionais, mensagens periódicas e Query Tool
    # -----------------------------------------------------------------------

    def check_growth(self) -> None:
        if self.city_time % 4 == 0:
            new_pop = (self.res_pop + self.com_pop * 8 + self.ind_pop * 8) * 20
            if self.last_city_pop != 0:
                msg: Optional[MicropolisMessage] = None
                if self.last_city_pop < 500000 <= new_pop:
                    msg = MicropolisMessage.POP_500K_REACHED
                elif self.last_city_pop < 100000 <= new_pop:
                    msg = MicropolisMessage.POP_100K_REACHED
                elif self.last_city_pop < 50000 <= new_pop:
                    msg = MicropolisMessage.POP_50K_REACHED
                elif self.last_city_pop < 10000 <= new_pop:
                    msg = MicropolisMessage.POP_10K_REACHED
                elif self.last_city_pop < 2000 <= new_pop:
                    msg = MicropolisMessage.POP_2K_REACHED
                if msg is not None:
                    self.send_message(msg)
            self.last_city_pop = new_pop

    def do_messages(self) -> None:
        self.check_growth()
        total_zone_count = self.res_zone_count + self.com_zone_count + self.ind_zone_count
        power_count = self.nuclear_count + self.coal_count

        z = self.city_time % 64
        if z == 1:
            if total_zone_count // 4 >= self.res_zone_count:
                self.send_message(MicropolisMessage.NEED_RES)
        elif z == 5:
            if total_zone_count // 8 >= self.com_zone_count:
                self.send_message(MicropolisMessage.NEED_COM)
        elif z == 10:
            if total_zone_count // 8 >= self.ind_zone_count:
                self.send_message(MicropolisMessage.NEED_IND)
        elif z == 14:
            if total_zone_count > 10 and total_zone_count * 2 > self.road_total:
                self.send_message(MicropolisMessage.NEED_ROADS)
        elif z == 18:
            if total_zone_count > 50 and total_zone_count > self.rail_total:
                self.send_message(MicropolisMessage.NEED_RAILS)
        elif z == 22:
            if total_zone_count > 10 and power_count == 0:
                self.send_message(MicropolisMessage.NEED_POWER)
        elif z == 26:
            self.res_cap = self.res_pop > 500 and self.stadium_count == 0
            if self.res_cap:
                self.send_message(MicropolisMessage.NEED_STADIUM)
        elif z == 28:
            self.ind_cap = self.ind_pop > 70 and self.seaport_count == 0
            if self.ind_cap:
                self.send_message(MicropolisMessage.NEED_SEAPORT)
        elif z == 30:
            self.com_cap = self.com_pop > 100 and self.airport_count == 0
            if self.com_cap:
                self.send_message(MicropolisMessage.NEED_AIRPORT)
        elif z == 32:
            tm = self.unpowered_zone_count + self.powered_zone_count
            if tm != 0 and (self.powered_zone_count / tm) < 0.7:
                self.send_message(MicropolisMessage.BLACKOUTS)
        elif z == 35:
            if self.pollution_average > 60:
                self.send_message(MicropolisMessage.HIGH_POLLUTION)
        elif z == 42:
            if self.crime_average > 100:
                self.send_message(MicropolisMessage.HIGH_CRIME)
        elif z == 45:
            if self.total_pop > 60 and self.fire_station_count == 0:
                self.send_message(MicropolisMessage.NEED_FIRESTATION)
        elif z == 48:
            if self.total_pop > 60 and self.police_count == 0:
                self.send_message(MicropolisMessage.NEED_POLICE)
        elif z == 51:
            if self.city_tax > 12:
                self.send_message(MicropolisMessage.HIGH_TAXES)
        elif z == 54:
            if self.road_effect < 20 and self.road_total > 30:
                self.send_message(MicropolisMessage.ROADS_NEED_FUNDING)
        elif z == 57:
            if self.fire_effect < 700 and self.total_pop > 20:
                self.send_message(MicropolisMessage.FIRE_NEED_FUNDING)
        elif z == 60:
            if self.police_effect < 700 and self.total_pop > 20:
                self.send_message(MicropolisMessage.POLICE_NEED_FUNDING)
        elif z == 63:
            if self.traffic_average > 60:
                self.send_message(MicropolisMessage.HIGH_TRAFFIC)

    def clear_mes(self) -> None:
        """Ponto de extensão herdado do SimCity original para limpar a última mensagem."""

    def send_message(self, message: MicropolisMessage) -> None:
        self.fire_city_message(message, None)

    def send_message_at(self, message: MicropolisMessage, x: int, y: int) -> None:
        self.fire_city_message(message, CityLocation(x, y))

    def query_zone_status(self, xpos: int, ypos: int) -> ZoneStatus:
        """Retorna estatísticas de diagnóstico para a ferramenta de consulta (Query)."""
        zs = ZoneStatus()
        zs.building = get_description_number(self.get_tile(xpos, ypos))

        z = (self.pop_density[ypos // 2][xpos // 2] // 64) % 4
        zs.pop_density = z + 1

        lv = self.land_value_mem[ypos // 2][xpos // 2]
        z = 4 if lv < 30 else 5 if lv < 80 else 6 if lv < 150 else 7
        zs.land_value = z + 1

        z = ((self.crime_mem[ypos // 2][xpos // 2] // 64) % 4) + 8
        zs.crime_level = z + 1

        z = max(13, ((self.pollution_mem[ypos // 2][xpos // 2] // 64) % 4) + 12)
        zs.pollution = z + 1

        rog = self.rate_og_mem[ypos // 8][xpos // 8]
        z = 16 if rog < 0 else 17 if rog == 0 else 18 if rog <= 100 else 19
        zs.growth_rate = z + 1

        return zs

    def get_res_valve(self) -> int:
        return self.res_valve

    def get_com_valve(self) -> int:
        return self.com_valve

    def get_ind_valve(self) -> int:
        return self.ind_valve

    def set_game_level(self, new_level: int) -> None:
        assert GameLevel.is_valid(new_level)
        self.game_level = new_level
        self.fire_options_changed()

    def set_funds(self, total_funds: int) -> None:
        self.budget.total_funds = total_funds

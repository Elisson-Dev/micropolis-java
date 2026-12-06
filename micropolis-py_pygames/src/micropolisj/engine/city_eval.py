# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Avaliação periódica da cidade: patrimônio, porte demográfico, pesquisa de
problemas urbanos, pontuação global e aprovação do prefeito.
"""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Dict, List

from .city_problem import CityProblem

if TYPE_CHECKING:
    from .micropolis import Micropolis


def _round_half_up(x: float) -> int:
    """Arredondamento metade-para-cima (``floor(x + 0.5)``), consistente com o modelo clássico do Micropolis."""
    return math.floor(x + 0.5)


class CityEval:
    """
    Executa a avaliação periódica da cidade e mantém os indicadores exibidos
    no painel de avaliação (``EvaluationPane``):

    1. Valor patrimonial avaliado (``city_ass_value``);
    2. População, variação e classificação de porte (``city_pop``, ``city_class``);
    3. Severidade e votação simulada dos 7 problemas urbanos (``problem_table``,
       ``problem_votes``, ``problem_order``);
    4. Pontuação global (``city_score`` 0..1000) e aprovação do prefeito
       (``city_yes`` / ``city_no``).
    """

    def __init__(self, engine: Micropolis) -> None:
        self._engine: Micropolis = engine
        self._prng: random.Random = engine.prng
        assert self._prng is not None

        self.city_yes: int = 0
        self.city_no: int = 0
        self.city_ass_value: int = 0
        self.city_score: int = 500
        self.delta_city_score: int = 0
        self.city_pop: int = 0
        self.delta_city_pop: int = 0
        self.city_class: int = 0  # 0..5
        self.problem_order: List[CityProblem] = []
        self.problem_votes: Dict[CityProblem, int] = {}
        self.problem_table: Dict[CityProblem, int] = {}

    def city_evaluation(self) -> None:
        """Executa um ciclo completo de avaliação e notifica os ouvintes do motor."""
        if self._engine.total_pop != 0:
            self.calculate_ass_value()
            self.do_pop_num()
            self.do_problems()
            self.calculate_score()
            self.do_votes()
        else:
            self.eval_init()
        self._engine.fire_evaluation_changed()

    def eval_init(self) -> None:
        """Redefine os indicadores para o estado neutro de uma cidade sem habitantes."""
        self.city_yes = 0
        self.city_no = 0
        self.city_ass_value = 0
        self.city_class = 0
        self.city_score = 500
        self.delta_city_score = 0
        self.problem_votes.clear()
        self.problem_order = []

    def calculate_ass_value(self) -> None:
        """Calcula o valor patrimonial da cidade com base na infraestrutura construída."""
        e = self._engine
        z = 0
        z += e.road_total * 5
        z += e.rail_total * 10
        z += e.police_count * 1000
        z += e.fire_station_count * 1000
        z += e.hospital_count * 400
        z += e.stadium_count * 3000
        z += e.seaport_count * 5000
        z += e.airport_count * 10000
        z += e.coal_count * 3000
        z += e.nuclear_count * 6000
        self.city_ass_value = z * 1000

    def do_pop_num(self) -> None:
        """Atualiza população, variação demográfica e categoria de porte (0..5)."""
        old_city_pop = self.city_pop
        self.city_pop = self._engine.get_city_population()
        self.delta_city_pop = self.city_pop - old_city_pop

        if self.city_pop > 500000:
            self.city_class = 5  # Megalópole
        elif self.city_pop > 100000:
            self.city_class = 4  # Metrópole
        elif self.city_pop > 50000:
            self.city_class = 3  # Capital
        elif self.city_pop > 10000:
            self.city_class = 2  # Cidade
        elif self.city_pop > 2000:
            self.city_class = 1  # Cidade pequena / Vila grande
        else:
            self.city_class = 0  # Povoado / Vila

    def do_problems(self) -> None:
        """Pontua os 7 problemas urbanos, realiza a votação simulada e seleciona até 4 piores."""
        e = self._engine
        self.problem_table.clear()
        self.problem_table[CityProblem.CRIME] = e.crime_average
        self.problem_table[CityProblem.POLLUTION] = e.pollution_average
        self.problem_table[CityProblem.HOUSING] = _round_half_up(e.land_value_average * 0.7)
        self.problem_table[CityProblem.TAXES] = e.city_tax * 10
        self.problem_table[CityProblem.TRAFFIC] = self.average_trf()
        self.problem_table[CityProblem.UNEMPLOYMENT] = self.get_unemployment()
        self.problem_table[CityProblem.FIRE] = self.get_fire()

        self.problem_votes = self.vote_problems(self.problem_table)

        prob_order = sorted(
            list(CityProblem),
            key=lambda p: self.problem_votes.get(p, 0),
            reverse=True,
        )

        selected: List[CityProblem] = []
        for p in prob_order:
            if len(selected) >= 4 or self.problem_votes.get(p, 0) == 0:
                break
            selected.append(p)
        self.problem_order = selected

    def vote_problems(self, prob_tab: Dict[CityProblem, int]) -> Dict[CityProblem, int]:
        """Simula pesquisa de opinião de até 100 votos em até 600 iterações."""
        pp = list(CityProblem)
        votes = [0] * len(pp)
        count_votes = 0
        for i in range(600):
            idx = i % len(pp)
            if self._prng.randrange(301) < prob_tab[pp[idx]]:
                votes[idx] += 1
                count_votes += 1
                if count_votes >= 100:
                    break
        return {pp[i]: votes[i] for i in range(len(pp))}

    def average_trf(self) -> int:
        """Calcula a densidade média de tráfego nas áreas desenvolvidas (com valor de terreno > 0)."""
        e = self._engine
        count = 1
        total = 0
        for y in range(e.get_height()):
            for x in range(e.get_width()):
                if e.get_land_value(x, y) != 0:
                    total += e.get_traffic_density(x, y)
                    count += 1
        e.traffic_average = _round_half_up((total / count) * 2.4)
        return e.traffic_average

    def get_unemployment(self) -> int:
        """Calcula a severidade de desemprego comparando ``res_pop`` com ``(com_pop + ind_pop) * 8``."""
        e = self._engine
        b = (e.com_pop + e.ind_pop) * 8
        if b == 0:
            return 0
        r = e.res_pop / b
        b = math.floor((r - 1.0) * 255)
        if b > 255:
            b = 255
        return b

    def get_fire(self) -> int:
        """Calcula a severidade de incêndios ativos (limitada a 255)."""
        return min(255, self._engine.fire_pop * 5)

    @staticmethod
    def clamp(x: float, min_val: float, max_val: float) -> float:
        """Limita ``x`` ao intervalo fechado ``[min_val, max_val]``."""
        return max(min_val, min(max_val, x))

    def calculate_score(self) -> None:
        """Calcula a nova pontuação global ``city_score`` (0..1000) com suavização exponencial."""
        e = self._engine
        old_city_score = self.city_score

        x = sum(self.problem_table.values())
        x = int(x / 3)  # truncamento em direção a zero
        x = min(256, x)

        z = self.clamp((256 - x) * 4, 0, 1000)

        if e.res_cap:
            z *= 0.85
        if e.com_cap:
            z *= 0.85
        if e.ind_cap:
            z *= 0.85
        if e.road_effect < 32:
            z -= 32 - e.road_effect
        if e.police_effect < 1000:
            z *= 0.9 + (e.police_effect / 10000.1)
        if e.fire_effect < 1000:
            z *= 0.9 + (e.fire_effect / 10000.1)
        if e.res_valve < -1000:
            z *= 0.85
        if e.com_valve < -1000:
            z *= 0.85
        if e.ind_valve < -1000:
            z *= 0.85

        sm = 1.0
        if self.city_pop == 0 and self.delta_city_pop == 0:
            sm = 1.0
        elif self.delta_city_pop == self.city_pop:
            sm = 1.0
        elif self.delta_city_pop > 0:
            sm = (self.delta_city_pop / self.city_pop) + 1.0
        elif self.delta_city_pop < 0:
            sm = 0.95 + (self.delta_city_pop / (self.city_pop - self.delta_city_pop))

        z *= sm
        z -= self.get_fire()
        z -= e.city_tax

        tm = e.unpowered_zone_count + e.powered_zone_count
        sm = (e.powered_zone_count / tm) if tm != 0 else 1.0
        z *= sm

        z = self.clamp(z, 0, 1000)

        self.city_score = _round_half_up((self.city_score + z) / 2.0)
        self.delta_city_score = self.city_score - old_city_score

    def do_votes(self) -> None:
        """Simula pesquisa de aprovação do prefeito com 100 eleitores."""
        self.city_yes = 0
        self.city_no = 0
        for _ in range(100):
            if self._prng.randrange(1001) < self.city_score:
                self.city_yes += 1
            else:
                self.city_no += 1

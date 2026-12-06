"""Avaliação periódica da cidade (equivalente a ``CityEval.java``)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Dict, List

from micropolisj.engine.city_problem import CityProblem

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis
    from micropolisj.engine.rng import JavaRandom


class CityEval:
    """Calcula valor, população, problemas, pontuação e votos da cidade."""

    def __init__(self, engine: "Micropolis") -> None:
        self.engine = engine
        self.PRNG: "JavaRandom" = engine.PRNG

        #: Até os 4 problemas mais votados.
        self.problemOrder: List[CityProblem] = []
        #: Votos (0 a 100) por problema.
        self.problemVotes: Dict[CityProblem, int] = {}
        #: Severidade bruta de cada problema.
        self.problemTable: Dict[CityProblem, int] = {}

        assert self.PRNG is not None

    #: Percentual de aprovação do prefeito.
    cityYes = 0
    #: Percentual de desaprovação do prefeito.
    cityNo = 0
    #: Valor patrimonial avaliado da cidade.
    cityAssValue = 0
    #: Pontuação geral (0 a 1000).
    cityScore = 0
    #: Variação da pontuação desde a avaliação anterior.
    deltaCityScore = 0
    #: População total.
    cityPop = 0
    #: Variação populacional desde a avaliação anterior.
    deltaCityPop = 0
    #: Classificação de porte (0 = vila ... 5 = megalópole).
    cityClass = 0

    def cityEvaluation(self) -> None:
        if self.engine.totalPop != 0:
            self.calculateAssValue()
            self.doPopNum()
            self.doProblems()
            self.calculateScore()
            self.doVotes()
        else:
            self.evalInit()
        self.engine.fireEvaluationChanged()

    def evalInit(self) -> None:
        self.cityYes = 0
        self.cityNo = 0
        self.cityAssValue = 0
        self.cityClass = 0
        self.cityScore = 500
        self.deltaCityScore = 0
        self.problemVotes.clear()
        self.problemOrder = []

    def calculateAssValue(self) -> None:
        e = self.engine
        z = 0
        z += e.roadTotal * 5
        z += e.railTotal * 10
        z += e.policeCount * 1000
        z += e.fireStationCount * 1000
        z += e.hospitalCount * 400
        z += e.stadiumCount * 3000
        z += e.seaportCount * 5000
        z += e.airportCount * 10000
        z += e.coalCount * 3000
        z += e.nuclearCount * 6000
        self.cityAssValue = z * 1000

    def doPopNum(self) -> None:
        oldCityPop = self.cityPop
        self.cityPop = self.engine.getCityPopulation()
        self.deltaCityPop = self.cityPop - oldCityPop

        self.cityClass = (
            5 if self.cityPop > 500000
            else 4 if self.cityPop > 100000
            else 3 if self.cityPop > 50000
            else 2 if self.cityPop > 10000
            else 1 if self.cityPop > 2000
            else 0
        )

    def doProblems(self) -> None:
        e = self.engine
        self.problemTable = {}
        self.problemTable[CityProblem.CRIME] = e.crimeAverage
        self.problemTable[CityProblem.POLLUTION] = e.pollutionAverage
        self.problemTable[CityProblem.HOUSING] = _java_round(
            e.landValueAverage * 0.7
        )
        self.problemTable[CityProblem.TAXES] = e.cityTax * 10
        self.problemTable[CityProblem.TRAFFIC] = self.averageTrf()
        self.problemTable[CityProblem.UNEMPLOYMENT] = self.getUnemployment()
        self.problemTable[CityProblem.FIRE] = self.getFire()

        self.problemVotes = self.voteProblems(self.problemTable)

        # Ordena do mais votado para o menos votado (estável, como Arrays.sort).
        probOrder: List[CityProblem] = list(CityProblem)
        probOrder.sort(key=lambda p: -self.problemVotes[p])

        c = 0
        while (
            c < len(probOrder)
            and self.problemVotes[probOrder[c]] != 0
            and c < 4
        ):
            c += 1

        self.problemOrder = probOrder[:c]

    def voteProblems(
        self, probTab: Dict[CityProblem, int]
    ) -> Dict[CityProblem, int]:
        pp = list(CityProblem)
        votes = [0] * len(pp)

        countVotes = 0
        for i in range(600):
            idx = i % len(pp)
            if self.PRNG.nextInt(301) < probTab[pp[idx]]:
                votes[idx] += 1
                countVotes += 1
                if countVotes >= 100:
                    break

        return {pp[i]: votes[i] for i in range(len(pp))}

    def averageTrf(self) -> int:
        count = 1
        total = 0

        for y in range(self.engine.getHeight()):
            for x in range(self.engine.getWidth()):
                if self.engine.getLandValue(x, y) != 0:
                    total += self.engine.getTrafficDensity(x, y)
                    count += 1

        self.engine.trafficAverage = _java_round((total / count) * 2.4)
        return self.engine.trafficAverage

    def getUnemployment(self) -> int:
        b = (self.engine.comPop + self.engine.indPop) * 8
        if b == 0:
            return 0

        r = self.engine.resPop / b
        b = int(math.floor((r - 1.0) * 255))
        if b > 255:
            b = 255
        return b

    def getFire(self) -> int:
        z = self.engine.firePop * 5
        return min(255, z)

    @staticmethod
    def clamp(x: float, min_: float, max_: float) -> float:
        return max(min_, min(max_, x))

    def calculateScore(self) -> None:
        e = self.engine
        oldCityScore = self.cityScore

        x = 0
        for z in self.problemTable.values():
            x += z

        # Divisão inteira truncando em direção a zero (como no Java).
        x = x // 3 if x >= 0 else -((-x) // 3)
        x = min(256, x)

        z = CityEval.clamp((256 - x) * 4, 0, 1000)

        # Limites de crescimento (falta de estádio/porto/aeroporto).
        if e.resCap:
            z = 0.85 * z
        if e.comCap:
            z = 0.85 * z
        if e.indCap:
            z = 0.85 * z
        # Subfinanciamento de serviços.
        if e.roadEffect < 32:
            z -= 32 - e.roadEffect
        if e.policeEffect < 1000:
            z *= 0.9 + (e.policeEffect / 10000.1)
        if e.fireEffect < 1000:
            z *= 0.9 + (e.fireEffect / 10000.1)
        # Demanda muito negativa nos setores R/C/I.
        if e.resValve < -1000:
            z *= 0.85
        if e.comValve < -1000:
            z *= 0.85
        if e.indValve < -1000:
            z *= 0.85

        # Multiplicador de crescimento/declínio populacional.
        SM = 1.0
        if self.cityPop == 0 and self.deltaCityPop == 0:
            SM = 1.0
        elif self.deltaCityPop == self.cityPop:
            SM = 1.0
        elif self.deltaCityPop > 0:
            SM = self.deltaCityPop / self.cityPop + 1.0
        elif self.deltaCityPop < 0:
            SM = 0.95 + (
                self.deltaCityPop / (self.cityPop - self.deltaCityPop)
            )
        z *= SM
        z -= self.getFire()
        z -= e.cityTax

        # Pondera pela fração de zonas energizadas.
        TM = e.unpoweredZoneCount + e.poweredZoneCount
        SM = (e.poweredZoneCount / TM) if TM != 0 else 1.0
        z *= SM

        z = CityEval.clamp(z, 0, 1000)

        # Suaviza com a pontuação da avaliação anterior.
        self.cityScore = _java_round((self.cityScore + z) / 2.0)
        self.deltaCityScore = self.cityScore - oldCityScore

    def doVotes(self) -> None:
        self.cityYes = 0
        self.cityNo = 0
        for _ in range(100):
            if self.PRNG.nextInt(1001) < self.cityScore:
                self.cityYes += 1
            else:
                self.cityNo += 1


def _java_round(value: float) -> int:
    """``Math.round`` do Java (arredonda .5 para cima), não o ``round`` do Python."""
    return int(math.floor(value + 0.5))

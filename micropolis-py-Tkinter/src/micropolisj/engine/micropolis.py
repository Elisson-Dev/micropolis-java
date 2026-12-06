"""Motor principal de simulação urbana do Micropolis.

Equivalente a ``Micropolis.java``.  Toda a lógica de estado da cidade,
simulação em 16 fases, varreduras de energia/poluição/crime, desastres,
sprites e persistência no formato binário ``.cty`` vive aqui.

A interface gráfica deve chamar :meth:`animate` periodicamente.  Observadores
são registrados por :meth:`addListener`, :meth:`addMapListener` e
:meth:`addEarthquakeListener`.
"""

from __future__ import annotations

import io
import math
from abc import ABC, abstractmethod
from typing import Any, BinaryIO, Optional, Union

from micropolisj.engine.budget_numbers import BudgetNumbers
from micropolisj.engine.city_budget import CityBudget
from micropolisj.engine.city_dimension import CityDimension
from micropolisj.engine.city_eval import CityEval
from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_problem import CityProblem
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.disaster import Disaster
from micropolisj.engine.earthquake_listener import EarthquakeListener
from micropolisj.engine.game_level import GameLevel
from micropolisj.engine.map_generator import MapGenerator
from micropolisj.engine.map_listener import MapListener
from micropolisj.engine.map_state import MapState
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.rng import JavaRandom
from micropolisj.engine.sound import Sound
from micropolisj.engine.speed import Speed
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_behavior import TileBehavior
from micropolisj.engine.tool_result import ToolResult
from micropolisj.engine.zone_status import ZoneStatus

from micropolisj.engine import map_scanner as _map_scanner_module
from micropolisj.engine import terrain_behavior as _terrain_behavior_module
from micropolisj.engine import tile_constants as _tile_constants_module

try:  # a conversão expõe as constantes na classe TileConstants
    from micropolisj.engine.tile_constants import TileConstants
except ImportError:  # ... mas aceitamos também constantes no nível do módulo
    TileConstants = _tile_constants_module  # type: ignore[assignment]

from micropolisj.engine.tile_spec import TileSpec
from micropolisj.engine.tiles import Tiles
from micropolisj.engine.tool_effect import ToolEffect

from micropolisj.engine.airplane_sprite import AirplaneSprite
from micropolisj.engine.explosion_sprite import ExplosionSprite
from micropolisj.engine.helicopter_sprite import HelicopterSprite
from micropolisj.engine.monster_sprite import MonsterSprite
from micropolisj.engine.ship_sprite import ShipSprite
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.tornado_sprite import TornadoSprite
from micropolisj.engine.train_sprite import TrainSprite

MapScanner = _map_scanner_module.MapScanner
TerrainBehavior = _terrain_behavior_module.TerrainBehavior

# Os enums internos ``B`` são preservados quando o conversor os aninha na
# classe; caso contrário, aceitamos a variante definida no módulo.
MapScannerB = getattr(MapScanner, "B", getattr(_map_scanner_module, "B", None))
TerrainBehaviorB = getattr(
    TerrainBehavior, "B", getattr(_terrain_behavior_module, "B", None)
)

_SPEED_VALUES = list(Speed)


def _java_round(value: float) -> int:
    """Equivalente a ``Math.round(double)`` (arredonda metade para cima)."""
    return int(math.floor(value + 0.5))


def _read_short(stream: BinaryIO) -> int:
    data = stream.read(2)
    if len(data) != 2:
        raise EOFError("fim inesperado do arquivo .cty")
    return int.from_bytes(data, "big", signed=True)


def _read_int(stream: BinaryIO) -> int:
    data = stream.read(4)
    if len(data) != 4:
        raise EOFError("fim inesperado do arquivo .cty")
    return int.from_bytes(data, "big", signed=True)


def _short_bytes(value: int) -> bytes:
    value &= 0xFFFF
    if value >= 0x8000:
        value -= 0x10000
    return value.to_bytes(2, "big", signed=True)


def _int_bytes(value: int) -> bytes:
    value &= 0xFFFFFFFF
    if value >= 0x80000000:
        value -= 0x100000000
    return value.to_bytes(4, "big", signed=True)


def _write_short(stream: BinaryIO, value: int) -> None:
    stream.write(_short_bytes(value))


def _write_int(stream: BinaryIO, value: int) -> None:
    stream.write(_int_bytes(value))


class Micropolis:
    """Estado e simulação completa de uma cidade."""

    # Gerador de números pseudoaleatórios padrão compartilhado pelas instâncias.
    DEFAULT_PRNG = JavaRandom()

    # Dimensões padrão compatíveis com os arquivos .cty clássicos.
    DEFAULT_WIDTH = 120
    DEFAULT_HEIGHT = 100

    # Intervalos de atualização do motor.
    VALVERATE = 2
    CENSUSRATE = 4
    TAXFREQ = 48

    # Custos anuais de manutenção.
    POLICE_STATION_MAINTENANCE = 100
    FIRE_STATION_MAINTENANCE = 100

    # Inverso da probabilidade de fusão nuclear por nível de dificuldade.
    MltdwnTab = [30000, 20000, 10000]

    # Impacto tributário nas válvulas RCI, indexado por taxEffect + gameLevel.
    TaxTable = [
        200,
        150,
        120,
        100,
        80,
        50,
        30,
        0,
        -10,
        -40,
        -100,
        -150,
        -200,
        -250,
        -300,
        -350,
        -400,
        -450,
        -500,
        -550,
        -600,
    ]

    # Multiplicadores de manutenção viária e de arrecadação por dificuldade.
    RLevels = [0.7, 0.9, 1.2]
    FLevels = [1.4, 1.2, 0.8]

    class Listener(ABC):
        """Interface Observer para eventos gerais da cidade."""

        @abstractmethod
        def cityMessage(
            self, message: MicropolisMessage, loc: Optional[CityLocation]
        ) -> None:  # noqa: N802
            ...

        @abstractmethod
        def citySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
            ...

        @abstractmethod
        def censusChanged(self) -> None:  # noqa: N802
            ...

        @abstractmethod
        def demandChanged(self) -> None:  # noqa: N802
            ...

        @abstractmethod
        def evaluationChanged(self) -> None:  # noqa: N802
            ...

        @abstractmethod
        def fundsChanged(self) -> None:  # noqa: N802
            ...

        @abstractmethod
        def optionsChanged(self) -> None:  # noqa: N802
            ...

    class History:
        """Séries históricas de 10 e 120 anos exibidas nos gráficos."""

        def __init__(self) -> None:
            self.cityTime = 0
            self.res = [0] * 240
            self.com = [0] * 240
            self.ind = [0] * 240
            self.money = [0] * 240
            self.pollution = [0] * 240
            self.crime = [0] * 240
            self.resMax = 0
            self.comMax = 0
            self.indMax = 0

    class FinancialHistory:
        """Registro do fechamento financeiro de um ano fiscal."""

        def __init__(self) -> None:
            self.cityTime = 0
            self.totalFunds = 0
            self.taxIncome = 0
            self.operatingExpenses = 0

    def __init__(self, width: int = DEFAULT_WIDTH, height: int = DEFAULT_HEIGHT) -> None:
        self.PRNG = Micropolis.DEFAULT_PRNG

        self.budget = CityBudget(self)
        self.evaluation = CityEval(self)

        self.history = Micropolis.History()
        self.financialHistory: list[Micropolis.FinancialHistory] = []

        self.listeners: list[Micropolis.Listener] = []
        self.mapListeners: list[MapListener] = []
        self.earthquakeListeners: list[EarthquakeListener] = []

        self.sprites: list[Sprite] = []
        self.powerPlants: list[CityLocation] = []
        self.tileBehaviors: dict[str, TileBehavior] = {}

        self.autoBulldoze = True
        self.autoBudget = False
        self.simSpeed = Speed.NORMAL
        self.noDisasters = False
        self.gameLevel = 0
        self.autoGo = False

        self.poweredZoneCount = 0
        self.unpoweredZoneCount = 0
        self.roadTotal = 0
        self.railTotal = 0
        self.firePop = 0
        self.resZoneCount = 0
        self.comZoneCount = 0
        self.indZoneCount = 0
        self.resPop = 0
        self.comPop = 0
        self.indPop = 0
        self.hospitalCount = 0
        self.churchCount = 0
        self.policeCount = 0
        self.fireStationCount = 0
        self.stadiumCount = 0
        self.coalCount = 0
        self.nuclearCount = 0
        self.seaportCount = 0
        self.airportCount = 0

        self.totalPop = 0
        self.lastCityPop = 0

        self.lastRoadTotal = 0
        self.lastRailTotal = 0
        self.lastTotalPop = 0
        self.lastFireStationCount = 0
        self.lastPoliceCount = 0

        self.trafficMaxLocationX = 0
        self.trafficMaxLocationY = 0
        self.pollutionMaxLocationX = 0
        self.pollutionMaxLocationY = 0
        self.crimeMaxLocationX = 0
        self.crimeMaxLocationY = 0
        self.centerMassX = 0
        self.centerMassY = 0
        self.meltdownLocation: Optional[CityLocation] = None
        self.crashLocation: Optional[CityLocation] = None

        self.needHospital = 0
        self.needChurch = 0

        self.crimeAverage = 0
        self.pollutionAverage = 0
        self.landValueAverage = 0
        self.trafficAverage = 0

        self.resValve = 0
        self.comValve = 0
        self.indValve = 0

        self.resCap = False
        self.comCap = False
        self.indCap = False
        self.crimeRamp = 0
        self.polluteRamp = 0

        self.cityTax = 7
        self.roadPercent = 1.0
        self.policePercent = 1.0
        self.firePercent = 1.0

        self.taxEffect = 7
        self.roadEffect = 32
        self.policeEffect = 1000
        self.fireEffect = 1000

        self.cashFlow = 0
        self.newPower = False

        self.floodCnt = 0
        self.floodX = 0
        self.floodY = 0

        self.cityTime = 0
        self.scycle = 0
        self.fcycle = 0
        self.acycle = 0

        self.init(width, height)
        self.initTileBehaviors()

    # =========================================================================
    # Finanças e inicialização
    # =========================================================================

    def spend(self, amount: int) -> None:
        """Debita (ou credita, se negativo) um valor dos fundos da cidade."""
        self.budget.totalFunds -= amount
        self.fireFundsChanged()

    def init(self, width: int, height: int) -> None:
        """Aloca as matrizes em escalas 1x1, 2x2, 4x4 e 8x8."""
        self.map = [[0] * width for _ in range(height)]
        self.powerMap = [[False] * width for _ in range(height)]

        hX = (width + 1) // 2
        hY = (height + 1) // 2

        self.landValueMem = [[0] * hX for _ in range(hY)]
        self.pollutionMem = [[0] * hX for _ in range(hY)]
        self.crimeMem = [[0] * hX for _ in range(hY)]
        self.popDensity = [[0] * hX for _ in range(hY)]
        self.trfDensity = [[0] * hX for _ in range(hY)]

        qX = (width + 3) // 4
        qY = (height + 3) // 4
        self.terrainMem = [[0] * qX for _ in range(qY)]

        smX = (width + 7) // 8
        smY = (height + 7) // 8

        self.rateOGMem = [[0] * smX for _ in range(smY)]
        self.fireStMap = [[0] * smX for _ in range(smY)]
        self.policeMap = [[0] * smX for _ in range(smY)]
        self.policeMapEffect = [[0] * smX for _ in range(smY)]
        self.fireRate = [[0] * smX for _ in range(smY)]
        self.comRate = [[0] * smX for _ in range(smY)]

        self.centerMassX = hX
        self.centerMassY = hY

    # =========================================================================
    # Disparo de eventos (padrão Observer)
    # =========================================================================

    def fireCensusChanged(self) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.censusChanged()

    def fireCityMessage(
        self, message: MicropolisMessage, loc: Optional[CityLocation]
    ) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.cityMessage(message, loc)

    def fireCitySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.citySound(sound, loc)

    def fireDemandChanged(self) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.demandChanged()

    def fireEarthquakeStarted(self) -> None:  # noqa: N802
        for listener in self.earthquakeListeners:
            listener.earthquakeStarted()

    def fireEvaluationChanged(self) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.evaluationChanged()

    def fireFundsChanged(self) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.fundsChanged()

    def fireMapOverlayDataChanged(self, overlayDataType: MapState) -> None:  # noqa: N802
        for listener in self.mapListeners:
            listener.mapOverlayDataChanged(overlayDataType)

    def fireOptionsChanged(self) -> None:  # noqa: N802
        for listener in self.listeners:
            listener.optionsChanged()

    def fireSpriteMoved(self, sprite: Sprite) -> None:  # noqa: N802
        for listener in self.mapListeners:
            listener.spriteMoved(sprite)

    def fireTileChanged(self, xpos: int, ypos: int) -> None:  # noqa: N802
        for listener in self.mapListeners:
            listener.tileChanged(xpos, ypos)

    def fireWholeMapChanged(self) -> None:  # noqa: N802
        for listener in self.mapListeners:
            listener.wholeMapChanged()

    def addListener(self, listener: "Micropolis.Listener") -> None:  # noqa: N802
        self.listeners.append(listener)

    def removeListener(self, listener: "Micropolis.Listener") -> None:  # noqa: N802
        if listener in self.listeners:
            self.listeners.remove(listener)

    def addEarthquakeListener(self, listener: EarthquakeListener) -> None:  # noqa: N802
        self.earthquakeListeners.append(listener)

    def removeEarthquakeListener(self, listener: EarthquakeListener) -> None:  # noqa: N802
        if listener in self.earthquakeListeners:
            self.earthquakeListeners.remove(listener)

    def addMapListener(self, listener: MapListener) -> None:  # noqa: N802
        self.mapListeners.append(listener)

    def removeMapListener(self, listener: MapListener) -> None:  # noqa: N802
        if listener in self.mapListeners:
            self.mapListeners.remove(listener)

    # =========================================================================
    # Acesso ao mapa e bits de estado
    # =========================================================================

    def getWidth(self) -> int:  # noqa: N802
        return len(self.map[0])

    def getHeight(self) -> int:  # noqa: N802
        return len(self.map)

    def getTile(self, xpos: int, ypos: int) -> int:  # noqa: N802
        return self.map[ypos][xpos] & TileConstants.LOMASK

    def getTileRaw(self, xpos: int, ypos: int) -> int:  # noqa: N802
        return self.map[ypos][xpos]

    def isTileDozeable(  # noqa: N802
        self, xpos: Any, ypos: Optional[int] = None
    ) -> bool:
        """Aceita ``(xpos, ypos)`` ou um ``ToolEffectIfc`` (sobrecarga Java)."""
        if ypos is None:
            eff = xpos
        else:
            eff = ToolEffect(self, xpos, ypos)
        return self.isTileDozeableEff(eff)

    def isTileDozeableEff(self, eff: Any) -> bool:  # noqa: N802
        myTile = eff.getTile(0, 0)
        ts = Tiles.get(myTile)
        if ts is None:
            return False
        if ts.canBulldoze:
            return True

        if ts.owner is not None:
            baseTile = eff.getTile(-ts.ownerOffsetX, -ts.ownerOffsetY)
            return not (ts.owner.tileNumber == baseTile)

        return False

    def isTilePowered(self, xpos: int, ypos: int) -> bool:  # noqa: N802
        return (self.getTileRaw(xpos, ypos) & TileConstants.PWRBIT) == TileConstants.PWRBIT

    def setTile(self, xpos: int, ypos: int, newTile: int) -> None:  # noqa: N802
        # O Java usa uma asserção aqui.  Ela é omitida porque ``animateTiles``
        # grava intencionalmente os bits superiores de flags junto ao tile.
        newTile &= 0xFFFF
        if self.map[ypos][xpos] != newTile:
            self.map[ypos][xpos] = newTile
            self.fireTileChanged(xpos, ypos)

    def setTilePower(self, xpos: int, ypos: int, power: bool) -> None:  # noqa: N802
        mask = ~TileConstants.PWRBIT
        value = self.map[ypos][xpos] & mask
        if power:
            value |= TileConstants.PWRBIT
        self.map[ypos][xpos] = value & 0xFFFF

    def testBounds(self, xpos: int, ypos: int) -> bool:  # noqa: N802
        return (
            0 <= xpos < self.getWidth()
            and 0 <= ypos < self.getHeight()
        )

    def hasPower(self, x: int, y: int) -> bool:  # noqa: N802
        return self.powerMap[y][x]

    def isBudgetTime(self) -> bool:  # noqa: N802
        return (
            self.cityTime != 0
            and (self.cityTime % self.TAXFREQ) == 0
            and ((self.fcycle + 1) % 16) == 10
            and ((self.acycle + 1) % 2) == 0
        )

    # =========================================================================
    # Loop principal e fases da simulação
    # =========================================================================

    def step(self) -> None:
        self.fcycle = (self.fcycle + 1) % 1024
        self.simulate(self.fcycle % 16)

    def clearCensus(self) -> None:  # noqa: N802
        self.poweredZoneCount = 0
        self.unpoweredZoneCount = 0
        self.firePop = 0
        self.roadTotal = 0
        self.railTotal = 0
        self.resPop = 0
        self.comPop = 0
        self.indPop = 0
        self.resZoneCount = 0
        self.comZoneCount = 0
        self.indZoneCount = 0
        self.hospitalCount = 0
        self.churchCount = 0
        self.policeCount = 0
        self.fireStationCount = 0
        self.stadiumCount = 0
        self.coalCount = 0
        self.nuclearCount = 0
        self.seaportCount = 0
        self.airportCount = 0
        self.powerPlants.clear()

        for y in range(len(self.fireStMap)):
            for x in range(len(self.fireStMap[y])):
                self.fireStMap[y][x] = 0
                self.policeMap[y][x] = 0

    def simulate(self, mod16: int) -> None:
        band = self.getWidth() // 8

        if mod16 == 0:
            self.scycle = (self.scycle + 1) % 1024
            self.cityTime += 1
            if self.scycle % 2 == 0:
                self.setValves()
            self.clearCensus()

        elif mod16 == 1:
            self.mapScan(0 * band, 1 * band)
        elif mod16 == 2:
            self.mapScan(1 * band, 2 * band)
        elif mod16 == 3:
            self.mapScan(2 * band, 3 * band)
        elif mod16 == 4:
            self.mapScan(3 * band, 4 * band)
        elif mod16 == 5:
            self.mapScan(4 * band, 5 * band)
        elif mod16 == 6:
            self.mapScan(5 * band, 6 * band)
        elif mod16 == 7:
            self.mapScan(6 * band, 7 * band)
        elif mod16 == 8:
            self.mapScan(7 * band, self.getWidth())

        elif mod16 == 9:
            if self.cityTime % self.CENSUSRATE == 0:
                self.takeCensus()
                if self.cityTime % (self.CENSUSRATE * 12) == 0:
                    self.takeCensus2()
                self.fireCensusChanged()

            self.collectTaxPartial()

            if self.cityTime % self.TAXFREQ == 0:
                self.collectTax()
                self.evaluation.cityEvaluation()

        elif mod16 == 10:
            if self.scycle % 5 == 0:
                self.decROGMem()
            self.decTrafficMem()
            self.fireMapOverlayDataChanged(MapState.TRAFFIC_OVERLAY)
            self.fireMapOverlayDataChanged(MapState.TRANSPORT)
            self.fireMapOverlayDataChanged(MapState.ALL)
            self.fireMapOverlayDataChanged(MapState.RESIDENTIAL)
            self.fireMapOverlayDataChanged(MapState.COMMERCIAL)
            self.fireMapOverlayDataChanged(MapState.INDUSTRIAL)
            self.doMessages()

        elif mod16 == 11:
            self.powerScan()
            self.fireMapOverlayDataChanged(MapState.POWER_OVERLAY)
            self.newPower = True

        elif mod16 == 12:
            self.ptlScan()

        elif mod16 == 13:
            self.crimeScan()

        elif mod16 == 14:
            self.popDenScan()

        elif mod16 == 15:
            self.fireAnalysis()
            self.doDisasters()

        else:
            raise RuntimeError("unreachable")

    def computePopDen(self, x: int, y: int, tile: int) -> int:  # noqa: N802
        if tile == TileConstants.RESCLR:
            return self.doFreePop(x, y)

        if tile < TileConstants.COMBASE:
            return TileConstants.residentialZonePop(tile)

        if tile < TileConstants.INDBASE:
            return TileConstants.commercialZonePop(tile) * 8

        if tile < TileConstants.PORTBASE:
            return TileConstants.industrialZonePop(tile) * 8

        return 0

    @staticmethod
    def doSmooth(tem: list[list[int]]) -> list[list[int]]:  # noqa: N802
        h = len(tem)
        w = len(tem[0])
        tem2 = [[0] * w for _ in range(h)]

        for y in range(h):
            for x in range(w):
                z = tem[y][x]
                if x > 0:
                    z += tem[y][x - 1]
                if x + 1 < w:
                    z += tem[y][x + 1]
                if y > 0:
                    z += tem[y - 1][x]
                if y + 1 < h:
                    z += tem[y + 1][x]
                z //= 4
                if z > 255:
                    z = 255
                tem2[y][x] = z

        return tem2

    def calculateCenterMass(self) -> None:  # noqa: N802
        self.popDenScan()

    def popDenScan(self) -> None:  # noqa: N802
        xtot = 0
        ytot = 0
        zoneCount = 0
        width = self.getWidth()
        height = self.getHeight()
        tem = [[0] * ((width + 1) // 2) for _ in range((height + 1) // 2)]

        for x in range(width):
            for y in range(height):
                tile = self.getTile(x, y)
                if TileConstants.isZoneCenter(tile):
                    den = self.computePopDen(x, y, tile) * 8
                    if den > 254:
                        den = 254
                    tem[y // 2][x // 2] = den
                    xtot += x
                    ytot += y
                    zoneCount += 1

        tem = self.doSmooth(tem)
        tem = self.doSmooth(tem)
        tem = self.doSmooth(tem)

        for x in range((width + 1) // 2):
            for y in range((height + 1) // 2):
                self.popDensity[y][x] = 2 * tem[y][x]

        self.distIntMarket()

        if zoneCount != 0:
            self.centerMassX = xtot // zoneCount
            self.centerMassY = ytot // zoneCount
        else:
            self.centerMassX = (width + 1) // 2
            self.centerMassY = (height + 1) // 2

        self.fireMapOverlayDataChanged(MapState.POPDEN_OVERLAY)
        self.fireMapOverlayDataChanged(MapState.GROWTHRATE_OVERLAY)

    def distIntMarket(self) -> None:  # noqa: N802
        for y in range(len(self.comRate)):
            for x in range(len(self.comRate[y])):
                z = self.getDisCC(x * 4, y * 4)
                z //= 4
                z = 64 - z
                self.comRate[y][x] = z

    def decROGMem(self) -> None:  # noqa: N802
        for y in range(len(self.rateOGMem)):
            for x in range(len(self.rateOGMem[y])):
                z = self.rateOGMem[y][x]
                if z == 0:
                    continue

                if z > 0:
                    self.rateOGMem[y][x] -= 1
                    if z > 200:
                        self.rateOGMem[y][x] = 200
                    continue

                if z < 0:
                    self.rateOGMem[y][x] += 1
                    if z < -200:
                        self.rateOGMem[y][x] = -200

    def decTrafficMem(self) -> None:  # noqa: N802
        for y in range(len(self.trfDensity)):
            for x in range(len(self.trfDensity[y])):
                z = self.trfDensity[y][x]
                if z != 0:
                    if z > 200:
                        self.trfDensity[y][x] = z - 34
                    elif z > 24:
                        self.trfDensity[y][x] = z - 24
                    else:
                        self.trfDensity[y][x] = 0

    def crimeScan(self) -> None:  # noqa: N802
        self.policeMap = self.smoothFirePoliceMap(self.policeMap)
        self.policeMap = self.smoothFirePoliceMap(self.policeMap)
        self.policeMap = self.smoothFirePoliceMap(self.policeMap)

        for sy in range(len(self.policeMap)):
            for sx in range(len(self.policeMap[sy])):
                self.policeMapEffect[sy][sx] = self.policeMap[sy][sx]

        count = 0
        total = 0
        cmax = 0
        for hy in range(len(self.landValueMem)):
            for hx in range(len(self.landValueMem[hy])):
                val = self.landValueMem[hy][hx]
                if val != 0:
                    count += 1
                    z = 128 - val + self.popDensity[hy][hx]
                    z = min(300, z)
                    z -= self.policeMap[hy // 4][hx // 4]
                    z = min(250, z)
                    z = max(0, z)
                    self.crimeMem[hy][hx] = z

                    total += z
                    if z > cmax or (z == cmax and self.PRNG.nextInt(4) == 0):
                        cmax = z
                        self.crimeMaxLocationX = hx * 2
                        self.crimeMaxLocationY = hy * 2
                else:
                    self.crimeMem[hy][hx] = 0

        self.crimeAverage = total // count if count != 0 else 0

        self.fireMapOverlayDataChanged(MapState.POLICE_OVERLAY)

    def doDisasters(self) -> None:  # noqa: N802
        if self.floodCnt > 0:
            self.floodCnt -= 1

        DisChance = [480, 240, 60]
        if self.noDisasters:
            return

        if self.PRNG.nextInt(DisChance[self.gameLevel] + 1) != 0:
            return

        z = self.PRNG.nextInt(9)
        if z in (0, 1):
            self.setFire()
        elif z in (2, 3):
            self.makeFlood()
        elif z == 5:
            self.makeTornado()
        elif z == 6:
            self.makeEarthquake()
        elif z in (7, 8):
            if self.pollutionAverage > 60:
                self.makeMonster()

    def smoothFirePoliceMap(self, omap: list[list[int]]) -> list[list[int]]:  # noqa: N802
        smX = len(omap[0])
        smY = len(omap)
        nmap = [[0] * smX for _ in range(smY)]
        for sy in range(smY):
            for sx in range(smX):
                edge = 0
                if sx > 0:
                    edge += omap[sy][sx - 1]
                if sx + 1 < smX:
                    edge += omap[sy][sx + 1]
                if sy > 0:
                    edge += omap[sy - 1][sx]
                if sy + 1 < smY:
                    edge += omap[sy + 1][sx]
                edge = edge // 4 + omap[sy][sx]
                nmap[sy][sx] = edge // 2
        return nmap

    def fireAnalysis(self) -> None:  # noqa: N802
        self.fireStMap = self.smoothFirePoliceMap(self.fireStMap)
        self.fireStMap = self.smoothFirePoliceMap(self.fireStMap)
        self.fireStMap = self.smoothFirePoliceMap(self.fireStMap)
        for sy in range(len(self.fireStMap)):
            for sx in range(len(self.fireStMap[sy])):
                self.fireRate[sy][sx] = self.fireStMap[sy][sx]

        self.fireMapOverlayDataChanged(MapState.FIRE_OVERLAY)

    def testForCond(self, loc: CityLocation, direction: int) -> bool:  # noqa: N802
        xsave = loc.x
        ysave = loc.y

        rv = False
        if self.movePowerLocation(loc, direction):
            t = self.getTile(loc.x, loc.y)
            rv = (
                TileConstants.isConductive(t)
                and t != TileConstants.NUCLEAR
                and t != TileConstants.POWERPLANT
                and not self.hasPower(loc.x, loc.y)
            )

        loc.x = xsave
        loc.y = ysave
        return rv

    def movePowerLocation(self, loc: CityLocation, direction: int) -> bool:  # noqa: N802
        if direction == 0:
            if loc.y > 0:
                loc.y -= 1
                return True
            return False
        if direction == 1:
            if loc.x + 1 < self.getWidth():
                loc.x += 1
                return True
            return False
        if direction == 2:
            if loc.y + 1 < self.getHeight():
                loc.y += 1
                return True
            return False
        if direction == 3:
            if loc.x > 0:
                loc.x -= 1
                return True
            return False
        if direction == 4:
            return True
        return False

    def powerScan(self) -> None:  # noqa: N802
        for row in self.powerMap:
            for x in range(len(row)):
                row[x] = False

        maxPower = self.coalCount * 700 + self.nuclearCount * 2000
        numPower = 0

        while self.powerPlants:
            loc = self.powerPlants.pop()

            aDir = 4
            while True:
                numPower += 1
                if numPower > maxPower:
                    self.sendMessage(MicropolisMessage.BROWNOUTS_REPORT)
                    return

                self.movePowerLocation(loc, aDir)
                self.powerMap[loc.y][loc.x] = True

                conNum = 0
                direction = 0
                while direction < 4 and conNum < 2:
                    if self.testForCond(loc, direction):
                        conNum += 1
                        aDir = direction
                    direction += 1

                if conNum > 1:
                    self.powerPlants.append(CityLocation(loc.x, loc.y))

                if conNum == 0:
                    break

    def addTraffic(self, mapX: int, mapY: int, traffic: int) -> None:  # noqa: N802
        z = self.trfDensity[mapY // 2][mapX // 2]
        z += traffic

        if z > 240 and self.PRNG.nextInt(6) == 0:
            z = 240
            self.trafficMaxLocationX = mapX
            self.trafficMaxLocationY = mapY

            copter = self.getSprite(SpriteKind.COP)
            if copter is not None:
                copter.destX = mapX
                copter.destY = mapY

        self.trfDensity[mapY // 2][mapX // 2] = z

    def getFireStationCoverage(self, xpos: int, ypos: int) -> int:  # noqa: N802
        return self.fireRate[ypos // 8][xpos // 8]

    def getLandValue(self, xpos: int, ypos: int) -> int:  # noqa: N802
        if self.testBounds(xpos, ypos):
            return self.landValueMem[ypos // 2][xpos // 2]
        return 0

    def getTrafficDensity(self, xpos: int, ypos: int) -> int:  # noqa: N802
        if self.testBounds(xpos, ypos):
            return self.trfDensity[ypos // 2][xpos // 2]
        return 0

    def ptlScan(self) -> None:  # noqa: N802
        qX = (self.getWidth() + 3) // 4
        qY = (self.getHeight() + 3) // 4
        qtem = [[0] * qX for _ in range(qY)]

        landValueTotal = 0
        landValueCount = 0

        HWLDX = (self.getWidth() + 1) // 2
        HWLDY = (self.getHeight() + 1) // 2
        tem = [[0] * HWLDX for _ in range(HWLDY)]

        for x in range(HWLDX):
            for y in range(HWLDY):
                plevel = 0
                lvflag = 0
                zx = 2 * x
                zy = 2 * y

                for mx in range(zx, zx + 2):
                    for my in range(zy, zy + 2):
                        if not self.testBounds(mx, my):
                            # Dimensões ímpares deixam a última célula 2x2
                            # parcialmente fora do mapa.
                            continue
                        tile = self.getTile(mx, my)
                        if tile != TileConstants.DIRT:
                            if tile < TileConstants.RUBBLE:
                                qtem[y // 2][x // 2] += 15
                                continue
                            plevel += TileConstants.getPollutionValue(tile)
                            if TileConstants.isConstructed(tile):
                                lvflag += 1

                if plevel < 0:
                    plevel = 250
                if plevel > 255:
                    plevel = 255

                tem[y][x] = plevel

                if lvflag != 0:
                    dis = 34 - self.getDisCC(x, y)
                    dis *= 4
                    dis += self.terrainMem[y // 2][x // 2]
                    dis -= self.pollutionMem[y][x]
                    if self.crimeMem[y][x] > 190:
                        dis -= 20
                    if dis > 250:
                        dis = 250
                    if dis < 1:
                        dis = 1
                    self.landValueMem[y][x] = dis
                    landValueTotal += dis
                    landValueCount += 1
                else:
                    self.landValueMem[y][x] = 0

        self.landValueAverage = (
            landValueTotal // landValueCount if landValueCount != 0 else 0
        )

        tem = self.doSmooth(tem)
        tem = self.doSmooth(tem)

        pcount = 0
        ptotal = 0
        pmax = 0
        for x in range(HWLDX):
            for y in range(HWLDY):
                z = tem[y][x]
                self.pollutionMem[y][x] = z

                if z != 0:
                    pcount += 1
                    ptotal += z

                    if z > pmax or (z == pmax and self.PRNG.nextInt(4) == 0):
                        pmax = z
                        self.pollutionMaxLocationX = 2 * x
                        self.pollutionMaxLocationY = 2 * y

        self.pollutionAverage = ptotal // pcount if pcount != 0 else 0

        self.terrainMem = self.smoothTerrain(qtem)

        self.fireMapOverlayDataChanged(MapState.POLLUTE_OVERLAY)
        self.fireMapOverlayDataChanged(MapState.LANDVALUE_OVERLAY)

    def getLocationOfMaxPollution(self) -> CityLocation:  # noqa: N802
        return CityLocation(self.pollutionMaxLocationX, self.pollutionMaxLocationY)

    def setValves(self) -> None:  # noqa: N802
        normResPop = self.resPop / 8.0
        self.totalPop = int(normResPop + self.comPop + self.indPop)

        if normResPop != 0.0:
            employment = (self.history.com[1] + self.history.ind[1]) / normResPop
        else:
            employment = 1.0

        migration = normResPop * (employment - 1)
        BIRTH_RATE = 0.02
        births = normResPop * BIRTH_RATE
        projectedResPop = normResPop + migration + births

        temp = float(self.history.com[1] + self.history.ind[1])
        if temp != 0.0:
            laborBase = self.history.res[1] / temp
        else:
            laborBase = 1.0

        laborBase = max(0.0, min(1.3, laborBase))

        internalMarket = (normResPop + self.comPop + self.indPop) / 3.7
        projectedComPop = internalMarket * laborBase

        z = self.gameLevel
        temp = 1.0
        if z == 0:
            temp = 1.2
        elif z == 1:
            temp = 1.1
        elif z == 2:
            temp = 0.98

        projectedIndPop = self.indPop * laborBase * temp
        if projectedIndPop < 5.0:
            projectedIndPop = 5.0

        if normResPop != 0:
            resRatio = projectedResPop / normResPop
        else:
            resRatio = 1.3

        if self.comPop != 0:
            comRatio = projectedComPop / self.comPop
        else:
            comRatio = projectedComPop

        if self.indPop != 0:
            indRatio = projectedIndPop / self.indPop
        else:
            indRatio = projectedIndPop

        if resRatio > 2.0:
            resRatio = 2.0
        if comRatio > 2.0:
            comRatio = 2.0
        if indRatio > 2.0:
            indRatio = 2.0

        z2 = self.taxEffect + self.gameLevel
        if z2 > 20:
            z2 = 20

        resRatio = (resRatio - 1) * 600 + self.TaxTable[z2]
        comRatio = (comRatio - 1) * 600 + self.TaxTable[z2]
        indRatio = (indRatio - 1) * 600 + self.TaxTable[z2]

        self.resValve += int(resRatio)
        self.comValve += int(comRatio)
        self.indValve += int(indRatio)

        if self.resValve > 2000:
            self.resValve = 2000
        elif self.resValve < -2000:
            self.resValve = -2000

        if self.comValve > 1500:
            self.comValve = 1500
        elif self.comValve < -1500:
            self.comValve = -1500

        if self.indValve > 1500:
            self.indValve = 1500
        elif self.indValve < -1500:
            self.indValve = -1500

        if self.resCap and self.resValve > 0:
            self.resValve = 0

        if self.comCap and self.comValve > 0:
            self.comValve = 0

        if self.indCap and self.indValve > 0:
            self.indValve = 0

        self.fireDemandChanged()

    def smoothTerrain(self, qtem: list[list[int]]) -> list[list[int]]:  # noqa: N802
        QWX = len(qtem[0])
        QWY = len(qtem)

        mem = [[0] * QWX for _ in range(QWY)]
        for y in range(QWY):
            for x in range(QWX):
                z = 0
                if x > 0:
                    z += qtem[y][x - 1]
                if x + 1 < QWX:
                    z += qtem[y][x + 1]
                if y > 0:
                    z += qtem[y - 1][x]
                if y + 1 < QWY:
                    z += qtem[y + 1][x]
                mem[y][x] = z // 4 + qtem[y][x] // 2
        return mem

    def getDisCC(self, x: int, y: int) -> int:  # noqa: N802
        xdis = abs(x - self.centerMassX // 2)
        ydis = abs(y - self.centerMassY // 2)

        z = xdis + ydis
        if z > 32:
            return 32
        return z

    # =========================================================================
    # Despacho de comportamentos de tiles
    # =========================================================================

    def initTileBehaviors(self) -> None:  # noqa: N802
        bb: dict[str, TileBehavior] = {}
        bb["FIRE"] = TerrainBehavior(self, TerrainBehaviorB.FIRE)
        bb["FLOOD"] = TerrainBehavior(self, TerrainBehaviorB.FLOOD)
        bb["RADIOACTIVE"] = TerrainBehavior(self, TerrainBehaviorB.RADIOACTIVE)
        bb["ROAD"] = TerrainBehavior(self, TerrainBehaviorB.ROAD)
        bb["RAIL"] = TerrainBehavior(self, TerrainBehaviorB.RAIL)
        bb["EXPLOSION"] = TerrainBehavior(self, TerrainBehaviorB.EXPLOSION)
        bb["RESIDENTIAL"] = MapScanner(self, MapScannerB.RESIDENTIAL)
        bb["HOSPITAL_CHURCH"] = MapScanner(self, MapScannerB.HOSPITAL_CHURCH)
        bb["COMMERCIAL"] = MapScanner(self, MapScannerB.COMMERCIAL)
        bb["INDUSTRIAL"] = MapScanner(self, MapScannerB.INDUSTRIAL)
        bb["COAL"] = MapScanner(self, MapScannerB.COAL)
        bb["NUCLEAR"] = MapScanner(self, MapScannerB.NUCLEAR)
        bb["FIRESTATION"] = MapScanner(self, MapScannerB.FIRESTATION)
        bb["POLICESTATION"] = MapScanner(self, MapScannerB.POLICESTATION)
        bb["STADIUM_EMPTY"] = MapScanner(self, MapScannerB.STADIUM_EMPTY)
        bb["STADIUM_FULL"] = MapScanner(self, MapScannerB.STADIUM_FULL)
        bb["AIRPORT"] = MapScanner(self, MapScannerB.AIRPORT)
        bb["SEAPORT"] = MapScanner(self, MapScannerB.SEAPORT)

        self.tileBehaviors = bb

    def mapScan(self, x0: int, x1: int) -> None:  # noqa: N802
        for x in range(x0, x1):
            for y in range(self.getHeight()):
                self.mapScanTile(x, y)

    def mapScanTile(self, xpos: int, ypos: int) -> None:  # noqa: N802
        tile = self.getTile(xpos, ypos)
        behaviorStr = TileConstants.getTileBehavior(tile)
        if behaviorStr is None:
            return

        behavior = self.tileBehaviors.get(behaviorStr)
        if behavior is not None:
            behavior.processTile(xpos, ypos)
        else:
            raise RuntimeError("Unknown behavior: " + str(behaviorStr))

    # =========================================================================
    # Sprites
    # =========================================================================

    def generateShip(self) -> None:  # noqa: N802
        edge = self.PRNG.nextInt(4)

        if edge == 0:
            for x in range(4, self.getWidth() - 2):
                if self.getTile(x, 0) == TileConstants.CHANNEL:
                    self.makeShipAt(x, 0, ShipSprite.NORTH_EDGE)
                    return
        elif edge == 1:
            for y in range(1, self.getHeight() - 2):
                if self.getTile(0, y) == TileConstants.CHANNEL:
                    self.makeShipAt(0, y, ShipSprite.EAST_EDGE)
                    return
        elif edge == 2:
            for x in range(4, self.getWidth() - 2):
                if self.getTile(x, self.getHeight() - 1) == TileConstants.CHANNEL:
                    self.makeShipAt(x, self.getHeight() - 1, ShipSprite.SOUTH_EDGE)
                    return
        else:
            for y in range(1, self.getHeight() - 2):
                if self.getTile(self.getWidth() - 1, y) == TileConstants.CHANNEL:
                    self.makeShipAt(self.getWidth() - 1, y, ShipSprite.EAST_EDGE)
                    return

    def getSprite(self, kind: SpriteKind) -> Optional[Sprite]:  # noqa: N802
        for sprite in self.sprites:
            if sprite.kind == kind:
                return sprite
        return None

    def hasSprite(self, kind: SpriteKind) -> bool:  # noqa: N802
        return self.getSprite(kind) is not None

    def makeShipAt(self, xpos: int, ypos: int, edge: int) -> None:  # noqa: N802
        self.sprites.append(ShipSprite(self, xpos, ypos, edge))

    def generateCopter(self, xpos: int, ypos: int) -> None:  # noqa: N802
        if not self.hasSprite(SpriteKind.COP):
            self.sprites.append(HelicopterSprite(self, xpos, ypos))

    def generatePlane(self, xpos: int, ypos: int) -> None:  # noqa: N802
        if not self.hasSprite(SpriteKind.AIR):
            self.sprites.append(AirplaneSprite(self, xpos, ypos))

    def generateTrain(self, xpos: int, ypos: int) -> None:  # noqa: N802
        if (
            self.totalPop > 20
            and not self.hasSprite(SpriteKind.TRA)
            and self.PRNG.nextInt(26) == 0
        ):
            self.sprites.append(TrainSprite(self, xpos, ypos))

    def doFreePop(self, xpos: int, ypos: int) -> int:  # noqa: N802
        count = 0

        for x in range(xpos - 1, xpos + 2):
            for y in range(ypos - 1, ypos + 2):
                if self.testBounds(x, y):
                    loc = self.getTile(x, y)
                    if TileConstants.LHTHR <= loc <= TileConstants.HHTHR:
                        count += 1

        return count

    # =========================================================================
    # Censo e relatórios
    # =========================================================================

    def takeCensus(self) -> None:  # noqa: N802
        resMax = 0
        comMax = 0
        indMax = 0

        for i in range(118, -1, -1):
            if self.history.res[i] > resMax:
                resMax = self.history.res[i]
            if self.history.com[i] > comMax:
                comMax = self.history.res[i]
            if self.history.ind[i] > indMax:
                indMax = self.history.ind[i]

            self.history.res[i + 1] = self.history.res[i]
            self.history.com[i + 1] = self.history.com[i]
            self.history.ind[i + 1] = self.history.ind[i]
            self.history.crime[i + 1] = self.history.crime[i]
            self.history.pollution[i + 1] = self.history.pollution[i]
            self.history.money[i + 1] = self.history.money[i]

        self.history.resMax = resMax
        self.history.comMax = comMax
        self.history.indMax = indMax

        self.history.res[0] = self.resPop // 8
        self.history.com[0] = self.comPop
        self.history.ind[0] = self.indPop

        self.crimeRamp += int((self.crimeAverage - self.crimeRamp) / 4)
        self.history.crime[0] = min(255, self.crimeRamp)

        self.polluteRamp += int((self.pollutionAverage - self.polluteRamp) / 4)
        self.history.pollution[0] = min(255, self.polluteRamp)

        moneyScaled = int(self.cashFlow / 20) + 128
        if moneyScaled < 0:
            moneyScaled = 0
        if moneyScaled > 255:
            moneyScaled = 255
        self.history.money[0] = moneyScaled

        self.history.cityTime = self.cityTime

        if self.hospitalCount < self.resPop // 256:
            self.needHospital = 1
        elif self.hospitalCount > self.resPop // 256:
            self.needHospital = -1
        else:
            self.needHospital = 0

        if self.churchCount < self.resPop // 256:
            self.needChurch = 1
        elif self.churchCount > self.resPop // 256:
            self.needChurch = -1
        else:
            self.needChurch = 0

    def takeCensus2(self) -> None:  # noqa: N802
        for i in range(238, 119, -1):
            self.history.res[i + 1] = self.history.res[i]
            self.history.com[i + 1] = self.history.com[i]
            self.history.ind[i + 1] = self.history.ind[i]
            self.history.crime[i + 1] = self.history.crime[i]
            self.history.pollution[i + 1] = self.history.pollution[i]
            self.history.money[i + 1] = self.history.money[i]

        self.history.res[120] = self.resPop // 8
        self.history.com[120] = self.comPop
        self.history.ind[120] = self.indPop
        self.history.crime[120] = self.history.crime[0]
        self.history.pollution[120] = self.history.pollution[0]
        self.history.money[120] = self.history.money[0]

    # =========================================================================
    # Impostos e orçamento
    # =========================================================================

    def collectTaxPartial(self) -> None:  # noqa: N802
        self.lastRoadTotal = self.roadTotal
        self.lastRailTotal = self.railTotal
        self.lastTotalPop = self.totalPop
        self.lastFireStationCount = self.fireStationCount
        self.lastPoliceCount = self.policeCount

        b = self.generateBudget()

        self.budget.taxFund += b.taxIncome
        self.budget.roadFundEscrow -= b.roadFunded
        self.budget.fireFundEscrow -= b.fireFunded
        self.budget.policeFundEscrow -= b.policeFunded

        self.taxEffect = b.taxRate
        self.roadEffect = (
            int(math.floor(32.0 * b.roadFunded / b.roadRequest))
            if b.roadRequest != 0
            else 32
        )
        self.policeEffect = (
            int(math.floor(1000.0 * b.policeFunded / b.policeRequest))
            if b.policeRequest != 0
            else 1000
        )
        self.fireEffect = (
            int(math.floor(1000.0 * b.fireFunded / b.fireRequest))
            if b.fireRequest != 0
            else 1000
        )

    def collectTax(self) -> None:  # noqa: N802
        revenue = self.budget.taxFund // self.TAXFREQ
        expenses = int(
            -(
                self.budget.roadFundEscrow
                + self.budget.fireFundEscrow
                + self.budget.policeFundEscrow
            )
            / self.TAXFREQ
        )

        hist = Micropolis.FinancialHistory()
        hist.cityTime = self.cityTime
        hist.taxIncome = revenue
        hist.operatingExpenses = expenses

        self.cashFlow = revenue - expenses
        self.spend(-self.cashFlow)

        hist.totalFunds = self.budget.totalFunds
        self.financialHistory.insert(0, hist)

        self.budget.taxFund = 0
        self.budget.roadFundEscrow = 0
        self.budget.fireFundEscrow = 0
        self.budget.policeFundEscrow = 0

    def generateBudget(self) -> BudgetNumbers:  # noqa: N802
        b = BudgetNumbers()
        b.taxRate = max(0, self.cityTax)
        b.roadPercent = max(0.0, self.roadPercent)
        b.firePercent = max(0.0, self.firePercent)
        b.policePercent = max(0.0, self.policePercent)

        b.previousBalance = self.budget.totalFunds
        b.taxIncome = int(
            _java_round(
                (self.lastTotalPop * self.landValueAverage // 120)
                * b.taxRate
                * self.FLevels[self.gameLevel]
            )
        )

        b.roadRequest = int(
            _java_round(
                (self.lastRoadTotal + self.lastRailTotal * 2)
                * self.RLevels[self.gameLevel]
            )
        )
        b.fireRequest = self.FIRE_STATION_MAINTENANCE * self.lastFireStationCount
        b.policeRequest = self.POLICE_STATION_MAINTENANCE * self.lastPoliceCount

        b.roadFunded = int(_java_round(b.roadRequest * b.roadPercent))
        b.fireFunded = int(_java_round(b.fireRequest * b.firePercent))
        b.policeFunded = int(_java_round(b.policeRequest * b.policePercent))

        yumDuckets = self.budget.totalFunds + b.taxIncome

        if yumDuckets >= b.roadFunded:
            yumDuckets -= b.roadFunded
            if yumDuckets >= b.fireFunded:
                yumDuckets -= b.fireFunded
                if yumDuckets >= b.policeFunded:
                    yumDuckets -= b.policeFunded
                else:
                    b.policeFunded = yumDuckets
                    b.policePercent = (
                        b.policeFunded / b.policeRequest
                        if b.policeRequest != 0
                        else 0.0
                    )
                    yumDuckets = 0
            else:
                b.fireFunded = yumDuckets
                b.firePercent = (
                    b.fireFunded / b.fireRequest if b.fireRequest != 0 else 0.0
                )
                b.policeFunded = 0
                b.policePercent = 0.0
                yumDuckets = 0
        else:
            b.roadFunded = yumDuckets
            b.roadPercent = (
                b.roadFunded / b.roadRequest if b.roadRequest != 0 else 0.0
            )
            b.fireFunded = 0
            b.firePercent = 0.0
            b.policeFunded = 0
            b.policePercent = 0.0

        b.operatingExpenses = b.roadFunded + b.fireFunded + b.policeFunded
        b.newBalance = b.previousBalance + b.taxIncome - b.operatingExpenses

        return b

    def getPopulationDensity(self, xpos: int, ypos: int) -> int:  # noqa: N802
        return self.popDensity[ypos // 2][xpos // 2]

    # =========================================================================
    # Desastres
    # =========================================================================

    def doMeltdown(self, xpos: int, ypos: int) -> None:  # noqa: N802
        self.meltdownLocation = CityLocation(xpos, ypos)

        self.makeExplosion(xpos - 1, ypos - 1)
        self.makeExplosion(xpos - 1, ypos + 2)
        self.makeExplosion(xpos + 2, ypos - 1)
        self.makeExplosion(xpos + 2, ypos + 2)

        for x in range(xpos - 1, xpos + 3):
            for y in range(ypos - 1, ypos + 3):
                self.setTile(x, y, TileConstants.FIRE + self.PRNG.nextInt(4))

        for _z in range(200):
            x = xpos - 20 + self.PRNG.nextInt(41)
            y = ypos - 15 + self.PRNG.nextInt(31)
            if not self.testBounds(x, y):
                continue

            t = self.map[y][x]
            if TileConstants.isZoneCenter(t & TileConstants.LOMASK):
                continue
            if (
                TileConstants.isCombustible(t & TileConstants.LOMASK)
                or (t & TileConstants.LOMASK) == TileConstants.DIRT
            ):
                self.setTile(x, y, TileConstants.RADTILE)

        self.clearMes()
        self.sendMessageAt(MicropolisMessage.MELTDOWN_REPORT, xpos, ypos)

    # =========================================================================
    # Persistência .cty
    # =========================================================================

    def loadHistoryArray(self, array: list[int], dis: BinaryIO) -> None:  # noqa: N802
        for i in range(240):
            array[i] = _read_short(dis)

    def writeHistoryArray(self, array: list[int], out: BinaryIO) -> None:  # noqa: N802
        for i in range(240):
            _write_short(out, array[i])

    def loadMisc(self, dis: BinaryIO) -> None:  # noqa: N802
        _read_short(dis)
        _read_short(dis)
        self.resPop = _read_short(dis)
        self.comPop = _read_short(dis)
        self.indPop = _read_short(dis)
        self.resValve = _read_short(dis)
        self.comValve = _read_short(dis)
        self.indValve = _read_short(dis)
        self.cityTime = _read_int(dis)
        self.crimeRamp = _read_short(dis)
        self.polluteRamp = _read_short(dis)
        self.landValueAverage = _read_short(dis)
        self.crimeAverage = _read_short(dis)
        self.pollutionAverage = _read_short(dis)
        self.gameLevel = _read_short(dis)
        self.evaluation.cityClass = _read_short(dis)
        self.evaluation.cityScore = _read_short(dis)

        for _i in range(18, 50):
            _read_short(dis)

        self.budget.totalFunds = _read_int(dis)
        self.autoBulldoze = _read_short(dis) != 0
        self.autoBudget = _read_short(dis) != 0
        self.autoGo = _read_short(dis) != 0
        _read_short(dis)
        self.cityTax = _read_short(dis)
        self.taxEffect = self.cityTax
        simSpeedAsInt = _read_short(dis)
        if 0 <= simSpeedAsInt <= 4:
            self.simSpeed = _SPEED_VALUES[simSpeedAsInt]
        else:
            self.simSpeed = Speed.NORMAL

        n = _read_int(dis)
        self.policePercent = n / 65536.0
        n = _read_int(dis)
        self.firePercent = n / 65536.0
        n = _read_int(dis)
        self.roadPercent = n / 65536.0

        for _i in range(64, 120):
            _read_short(dis)

        if self.cityTime < 0:
            self.cityTime = 0
        if self.cityTax < 0 or self.cityTax > 20:
            self.cityTax = 7
        if self.gameLevel < 0 or self.gameLevel > 2:
            self.gameLevel = 0
        if self.evaluation.cityClass < 0 or self.evaluation.cityClass > 5:
            self.evaluation.cityClass = 0
        if self.evaluation.cityScore < 1 or self.evaluation.cityScore > 999:
            self.evaluation.cityScore = 500

        self.resCap = False
        self.comCap = False
        self.indCap = False

    def writeMisc(self, out: BinaryIO) -> None:  # noqa: N802
        _write_short(out, 0)
        _write_short(out, 0)
        _write_short(out, self.resPop)
        _write_short(out, self.comPop)
        _write_short(out, self.indPop)
        _write_short(out, self.resValve)
        _write_short(out, self.comValve)
        _write_short(out, self.indValve)
        _write_int(out, self.cityTime)
        _write_short(out, self.crimeRamp)
        _write_short(out, self.polluteRamp)
        _write_short(out, self.landValueAverage)
        _write_short(out, self.crimeAverage)
        _write_short(out, self.pollutionAverage)
        _write_short(out, self.gameLevel)
        _write_short(out, self.evaluation.cityClass)
        _write_short(out, self.evaluation.cityScore)

        for _i in range(18, 50):
            _write_short(out, 0)

        _write_int(out, self.budget.totalFunds)
        _write_short(out, 1 if self.autoBulldoze else 0)
        _write_short(out, 1 if self.autoBudget else 0)
        _write_short(out, 1 if self.autoGo else 0)
        _write_short(out, 1)
        _write_short(out, self.cityTax)
        _write_short(out, _SPEED_VALUES.index(self.simSpeed))

        _write_int(out, int(self.policePercent * 65536))
        _write_int(out, int(self.firePercent * 65536))
        _write_int(out, int(self.roadPercent * 65536))

        for _i in range(64, 120):
            _write_short(out, 0)

    def loadMap(self, dis: BinaryIO) -> None:  # noqa: N802
        for x in range(self.DEFAULT_WIDTH):
            for y in range(self.DEFAULT_HEIGHT):
                z = _read_short(dis)
                z &= ~(1024 | 2048 | 4096 | 8192 | 16384)
                self.map[y][x] = z & 0xFFFF

    def writeMap(self, out: BinaryIO) -> None:  # noqa: N802
        for x in range(self.DEFAULT_WIDTH):
            for y in range(self.DEFAULT_HEIGHT):
                z = self.map[y][x]
                if TileConstants.isConductive(z & TileConstants.LOMASK):
                    z |= 16384
                if TileConstants.isCombustible(z & TileConstants.LOMASK):
                    z |= 8192
                if self.isTileDozeable(x, y):
                    z |= 4096
                if TileConstants.isAnimated(z & TileConstants.LOMASK):
                    z |= 2048
                if TileConstants.isZoneCenter(z & TileConstants.LOMASK):
                    z |= 1024
                _write_short(out, z)

    def load(self, source: Union[str, Any]) -> None:
        """Carrega uma cidade de um caminho ou fluxo binário ``.cty``."""
        if hasattr(source, "read"):
            self._load_stream(source)
            return

        with open(source, "rb") as fh:
            data = fh.read()

        if len(data) > 27120:
            data = data[128:]

        self._load_stream(io.BytesIO(data))

    def _load_stream(self, inStream: BinaryIO) -> None:
        self.loadHistoryArray(self.history.res, inStream)
        self.loadHistoryArray(self.history.com, inStream)
        self.loadHistoryArray(self.history.ind, inStream)
        self.loadHistoryArray(self.history.crime, inStream)
        self.loadHistoryArray(self.history.pollution, inStream)
        self.loadHistoryArray(self.history.money, inStream)
        self.loadMisc(inStream)
        self.loadMap(inStream)

        self.checkPowerMap()

        self.fireWholeMapChanged()
        self.fireDemandChanged()
        self.fireFundsChanged()

    def checkPowerMap(self) -> None:  # noqa: N802
        self.coalCount = 0
        self.nuclearCount = 0

        self.powerPlants.clear()
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                tile = self.getTile(x, y)
                if tile == TileConstants.NUCLEAR:
                    self.nuclearCount += 1
                    self.powerPlants.append(CityLocation(x, y))
                elif tile == TileConstants.POWERPLANT:
                    self.coalCount += 1
                    self.powerPlants.append(CityLocation(x, y))

        self.powerScan()
        self.newPower = True

    def save(self, target: Union[str, Any]) -> None:
        """Grava a cidade em um caminho ou fluxo binário ``.cty``."""
        buffer = io.BytesIO()
        self.writeHistoryArray(self.history.res, buffer)
        self.writeHistoryArray(self.history.com, buffer)
        self.writeHistoryArray(self.history.ind, buffer)
        self.writeHistoryArray(self.history.crime, buffer)
        self.writeHistoryArray(self.history.pollution, buffer)
        self.writeHistoryArray(self.history.money, buffer)
        self.writeMisc(buffer)
        self.writeMap(buffer)
        data = buffer.getvalue()

        if hasattr(target, "write"):
            target.write(data)
        else:
            with open(target, "wb") as fh:
                fh.write(data)

    # =========================================================================
    # Opções, animação e sprites
    # =========================================================================

    def toggleAutoBudget(self) -> None:  # noqa: N802
        self.autoBudget = not self.autoBudget
        self.fireOptionsChanged()

    def toggleAutoBulldoze(self) -> None:  # noqa: N802
        self.autoBulldoze = not self.autoBulldoze
        self.fireOptionsChanged()

    def toggleDisasters(self) -> None:  # noqa: N802
        self.noDisasters = not self.noDisasters
        self.fireOptionsChanged()

    def setSpeed(self, newSpeed: Speed) -> None:  # noqa: N802
        self.simSpeed = newSpeed
        self.fireOptionsChanged()

    def animate(self) -> None:
        self.acycle = (self.acycle + 1) % 960
        if self.acycle % 2 == 0:
            self.step()
        self.moveObjects()
        self.animateTiles()

    def allSprites(self) -> list[Sprite]:  # noqa: N802
        return list(self.sprites)

    def moveObjects(self) -> None:  # noqa: N802
        for sprite in self.allSprites():
            sprite.move()
            if sprite.frame == 0:
                self.sprites.remove(sprite)

    def animateTiles(self) -> None:  # noqa: N802
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                tilevalue = self.map[y][x]
                spec = Tiles.get(tilevalue & TileConstants.LOMASK)
                if spec is not None and spec.animNext is not None:
                    flags = tilevalue & TileConstants.ALLBITS
                    self.setTile(
                        x, y, spec.animNext.tileNumber | flags
                    )

    def getCityPopulation(self) -> int:  # noqa: N802
        return self.lastCityPop

    def makeSound(self, x: int, y: int, sound: Sound) -> None:  # noqa: N802
        self.fireCitySound(sound, CityLocation(x, y))

    def makeEarthquake(self) -> None:  # noqa: N802
        self.makeSound(self.centerMassX, self.centerMassY, Sound.EXPLOSION_LOW)
        self.fireEarthquakeStarted()

        self.sendMessageAt(
            MicropolisMessage.EARTHQUAKE_REPORT, self.centerMassX, self.centerMassY
        )
        time = self.PRNG.nextInt(701) + 300
        for _z in range(time):
            x = self.PRNG.nextInt(self.getWidth())
            y = self.PRNG.nextInt(self.getHeight())

            if TileConstants.isVulnerable(self.getTile(x, y)):
                if self.PRNG.nextInt(4) != 0:
                    self.setTile(x, y, TileConstants.RUBBLE + self.PRNG.nextInt(4))
                else:
                    self.setTile(x, y, TileConstants.FIRE + self.PRNG.nextInt(8))

    def setFire(self) -> None:  # noqa: N802
        x = self.PRNG.nextInt(self.getWidth())
        y = self.PRNG.nextInt(self.getHeight())
        t = self.getTile(x, y)

        if TileConstants.isArsonable(t):
            self.setTile(x, y, TileConstants.FIRE + self.PRNG.nextInt(8))
            self.crashLocation = CityLocation(x, y)
            self.sendMessageAt(MicropolisMessage.FIRE_REPORT, x, y)

    def makeFire(self) -> None:  # noqa: N802
        for _t in range(40):
            x = self.PRNG.nextInt(self.getWidth())
            y = self.PRNG.nextInt(self.getHeight())
            tile = self.getTile(x, y)
            if (
                not TileConstants.isZoneCenter(tile)
                and TileConstants.isCombustible(tile)
            ):
                if 21 < tile < TileConstants.LASTZONE:
                    self.setTile(x, y, TileConstants.FIRE + self.PRNG.nextInt(8))
                    self.sendMessageAt(MicropolisMessage.FIRE_REPORT, x, y)
                    return

    def makeMeltdown(self) -> bool:  # noqa: N802
        candidates: list[CityLocation] = []
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                if self.getTile(x, y) == TileConstants.NUCLEAR:
                    candidates.append(CityLocation(x, y))

        if not candidates:
            return False

        i = self.PRNG.nextInt(len(candidates))
        p = candidates[i]
        self.doMeltdown(p.x, p.y)
        return True

    def makeMonster(self) -> None:  # noqa: N802
        monster = self.getSprite(SpriteKind.GOD)
        if monster is not None:
            monster.soundCount = 1
            monster.count = 1000
            monster.flag = False
            monster.destX = self.pollutionMaxLocationX
            monster.destY = self.pollutionMaxLocationY
            return

        for _i in range(300):
            x = self.PRNG.nextInt(self.getWidth() - 19) + 10
            y = self.PRNG.nextInt(self.getHeight() - 9) + 5
            t = self.getTile(x, y)
            if t == TileConstants.RIVER:
                self.makeMonsterAt(x, y)
                return

        self.makeMonsterAt(self.getWidth() // 2, self.getHeight() // 2)

    def makeMonsterAt(self, xpos: int, ypos: int) -> None:  # noqa: N802
        self.sprites.append(MonsterSprite(self, xpos, ypos))
        self.sendMessageAt(MicropolisMessage.MONSTER_REPORT, xpos, ypos)

    def makeTornado(self) -> None:  # noqa: N802
        tornado = self.getSprite(SpriteKind.TOR)
        if tornado is not None:
            tornado.count = 200
            return

        xpos = self.PRNG.nextInt(self.getWidth() - 19) + 10
        ypos = self.PRNG.nextInt(self.getHeight() - 19) + 10
        self.sprites.append(TornadoSprite(self, xpos, ypos))
        self.sendMessageAt(MicropolisMessage.TORNADO_REPORT, xpos, ypos)

    def makeFlood(self) -> None:  # noqa: N802
        DX = [0, 1, 0, -1]
        DY = [-1, 0, 1, 0]

        for _z in range(300):
            x = self.PRNG.nextInt(self.getWidth())
            y = self.PRNG.nextInt(self.getHeight())
            tile = self.getTile(x, y)
            if TileConstants.isRiverEdge(tile):
                for t in range(4):
                    xx = x + DX[t]
                    yy = y + DY[t]
                    if self.testBounds(xx, yy):
                        c = self.map[yy][xx]
                        if TileConstants.isFloodable(c & TileConstants.LOMASK):
                            self.setTile(xx, yy, TileConstants.FLOOD)
                            self.floodCnt = 30
                            self.sendMessageAt(MicropolisMessage.FLOOD_REPORT, xx, yy)
                            self.floodX = xx
                            self.floodY = yy
                            return

    # =========================================================================
    # Ciclo de vida de zonas
    # =========================================================================

    def killZone(self, xpos: int, ypos: int, zoneTile: int) -> None:  # noqa: N802
        self.rateOGMem[ypos // 8][xpos // 8] -= 20

        dim = TileConstants.getZoneSizeFor(zoneTile & TileConstants.LOMASK)
        if dim is None:
            return

        self.shutdownZone(xpos, ypos, dim)

    def powerZone(  # noqa: N802
        self, xpos: int, ypos: int, zoneSize: CityDimension
    ) -> None:
        for dx in range(zoneSize.width):
            for dy in range(zoneSize.height):
                x = xpos - 1 + dx
                y = ypos - 1 + dy
                tile = self.getTileRaw(x, y)
                ts = Tiles.get(tile & TileConstants.LOMASK)
                if ts is not None and ts.onPower is not None:
                    self.setTile(x, y, ts.onPower.tileNumber | (tile & TileConstants.ALLBITS))

    def shutdownZone(  # noqa: N802
        self, xpos: int, ypos: int, zoneSize: CityDimension
    ) -> None:
        for dx in range(zoneSize.width):
            for dy in range(zoneSize.height):
                x = xpos - 1 + dx
                y = ypos - 1 + dy
                tile = self.getTileRaw(x, y)
                ts = Tiles.get(tile & TileConstants.LOMASK)
                if ts is not None and ts.onShutdown is not None:
                    self.setTile(
                        x, y, ts.onShutdown.tileNumber | (tile & TileConstants.ALLBITS)
                    )

    def makeExplosion(self, xpos: int, ypos: int) -> None:  # noqa: N802
        self.makeExplosionAt(xpos * 16 + 8, ypos * 16 + 8)

    def makeExplosionAt(self, x: int, y: int) -> None:  # noqa: N802
        self.sprites.append(ExplosionSprite(self, x, y))

    # =========================================================================
    # Crescimento, mensagens e consultas
    # =========================================================================

    def checkGrowth(self) -> None:  # noqa: N802
        if self.cityTime % 4 == 0:
            newPop = (self.resPop + self.comPop * 8 + self.indPop * 8) * 20
            if self.lastCityPop != 0:
                z = None
                if self.lastCityPop < 500000 and newPop >= 500000:
                    z = MicropolisMessage.POP_500K_REACHED
                elif self.lastCityPop < 100000 and newPop >= 100000:
                    z = MicropolisMessage.POP_100K_REACHED
                elif self.lastCityPop < 50000 and newPop >= 50000:
                    z = MicropolisMessage.POP_50K_REACHED
                elif self.lastCityPop < 10000 and newPop >= 10000:
                    z = MicropolisMessage.POP_10K_REACHED
                elif self.lastCityPop < 2000 and newPop >= 2000:
                    z = MicropolisMessage.POP_2K_REACHED
                if z is not None:
                    self.sendMessage(z)
            self.lastCityPop = newPop

    def doMessages(self) -> None:  # noqa: N802
        self.checkGrowth()

        totalZoneCount = self.resZoneCount + self.comZoneCount + self.indZoneCount
        powerCount = self.nuclearCount + self.coalCount

        z = self.cityTime % 64
        if z == 1:
            if totalZoneCount // 4 >= self.resZoneCount:
                self.sendMessage(MicropolisMessage.NEED_RES)
        elif z == 5:
            if totalZoneCount // 8 >= self.comZoneCount:
                self.sendMessage(MicropolisMessage.NEED_COM)
        elif z == 10:
            if totalZoneCount // 8 >= self.indZoneCount:
                self.sendMessage(MicropolisMessage.NEED_IND)
        elif z == 14:
            if totalZoneCount > 10 and totalZoneCount * 2 > self.roadTotal:
                self.sendMessage(MicropolisMessage.NEED_ROADS)
        elif z == 18:
            if totalZoneCount > 50 and totalZoneCount > self.railTotal:
                self.sendMessage(MicropolisMessage.NEED_RAILS)
        elif z == 22:
            if totalZoneCount > 10 and powerCount == 0:
                self.sendMessage(MicropolisMessage.NEED_POWER)
        elif z == 26:
            self.resCap = self.resPop > 500 and self.stadiumCount == 0
            if self.resCap:
                self.sendMessage(MicropolisMessage.NEED_STADIUM)
        elif z == 28:
            self.indCap = self.indPop > 70 and self.seaportCount == 0
            if self.indCap:
                self.sendMessage(MicropolisMessage.NEED_SEAPORT)
        elif z == 30:
            self.comCap = self.comPop > 100 and self.airportCount == 0
            if self.comCap:
                self.sendMessage(MicropolisMessage.NEED_AIRPORT)
        elif z == 32:
            TM = self.unpoweredZoneCount + self.poweredZoneCount
            if TM != 0:
                if self.poweredZoneCount / TM < 0.7:
                    self.sendMessage(MicropolisMessage.BLACKOUTS)
        elif z == 35:
            if self.pollutionAverage > 60:
                self.sendMessage(MicropolisMessage.HIGH_POLLUTION)
        elif z == 42:
            if self.crimeAverage > 100:
                self.sendMessage(MicropolisMessage.HIGH_CRIME)
        elif z == 45:
            if self.totalPop > 60 and self.fireStationCount == 0:
                self.sendMessage(MicropolisMessage.NEED_FIRESTATION)
        elif z == 48:
            if self.totalPop > 60 and self.policeCount == 0:
                self.sendMessage(MicropolisMessage.NEED_POLICE)
        elif z == 51:
            if self.cityTax > 12:
                self.sendMessage(MicropolisMessage.HIGH_TAXES)
        elif z == 54:
            if self.roadEffect < 20 and self.roadTotal > 30:
                self.sendMessage(MicropolisMessage.ROADS_NEED_FUNDING)
        elif z == 57:
            if self.fireEffect < 700 and self.totalPop > 20:
                self.sendMessage(MicropolisMessage.FIRE_NEED_FUNDING)
        elif z == 60:
            if self.policeEffect < 700 and self.totalPop > 20:
                self.sendMessage(MicropolisMessage.POLICE_NEED_FUNDING)
        elif z == 63:
            if self.trafficAverage > 60:
                self.sendMessage(MicropolisMessage.HIGH_TRAFFIC)

    def clearMes(self) -> None:  # noqa: N802
        """Ponto de extensão mantido por compatibilidade com o original."""
        return

    def sendMessage(self, message: MicropolisMessage) -> None:  # noqa: N802
        self.fireCityMessage(message, None)

    def sendMessageAt(self, message: MicropolisMessage, x: int, y: int) -> None:  # noqa: N802
        self.fireCityMessage(message, CityLocation(x, y))

    def queryZoneStatus(self, xpos: int, ypos: int) -> ZoneStatus:  # noqa: N802
        zs = ZoneStatus()
        zs.building = TileConstants.getDescriptionNumber(self.getTile(xpos, ypos))

        z = (self.popDensity[ypos // 2][xpos // 2] // 64) % 4
        zs.popDensity = z + 1

        z = self.landValueMem[ypos // 2][xpos // 2]
        z = 4 if z < 30 else 5 if z < 80 else 6 if z < 150 else 7
        zs.landValue = z + 1

        z = ((self.crimeMem[ypos // 2][xpos // 2] // 64) % 4) + 8
        zs.crimeLevel = z + 1

        z = max(13, ((self.pollutionMem[ypos // 2][xpos // 2] // 64) % 4) + 12)
        zs.pollution = z + 1

        z = self.rateOGMem[ypos // 8][xpos // 8]
        z = 16 if z < 0 else 17 if z == 0 else 18 if z <= 100 else 19
        zs.growthRate = z + 1

        return zs

    def getResValve(self) -> int:  # noqa: N802
        return self.resValve

    def getComValve(self) -> int:  # noqa: N802
        return self.comValve

    def getIndValve(self) -> int:  # noqa: N802
        return self.indValve

    def setGameLevel(self, newLevel: int) -> None:  # noqa: N802
        assert GameLevel.isValid(newLevel)
        self.gameLevel = newLevel
        self.fireOptionsChanged()

    def setFunds(self, totalFunds: int) -> None:  # noqa: N802
        self.budget.totalFunds = totalFunds

"""Simulação de zonas urbanas e grandes edificações (Strategy por ``B``)."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_behavior import TileBehavior
from micropolisj.engine.tile_constants import *  # noqa: F401,F403 (constantes e utilitários)
from micropolisj.engine.tiles import Tiles
from micropolisj.engine.traffic_gen import TrafficGen, ZoneType

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class MapScanner(TileBehavior):
    """Estratégia de ``TileBehavior`` para zonas e edificações de grande porte.

    Processa energia, usinas, cobertura de bombeiros/polícia, hospital/igreja,
    reparo de danos e crescimento/decaimento R/C/I.
    """

    class B(Enum):
        """Estratégias de simulação tratadas por ``MapScanner``."""

        RESIDENTIAL = "RESIDENTIAL"
        HOSPITAL_CHURCH = "HOSPITAL_CHURCH"
        COMMERCIAL = "COMMERCIAL"
        INDUSTRIAL = "INDUSTRIAL"
        COAL = "COAL"
        NUCLEAR = "NUCLEAR"
        FIRESTATION = "FIRESTATION"
        POLICESTATION = "POLICESTATION"
        STADIUM_EMPTY = "STADIUM_EMPTY"
        STADIUM_FULL = "STADIUM_FULL"
        AIRPORT = "AIRPORT"
        SEAPORT = "SEAPORT"

    def __init__(self, city: "Micropolis", behavior: "MapScanner.B") -> None:
        super().__init__(city)
        self.behavior = behavior
        self.traffic = TrafficGen(city)

    def apply(self) -> None:
        b = self.behavior
        if b == MapScanner.B.RESIDENTIAL:
            self.doResidential()
        elif b == MapScanner.B.HOSPITAL_CHURCH:
            self.doHospitalChurch()
        elif b == MapScanner.B.COMMERCIAL:
            self.doCommercial()
        elif b == MapScanner.B.INDUSTRIAL:
            self.doIndustrial()
        elif b == MapScanner.B.COAL:
            self.doCoalPower()
        elif b == MapScanner.B.NUCLEAR:
            self.doNuclearPower()
        elif b == MapScanner.B.FIRESTATION:
            self.doFireStation()
        elif b == MapScanner.B.POLICESTATION:
            self.doPoliceStation()
        elif b == MapScanner.B.STADIUM_EMPTY:
            self.doStadiumEmpty()
        elif b == MapScanner.B.STADIUM_FULL:
            self.doStadiumFull()
        elif b == MapScanner.B.AIRPORT:
            self.doAirport()
        elif b == MapScanner.B.SEAPORT:
            self.doSeaport()
        else:
            raise AssertionError("behavior não suportado: %r" % (b,))

    def checkZonePower(self) -> bool:  # noqa: N802
        """Atualiza a energia da zona e contabiliza zonas energizadas."""
        zonePwrFlag = self.setZonePower()

        if zonePwrFlag:
            self.city.poweredZoneCount += 1
        else:
            self.city.unpoweredZoneCount += 1

        return zonePwrFlag

    def setZonePower(self) -> bool:  # noqa: N802
        """Sincroniza a energia do tile central com a malha elétrica da cidade."""
        oldPower = self.city.isTilePowered(self.xpos, self.ypos)
        newPower = (
            self.tile == NUCLEAR
            or self.tile == POWERPLANT
            or self.city.hasPower(self.xpos, self.ypos)
        )

        if newPower and not oldPower:
            self.city.setTilePower(self.xpos, self.ypos, True)
            self.city.powerZone(self.xpos, self.ypos, getZoneSizeFor(self.tile))
        elif not newPower and oldPower:
            self.city.setTilePower(self.xpos, self.ypos, False)
            self.city.shutdownZone(self.xpos, self.ypos, getZoneSizeFor(self.tile))

        return newPower

    def zonePlop(self, base: int) -> bool:  # noqa: N802
        """Posiciona uma zona multi-tile a partir do seu tile central."""
        assert isZoneCenter(base)

        bi = Tiles.get(base).getBuildingInfo()
        assert bi is not None
        if bi is None:
            return False

        # Valida toda a pegada antes de modificar o mapa
        for y in range(self.ypos - 1, self.ypos - 1 + bi.height):
            for x in range(self.xpos - 1, self.xpos - 1 + bi.width):
                if not self.city.testBounds(x, y):
                    return False
                if isIndestructible2(self.city.getTile(x, y)):
                    return False

        assert len(bi.members) == bi.width * bi.height
        i = 0
        for y in range(self.ypos - 1, self.ypos - 1 + bi.height):
            for x in range(self.xpos - 1, self.xpos - 1 + bi.width):
                self.city.setTile(x, y, bi.members[i] & 0xFFFF)
                i += 1

        self.tile = self.city.getTile(self.xpos, self.ypos)

        self.setZonePower()
        return True

    def doCoalPower(self) -> None:  # noqa: N802
        self.checkZonePower()
        self.city.coalCount += 1
        if (self.city.cityTime % 8) == 0:
            self.repairZone(POWERPLANT, 4)

        self.city.powerPlants.append(CityLocation(self.xpos, self.ypos))

    def doNuclearPower(self) -> None:  # noqa: N802
        self.checkZonePower()
        if (
            not self.city.noDisasters
            and self.PRNG.nextInt(self.city.MltdwnTab[self.city.gameLevel] + 1) == 0
        ):
            self.city.doMeltdown(self.xpos, self.ypos)
            return

        self.city.nuclearCount += 1
        if (self.city.cityTime % 8) == 0:
            self.repairZone(NUCLEAR, 4)

        self.city.powerPlants.append(CityLocation(self.xpos, self.ypos))

    def doFireStation(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.fireStationCount += 1
        if (self.city.cityTime % 8) == 0:
            self.repairZone(FIRESTATION, 3)

        if powerOn:
            z = self.city.fireEffect
        else:
            z = int(self.city.fireEffect / 2)

        self.traffic.mapX = self.xpos
        self.traffic.mapY = self.ypos
        if not self.traffic.findPerimeterRoad():
            z = int(z / 2)

        self.city.fireStMap[int(self.ypos / 8)][int(self.xpos / 8)] += z

    def doPoliceStation(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.policeCount += 1
        if (self.city.cityTime % 8) == 0:
            self.repairZone(POLICESTATION, 3)

        if powerOn:
            z = self.city.policeEffect
        else:
            z = int(self.city.policeEffect / 2)

        self.traffic.mapX = self.xpos
        self.traffic.mapY = self.ypos
        if not self.traffic.findPerimeterRoad():
            z = int(z / 2)

        self.city.policeMap[int(self.ypos / 8)][int(self.xpos / 8)] += z

    def doStadiumEmpty(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.stadiumCount += 1
        if (self.city.cityTime % 16) == 0:
            self.repairZone(STADIUM, 4)

        if powerOn:
            if ((self.city.cityTime + self.xpos + self.ypos) % 32) == 0:
                self.drawStadium(FULLSTADIUM)
                self.city.setTile(self.xpos + 1, self.ypos, FOOTBALLGAME1)
                self.city.setTile(self.xpos + 1, self.ypos + 1, FOOTBALLGAME2)

    def doStadiumFull(self) -> None:  # noqa: N802
        self.checkZonePower()
        self.city.stadiumCount += 1
        if ((self.city.cityTime + self.xpos + self.ypos) % 8) == 0:
            self.drawStadium(STADIUM)

    def doAirport(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.airportCount += 1
        if (self.city.cityTime % 8) == 0:
            self.repairZone(AIRPORT, 6)

        if powerOn:
            if self.PRNG.nextInt(6) == 0:
                self.city.generatePlane(self.xpos, self.ypos)

            if self.PRNG.nextInt(13) == 0:
                self.city.generateCopter(self.xpos, self.ypos)

    def doSeaport(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.seaportCount += 1
        if (self.city.cityTime % 16) == 0:
            self.repairZone(PORT, 4)

        if powerOn and not self.city.hasSprite(SpriteKind.SHI):
            self.city.generateShip()

    def makeHospital(self) -> None:  # noqa: N802
        if self.city.needHospital > 0:
            self.zonePlop(HOSPITAL)
            self.city.needHospital = 0

        # FIXME: deveria ser 'elif' para não sobrescrever o hospital recém-criado
        if self.city.needChurch > 0:
            self.zonePlop(CHURCH)
            self.city.needChurch = 0

    def doHospitalChurch(self) -> None:  # noqa: N802
        self.checkZonePower()
        if self.tile == HOSPITAL:
            self.city.hospitalCount += 1

            if self.city.cityTime % 16 == 0:
                self.repairZone(HOSPITAL, 3)
            if self.city.needHospital == -1:
                if self.PRNG.nextInt(21) == 0:
                    self.zonePlop(RESCLR)
        elif self.tile == CHURCH:
            self.city.churchCount += 1

            if self.city.cityTime % 16 == 0:
                self.repairZone(CHURCH, 3)
            if self.city.needChurch == -1:
                if self.PRNG.nextInt(21) == 0:
                    self.zonePlop(RESCLR)

    def repairZone(self, zoneCenter: int, zoneSize: int) -> None:  # noqa: N802
        """Restaura gradualmente os tiles periféricos danificados de uma zona."""
        # O tile central fica em (1,1); recua até o tile noroeste (0,0)
        zoneBase = zoneCenter - 1 - zoneSize

        for y in range(zoneSize):
            for x in range(zoneSize):
                xx = self.xpos - 1 + x
                yy = self.ypos - 1 + y

                if self.city.testBounds(xx, yy):
                    thCh = self.city.getTile(xx, yy)
                    if isZoneCenter(thCh):
                        zoneBase += 1
                        continue

                    if isAnimated(thCh):
                        zoneBase += 1
                        continue

                    if not isIndestructible(thCh):
                        self.city.setTile(xx, yy, zoneBase & 0xFFFF)

                zoneBase += 1

    def doCommercial(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.comZoneCount += 1

        tpop = commercialZonePop(self.tile)
        self.city.comPop += tpop

        if tpop > self.PRNG.nextInt(6):
            trafficGood = self.makeTraffic(ZoneType.COMMERCIAL)
        else:
            trafficGood = 1

        if trafficGood == -1:
            value = self.getCRValue()
            self.doCommercialOut(tpop, value)
            return

        if self.PRNG.nextInt(8) == 0:
            locValve = self.evalCommercial(trafficGood)
            zscore = self.city.comValve + locValve

            if not powerOn:
                zscore = -500

            if (
                trafficGood != 0
                and zscore > -350
                and zscore - 26380 > (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                value = self.getCRValue()
                self.doCommercialIn(tpop, value)
                return

            if (
                zscore < 350
                and zscore + 26380 < (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                value = self.getCRValue()
                self.doCommercialOut(tpop, value)

    def doIndustrial(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.indZoneCount += 1

        tpop = industrialZonePop(self.tile)
        self.city.indPop += tpop

        if tpop > self.PRNG.nextInt(6):
            trafficGood = self.makeTraffic(ZoneType.INDUSTRIAL)
        else:
            trafficGood = 1

        if trafficGood == -1:
            self.doIndustrialOut(tpop, self.PRNG.nextInt(2))
            return

        if self.PRNG.nextInt(8) == 0:
            locValve = self.evalIndustrial(trafficGood)
            zscore = self.city.indValve + locValve

            if not powerOn:
                zscore = -500

            if (
                zscore > -350
                and zscore - 26380 > (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                value = self.PRNG.nextInt(2)
                self.doIndustrialIn(tpop, value)
                return

            if (
                zscore < 350
                and zscore + 26380 < (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                value = self.PRNG.nextInt(2)
                self.doIndustrialOut(tpop, value)

    def doResidential(self) -> None:  # noqa: N802
        powerOn = self.checkZonePower()
        self.city.resZoneCount += 1

        if self.tile == RESCLR:
            tpop = self.city.doFreePop(self.xpos, self.ypos)
        else:
            tpop = residentialZonePop(self.tile)

        self.city.resPop += tpop

        if tpop > self.PRNG.nextInt(36):
            trafficGood = self.makeTraffic(ZoneType.RESIDENTIAL)
        else:
            trafficGood = 1

        if trafficGood == -1:
            value = self.getCRValue()
            self.doResidentialOut(tpop, value)
            return

        if self.tile == RESCLR or self.PRNG.nextInt(8) == 0:
            locValve = self.evalResidential(trafficGood)
            zscore = self.city.resValve + locValve

            if not powerOn:
                zscore = -500

            if (
                zscore > -350
                and zscore - 26380 > (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                if tpop == 0 and self.PRNG.nextInt(4) == 0:
                    self.makeHospital()
                    return

                value = self.getCRValue()
                self.doResidentialIn(tpop, value)
                return

            if (
                zscore < 350
                and zscore + 26380 < (self.PRNG.nextInt(0x10000) - 0x8000)
            ):
                value = self.getCRValue()
                self.doResidentialOut(tpop, value)

    def evalLot(self, x: int, y: int) -> int:  # noqa: N802
        """Avalia a adequação de construir uma casa 1x1 em ``(x, y)``."""
        aTile = self.city.getTile(x, y)
        if aTile != DIRT and not isResidentialClear(aTile):
            return -1

        score = 1

        DX = [0, 1, 0, -1]
        DY = [-1, 0, 1, 0]
        for z in range(4):
            xx = x + DX[z]
            yy = y + DY[z]

            if self.city.testBounds(xx, yy):
                tmp = self.city.getTile(xx, yy)
                if isRoadAny(tmp) or isRail(tmp):
                    score += 1

        return score

    def buildHouse(self, value: int) -> None:  # noqa: N802
        """Constrói uma casa 1x1 em um dos 8 lotes ao redor do centro."""
        assert 0 <= value <= 3

        ZeX = [0, -1, 0, 1, -1, 1, -1, 0, 1]
        ZeY = [0, -1, -1, -1, 0, 0, 1, 1, 1]

        bestLoc = 0
        hscore = 0

        for z in range(1, 9):
            xx = self.xpos + ZeX[z]
            yy = self.ypos + ZeY[z]

            if self.city.testBounds(xx, yy):
                score = self.evalLot(xx, yy)

                if score != 0:
                    if score > hscore:
                        hscore = score
                        bestLoc = z

                    if score == hscore and self.PRNG.nextInt(8) == 0:
                        bestLoc = z

        if bestLoc != 0:
            xx = self.xpos + ZeX[bestLoc]
            yy = self.ypos + ZeY[bestLoc]
            houseNumber = value * 3 + self.PRNG.nextInt(3)
            assert 0 <= houseNumber < 12

            assert self.city.testBounds(xx, yy)
            self.city.setTile(xx, yy, (HOUSE + houseNumber) & 0xFFFF)

    def doCommercialIn(self, pop: int, value: int) -> None:  # noqa: N802
        z = int(self.city.getLandValue(self.xpos, self.ypos) / 32)
        if pop > z:
            return

        if pop < 5:
            self.comPlop(pop, value)
            self.adjustROG(8)

    def doIndustrialIn(self, pop: int, value: int) -> None:  # noqa: N802
        if pop < 4:
            self.indPlop(pop, value)
            self.adjustROG(8)

    def doResidentialIn(self, pop: int, value: int) -> None:  # noqa: N802
        assert 0 <= value <= 3

        z = self.city.pollutionMem[int(self.ypos / 2)][int(self.xpos / 2)]
        if z > 128:
            return

        if self.tile == RESCLR:
            if pop < 8:
                self.buildHouse(value)
                self.adjustROG(1)
                return

            if self.city.getPopulationDensity(self.xpos, self.ypos) > 64:
                self.residentialPlop(0, value)
                self.adjustROG(8)
                return
            return

        if pop < 40:
            self.residentialPlop(int(pop / 8) - 1, value)
            self.adjustROG(8)

    def comPlop(self, density: int, value: int) -> None:  # noqa: N802
        base = (value * 5 + density) * 9 + CZB
        self.zonePlop(base)

    def indPlop(self, density: int, value: int) -> None:  # noqa: N802
        base = (value * 4 + density) * 9 + IZB
        self.zonePlop(base)

    def residentialPlop(self, density: int, value: int) -> None:  # noqa: N802
        base = (value * 4 + density) * 9 + RZB
        self.zonePlop(base)

    def doCommercialOut(self, pop: int, value: int) -> None:  # noqa: N802
        if pop > 1:
            self.comPlop(pop - 2, value)
            self.adjustROG(-8)
        elif pop == 1:
            self.zonePlop(COMCLR)
            self.adjustROG(-8)

    def doIndustrialOut(self, pop: int, value: int) -> None:  # noqa: N802
        if pop > 1:
            self.indPlop(pop - 2, value)
            self.adjustROG(-8)
        elif pop == 1:
            self.zonePlop(INDCLR)
            self.adjustROG(-8)

    def doResidentialOut(self, pop: int, value: int) -> None:  # noqa: N802
        assert 0 <= value < 4

        Brdr = [0, 3, 6, 1, 4, 7, 2, 5, 8]

        if pop == 0:
            return

        if pop > 16:
            self.residentialPlop(int((pop - 24) / 8), value)
            self.adjustROG(-8)
            return

        if pop == 16:
            pwr = self.city.isTilePowered(self.xpos, self.ypos)
            self.city.setTile(self.xpos, self.ypos, RESCLR)
            self.city.setTilePower(self.xpos, self.ypos, pwr)

            for x in range(self.xpos - 1, self.xpos + 2):
                for y in range(self.ypos - 1, self.ypos + 2):
                    if self.city.testBounds(x, y):
                        if not (x == self.xpos and y == self.ypos):
                            houseNumber = value * 3 + self.PRNG.nextInt(3)
                            self.city.setTile(x, y, (HOUSE + houseNumber) & 0xFFFF)

            self.adjustROG(-8)
            return

        if pop < 16:
            self.adjustROG(-1)
            z = 0

            for x in range(self.xpos - 1, self.xpos + 2):
                for y in range(self.ypos - 1, self.ypos + 2):
                    if self.city.testBounds(x, y):
                        loc = self.city.map[y][x] & LOMASK
                        if LHTHR <= loc <= HHTHR:
                            self.city.setTile(x, y, (Brdr[z] + RESCLR - 4) & 0xFFFF)
                            return
                    z += 1

    def evalCommercial(self, traf: int) -> int:  # noqa: N802
        if traf < 0:
            return -3000

        return self.city.comRate[int(self.ypos / 8)][int(self.xpos / 8)]

    def evalIndustrial(self, traf: int) -> int:  # noqa: N802
        if traf < 0:
            return -1000
        return 0

    def evalResidential(self, traf: int) -> int:  # noqa: N802
        if traf < 0:
            return -3000

        value = self.city.getLandValue(self.xpos, self.ypos)
        value -= self.city.pollutionMem[int(self.ypos / 2)][int(self.xpos / 2)]

        if value < 0:
            value = 0
        else:
            value *= 32

        if value > 6000:
            value = 6000

        return value - 3000

    def getCRValue(self) -> int:  # noqa: N802
        lval = self.city.getLandValue(self.xpos, self.ypos)
        lval -= self.city.pollutionMem[int(self.ypos / 2)][int(self.xpos / 2)]

        if lval < 30:
            return 0

        if lval < 80:
            return 1

        if lval < 150:
            return 2

        return 3

    def adjustROG(self, amount: int) -> None:  # noqa: N802
        self.city.rateOGMem[int(self.ypos / 8)][int(self.xpos / 8)] += 4 * amount

    def drawStadium(self, zoneCenter: int) -> None:  # noqa: N802
        zoneBase = zoneCenter - 1 - 4

        for y in range(4):
            for x in range(4):
                self.city.setTile(
                    self.xpos - 1 + x, self.ypos - 1 + y, zoneBase & 0xFFFF
                )
                zoneBase += 1
        self.city.setTilePower(self.xpos, self.ypos, True)

    def makeTraffic(self, zoneType: ZoneType) -> int:  # noqa: N802
        self.traffic.mapX = self.xpos
        self.traffic.mapY = self.ypos
        self.traffic.sourceZone = zoneType
        return self.traffic.makeTraffic()

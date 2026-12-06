"""Busca de rotas e geração de tráfego urbano."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.tile_constants import *  # noqa: F401,F403 (constantes)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class TrafficGen:
    """Simula viagens por estradas/ferrovias e acumula densidade de tráfego."""

    class ZoneType(Enum):
        """Tipos de zona de origem/destino da simulação de tráfego."""

        RESIDENTIAL = "RESIDENTIAL"
        COMMERCIAL = "COMMERCIAL"
        INDUSTRIAL = "INDUSTRIAL"

    MAX_TRAFFIC_DISTANCE = 30

    # Perímetro externo de uma zona 3x3
    PerimX = [-1, 0, 1, 2, 2, 2, 1, 0, -1, -2, -2, -2]
    PerimY = [-2, -2, -2, -1, 0, 1, 2, 2, 2, 1, 0, -1]

    # Vetores das 4 direções cardeais: Norte, Leste, Sul, Oeste
    DX = [0, 1, 0, -1]
    DY = [-1, 0, 1, 0]

    def __init__(self, city: "Micropolis") -> None:
        self.city = city
        self.mapX: int = 0
        self.mapY: int = 0
        self.sourceZone: "TrafficGen.ZoneType" = TrafficGen.ZoneType.RESIDENTIAL
        self.lastdir: int = 0
        self.positions: list[CityLocation] = []

    def makeTraffic(self) -> int:  # noqa: N802
        """Executa uma viagem completa a partir de ``(mapX, mapY)``.

        Retorna 1 se chegou a um destino válido, 0 se encontrou estrada mas não
        alcançou destino, e -1 se não há via no perímetro.
        """
        if self.findPerimeterRoad():
            if self.tryDrive():
                self.setTrafficMem()
                return 1

            return 0
        else:
            return -1

    def setTrafficMem(self) -> None:  # noqa: N802
        """Acumula 50 unidades de tráfego em cada estrada amostrada na rota."""
        while self.positions:
            pos = self.positions.pop()
            self.mapX = pos.x
            self.mapY = pos.y
            assert self.city.testBounds(self.mapX, self.mapY)

            tile = self.city.getTile(self.mapX, self.mapY)
            if ROADBASE <= tile < POWERBASE:
                self.city.addTraffic(self.mapX, self.mapY, 50)

    def findPerimeterRoad(self) -> bool:  # noqa: N802
        """Procura estrada/ferrovia nas 12 células do perímetro da zona 3x3."""
        for z in range(12):
            tx = self.mapX + TrafficGen.PerimX[z]
            ty = self.mapY + TrafficGen.PerimY[z]

            if self.roadTest(tx, ty):
                self.mapX = tx
                self.mapY = ty
                return True
        return False

    def roadTest(self, tx: int, ty: int) -> bool:  # noqa: N802
        """Verifica se ``(tx, ty)`` é transitável por tráfego."""
        if not self.city.testBounds(tx, ty):
            return False

        c = self.city.getTile(tx, ty)

        if c < ROADBASE:
            return False
        elif c > LASTRAIL:
            return False
        elif POWERBASE <= c < LASTPOWER:
            return False
        else:
            return True

    def tryDrive(self) -> bool:  # noqa: N802
        """Tenta percorrer a malha viária até um destino compatível."""
        self.lastdir = 5
        self.positions.clear()

        z = 0
        while z < TrafficGen.MAX_TRAFFIC_DISTANCE:
            if self.tryGo(z):
                if self.driveDone():
                    return True
            else:
                if self.positions:
                    self.positions.pop()
                    z += 3
                else:
                    return False
            z += 1

        return False

    def tryGo(self, z: int) -> bool:  # noqa: N802
        """Tenta avançar uma célula em uma das 4 direções cardeais."""
        rdir = self.city.PRNG.nextInt(4)

        for d in range(rdir, rdir + 4):
            realdir = d % 4
            if realdir == self.lastdir:
                continue

            if self.roadTest(
                self.mapX + TrafficGen.DX[realdir],
                self.mapY + TrafficGen.DY[realdir],
            ):
                self.mapX += TrafficGen.DX[realdir]
                self.mapY += TrafficGen.DY[realdir]
                self.lastdir = (realdir + 2) % 4

                if z % 2 == 1:
                    # Amostra a rota a cada dois movimentos
                    self.positions.append(CityLocation(self.mapX, self.mapY))

                return True

        return False

    def driveDone(self) -> bool:  # noqa: N802
        """Verifica se há um destino compatível ao lado da posição atual."""
        if self.sourceZone == TrafficGen.ZoneType.RESIDENTIAL:
            low = COMBASE
            high = NUCLEAR
        elif self.sourceZone == TrafficGen.ZoneType.COMMERCIAL:
            low = LHTHR
            high = PORT
        elif self.sourceZone == TrafficGen.ZoneType.INDUSTRIAL:
            low = LHTHR
            high = COMBASE
        else:
            raise RuntimeError("unreachable")

        # Norte
        if self.mapY > 0:
            tile = self.city.getTile(self.mapX, self.mapY - 1)
            if low <= tile <= high:
                return True
        # Leste
        if self.mapX + 1 < self.city.getWidth():
            tile = self.city.getTile(self.mapX + 1, self.mapY)
            if low <= tile <= high:
                return True
        # Sul
        if self.mapY + 1 < self.city.getHeight():
            tile = self.city.getTile(self.mapX, self.mapY + 1)
            if low <= tile <= high:
                return True
        # Oeste
        if self.mapX > 0:
            tile = self.city.getTile(self.mapX - 1, self.mapY)
            if low <= tile <= high:
                return True

        return False


# Atalho de módulo, preservando o enum interno ``TrafficGen.ZoneType``
ZoneType = TrafficGen.ZoneType

"""Geração procedural de terrenos (ilhas, rios, lagos e florestas)."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Optional

from micropolisj.engine.rng import JavaRandom
from micropolisj.engine.tile_constants import *  # noqa: F401,F403 (constantes)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class MapGenerator:
    """Gera o mapa de uma nova cidade combinando carimbos e autotiling."""

    class CreateIsland(Enum):
        """Políticas de criação de mapa como ilha."""

        NEVER = "NEVER"
        ALWAYS = "ALWAYS"
        SELDOM = "SELDOM"  # 10% das vezes

    # Carimbo 9x9 para rios largos e recortes costeiros
    # 0 = transparente, 2 = RIVER, 3 = REDGE, 4 = CHANNEL
    BRMatrix = [
        [0, 0, 0, 3, 3, 3, 0, 0, 0],
        [0, 0, 3, 2, 2, 2, 3, 0, 0],
        [0, 3, 2, 2, 2, 2, 2, 3, 0],
        [3, 2, 2, 2, 2, 2, 2, 2, 3],
        [3, 2, 2, 2, 4, 2, 2, 2, 3],
        [3, 2, 2, 2, 2, 2, 2, 2, 3],
        [0, 3, 2, 2, 2, 2, 2, 3, 0],
        [0, 0, 3, 2, 2, 2, 3, 0, 0],
        [0, 0, 0, 3, 3, 3, 0, 0, 0],
    ]

    # Carimbo 6x6 para rios estreitos, lagos e detalhes costeiros
    SRMatrix = [
        [0, 0, 3, 3, 0, 0],
        [0, 3, 2, 2, 3, 0],
        [3, 2, 2, 2, 2, 3],
        [3, 2, 2, 2, 2, 3],
        [0, 3, 2, 2, 3, 0],
        [0, 0, 3, 3, 0, 0],
    ]

    # Lookup de autotiling das margens de água
    REdTab = [
        RIVEDGE + 8,
        RIVEDGE + 8,
        RIVEDGE + 12,
        RIVEDGE + 10,
        RIVEDGE + 0,
        RIVER,
        RIVEDGE + 14,
        RIVEDGE + 12,
        RIVEDGE + 4,
        RIVEDGE + 6,
        RIVER,
        RIVEDGE + 8,
        RIVEDGE + 2,
        RIVEDGE + 4,
        RIVEDGE + 0,
        RIVER,
    ]

    # Lookup de suavização das bordas de floresta
    TEdTab = [
        0,
        0,
        0,
        34,
        0,
        0,
        36,
        35,
        0,
        32,
        0,
        33,
        30,
        31,
        29,
        37,
    ]

    # Rosa dos ventos de 8 direções (N, NE, L, SE, S, SO, O, NO)
    DIRECTION_TABX = [0, 1, 1, 1, 0, -1, -1, -1]
    DIRECTION_TABY = [-1, -1, 0, 1, 1, 1, 0, -1]

    # Vizinhos ortogonais usados no autotiling (O, S, L, N)
    DX = [-1, 0, 1, 0]
    DY = [0, 1, 0, -1]

    def __init__(self, engine: "Micropolis") -> None:
        assert engine is not None
        self.engine = engine
        self.map = engine.map
        self.PRNG: Optional[JavaRandom] = None

        self.createIsland = MapGenerator.CreateIsland.SELDOM
        self.treeLevel = -1
        self.curveLevel = -1
        self.lakeLevel = -1

        self.xStart = 0
        self.yStart = 0
        self.mapX = 0
        self.mapY = 0
        self.dir = 0
        self.lastDir = 0

    def getWidth(self) -> int:  # noqa: N802
        return len(self.map[0])

    def getHeight(self) -> int:  # noqa: N802
        return len(self.map)

    def generateNewCity(self) -> None:  # noqa: N802
        from micropolisj.engine.micropolis import Micropolis

        r = Micropolis.DEFAULT_PRNG.nextLong()
        self.generateSomeCity(r)

    def generateSomeCity(self, r: int) -> None:  # noqa: N802
        self.generateMap(r)
        self.engine.fireWholeMapChanged()

    def generateMap(self, r: int) -> None:  # noqa: N802
        """Executa o pipeline completo de geração a partir da semente ``r``."""
        self.PRNG = JavaRandom(r)

        if self.createIsland == MapGenerator.CreateIsland.SELDOM:
            if self.PRNG.nextInt(100) < 10:
                self.makeIsland()
                return

        if self.createIsland == MapGenerator.CreateIsland.ALWAYS:
            self.makeNakedIsland()
        else:
            self.clearMap()

        self.getRandStart()

        if self.curveLevel != 0:
            self.doRivers()

        if self.lakeLevel != 0:
            self.makeLakes()

        self.smoothRiver()

        if self.treeLevel != 0:
            self.doTrees()

    def makeIsland(self) -> None:  # noqa: N802
        self.makeNakedIsland()
        self.smoothRiver()
        self.doTrees()

    def erand(self, limit: int) -> int:
        """Sorteio enviesado para valores menores (mínimo de dois uniformes)."""
        return min(self.PRNG.nextInt(limit), self.PRNG.nextInt(limit))

    def makeNakedIsland(self) -> None:  # noqa: N802
        ISLAND_RADIUS = 18
        WORLD_X = self.getWidth()
        WORLD_Y = self.getHeight()

        for y in range(WORLD_Y):
            for x in range(WORLD_X):
                self.map[y][x] = RIVER

        for y in range(5, WORLD_Y - 5):
            for x in range(5, WORLD_X - 5):
                self.map[y][x] = DIRT

        # Recortes orgânicos nas costas Norte e Sul
        for x in range(0, WORLD_X - 5, 2):
            self.mapX = x
            self.mapY = self.erand(ISLAND_RADIUS + 1)
            self.BRivPlop()
            self.mapY = (WORLD_Y - 10) - self.erand(ISLAND_RADIUS + 1)
            self.BRivPlop()
            self.mapY = 0
            self.SRivPlop()
            self.mapY = WORLD_Y - 6
            self.SRivPlop()

        # Recortes orgânicos nas costas Oeste e Leste
        for y in range(0, WORLD_Y - 5, 2):
            self.mapY = y
            self.mapX = self.erand(ISLAND_RADIUS + 1)
            self.BRivPlop()
            self.mapX = (WORLD_X - 10) - self.erand(ISLAND_RADIUS + 1)
            self.BRivPlop()
            self.mapX = 0
            self.SRivPlop()
            self.mapX = WORLD_X - 6
            self.SRivPlop()

    def clearMap(self) -> None:  # noqa: N802
        for y in range(len(self.map)):
            for x in range(len(self.map[y])):
                self.map[y][x] = DIRT

    def getRandStart(self) -> None:  # noqa: N802
        self.xStart = 40 + self.PRNG.nextInt(self.getWidth() - 79)
        self.yStart = 33 + self.PRNG.nextInt(self.getHeight() - 66)

        self.mapX = self.xStart
        self.mapY = self.yStart

    def makeLakes(self) -> None:  # noqa: N802
        if self.lakeLevel < 0:
            lim1 = self.PRNG.nextInt(11)
        else:
            lim1 = int(self.lakeLevel / 2)

        for _t in range(lim1):
            x = self.PRNG.nextInt(self.getWidth() - 20) + 10
            y = self.PRNG.nextInt(self.getHeight() - 19) + 10
            lim2 = self.PRNG.nextInt(13) + 2

            for _z in range(lim2):
                self.mapX = x - 6 + self.PRNG.nextInt(13)
                self.mapY = y - 6 + self.PRNG.nextInt(13)

                if self.PRNG.nextInt(5) != 0:
                    self.SRivPlop()
                else:
                    self.BRivPlop()

    def doRivers(self) -> None:  # noqa: N802
        self.dir = self.PRNG.nextInt(4)
        self.lastDir = self.dir
        self.doBRiv()

        self.mapX = self.xStart
        self.mapY = self.yStart
        self.dir = self.lastDir ^ 4
        self.lastDir = self.dir
        self.doBRiv()

        self.mapX = self.xStart
        self.mapY = self.yStart
        self.lastDir = self.PRNG.nextInt(4)
        self.doSRiv()

    def doBRiv(self) -> None:  # noqa: N802
        if self.curveLevel < 0:
            r1 = 100
            r2 = 200
        else:
            r1 = self.curveLevel + 10
            r2 = self.curveLevel + 100

        while self.engine.testBounds(self.mapX + 4, self.mapY + 4):
            self.BRivPlop()
            if self.PRNG.nextInt(r1 + 1) < 10:
                self.dir = self.lastDir
            else:
                if self.PRNG.nextInt(r2 + 1) > 90:
                    self.dir += 1
                if self.PRNG.nextInt(r2 + 1) > 90:
                    self.dir -= 1
            self.moveMap(self.dir)

    def doSRiv(self) -> None:  # noqa: N802
        if self.curveLevel < 0:
            r1 = 100
            r2 = 200
        else:
            r1 = self.curveLevel + 10
            r2 = self.curveLevel + 100

        while self.engine.testBounds(self.mapX + 3, self.mapY + 3):
            self.SRivPlop()
            if self.PRNG.nextInt(r1 + 1) < 10:
                self.dir = self.lastDir
            else:
                if self.PRNG.nextInt(r2 + 1) > 90:
                    self.dir += 1
                if self.PRNG.nextInt(r2 + 1) > 90:
                    self.dir -= 1
            self.moveMap(self.dir)

    def BRivPlop(self) -> None:  # noqa: N802
        for x in range(9):
            for y in range(9):
                self.putOnMap(MapGenerator.BRMatrix[y][x], x, y)

    def SRivPlop(self) -> None:  # noqa: N802
        for x in range(6):
            for y in range(6):
                self.putOnMap(MapGenerator.SRMatrix[y][x], x, y)

    def putOnMap(self, mapChar: int, xoff: int, yoff: int) -> None:  # noqa: N802
        """Grava um tile do carimbo respeitando a hierarquia água/margem/canal."""
        if mapChar == 0:
            return

        xloc = self.mapX + xoff
        yloc = self.mapY + yoff

        if not self.engine.testBounds(xloc, yloc):
            return

        tmp = self.map[yloc][xloc]
        if tmp != DIRT:
            tmp &= LOMASK
            if tmp == RIVER and mapChar != CHANNEL:
                return
            if tmp == CHANNEL:
                return
        self.map[yloc][xloc] = mapChar & 0xFFFF

    def smoothRiver(self) -> None:  # noqa: N802
        """Autotiling das margens de água (tiles ``REDGE``)."""
        for my in range(len(self.map)):
            for mx in range(len(self.map[my])):
                if self.map[my][mx] == REDGE:
                    bitindex = 0

                    for z in range(4):
                        bitindex <<= 1
                        xtem = mx + MapGenerator.DX[z]
                        ytem = my + MapGenerator.DY[z]
                        if (
                            self.engine.testBounds(xtem, ytem)
                            and (self.map[ytem][xtem] & LOMASK) != DIRT
                            and (
                                (self.map[ytem][xtem] & LOMASK) < WOODS_LOW
                                or (self.map[ytem][xtem] & LOMASK) > WOODS_HIGH
                            )
                        ):
                            bitindex |= 1

                    temp = MapGenerator.REdTab[bitindex & 15]
                    if temp != RIVER and self.PRNG.nextInt(2) != 0:
                        temp += 1
                    self.map[my][mx] = temp

    def doTrees(self) -> None:  # noqa: N802
        if self.treeLevel < 0:
            amount = self.PRNG.nextInt(101) + 50
        else:
            amount = self.treeLevel + 3

        for _x in range(amount):
            xloc = self.PRNG.nextInt(self.getWidth())
            yloc = self.PRNG.nextInt(self.getHeight())
            self.treeSplash(xloc, yloc)

        self.smoothTrees()
        self.smoothTrees()

    def treeSplash(self, xloc: int, yloc: int) -> None:  # noqa: N802
        """Planta uma mancha de floresta por passeio aleatório em 8 direções."""
        if self.treeLevel < 0:
            dis = self.PRNG.nextInt(151) + 50
        else:
            dis = self.PRNG.nextInt(101 + self.treeLevel * 2) + 50

        self.mapX = xloc
        self.mapY = yloc

        for _z in range(dis):
            d = self.PRNG.nextInt(8)
            self.moveMap(d)

            if not self.engine.testBounds(self.mapX, self.mapY):
                return

            if (self.map[self.mapY][self.mapX] & LOMASK) == DIRT:
                self.map[self.mapY][self.mapX] = WOODS

    def moveMap(self, direction: int) -> None:  # noqa: N802
        direction = direction & 7
        self.mapX += MapGenerator.DIRECTION_TABX[direction]
        self.mapY += MapGenerator.DIRECTION_TABY[direction]

    def smoothTrees(self) -> None:  # noqa: N802
        """Autotiling das bordas de floresta."""
        for my in range(len(self.map)):
            for mx in range(len(self.map[my])):
                if isTree(self.map[my][mx]):
                    bitindex = 0
                    for z in range(4):
                        bitindex <<= 1
                        xtem = mx + MapGenerator.DX[z]
                        ytem = my + MapGenerator.DY[z]
                        if self.engine.testBounds(
                            xtem, ytem
                        ) and isTree(self.map[ytem][xtem]):
                            bitindex |= 1

                    temp = MapGenerator.TEdTab[bitindex & 15]
                    if temp != 0:
                        if temp != WOODS:
                            # Alterna a variante visual em padrão xadrez
                            if ((mx + my) & 1) != 0:
                                temp -= 8
                        self.map[my][mx] = temp
                    else:
                        self.map[my][mx] = temp

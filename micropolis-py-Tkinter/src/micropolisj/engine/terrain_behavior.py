"""Simulação de fogo, enchentes, radiação, vias, trilhos e explosões."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_behavior import TileBehavior
from micropolisj.engine.tile_constants import *  # noqa: F401,F403 (constantes e utilitários)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class TerrainBehavior(TileBehavior):
    """Estratégia de ``TileBehavior`` para terrenos dinâmicos e desastres."""

    class B(Enum):
        """Estratégias de terreno suportadas."""

        FIRE = "FIRE"
        FLOOD = "FLOOD"
        RADIOACTIVE = "RADIOACTIVE"
        ROAD = "ROAD"
        RAIL = "RAIL"
        EXPLOSION = "EXPLOSION"

    def __init__(self, city: "Micropolis", behavior: "TerrainBehavior.B") -> None:
        super().__init__(city)
        self.behavior = behavior

    def apply(self) -> None:
        b = self.behavior
        if b == TerrainBehavior.B.FIRE:
            self.doFire()
        elif b == TerrainBehavior.B.FLOOD:
            self.doFlood()
        elif b == TerrainBehavior.B.RADIOACTIVE:
            self.doRadioactiveTile()
        elif b == TerrainBehavior.B.ROAD:
            self.doRoad()
        elif b == TerrainBehavior.B.RAIL:
            self.doRail()
        elif b == TerrainBehavior.B.EXPLOSION:
            self.doExplosion()
        else:
            raise AssertionError("behavior não suportado: %r" % (b,))

    def doFire(self) -> None:  # noqa: N802
        self.city.firePop += 1

        if self.PRNG.nextInt(4) != 0:
            return

        DX = [0, 1, 0, -1]
        DY = [-1, 0, 1, 0]

        # Propagação do incêndio nas 4 direções cardeais
        for direction in range(4):
            if self.PRNG.nextInt(8) == 0:
                xtem = self.xpos + DX[direction]
                ytem = self.ypos + DY[direction]
                if not self.city.testBounds(xtem, ytem):
                    continue

                c = self.city.getTile(xtem, ytem)
                if isCombustible(c):
                    if isZoneCenter(c):
                        self.city.killZone(xtem, ytem, c)
                        if c > IZB:
                            self.city.makeExplosion(xtem, ytem)
                    self.city.setTile(
                        xtem, ytem, (FIRE + self.PRNG.nextInt(4)) & 0xFFFF
                    )

        # Velocidade de extinção conforme a cobertura local de bombeiros
        cov = self.city.getFireStationCoverage(self.xpos, self.ypos)
        rate = 1 if cov > 100 else 2 if cov > 20 else 3 if cov != 0 else 10

        if self.PRNG.nextInt(rate + 1) == 0:
            self.city.setTile(
                self.xpos, self.ypos, (RUBBLE + self.PRNG.nextInt(4)) & 0xFFFF
            )

    def doFlood(self) -> None:  # noqa: N802
        DX = [0, 1, 0, -1]
        DY = [-1, 0, 1, 0]

        if self.city.floodCnt != 0:
            for z in range(4):
                if self.PRNG.nextInt(8) == 0:
                    xx = self.xpos + DX[z]
                    yy = self.ypos + DY[z]
                    if self.city.testBounds(xx, yy):
                        t = self.city.getTile(xx, yy)
                        if (
                            isCombustible(t)
                            or t == DIRT
                            or (WOODS5 <= t < FLOOD)
                        ):
                            if isZoneCenter(t):
                                self.city.killZone(xx, yy, t)
                            self.city.setTile(
                                xx, yy, (FLOOD + self.PRNG.nextInt(3)) & 0xFFFF
                            )
        else:
            # Enchente encerrada: seca gradualmente
            if self.PRNG.nextInt(16) == 0:
                self.city.setTile(self.xpos, self.ypos, DIRT)

    def doRadioactiveTile(self) -> None:  # noqa: N802
        if self.PRNG.nextInt(4096) == 0:
            self.city.setTile(self.xpos, self.ypos, DIRT)

    # Base dos tiles de estrada indexada pelo nível visual de tráfego
    TRAFFIC_DENSITY_TAB = [ROADBASE, LTRFBASE, HTRFBASE]

    def doRoad(self) -> None:  # noqa: N802
        self.city.roadTotal += 1

        if self.city.roadEffect < 30:
            if self.PRNG.nextInt(512) == 0:
                if not isConductive(self.tile):
                    if self.city.roadEffect < self.PRNG.nextInt(32):
                        if isOverWater(self.tile):
                            self.city.setTile(self.xpos, self.ypos, RIVER)
                        else:
                            self.city.setTile(
                                self.xpos,
                                self.ypos,
                                (RUBBLE + self.PRNG.nextInt(4)) & 0xFFFF,
                            )
                        return

        if not isCombustible(self.tile):  # ponte rodoviária sobre água
            self.city.roadTotal += 4
            if self.doBridge():
                return

        # Faixa atual de animação de tráfego exibida pelo tile
        if self.tile < LTRFBASE:
            tden = 0
        elif self.tile < HTRFBASE:
            tden = 1
        else:
            self.city.roadTotal += 1
            tden = 2

        trafficDensity = self.city.getTrafficDensity(self.xpos, self.ypos)
        newLevel = 0 if trafficDensity < 64 else 1 if trafficDensity < 192 else 2

        assert 0 <= newLevel < len(TerrainBehavior.TRAFFIC_DENSITY_TAB)

        if tden != newLevel:
            # Preserva os 4 bits inferiores de conectividade da estrada
            z = (
                (self.tile - ROADBASE) & 15
            ) + TerrainBehavior.TRAFFIC_DENSITY_TAB[newLevel]
            self.city.setTile(self.xpos, self.ypos, z & 0xFFFF)

    def doRail(self) -> None:  # noqa: N802
        self.city.railTotal += 1
        self.city.generateTrain(self.xpos, self.ypos)

        if self.city.roadEffect < 30:
            if self.PRNG.nextInt(512) == 0:
                if not isConductive(self.tile):
                    if self.city.roadEffect < self.PRNG.nextInt(32):
                        if isOverWater(self.tile):
                            self.city.setTile(self.xpos, self.ypos, RIVER)
                        else:
                            self.city.setTile(
                                self.xpos,
                                self.ypos,
                                (RUBBLE + self.PRNG.nextInt(4)) & 0xFFFF,
                            )

    def doBridge(self) -> bool:  # noqa: N802
        """Abre/fecha pontes levadiças conforme a proximidade de um navio."""
        HDx = [-2, 2, -2, -1, 0, 1, 2]
        HDy = [-1, -1, 0, 0, 0, 0, 0]
        HBRTAB = [
            HBRDG1,
            HBRDG3,
            HBRDG0,
            RIVER,
            BRWH,
            RIVER,
            HBRDG2,
        ]
        HBRTAB2 = [
            RIVER,
            RIVER,
            HBRIDGE,
            HBRIDGE,
            HBRIDGE,
            HBRIDGE,
            HBRIDGE,
        ]

        VDx = [0, 1, 0, 0, 0, 0, 1]
        VDy = [-2, -2, -1, 0, 1, 2, 2]
        VBRTAB = [
            VBRDG0,
            VBRDG1,
            RIVER,
            BRWV,
            RIVER,
            VBRDG2,
            VBRDG3,
        ]
        VBRTAB2 = [
            VBRIDGE,
            RIVER,
            VBRIDGE,
            VBRIDGE,
            VBRIDGE,
            VBRIDGE,
            RIVER,
        ]

        if self.tile == BRWV:
            # Ponte vertical aberta: fecha quando o navio se afasta
            if self.PRNG.nextInt(4) == 0 and self.getBoatDis() > int(340 / 16):
                self.applyBridgeChange(VDx, VDy, VBRTAB, VBRTAB2)
            return True
        elif self.tile == BRWH:
            # Ponte horizontal aberta: fecha quando o navio se afasta
            if self.PRNG.nextInt(4) == 0 and self.getBoatDis() > int(340 / 16):
                self.applyBridgeChange(HDx, HDy, HBRTAB, HBRTAB2)
            return True

        # Ponte fechada: verifica se há navio se aproximando
        if self.getBoatDis() < int(300 / 16) and self.PRNG.nextInt(8) == 0:
            if (self.tile & 1) != 0:
                # Ponte vertical: CHANNEL à direita marca o eixo navegável
                if self.xpos < self.city.getWidth() - 1:
                    if self.city.getTile(self.xpos + 1, self.ypos) == CHANNEL:
                        self.applyBridgeChange(VDx, VDy, VBRTAB2, VBRTAB)
                        return True
                return False
            else:
                # Ponte horizontal: CHANNEL acima marca o eixo navegável
                if self.ypos > 0:
                    if self.city.getTile(self.xpos, self.ypos - 1) == CHANNEL:
                        self.applyBridgeChange(HDx, HDy, HBRTAB2, HBRTAB)
                        return True
                return False

        return False

    def applyBridgeChange(  # noqa: N802
        self,
        Dx: list[int],
        Dy: list[int],
        fromTab: list[int],
        toTab: list[int],
    ) -> None:
        # FIXME: tráfego sobre ponte fechada não é tratado corretamente aqui
        for z in range(7):
            x = self.xpos + Dx[z]
            y = self.ypos + Dy[z]
            if self.city.testBounds(x, y):
                if self.city.getTile(x, y) == fromTab[z] or self.city.getTile(
                    x, y
                ) == CHANNEL:
                    self.city.setTile(x, y, toTab[z] & 0xFFFF)

    def getBoatDis(self) -> int:  # noqa: N802
        """Menor distância de Manhattan (em tiles) até um navio visível."""
        dist = 99999
        for s in self.city.sprites:
            if s.isVisible() and s.kind == SpriteKind.SHI:
                x = int(s.x / 16)
                y = int(s.y / 16)
                d = abs(self.xpos - x) + abs(self.ypos - y)
                dist = min(d, dist)
        return dist

    def doExplosion(self) -> None:  # noqa: N802
        # Converte entulho animado em entulho estático
        self.city.setTile(
            self.xpos, self.ypos, (RUBBLE + self.PRNG.nextInt(4)) & 0xFFFF
        )

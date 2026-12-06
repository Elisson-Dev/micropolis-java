"""Ferramentas de redes lineares: estradas, ferrovias e linhas de energia."""

from __future__ import annotations

from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.tile_constants import (
    CHANNEL,
    DIRT,
    HBRIDGE,
    HPOWER,
    HRAIL,
    HRAILROAD,
    HROADPOWER,
    INTERSECTION,
    LHRAIL,
    LHPOWER,
    LVRAIL,
    LVPOWER,
    RAILHPOWERV,
    RAILVPOWERH,
    REDGE,
    RIVER,
    ROADS,
    ROADS2,
    VBRIDGE,
    VPOWER,
    VRAIL,
    VRAILROAD,
    VROADPOWER,
    canAutoBulldozeRRW,
    isConductive,
    neutralizeRoad,
)
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_stroke import ToolStroke
from micropolisj.engine.translated_tool_effect import TranslatedToolEffect


class RoadLikeTool(ToolStroke):
    """Redes de 1x1 tile com traço linear e conexões automáticas."""

    def __init__(self, city, tool: MicropolisTool, xpos: int, ypos: int) -> None:
        super().__init__(city, tool, xpos, ypos)

    def applyArea(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Alterna passadas para frente e para trás até estabilizar."""
        while True:
            if not self.applyForward(eff):
                break
            if not self.applyBackward(eff):
                break

    def applyBackward(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Varre o retângulo do fim para o início."""
        anyChange = False

        b = self.getBounds()
        for i in range(b.height - 1, -1, -1):
            for j in range(b.width - 1, -1, -1):
                tte = TranslatedToolEffect(eff, b.x + j, b.y + i)
                anyChange = anyChange or self.applySingle(tte)
        return anyChange

    def applyForward(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Varre o retângulo do início para o fim."""
        anyChange = False

        b = self.getBounds()
        for i in range(b.height):
            for j in range(b.width):
                tte = TranslatedToolEffect(eff, b.x + j, b.y + i)
                anyChange = anyChange or self.applySingle(tte)
        return anyChange

    def getBounds(self) -> CityRect:  # noqa: N802
        """Restringe o arrasto a uma linha reta de espessura 1 tile."""
        assert self.tool.getWidth() == 1
        assert self.tool.getHeight() == 1

        if abs(self.xdest - self.xpos) >= abs(self.ydest - self.ypos):
            # linha horizontal
            r = CityRect()
            r.x = min(self.xpos, self.xdest)
            r.width = abs(self.xdest - self.xpos) + 1
            r.y = self.ypos
            r.height = 1
            return r

        # linha vertical
        r = CityRect()
        r.x = self.xpos
        r.width = 1
        r.y = min(self.ypos, self.ydest)
        r.height = abs(self.ydest - self.ypos) + 1
        return r

    def applySingle(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Despacha a aplicação em um único tile para o método específico."""
        if self.tool == MicropolisTool.RAIL:
            return self.applyRailTool(eff)

        if self.tool == MicropolisTool.ROADS:
            return self.applyRoadTool(eff)

        if self.tool == MicropolisTool.WIRE:
            return self.applyWireTool(eff)

        raise RuntimeError(f"Unexpected tool: {self.tool}")

    def applyRailTool(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Tenta assentar um trilho em (0, 0) e recalcula as conexões."""
        if self.layRail(eff):
            self.fixZone(eff)
            return True
        return False

    def applyRoadTool(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Tenta assentar uma estrada em (0, 0) e recalcula as conexões."""
        if self.layRoad(eff):
            self.fixZone(eff)
            return True
        return False

    def applyWireTool(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Tenta assentar fiação em (0, 0) e recalcula as conexões."""
        if self.layWire(eff):
            self.fixZone(eff)
            return True
        return False

    def layRail(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Regras de assentamento de ferrovia em (0, 0)."""
        RAIL_COST = 20
        TUNNEL_COST = 100

        cost = RAIL_COST
        tile = neutralizeRoad(eff.getTile(0, 0))

        if tile in (RIVER, REDGE, CHANNEL):
            cost = TUNNEL_COST
            newTile = None

            # verifica vizinho a leste para continuar segmento horizontal
            eTile = neutralizeRoad(eff.getTile(1, 0))
            if (
                eTile == RAILHPOWERV
                or eTile == HRAIL
                or (LHRAIL <= eTile <= HRAILROAD)
            ):
                newTile = HRAIL

            # verifica vizinho a oeste para continuar segmento horizontal
            if newTile is None:
                wTile = neutralizeRoad(eff.getTile(-1, 0))
                if (
                    wTile == RAILHPOWERV
                    or wTile == HRAIL
                    or (VRAIL < wTile < VRAILROAD)
                ):
                    newTile = HRAIL

            # verifica vizinho ao sul para continuar segmento vertical
            if newTile is None:
                sTile = neutralizeRoad(eff.getTile(0, 1))
                if (
                    sTile == RAILVPOWERH
                    or sTile == VRAILROAD
                    or (HRAIL < sTile < HRAILROAD)
                ):
                    newTile = VRAIL

            # verifica vizinho ao norte para continuar segmento vertical
            if newTile is None:
                nTile = neutralizeRoad(eff.getTile(0, -1))
                if (
                    nTile == RAILVPOWERH
                    or nTile == VRAILROAD
                    or (HRAIL < nTile < HRAILROAD)
                ):
                    newTile = VRAIL

            if newTile is None:
                # não é possível iniciar trilho isolado no meio da água
                return False

            eff.setTile(0, 0, newTile)

        elif tile == LHPOWER:  # trilho vertical cruzando fio horizontal
            eff.setTile(0, 0, RAILVPOWERH)

        elif tile == LVPOWER:  # trilho horizontal cruzando fio vertical
            eff.setTile(0, 0, RAILHPOWERV)

        elif tile == ROADS:  # trilho vertical cruzando estrada horizontal
            eff.setTile(0, 0, VRAILROAD)

        elif tile == ROADS2:  # trilho horizontal cruzando estrada vertical
            eff.setTile(0, 0, HRAILROAD)

        else:
            if tile != DIRT:
                if self.city.autoBulldoze and canAutoBulldozeRRW(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # obstáculo impede a construção do trilho
                    return False

            # trilho sobre terra limpa; fixZone definirá a forma exata
            eff.setTile(0, 0, LHRAIL)

        eff.spend(cost)
        return True

    def layRoad(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Regras de assentamento de estrada em (0, 0)."""
        ROAD_COST = 10
        BRIDGE_COST = 50

        cost = ROAD_COST
        tile = eff.getTile(0, 0)

        if tile in (RIVER, REDGE, CHANNEL):
            cost = BRIDGE_COST
            newTile = None

            # verifica vizinho a leste para ponte horizontal
            eTile = neutralizeRoad(eff.getTile(1, 0))
            if (
                eTile == VRAILROAD
                or eTile == HBRIDGE
                or (ROADS <= eTile <= HROADPOWER)
            ):
                newTile = HBRIDGE

            # verifica vizinho a oeste para ponte horizontal
            if newTile is None:
                wTile = neutralizeRoad(eff.getTile(-1, 0))
                if (
                    wTile == VRAILROAD
                    or wTile == HBRIDGE
                    or (ROADS <= wTile <= INTERSECTION)
                ):
                    newTile = HBRIDGE

            # verifica vizinho ao sul para ponte vertical
            if newTile is None:
                sTile = neutralizeRoad(eff.getTile(0, 1))
                if (
                    sTile == HRAILROAD
                    or sTile == VROADPOWER
                    or (VBRIDGE <= sTile <= INTERSECTION)
                ):
                    newTile = VBRIDGE

            # verifica vizinho ao norte para ponte vertical
            if newTile is None:
                nTile = neutralizeRoad(eff.getTile(0, -1))
                if (
                    nTile == HRAILROAD
                    or nTile == VROADPOWER
                    or (VBRIDGE <= nTile <= INTERSECTION)
                ):
                    newTile = VBRIDGE

            if newTile is None:
                # não é possível construir estrada isolada sobre a água
                return False

            eff.setTile(0, 0, newTile)

        elif tile == LHPOWER:  # estrada vertical cruzando fio horizontal
            eff.setTile(0, 0, VROADPOWER)

        elif tile == LVPOWER:  # estrada horizontal cruzando fio vertical
            eff.setTile(0, 0, HROADPOWER)

        elif tile == LHRAIL:  # estrada cruzando ferrovia horizontal
            eff.setTile(0, 0, HRAILROAD)

        elif tile == LVRAIL:  # estrada cruzando ferrovia vertical
            eff.setTile(0, 0, VRAILROAD)

        else:
            if tile != DIRT:
                if self.city.autoBulldoze and canAutoBulldozeRRW(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # obstáculo impede a construção da estrada
                    return False

            # Estrada sobre terra limpa: fixZone ajustará curvas e cruzamentos
            eff.setTile(0, 0, ROADS)

        eff.spend(cost)
        return True

    def layWire(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Regras de assentamento de fiação elétrica em (0, 0)."""
        WIRE_COST = 5
        UNDERWATER_WIRE_COST = 25

        cost = WIRE_COST
        tile = neutralizeRoad(eff.getTile(0, 0))

        if tile in (RIVER, REDGE, CHANNEL):
            cost = UNDERWATER_WIRE_COST
            newTile = None

            # verifica condutor a leste (segmento vertical/VPOWER sobre água)
            tmp = eff.getTile(1, 0)
            tmpn = neutralizeRoad(tmp)
            if (
                isConductive(tmp)
                and tmpn != HROADPOWER
                and tmpn != RAILHPOWERV
                and tmpn != HPOWER
            ):
                newTile = VPOWER

            # verifica condutor a oeste
            if newTile is None:
                tmp = eff.getTile(-1, 0)
                tmpn = neutralizeRoad(tmp)
                if (
                    isConductive(tmp)
                    and tmpn != HROADPOWER
                    and tmpn != RAILHPOWERV
                    and tmpn != HPOWER
                ):
                    newTile = VPOWER

            # verifica condutor ao sul (segmento horizontal/HPOWER sobre água)
            if newTile is None:
                tmp = eff.getTile(0, 1)
                tmpn = neutralizeRoad(tmp)
                if (
                    isConductive(tmp)
                    and tmpn != VROADPOWER
                    and tmpn != RAILVPOWERH
                    and tmpn != VPOWER
                ):
                    newTile = HPOWER

            # verifica condutor ao norte
            if newTile is None:
                tmp = eff.getTile(0, -1)
                tmpn = neutralizeRoad(tmp)
                if (
                    isConductive(tmp)
                    and tmpn != VROADPOWER
                    and tmpn != RAILVPOWERH
                    and tmpn != VPOWER
                ):
                    newTile = HPOWER

            if newTile is None:
                # não é possível instalar cabo subaquático sem vizinho compatível
                return False

            eff.setTile(0, 0, newTile)

        elif tile == ROADS:  # fiação cruzando estrada Leste/Oeste
            eff.setTile(0, 0, HROADPOWER)

        elif tile == ROADS2:  # fiação cruzando estrada Norte/Sul
            eff.setTile(0, 0, VROADPOWER)

        elif tile == LHRAIL:  # fiação cruzando trilho Leste/Oeste
            eff.setTile(0, 0, RAILHPOWERV)

        elif tile == LVRAIL:  # fiação cruzando trilho Norte/Sul
            eff.setTile(0, 0, RAILVPOWERH)

        else:
            if tile != DIRT:
                if self.city.autoBulldoze and canAutoBulldozeRRW(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # obstáculo impede a instalação da linha de energia
                    return False

            # fiação sobre terra limpa; fixZone ajustará as conexões
            eff.setTile(0, 0, LHPOWER)

        eff.spend(cost)
        return True

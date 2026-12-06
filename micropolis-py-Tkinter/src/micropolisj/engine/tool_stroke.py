"""Traço interativo de uma ferramenta sobre o mapa da cidade."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.tile_constants import (
    COMCLR,
    DIRT,
    FOUNTAIN,
    INDCLR,
    LOMASK,
    RESCLR,
    RoadTable,
    RailTable,
    WireTable,
    canAutoBulldozeZ,
    isRailDynamic,
    isRoadDynamic,
    isRubble,
    isWireDynamic,
    isZoneCenter,
    railConnectsEast,
    railConnectsNorth,
    railConnectsSouth,
    railConnectsWest,
    roadConnectsEast,
    roadConnectsNorth,
    roadConnectsSouth,
    roadConnectsWest,
    wireConnectsEast,
    wireConnectsNorth,
    wireConnectsSouth,
    wireConnectsWest,
    WOODS2,
)
from micropolisj.engine.tiles import Tiles
from micropolisj.engine.tool_effect import ToolEffect
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_preview import ToolPreview
from micropolisj.engine.tool_result import ToolResult
from micropolisj.engine.translated_tool_effect import TranslatedToolEffect

if TYPE_CHECKING:  # evita import circular
    from micropolisj.engine.micropolis import Micropolis


class ToolStroke:
    """Núcleo transacional do subsistema de ferramentas.

    A implementação base trata zonas em grade (R/C/I) e parques, além de
    oferecer rotinas reutilizadas por Bulldozer, BuildingTool e RoadLikeTool.
    """

    def __init__(
        self, city: "Micropolis", tool: MicropolisTool, xpos: int, ypos: int
    ) -> None:
        self.city = city
        self.tool = tool
        self.xpos = xpos
        self.ypos = ypos
        self.xdest = xpos
        self.ydest = ypos
        self.inPreview = False

    def getPreview(self) -> ToolPreview:  # noqa: N802
        """Calcula a pré-visualização sem alterar o mapa real."""
        eff = ToolEffect(self.city)
        self.inPreview = True
        try:
            self.applyArea(eff)
        finally:
            self.inPreview = False
        return eff.preview

    def apply(self) -> ToolResult:
        """Executa a ferramenta e tenta confirmar as alterações atomicamente."""
        eff = ToolEffect(self.city)
        self.applyArea(eff)
        return eff.apply()

    def applyArea(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Aplica a ferramenta em blocos alinhados pela dimensão da ferramenta."""
        r = self.getBounds()

        i = 0
        while i < r.height:
            j = 0
            while j < r.width:
                self.apply1(TranslatedToolEffect(eff, r.x + j, r.y + i))
                j += self.tool.getWidth()
            i += self.tool.getHeight()

    def apply1(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Aplica uma única instância da ferramenta na origem local (0, 0)."""
        if self.tool == MicropolisTool.PARK:
            return self.applyParkTool(eff)

        if self.tool == MicropolisTool.RESIDENTIAL:
            return self.applyZone(eff, RESCLR)

        if self.tool == MicropolisTool.COMMERCIAL:
            return self.applyZone(eff, COMCLR)

        if self.tool == MicropolisTool.INDUSTRIAL:
            return self.applyZone(eff, INDCLR)

        # não esperado: outras ferramentas usam subclasses especializadas
        raise RuntimeError(f"unexpected tool: {self.tool}")

    def dragTo(self, xdest: int, ydest: int) -> None:  # noqa: N802
        """Atualiza o ponto final do arrasto do mouse."""
        self.xdest = xdest
        self.ydest = ydest

    def getBounds(self) -> CityRect:  # noqa: N802
        """Retângulo coberto pelo arrasto, alinhado à dimensão da ferramenta."""
        r = CityRect()

        r.x = self.xpos
        if self.tool.getWidth() >= 3:
            r.x -= 1
        if self.xdest >= self.xpos:
            r.width = (
                int((self.xdest - self.xpos) / self.tool.getWidth()) + 1
            ) * self.tool.getWidth()
        else:
            r.width = (
                int((self.xpos - self.xdest) / self.tool.getWidth()) + 1
            ) * self.tool.getHeight()
            r.x += self.tool.getWidth() - r.width

        r.y = self.ypos
        if self.tool.getHeight() >= 3:
            r.y -= 1
        if self.ydest >= self.ypos:
            r.height = (
                int((self.ydest - self.ypos) / self.tool.getHeight()) + 1
            ) * self.tool.getHeight()
        else:
            r.height = (
                int((self.ypos - self.ydest) / self.tool.getHeight()) + 1
            ) * self.tool.getHeight()
            r.y += self.tool.getHeight() - r.height

        return r

    def getLocation(self) -> CityLocation:  # noqa: N802
        """Retorna a posição inicial (âncora) do traço."""
        return CityLocation(self.xpos, self.ypos)

    def applyZone(self, eff: ToolEffectIfc, base: int) -> bool:  # noqa: N802
        """Posiciona uma zona ou edifício multi-tile a partir de (0, 0)."""
        assert isZoneCenter(base)

        bi = Tiles.get(base).getBuildingInfo()
        if bi is None:
            raise RuntimeError(f"Cannot applyZone to #{base}")

        cost = self.tool.getToolCost()
        canBuild = True
        for rowNum in range(bi.height):
            for columnNum in range(bi.width):
                tileValue = eff.getTile(columnNum, rowNum)
                tileValue = tileValue & LOMASK

                if tileValue != DIRT:
                    if self.city.autoBulldoze and canAutoBulldozeZ(tileValue):
                        cost += 1
                    else:
                        canBuild = False

        if not canBuild:
            eff.toolResult(ToolResult.UH_OH)
            return False

        eff.spend(cost)

        i = 0
        for rowNum in range(bi.height):
            for columnNum in range(bi.width):
                eff.setTile(columnNum, rowNum, bi.members[i] & 0xFFFF)
                i += 1

        self.fixBorder(eff, bi.width, bi.height)
        return True

    def fixBorder(  # noqa: N802
        self,
        eff,
        width: int | None = None,
        height: int | None = None,
        bottom: int | None = None,
    ) -> None:
        """Revisa conexões no perímetro de um retângulo.

        Aceita ``fixBorder(eff, width, height)`` (coordenadas relativas) ou
        ``fixBorder(left, top, right, bottom)`` (coordenadas absolutas).
        """
        if bottom is not None:
            left, top, right = eff, width, height
            eff = ToolEffect(self.city, left, top)
            self.fixBorder(eff, right + 1 - left, bottom + 1 - top)
            eff.apply()
            return

        assert width is not None and height is not None
        for x in range(width):
            self.fixZone(TranslatedToolEffect(eff, x, 0))
            self.fixZone(TranslatedToolEffect(eff, x, height - 1))
        for y in range(1, height - 1):
            self.fixZone(TranslatedToolEffect(eff, 0, y))
            self.fixZone(TranslatedToolEffect(eff, width - 1, y))

    def applyParkTool(self, eff: ToolEffectIfc) -> bool:  # noqa: N802
        """Constrói um parque (árvores ou fonte) em (0, 0)."""
        cost = self.tool.getToolCost()

        if eff.getTile(0, 0) != DIRT:
            # É necessário limpar o terreno antes de construir o parque
            if not self.city.autoBulldoze:
                eff.toolResult(ToolResult.UH_OH)
                return False

            if isRubble(eff.getTile(0, 0)):
                # Escombros podem ser limpos automaticamente por $1 extra
                cost += 1
            else:
                # Obstáculo não pode ser removido automaticamente
                eff.toolResult(ToolResult.UH_OH)
                return False

        z = 0 if self.inPreview else self.city.PRNG.nextInt(5)
        if z < 4:
            tile = WOODS2 + z
        else:
            tile = FOUNTAIN

        eff.spend(cost)
        eff.setTile(0, 0, tile)

        return True

    def fixZone(self, eff, ypos=None) -> None:  # noqa: N802
        """Reajusta o tile em (0, 0) e seus quatro vizinhos cardinais.

        Aceita ``fixZone(eff)`` (coordenadas relativas) ou
        ``fixZone(xpos, ypos)`` (coordenada absoluta do mapa).
        """
        if isinstance(eff, int):
            effect = ToolEffect(self.city, eff, ypos)
            self.fixZone(effect)
            effect.apply()
            return

        self.fixSingle(eff)

        # Reajusta as células vizinhas ao norte, oeste, leste e sul
        self.fixSingle(TranslatedToolEffect(eff, 0, -1))
        self.fixSingle(TranslatedToolEffect(eff, -1, 0))
        self.fixSingle(TranslatedToolEffect(eff, 1, 0))
        self.fixSingle(TranslatedToolEffect(eff, 0, 1))

    def fixSingle(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Recalcula o sprite de uma célula dinâmica pela máscara de vizinhança."""
        tile = eff.getTile(0, 0)

        if isRoadDynamic(tile):
            adjTile = 0

            if roadConnectsSouth(eff.getTile(0, -1)):
                adjTile |= 1
            if roadConnectsWest(eff.getTile(1, 0)):
                adjTile |= 2
            if roadConnectsNorth(eff.getTile(0, 1)):
                adjTile |= 4
            if roadConnectsEast(eff.getTile(-1, 0)):
                adjTile |= 8

            eff.setTile(0, 0, RoadTable[adjTile])

        elif isRailDynamic(tile):
            adjTile = 0

            if railConnectsSouth(eff.getTile(0, -1)):
                adjTile |= 1
            if railConnectsWest(eff.getTile(1, 0)):
                adjTile |= 2
            if railConnectsNorth(eff.getTile(0, 1)):
                adjTile |= 4
            if railConnectsEast(eff.getTile(-1, 0)):
                adjTile |= 8

            eff.setTile(0, 0, RailTable[adjTile])

        elif isWireDynamic(tile):
            adjTile = 0

            if wireConnectsSouth(eff.getTile(0, -1)):
                adjTile |= 1
            if wireConnectsWest(eff.getTile(1, 0)):
                adjTile |= 2
            if wireConnectsNorth(eff.getTile(0, 1)):
                adjTile |= 4
            if wireConnectsEast(eff.getTile(-1, 0)):
                adjTile |= 8

            eff.setTile(0, 0, WireTable[adjTile])

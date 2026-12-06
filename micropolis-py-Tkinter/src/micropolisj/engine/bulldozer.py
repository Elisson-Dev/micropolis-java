"""Ferramenta trator/demolidora (BULLDOZER)."""

from __future__ import annotations

from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.sound import Sound
from micropolisj.engine.tile_constants import (
    CLEAR,
    DIRT,
    RADTILE,
    RIVER,
    TINYEXP,
    getZoneSizeFor,
    isOverWater,
    isZoneCenter,
)
from micropolisj.engine.tool_effect_ifc import ToolEffectIfc
from micropolisj.engine.tool_stroke import ToolStroke
from micropolisj.engine.translated_tool_effect import TranslatedToolEffect


class Bulldozer(ToolStroke):
    """Demolição em duas passadas: tiles simples e depois zonas multi-tile."""

    def __init__(self, city, xpos: int, ypos: int) -> None:
        super().__init__(city, MicropolisTool.BULLDOZER, xpos, ypos)

    def applyArea(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Executa as duas varreduras de demolição no retângulo selecionado."""
        b = self.getBounds()

        # 1ª passada: escombros, floresta, estradas, etc.
        for y in range(b.height):
            for x in range(b.width):
                subEff = TranslatedToolEffect(eff, b.x + x, b.y + y)
                if self.city.isTileDozeable(subEff):
                    self.dozeField(subEff)

        # 2ª passada: centros de zonas multi-tile para demolição completa
        for y in range(b.height):
            for x in range(b.width):
                if isZoneCenter(eff.getTile(b.x + x, b.y + y)):
                    self.dozeZone(TranslatedToolEffect(eff, b.x + x, b.y + y))

    def dozeZone(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Demole integralmente a zona cujo tile central está em (0, 0)."""
        currTile = eff.getTile(0, 0)

        assert isZoneCenter(currTile)

        dim = getZoneSizeFor(currTile)
        assert dim is not None
        assert dim.width >= 3
        assert dim.height >= 3

        eff.spend(1)

        # Som de explosão proporcional à área da zona demolida
        if dim.width * dim.height < 16:
            eff.makeSound(0, 0, Sound.EXPLOSION_HIGH)
        elif dim.width * dim.height < 36:
            eff.makeSound(0, 0, Sound.EXPLOSION_LOW)
        else:
            eff.makeSound(0, 0, Sound.EXPLOSION_BOTH)

        self.putRubble(TranslatedToolEffect(eff, -1, -1), dim.width, dim.height)

    def dozeField(self, eff: ToolEffectIfc) -> None:  # noqa: N802
        """Demole um único tile simples em (0, 0), cobrando $1."""
        tile = eff.getTile(0, 0)

        if isOverWater(tile):
            # Demolindo estrutura sobre a água: restaura água (RIVER)
            eff.setTile(0, 0, RIVER)
        else:
            # Demolindo em terra firme: restaura terra limpa (DIRT)
            eff.setTile(0, 0, DIRT)

        self.fixZone(eff)
        eff.spend(1)

    def putRubble(self, eff: ToolEffectIfc, w: int, h: int) -> None:  # noqa: N802
        """Preenche a pegada ``w x h`` com tiles de escombros."""
        for yy in range(h):
            for xx in range(w):
                tile = eff.getTile(xx, yy)
                if tile == CLEAR:
                    continue

                if tile != RADTILE and tile != DIRT:
                    z = 0 if self.inPreview else self.city.PRNG.nextInt(3)
                    eff.setTile(xx, yy, TINYEXP + z)

        self.fixBorder(eff, w, h)

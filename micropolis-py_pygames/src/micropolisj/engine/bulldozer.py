# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ferramenta trator/demolidora (``Bulldozer``), subclasse de ``ToolStroke``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .micropolis_tool import MicropolisTool
from .sound import Sound
from .tile_constants import (
    CLEAR,
    DIRT,
    RADTILE,
    RIVER,
    TINYEXP,
    get_zone_size_for,
    is_over_water,
    is_zone_center,
)
from .tool_effect_ifc import ToolEffectIfc
from .tool_stroke import ToolStroke
from .translated_tool_effect import TranslatedToolEffect

if TYPE_CHECKING:
    from .micropolis import Micropolis


class Bulldozer(ToolStroke):
    """
    Subclasse de ``ToolStroke`` especializada na ferramenta trator/demolidora
    (``MicropolisTool.BULLDOZER``), instanciada pelo *Factory Method*
    ``MicropolisTool.begin_stroke``.

    A demolição ocorre em **duas passadas** sobre a área selecionada para lidar
    corretamente tanto com tiles isolados (árvores, escombros, estradas, pontes,
    fios, trilhos) quanto com **zonas e edifícios multi-tile** (3x3, 4x4 e 6x6):

    1. **Primeira passada (``doze_field``):** remove tiles individuais
       demolíveis, restaurando ``RIVER`` em estruturas sobre a água ou ``DIRT``
       em terra firme, e reconecta os vizinhos com ``fix_zone(eff)``.
    2. **Segunda passada (``doze_zone``):** localiza tiles marcados como centro
       de zona (``is_zone_center``) e demole toda a pegada ``w x h`` da
       construção de uma só vez, convertendo-a em escombros (``TINYEXP``) e
       emitindo um som de explosão proporcional ao porte da edificação.
    """

    def __init__(self, city: Micropolis, xpos: int, ypos: int) -> None:
        super().__init__(city, MicropolisTool.BULLDOZER, xpos, ypos)

    def apply_area(self, eff: ToolEffectIfc) -> None:
        """
        Executa as duas varreduras de demolição (tiles simples e depois centros
        de zonas multi-tile) dentro do retângulo selecionado.
        """
        b = self.get_bounds()

        # 1ª passada: varre a área selecionada em busca de escombros, floresta, estradas, etc.
        for y in range(b.height):
            for x in range(b.width):
                sub_eff = TranslatedToolEffect(eff, b.x + x, b.y + y)
                if self.city.is_tile_dozeable_effect(sub_eff):
                    self.doze_field(sub_eff)

        # 2ª passada: varre a área em busca de centros de zonas multi-tile para demolição completa
        for y in range(b.height):
            for x in range(b.width):
                if is_zone_center(eff.get_tile(b.x + x, b.y + y)):
                    self.doze_zone(TranslatedToolEffect(eff, b.x + x, b.y + y))

    def doze_zone(self, eff: ToolEffectIfc) -> None:
        """
        Demole integralmente uma zona ou edifício multi-tile cujo tile central
        está em ``(0, 0)``.

        No Micropolis, o tile central de toda zona (3x3, 4x4 ou 6x6) localiza-se
        sempre no deslocamento ``(+1, +1)`` a partir do canto superior esquerdo
        da construção. Por isso, ``put_rubble`` recebe um ``TranslatedToolEffect``
        deslocado em ``(-1, -1)``, alinhando a varredura ``0..width-1`` x
        ``0..height-1`` exatamente à pegada completa da edificação.
        """
        curr_tile = eff.get_tile(0, 0)

        # O tile deve ser obrigatoriamente um centro de zona
        assert is_zone_center(curr_tile)

        dim = get_zone_size_for(curr_tile)
        assert dim is not None
        assert dim.width >= 3
        assert dim.height >= 3

        eff.spend(1)

        # Emite som de explosão proporcional à área da zona demolida:
        # zonas maiores (4x4, 6x6) produzem explosões mais graves/intensas
        area = dim.width * dim.height
        if area < 16:
            eff.make_sound(0, 0, Sound.EXPLOSION_HIGH)
        elif area < 36:
            eff.make_sound(0, 0, Sound.EXPLOSION_LOW)
        else:
            eff.make_sound(0, 0, Sound.EXPLOSION_BOTH)

        self.put_rubble(TranslatedToolEffect(eff, -1, -1), dim.width, dim.height)

    def doze_field(self, eff: ToolEffectIfc) -> None:
        """
        Demole um único tile simples em ``(0, 0)``, substituindo estruturas sobre
        água (pontes, túneis, cabos subaquáticos) por ``RIVER`` e estruturas em
        terra por ``DIRT``, reajustando as conexões dos vizinhos via ``fix_zone``
        e cobrando ``$1``.
        """
        tile = eff.get_tile(0, 0)

        if is_over_water(tile):
            # Demolindo estrutura sobre a água: restaura água (RIVER)
            eff.set_tile(0, 0, RIVER)
        else:
            # Demolindo em terra firme: restaura terra limpa (DIRT)
            eff.set_tile(0, 0, DIRT)

        self.fix_zone(eff)
        eff.spend(1)

    def put_rubble(self, eff: ToolEffectIfc, w: int, h: int) -> None:
        """
        Preenche a pegada ``w x h`` de uma zona demolida (a partir do seu canto
        superior esquerdo local ``(0, 0)``) com tiles de escombros
        (``TINYEXP`` + 0..2), preservando tiles vazios (``CLEAR``), radiação
        (``RADTILE``) e terra já limpa (``DIRT``).

        Ao final, chama ``fix_border(eff, w, h)`` para recalcular conexões de
        estradas, trilhos e fios ao redor do perímetro.
        """
        for yy in range(h):
            for xx in range(w):
                tile = eff.get_tile(xx, yy)
                if tile == CLEAR:
                    continue

                if tile != RADTILE and tile != DIRT:
                    z = 0 if self.in_preview else self.city.prng.randrange(3)
                    n_tile = TINYEXP + z
                    eff.set_tile(xx, yy, n_tile)

        self.fix_border(eff, w, h)

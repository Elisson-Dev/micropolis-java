# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Núcleo de traços interativos de ferramentas sobre o mapa (``ToolStroke``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Union, overload

from .city_location import CityLocation
from .city_rect import CityRect
from .micropolis_tool import MicropolisTool
from .tile_constants import (
    COMCLR,
    DIRT,
    FOUNTAIN,
    INDCLR,
    LOMASK,
    RAIL_TABLE,
    RESCLR,
    ROAD_TABLE,
    WIRE_TABLE,
    WOODS2,
    can_auto_bulldoze_z,
    is_rail_dynamic,
    is_road_dynamic,
    is_rubble,
    is_wire_dynamic,
    is_zone_center,
    rail_connects_east,
    rail_connects_north,
    rail_connects_south,
    rail_connects_west,
    road_connects_east,
    road_connects_north,
    road_connects_south,
    road_connects_west,
    wire_connects_east,
    wire_connects_north,
    wire_connects_south,
    wire_connects_west,
)
from .tiles import Tiles
from .tool_effect import ToolEffect
from .tool_effect_ifc import ToolEffectIfc
from .tool_preview import ToolPreview
from .tool_result import ToolResult
from .translated_tool_effect import TranslatedToolEffect

if TYPE_CHECKING:
    from .micropolis import Micropolis


class ToolStroke:
    """
    Representa um traço (operação interativa de clique ou arrasto) de uma
    ferramenta sobre o mapa da cidade.

    Esta classe é o núcleo da arquitetura transacional (*Command/Transaction*)
    do subsistema de ferramentas:

    - ``get_preview()`` executa ``apply_area(eff)`` sobre um ``ToolEffect``
      temporário (com ``in_preview = True`` para suprimir aleatoriedade visual
      durante o arrasto) e devolve o ``ToolPreview`` sem modificar a cidade.
    - ``apply()`` executa exatamente a mesma lógica ``apply_area(eff)`` e chama
      ``ToolEffect.apply()`` para validar limites e fundos antes de confirmar
      atomicamente as alterações no mapa real.

    Na implementação base, ``ToolStroke`` trata ferramentas de zonas em grade
    (``RESIDENTIAL``, ``COMMERCIAL``, ``INDUSTRIAL``) e parques (``PARK``),
    além de fornecer rotinas reutilizáveis pelas subclasses (``Bulldozer``,
    ``BuildingTool`` e ``RoadLikeTool``), como o posicionamento de zonas
    multi-tile (``apply_zone``) e a reconexão automática de estradas, trilhos e
    fios por máscara de vizinhança de 4 bits (``fix_zone`` e ``fix_border``).
    """

    def __init__(
        self,
        city: Micropolis,
        tool: MicropolisTool,
        xpos: int,
        ypos: int,
    ) -> None:
        self.city: Micropolis = city
        self.tool: MicropolisTool = tool
        self.xpos: int = xpos
        self.ypos: int = ypos
        self.xdest: int = xpos
        self.ydest: int = ypos
        # Quando True, suprime variações aleatórias durante pré-visualização
        self.in_preview: bool = False

    def get_preview(self) -> ToolPreview:
        """
        Calcula a pré-visualização do traço atual sem alterar o estado real da
        cidade.

        Reutiliza ``apply_area(eff)`` sobre um ``ToolEffect`` isolado,
        retornando o ``ToolPreview`` resultante com tiles previstos e custo
        acumulado.
        """
        eff = ToolEffect(self.city)
        self.in_preview = True
        try:
            self.apply_area(eff)
        finally:
            self.in_preview = False
        return eff.preview

    def apply(self) -> ToolResult:
        """
        Executa a lógica da ferramenta sobre um ``ToolEffect`` e tenta confirmar
        atomicamente todas as alterações no mapa da cidade.
        """
        eff = ToolEffect(self.city)
        self.apply_area(eff)
        return eff.apply()

    def apply_area(self, eff: ToolEffectIfc) -> None:
        """
        Aplica a ferramenta a toda a área delimitada por ``get_bounds()``,
        avançando em passos iguais à largura e altura da ferramenta.

        Cada célula/bloco recebe um ``TranslatedToolEffect`` ancorado em seu
        canto superior esquerdo ``(r.x + j, r.y + i)``, permitindo que
        ``apply1(eff)`` trabalhe em coordenadas locais a partir de ``(0, 0)``.
        """
        r = self.get_bounds()
        step_h = self.tool.get_height()
        step_w = self.tool.get_width()

        for i in range(0, r.height, step_h):
            for j in range(0, r.width, step_w):
                self.apply1(TranslatedToolEffect(eff, r.x + j, r.y + i))

    def apply1(self, eff: ToolEffectIfc) -> bool:
        """Aplica uma única instância da ferramenta na origem local ``(0, 0)``."""
        if self.tool is MicropolisTool.PARK:
            return self.apply_park_tool(eff)
        if self.tool is MicropolisTool.RESIDENTIAL:
            return self.apply_zone(eff, RESCLR)
        if self.tool is MicropolisTool.COMMERCIAL:
            return self.apply_zone(eff, COMCLR)
        if self.tool is MicropolisTool.INDUSTRIAL:
            return self.apply_zone(eff, INDCLR)

        raise ValueError(f"Ferramenta inesperada em ToolStroke.apply1: {self.tool}")

    def drag_to(self, xdest: int, ydest: int) -> None:
        """
        Atualiza o ponto final do arrasto do mouse.

        Subclasses como ``BuildingTool`` sobrescrevem este método quando o
        arrasto deve apenas reposicionar uma única construção em vez de expandir
        uma área retangular.
        """
        self.xdest = xdest
        self.ydest = ydest

    def get_bounds(self) -> CityRect:
        """
        Calcula o retângulo da área coberta pelo arrasto entre ``(xpos, ypos)``
        e ``(xdest, ydest)``, alinhado a múltiplos das dimensões da ferramenta.

        Para ferramentas com dimensão ``>= 3`` (zonas e edifícios), recua a
        origem em 1 tile em X e Y para alinhar o cursor ao ponto de referência
        interno ``(1, 1)`` da estrutura (o centro em zonas 3x3).
        """
        r = CityRect()
        tw = self.tool.get_width()
        th = self.tool.get_height()

        r.x = self.xpos
        if tw >= 3:
            r.x -= 1
        if self.xdest >= self.xpos:
            r.width = ((self.xdest - self.xpos) // tw + 1) * tw
        else:
            # Multiplica pelo comprimento horizontal da ferramenta (width) ao arrastar para a esquerda
            r.width = ((self.xpos - self.xdest) // tw + 1) * tw
            r.x += tw - r.width

        r.y = self.ypos
        if th >= 3:
            r.y -= 1
        if self.ydest >= self.ypos:
            r.height = ((self.ydest - self.ypos) // th + 1) * th
        else:
            r.height = ((self.ypos - self.ydest) // th + 1) * th
            r.y += th - r.height

        return r

    def get_location(self) -> CityLocation:
        """Retorna a posição inicial (âncora) do traço no mapa."""
        return CityLocation(self.xpos, self.ypos)

    def apply_zone(self, eff: ToolEffectIfc, base: int) -> bool:
        """
        Posiciona uma zona ou edifício multi-tile identificado pelo seu tile
        central ``base``, a partir do canto superior esquerdo local ``(0, 0)``.

        Passos executados:
        1. Consulta ``TileSpec.BuildingInfo`` para obter largura, altura e os
           tiles componentes (``bi.members``).
        2. Verifica cada célula da pegada: exige terra limpa (``DIRT``) ou
           terreno compatível com auto-demolição (``city.auto_bulldoze`` e
           ``can_auto_bulldoze_z``), somando ``$1`` ao custo por tile limpo.
        3. Se houver qualquer obstáculo inválido, registra ``ToolResult.UH_OH``
           e aborta.
        4. Debita o custo, grava todos os tiles da estrutura e chama
           ``fix_border(eff, bi.width, bi.height)`` para ajustar conexões nas
           bordas adjacentes.
        """
        assert is_zone_center(base)

        spec = Tiles.get(base)
        bi = spec.get_building_info() if spec is not None else None
        if bi is None:
            raise RuntimeError(f"Não é possível executar apply_zone para o tile #{base}")

        cost = self.tool.get_tool_cost()
        can_build = True
        for row_num in range(bi.height):
            for column_num in range(bi.width):
                tile_value = eff.get_tile(column_num, row_num) & LOMASK
                if tile_value != DIRT:
                    if self.city.auto_bulldoze and can_auto_bulldoze_z(tile_value):
                        cost += 1
                    else:
                        can_build = False

        if not can_build:
            eff.tool_result(ToolResult.UH_OH)
            return False

        eff.spend(cost)

        i = 0
        for row_num in range(bi.height):
            for column_num in range(bi.width):
                eff.set_tile(column_num, row_num, bi.members[i])
                i += 1

        self.fix_border(eff, bi.width, bi.height)
        return True

    @overload
    def fix_border(self, eff_or_left: ToolEffectIfc, width_or_top: int, height_or_right: int) -> None: ...

    @overload
    def fix_border(
        self, eff_or_left: int, width_or_top: int, height_or_right: int, bottom: int
    ) -> None: ...

    def fix_border(
        self,
        eff_or_left: Union[ToolEffectIfc, int],
        width_or_top: int,
        height_or_right: int,
        bottom: Optional[int] = None,
    ) -> None:
        """
        Revisa as conexões de estradas, trilhos e fios ao longo de todo o
        perímetro de uma área retangular.

        Aceita as duas assinaturas do código original:
        - ``fix_border(eff, width, height)``: opera no ``ToolEffectIfc`` com
          origem em ``(0, 0)``;
        - ``fix_border(left, top, right, bottom)``: sobrecarga de compatibilidade
          em coordenadas absolutas que cria e aplica um ``ToolEffect`` dedicado.
        """
        if isinstance(eff_or_left, ToolEffectIfc):
            eff = eff_or_left
            width = width_or_top
            height = height_or_right
            for x in range(width):
                self.fix_zone(TranslatedToolEffect(eff, x, 0))
                self.fix_zone(TranslatedToolEffect(eff, x, height - 1))
            for y in range(1, height - 1):
                self.fix_zone(TranslatedToolEffect(eff, 0, y))
                self.fix_zone(TranslatedToolEffect(eff, width - 1, y))
        else:
            assert bottom is not None
            left = eff_or_left
            top = width_or_top
            right = height_or_right
            eff = ToolEffect(self.city, left, top)
            self.fix_border(eff, right + 1 - left, bottom + 1 - top)
            eff.apply()

    def apply_park_tool(self, eff: ToolEffectIfc) -> bool:
        """
        Constrói um parque em ``(0, 0)``, escolhendo um tile de árvores
        (``WOODS2..WOODS5``) ou uma fonte (``FOUNTAIN``).

        Durante a pré-visualização (``in_preview``), fixa ``z = 0`` para manter
        a imagem estável; na aplicação real, sorteia entre 5 opções. Se o tile
        não for ``DIRT``, permite auto-demolição apenas sobre escombros
        (``is_rubble``), com custo extra de ``$1``.
        """
        cost = self.tool.get_tool_cost()

        if eff.get_tile(0, 0) != DIRT:
            # É necessário limpar o terreno antes de construir o parque
            if not self.city.auto_bulldoze:
                eff.tool_result(ToolResult.UH_OH)
                return False

            # Nota herdada do original: usar função estilo can_auto_bulldoze aqui
            if is_rubble(eff.get_tile(0, 0)):
                # Escombros podem ser limpos automaticamente por $1 extra
                cost += 1
            else:
                # Obstáculo não pode ser removido automaticamente
                eff.tool_result(ToolResult.UH_OH)
                return False

        z = 0 if self.in_preview else self.city.prng.randrange(5)
        tile = (WOODS2 + z) if z < 4 else FOUNTAIN

        eff.spend(cost)
        eff.set_tile(0, 0, tile)

        return True

    @overload
    def fix_zone(self, eff_or_x: ToolEffectIfc) -> None: ...

    @overload
    def fix_zone(self, eff_or_x: int, ypos: int) -> None: ...

    def fix_zone(
        self,
        eff_or_x: Union[ToolEffectIfc, int],
        ypos: Optional[int] = None,
    ) -> None:
        """
        Atualiza o desenho de conexão automática do tile em ``(0, 0)`` e de seus
        4 vizinhos cardinais (Norte, Oeste, Leste e Sul).

        Aceita ``fix_zone(eff)`` (dentro de uma transação existente) ou
        ``fix_zone(xpos, ypos)`` (conveniência que cria e aplica um ``ToolEffect``
        próprio na coordenada absoluta).
        """
        if isinstance(eff_or_x, ToolEffectIfc):
            eff = eff_or_x
            self._fix_single(eff)

            # Reajusta as células vizinhas ao norte, oeste, leste e sul
            self._fix_single(TranslatedToolEffect(eff, 0, -1))
            self._fix_single(TranslatedToolEffect(eff, -1, 0))
            self._fix_single(TranslatedToolEffect(eff, 1, 0))
            self._fix_single(TranslatedToolEffect(eff, 0, 1))
        else:
            assert ypos is not None
            eff = ToolEffect(self.city, eff_or_x, ypos)
            self.fix_zone(eff)
            eff.apply()

    def _fix_single(self, eff: ToolEffectIfc) -> None:
        """
        Recalcula o sprite/tile exato de uma célula dinâmica de estrada,
        ferrovia ou fiação elétrica na posição local ``(0, 0)`` usando uma
        **máscara de vizinhança de 4 bits** (``adj_tile``, de 0 a 15):

        - **Bit 0 (``1``):** vizinho ao Norte ``(0, -1)`` conecta-se ao Sul;
        - **Bit 1 (``2``):** vizinho a Leste ``(1, 0)`` conecta-se a Oeste;
        - **Bit 2 (``4``):** vizinho ao Sul ``(0, 1)`` conecta-se ao Norte;
        - **Bit 3 (``8``):** vizinho a Oeste ``(-1, 0)`` conecta-se a Leste.

        O inteiro resultante indexa diretamente ``ROAD_TABLE``, ``RAIL_TABLE``
        ou ``WIRE_TABLE``. Tiles especiais não dinâmicos (pontes, túneis e
        cruzamentos mistos) permanecem inalterados.
        """
        tile = eff.get_tile(0, 0)

        if is_road_dynamic(tile):
            # Recalcula a máscara de conexões da estrada (N=1, L=2, S=4, O=8)
            adj_tile = 0
            if road_connects_south(eff.get_tile(0, -1)):
                adj_tile |= 1
            if road_connects_west(eff.get_tile(1, 0)):
                adj_tile |= 2
            if road_connects_north(eff.get_tile(0, 1)):
                adj_tile |= 4
            if road_connects_east(eff.get_tile(-1, 0)):
                adj_tile |= 8

            eff.set_tile(0, 0, ROAD_TABLE[adj_tile])

        elif is_rail_dynamic(tile):
            # Recalcula a máscara de conexões da ferrovia (N=1, L=2, S=4, O=8)
            adj_tile = 0
            if rail_connects_south(eff.get_tile(0, -1)):
                adj_tile |= 1
            if rail_connects_west(eff.get_tile(1, 0)):
                adj_tile |= 2
            if rail_connects_north(eff.get_tile(0, 1)):
                adj_tile |= 4
            if rail_connects_east(eff.get_tile(-1, 0)):
                adj_tile |= 8

            eff.set_tile(0, 0, RAIL_TABLE[adj_tile])

        elif is_wire_dynamic(tile):
            # Recalcula a máscara de conexões da linha de energia (N=1, L=2, S=4, O=8)
            adj_tile = 0
            if wire_connects_south(eff.get_tile(0, -1)):
                adj_tile |= 1
            if wire_connects_west(eff.get_tile(1, 0)):
                adj_tile |= 2
            if wire_connects_north(eff.get_tile(0, 1)):
                adj_tile |= 4
            if wire_connects_east(eff.get_tile(-1, 0)):
                adj_tile |= 8

            eff.set_tile(0, 0, WIRE_TABLE[adj_tile])

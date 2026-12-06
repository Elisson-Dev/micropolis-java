# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ferramenta para redes lineares 1x1: estradas, ferrovias e linhas de energia
(``RoadLikeTool``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .city_rect import CityRect
from .micropolis_tool import MicropolisTool
from .tile_constants import (
    CHANNEL,
    DIRT,
    HBRIDGE,
    HPOWER,
    HRAIL,
    HRAILROAD,
    HROADPOWER,
    INTERSECTION,
    LHPOWER,
    LHRAIL,
    LVPOWER,
    LVRAIL,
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
    can_auto_bulldoze_rrw,
    is_conductive,
    neutralize_road,
)
from .tool_effect_ifc import ToolEffectIfc
from .tool_stroke import ToolStroke
from .translated_tool_effect import TranslatedToolEffect

if TYPE_CHECKING:
    from .micropolis import Micropolis


class RoadLikeTool(ToolStroke):
    """
    Subclasse de ``ToolStroke`` responsável pelas ferramentas de redes lineares
    de 1x1 tile: estradas (``MicropolisTool.ROADS``), ferrovias
    (``MicropolisTool.RAIL``) e linhas de energia (``MicropolisTool.WIRE``),
    instanciada pelo *Factory Method* ``MicropolisTool.begin_stroke``.

    Principais regras implementadas nesta classe:

    - **Traço estritamente linear (``get_bounds``):** restringe o arrasto a uma
      linha horizontal ou vertical de espessura 1 tile, escolhendo o eixo com
      maior deslocamento absoluto.
    - **Propagação bidirecional (``apply_area``):** alterna varreduras para
      frente (``apply_forward``) e para trás (``apply_backward``) até
      estabilizar. Isso é indispensável para travessias sobre água (pontes,
      túneis ferroviários e cabos subaquáticos), pois cada segmento sobre água
      exige um segmento compatível já construído em uma das extremidades
      adjacentes — a alternância permite que a travessia avance a partir de
      qualquer margem.
    - **Cruzamentos e conexões automáticas:** ``_lay_road``, ``_lay_rail`` e
      ``_lay_wire`` detectam sobreposições ortogonais (ex.: estrada cruzando
      fiação ou trilho) e travessias aquáticas, e em seguida acionam
      ``ToolStroke.fix_zone`` para aplicar as máscaras de vizinhança de 4 bits
      sobre o tile e seus 4 vizinhos cardinais.
    """

    def __init__(
        self,
        city: Micropolis,
        tool: MicropolisTool,
        xpos: int,
        ypos: int,
    ) -> None:
        super().__init__(city, tool, xpos, ypos)

    def apply_area(self, eff: ToolEffectIfc) -> None:
        """
        Aplica a ferramenta repetidamente em passadas alternadas (frente e trás)
        até que nenhuma nova alteração ocorra no segmento.

        Como ``ToolEffect.get_tile`` lê as próprias escritas já registradas na
        transação, cada passada enxerga os tiles colocados anteriormente,
        permitindo que pontes, túneis e cabos subaquáticos se estendam a partir
        de qualquer extremidade conectada.
        """
        while True:
            if not self.apply_forward(eff):
                break
            if not self.apply_backward(eff):
                break

    def apply_backward(self, eff: ToolEffectIfc) -> bool:
        """
        Varre o retângulo linear do fim para o início, tentando construir em
        cada tile por meio de ``TranslatedToolEffect``.

        Retorna ``True`` se ao menos um tile foi modificado nesta passada.
        """
        any_change = False
        b = self.get_bounds()

        for i in range(b.height - 1, -1, -1):
            for j in range(b.width - 1, -1, -1):
                tte = TranslatedToolEffect(eff, b.x + j, b.y + i)
                # O operador `or` em curto-circuito garante que apply_backward só execute se apply_forward retornar False,
                # interrompendo novas chamadas nesta passada assim que um tile
                # muda; o laço em apply_area continua alternando até convergir.
                any_change = any_change or self.apply_single(tte)

        return any_change

    def apply_forward(self, eff: ToolEffectIfc) -> bool:
        """
        Varre o retângulo linear do início para o fim, tentando construir em
        cada tile por meio de ``TranslatedToolEffect``.

        Retorna ``True`` se ao menos um tile foi modificado nesta passada.
        """
        any_change = False
        b = self.get_bounds()

        for i in range(b.height):
            for j in range(b.width):
                tte = TranslatedToolEffect(eff, b.x + j, b.y + i)
                # Mesmo comportamento em curto-circuito de apply_backward
                any_change = any_change or self.apply_single(tte)

        return any_change

    def get_bounds(self) -> CityRect:
        """
        Restringe os limites do arrasto a uma linha reta de largura 1 (vertical)
        ou altura 1 (horizontal), conforme o eixo de maior deslocamento.
        """
        assert self.tool.get_width() == 1
        assert self.tool.get_height() == 1

        if abs(self.xdest - self.xpos) >= abs(self.ydest - self.ypos):
            # Linha horizontal
            return CityRect(
                x=min(self.xpos, self.xdest),
                y=self.ypos,
                width=abs(self.xdest - self.xpos) + 1,
                height=1,
            )

        # Linha vertical
        return CityRect(
            x=self.xpos,
            y=min(self.ypos, self.ydest),
            width=1,
            height=abs(self.ydest - self.ypos) + 1,
        )

    def apply_single(self, eff: ToolEffectIfc) -> bool:
        """
        Despacha a aplicação em um único tile ``(0, 0)`` para o método
        específico de ferrovia, estrada ou fiação elétrica.
        """
        if self.tool is MicropolisTool.RAIL:
            return self.apply_rail_tool(eff)
        if self.tool is MicropolisTool.ROADS:
            return self.apply_road_tool(eff)
        if self.tool is MicropolisTool.WIRE:
            return self.apply_wire_tool(eff)

        raise ValueError(f"Ferramenta inesperada em RoadLikeTool.apply_single: {self.tool}")

    def apply_rail_tool(self, eff: ToolEffectIfc) -> bool:
        """Tenta assentar um trilho em ``(0, 0)`` e recalcula as conexões vizinhas."""
        if self._lay_rail(eff):
            self.fix_zone(eff)
            return True
        return False

    def apply_road_tool(self, eff: ToolEffectIfc) -> bool:
        """Tenta assentar uma estrada em ``(0, 0)`` e recalcula as conexões vizinhas."""
        if self._lay_road(eff):
            self.fix_zone(eff)
            return True
        return False

    def apply_wire_tool(self, eff: ToolEffectIfc) -> bool:
        """Tenta assentar fiação elétrica em ``(0, 0)`` e recalcula as conexões vizinhas."""
        if self._lay_wire(eff):
            self.fix_zone(eff)
            return True
        return False

    def _lay_rail(self, eff: ToolEffectIfc) -> bool:
        """
        Regras de assentamento de ferrovia em ``(0, 0)``:

        - **Sobre água (``RIVER``, ``REDGE``, ``CHANNEL``):** constrói trilho
          sobre/sob a água (``HRAIL`` ou ``VRAIL``) ao custo de ``$100``,
          exigindo um trilho compatível ao Leste, Oeste, Sul ou Norte para
          definir a orientação.
        - **Sobre linha de energia ou estrada:** cria o respectivo tile de
          cruzamento (``RAILVPOWERH``, ``RAILHPOWERV``, ``VRAILROAD`` ou
          ``HRAILROAD``).
        - **Sobre terra (ou obstáculo auto-demolível):** coloca o trilho base
          ``LHRAIL`` (que ``fix_zone`` ajustará via máscara de vizinhança) ao
          custo de ``$20`` (``+$1`` se houver auto-demolição).
        """
        rail_cost = 20
        tunnel_cost = 100
        cost = rail_cost

        # Remove variações de tráfego em estradas para facilitar a comparação de tipo
        tile = neutralize_road(eff.get_tile(0, 0))

        if tile in (RIVER, REDGE, CHANNEL):
            cost = tunnel_cost

            # Verifica vizinho a leste para continuar segmento horizontal
            e_tile = neutralize_road(eff.get_tile(1, 0))
            if (
                e_tile == RAILHPOWERV
                or e_tile == HRAIL
                or (LHRAIL <= e_tile <= HRAILROAD)
            ):
                eff.set_tile(0, 0, HRAIL)
            else:
                # Verifica vizinho a oeste para continuar segmento horizontal
                w_tile = neutralize_road(eff.get_tile(-1, 0))
                if (
                    w_tile == RAILHPOWERV
                    or w_tile == HRAIL
                    or (VRAIL < w_tile < VRAILROAD)
                ):
                    eff.set_tile(0, 0, HRAIL)
                else:
                    # Verifica vizinho ao sul para continuar segmento vertical
                    s_tile = neutralize_road(eff.get_tile(0, 1))
                    if (
                        s_tile == RAILVPOWERH
                        or s_tile == VRAILROAD
                        or (HRAIL < s_tile < HRAILROAD)
                    ):
                        eff.set_tile(0, 0, VRAIL)
                    else:
                        # Verifica vizinho ao norte para continuar segmento vertical
                        n_tile = neutralize_road(eff.get_tile(0, -1))
                        if (
                            n_tile == RAILVPOWERH
                            or n_tile == VRAILROAD
                            or (HRAIL < n_tile < HRAILROAD)
                        ):
                            eff.set_tile(0, 0, VRAIL)
                        else:
                            # Não é possível iniciar trilho isolado no meio da água
                            return False

        elif tile == LHPOWER:  # trilho vertical cruzando fio horizontal
            eff.set_tile(0, 0, RAILVPOWERH)

        elif tile == LVPOWER:  # trilho horizontal cruzando fio vertical
            eff.set_tile(0, 0, RAILHPOWERV)

        elif tile == ROADS:  # trilho vertical cruzando estrada horizontal
            eff.set_tile(0, 0, VRAILROAD)

        elif tile == ROADS2:  # trilho horizontal cruzando estrada vertical
            eff.set_tile(0, 0, HRAILROAD)

        else:
            if tile != DIRT:
                if self.city.auto_bulldoze and can_auto_bulldoze_rrw(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # Obstáculo impede a construção do trilho
                    return False

            # Trilho sobre terra limpa; fix_zone definirá a forma exata pelas conexões
            eff.set_tile(0, 0, LHRAIL)

        eff.spend(cost)
        return True

    def _lay_road(self, eff: ToolEffectIfc) -> bool:
        """
        Regras de assentamento de estrada em ``(0, 0)``:

        - **Sobre água (``RIVER``, ``REDGE``, ``CHANNEL``):** constrói ponte
          (``HBRIDGE`` ou ``VBRIDGE``) ao custo de ``$50``, exigindo uma estrada
          ou ponte compatível em um dos 4 vizinhos cardinais.
        - **Sobre linha de energia ou ferrovia:** cria o tile de cruzamento
          correspondente (``VROADPOWER``, ``HROADPOWER``, ``HRAILROAD`` ou
          ``VRAILROAD``).
        - **Sobre terra (ou obstáculo auto-demolível):** posiciona uma estrada
          básica (``ROADS``) ao custo de ``$10`` (``+$1`` se houver
          auto-demolição), deixando o formato final para ``fix_zone``.
        """
        road_cost = 10
        bridge_cost = 50
        cost = road_cost

        tile = eff.get_tile(0, 0)

        if tile in (RIVER, REDGE, CHANNEL):
            cost = bridge_cost

            # Verifica vizinho a leste para ponte horizontal
            e_tile = neutralize_road(eff.get_tile(1, 0))
            if (
                e_tile == VRAILROAD
                or e_tile == HBRIDGE
                or (ROADS <= e_tile <= HROADPOWER)
            ):
                eff.set_tile(0, 0, HBRIDGE)
            else:
                # Verifica vizinho a oeste para ponte horizontal
                w_tile = neutralize_road(eff.get_tile(-1, 0))
                if (
                    w_tile == VRAILROAD
                    or w_tile == HBRIDGE
                    or (ROADS <= w_tile <= INTERSECTION)
                ):
                    eff.set_tile(0, 0, HBRIDGE)
                else:
                    # Verifica vizinho ao sul para ponte vertical
                    s_tile = neutralize_road(eff.get_tile(0, 1))
                    if (
                        s_tile == HRAILROAD
                        or s_tile == VROADPOWER
                        or (VBRIDGE <= s_tile <= INTERSECTION)
                    ):
                        eff.set_tile(0, 0, VBRIDGE)
                    else:
                        # Verifica vizinho ao norte para ponte vertical
                        n_tile = neutralize_road(eff.get_tile(0, -1))
                        if (
                            n_tile == HRAILROAD
                            or n_tile == VROADPOWER
                            or (VBRIDGE <= n_tile <= INTERSECTION)
                        ):
                            eff.set_tile(0, 0, VBRIDGE)
                        else:
                            # Não é possível construir estrada isolada sobre a água
                            return False

        elif tile == LHPOWER:  # estrada vertical cruzando fio horizontal
            eff.set_tile(0, 0, VROADPOWER)

        elif tile == LVPOWER:  # estrada horizontal cruzando fio vertical
            eff.set_tile(0, 0, HROADPOWER)

        elif tile == LHRAIL:  # estrada cruzando ferrovia horizontal
            eff.set_tile(0, 0, HRAILROAD)

        elif tile == LVRAIL:  # estrada cruzando ferrovia vertical
            eff.set_tile(0, 0, VRAILROAD)

        else:
            if tile != DIRT:
                if self.city.auto_bulldoze and can_auto_bulldoze_rrw(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # Obstáculo impede a construção da estrada
                    return False

            # Estrada sobre terra limpa; fix_zone ajusta curvas e cruzamentos
            eff.set_tile(0, 0, ROADS)

        eff.spend(cost)
        return True

    def _lay_wire(self, eff: ToolEffectIfc) -> bool:
        """
        Regras de assentamento de fiação elétrica em ``(0, 0)``:

        - **Sobre água (``RIVER``, ``REDGE``, ``CHANNEL``):** instala cabo
          subaquático (``VPOWER`` ou ``HPOWER``) ao custo de ``$25``, exigindo
          um tile condutor (``is_conductive``) compatível em um dos 4 vizinhos
          cardinais (excluindo orientações perpendiculares que não se conectam).
        - **Sobre estrada ou ferrovia:** cria o cruzamento aéreo apropriado
          (``HROADPOWER``, ``VROADPOWER``, ``RAILHPOWERV`` ou ``RAILVPOWERH``).
        - **Sobre terra (ou obstáculo auto-demolível):** posiciona o fio básico
          ``LHPOWER`` ao custo de ``$5`` (``+$1`` se houver auto-demolição),
          deixando ``fix_zone`` ajustar as conexões.
        """
        wire_cost = 5
        underwater_wire_cost = 25
        cost = wire_cost

        tile = neutralize_road(eff.get_tile(0, 0))

        if tile in (RIVER, REDGE, CHANNEL):
            cost = underwater_wire_cost

            # Verifica condutor a leste (gera segmento horizontal/VPOWER sobre água)
            tmp = eff.get_tile(1, 0)
            tmpn = neutralize_road(tmp)
            if (
                is_conductive(tmp)
                and tmpn != HROADPOWER
                and tmpn != RAILHPOWERV
                and tmpn != HPOWER
            ):
                eff.set_tile(0, 0, VPOWER)
            else:
                # Verifica condutor a oeste
                tmp = eff.get_tile(-1, 0)
                tmpn = neutralize_road(tmp)
                if (
                    is_conductive(tmp)
                    and tmpn != HROADPOWER
                    and tmpn != RAILHPOWERV
                    and tmpn != HPOWER
                ):
                    eff.set_tile(0, 0, VPOWER)
                else:
                    # Verifica condutor ao sul (gera segmento vertical/HPOWER sobre água)
                    tmp = eff.get_tile(0, 1)
                    tmpn = neutralize_road(tmp)
                    if (
                        is_conductive(tmp)
                        and tmpn != VROADPOWER
                        and tmpn != RAILVPOWERH
                        and tmpn != VPOWER
                    ):
                        eff.set_tile(0, 0, HPOWER)
                    else:
                        # Verifica condutor ao norte
                        tmp = eff.get_tile(0, -1)
                        tmpn = neutralize_road(tmp)
                        if (
                            is_conductive(tmp)
                            and tmpn != VROADPOWER
                            and tmpn != RAILVPOWERH
                            and tmpn != VPOWER
                        ):
                            eff.set_tile(0, 0, HPOWER)
                        else:
                            # Não é possível instalar cabo subaquático sem vizinho condutor
                            return False

        elif tile == ROADS:  # fiação cruzando estrada Leste/Oeste
            eff.set_tile(0, 0, HROADPOWER)

        elif tile == ROADS2:  # fiação cruzando estrada Norte/Sul
            eff.set_tile(0, 0, VROADPOWER)

        elif tile == LHRAIL:  # fiação cruzando trilho Leste/Oeste
            eff.set_tile(0, 0, RAILHPOWERV)

        elif tile == LVRAIL:  # fiação cruzando trilho Norte/Sul
            eff.set_tile(0, 0, RAILVPOWERH)

        else:
            if tile != DIRT:
                if self.city.auto_bulldoze and can_auto_bulldoze_rrw(tile):
                    cost += 1  # taxa extra de auto-demolição
                else:
                    # Obstáculo impede a instalação da linha de energia
                    return False

            # Fiação sobre terra limpa; fix_zone ajustará conexões pela vizinhança
            eff.set_tile(0, 0, LHPOWER)

        eff.spend(cost)
        return True

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Implementação transacional de ``ToolEffectIfc`` com isolamento em buffer e
commit atômico no mapa da cidade (``ToolEffect``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sound import Sound
from .tile_constants import CLEAR, DIRT
from .tool_effect_ifc import ToolEffectIfc
from .tool_preview import ToolPreview
from .tool_result import ToolResult

if TYPE_CHECKING:
    from .micropolis import Micropolis


class ToolEffect(ToolEffectIfc):
    """
    Implementação transacional de ``ToolEffectIfc`` que isola as alterações de
    uma ferramenta em um ``ToolPreview`` antes de confirmá-las no mapa real de
    ``Micropolis``.

    Arquitetura *Command/Transaction*:

    - **Escritas em buffer:** ``set_tile``, ``spend``, ``make_sound`` e
      ``tool_result`` são delegados ao ``preview``, sem modificar o estado da
      cidade durante o cálculo.
    - **Leitura consistente (*read-your-own-writes*):** ``get_tile`` consulta
      primeiro o ``preview``; caso o tile ainda não tenha sido alterado nesta
      transação (``CLEAR``), consulta o mapa real da cidade. Isso permite que
      etapas subsequentes do mesmo traço (como ``ToolStroke.fix_zone`` ou a
      construção de pontes em ``RoadLikeTool``) enxerguem os tiles
      recém-posicionados.
    - **Commit atômico:** ``apply()`` valida os limites do mapa e o orçamento
      disponível antes de gravar qualquer tile, emitir sons ou debitar fundos da
      cidade. Se a validação falhar, a cidade permanece completamente intacta.
    """

    def __init__(self, city: Micropolis, xpos: int = 0, ypos: int = 0) -> None:
        """
        Cria um efeito transacional ancorado na coordenada ``(xpos, ypos)`` do
        mapa da cidade (padrão: origem ``(0, 0)``).
        """
        self.city: Micropolis = city
        self.preview: ToolPreview = ToolPreview()
        self.origin_x: int = xpos
        self.origin_y: int = ypos

    def get_tile(self, dx: int, dy: int) -> int:
        """
        Retorna o tile visível na posição relativa ``(dx, dy)``.

        Prioriza o valor já gravado no ``preview`` durante esta transação; se
        não houver modificação pendente (``CLEAR``), lê do mapa real da cidade.
        Coordenadas fora dos limites do mapa são tratadas como terra vazia
        (tile ``0`` / ``DIRT``).
        """
        c = self.preview.get_tile(dx, dy)
        if c != CLEAR:
            return c

        if self.city.test_bounds(self.origin_x + dx, self.origin_y + dy):
            return self.city.get_tile(self.origin_x + dx, self.origin_y + dy)

        # Tiles fora dos limites da cidade são assumidos como terra limpa (DIRT)
        return DIRT

    def make_sound(self, dx: int, dy: int, sound: Sound) -> None:
        """Agenda um efeito sonoro no buffer da transação."""
        self.preview.make_sound(dx, dy, sound)

    def set_tile(self, dx: int, dy: int, tile_value: int) -> None:
        """Registra um novo valor de tile em ``(dx, dy)`` no buffer da transação."""
        self.preview.set_tile(dx, dy, tile_value)

    def spend(self, amount: int) -> None:
        """Acumula o custo monetário no buffer da transação."""
        self.preview.spend(amount)

    def tool_result(self, tr: ToolResult) -> None:
        """Registra um código de resultado explícito no buffer da transação."""
        self.preview.tool_result(tr)

    def apply(self) -> ToolResult:
        """
        Confirma (*commit*) as alterações acumuladas em ``preview`` no mapa real
        da cidade, após validar os limites geográficos e o saldo financeiro.

        Retorna:
        - ``ToolResult.UH_OH`` se a área ultrapassar os limites do mapa;
        - ``ToolResult.INSUFFICIENT_FUNDS`` se não houver verba suficiente;
        - ``ToolResult.SUCCESS`` se houve alteração efetiva com custo;
        - ``preview.tool_result_val`` nos demais casos.
        """
        # Verifica se o retângulo afetado pelo preview está inteiramente dentro do mapa
        if (
            self.origin_x - self.preview.offset_x < 0
            or self.origin_x - self.preview.offset_x + self.preview.get_width()
            > self.city.get_width()
            or self.origin_y - self.preview.offset_y < 0
            or self.origin_y - self.preview.offset_y + self.preview.get_height()
            > self.city.get_height()
        ):
            return ToolResult.UH_OH

        # Garante que a cidade possui recursos suficientes antes de alterar o mapa
        if self.city.budget.total_funds < self.preview.cost:
            return ToolResult.INSUFFICIENT_FUNDS

        # Aplica efetivamente todos os tiles modificados (ignorando posições CLEAR)
        any_found = False
        for y, row in enumerate(self.preview.tiles):
            for x, c in enumerate(row):
                if c != CLEAR:
                    self.city.set_tile(
                        self.origin_x + x - self.preview.offset_x,
                        self.origin_y + y - self.preview.offset_y,
                        c,
                    )
                    any_found = True

        # Reproduz os efeitos sonoros agendados durante a operação
        for si in self.preview.sounds:
            self.city.make_sound(self.origin_x + si.x, self.origin_y + si.y, si.sound)

        # Só debita o orçamento e sinaliza sucesso se algum tile foi de fato gravado
        if any_found and self.preview.cost != 0:
            self.city.spend(self.preview.cost)
            return ToolResult.SUCCESS

        return self.preview.tool_result_val

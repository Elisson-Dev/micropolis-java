# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Buffer dinâmico de pré-visualização e registro de alterações de ferramentas
(``ToolPreview``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .city_rect import CityRect
from .sound import Sound
from .tile_constants import CLEAR
from .tool_effect_ifc import ToolEffectIfc
from .tool_result import ToolResult


class ToolPreview(ToolEffectIfc):
    """
    Buffer dinâmico que armazena todas as alterações propostas por uma ferramenta
    antes de serem confirmadas no mapa da cidade.

    No padrão transacional (*Command/Transaction*) do Micropolis, esta classe
    cumpre dois papéis simultâneos usando exatamente a mesma lógica de ferramenta:

    1. **Pré-visualização na interface gráfica:** devolvida por
       ``ToolStroke.get_preview()``, permite desenhar os tiles previstos e
       exibir o custo estimado enquanto o jogador arrasta o mouse, sem alterar
       o estado real do jogo.
    2. **Registro de commit:** utilizada internamente por ``ToolEffect`` para
       acumular tiles, custo, sons e resultado até o momento de validar e gravar
       tudo atomicamente em ``ToolEffect.apply()``.

    A matriz ``tiles`` cresce sob demanda em qualquer direção (inclusive
    coordenadas negativas) por meio de ``expand_to(dx, dy)``, mantendo o
    mapeamento entre coordenadas lógicas ``(dx, dy)`` e índices da matriz via
    ``tiles[offset_y + dy][offset_x + dx]``. Posições não alteradas permanecem
    com o sentinela ``CLEAR`` (``-1``).

    .. note::
       O resultado acumulado é armazenado no atributo ``tool_result_val`` (e não
       ``tool_result``) para não sombrear o método ``tool_result(tr)`` herdado
       de ``ToolEffectIfc``.
    """

    @dataclass
    class SoundInfo:
        """Associa um efeito sonoro à sua posição relativa ``(x, y)`` no mapa."""

        x: int
        y: int
        sound: Sound

    def __init__(self) -> None:
        """
        Inicializa um buffer de pré-visualização vazio, sem custo e com
        resultado inicial ``ToolResult.NONE``.
        """
        self.offset_x: int = 0
        self.offset_y: int = 0
        self.tiles: List[List[int]] = []
        self.cost: int = 0
        self.tool_result_val: ToolResult = ToolResult.NONE
        self.sounds: List[ToolPreview.SoundInfo] = []

    def get_tile(self, dx: int, dy: int) -> int:
        """
        Retorna o tile gravado na posição relativa ``(dx, dy)``, ou ``CLEAR``
        (``-1``) caso essa posição ainda não tenha sido modificada no buffer.

        A guarda explícita ``in_range(dx, dy)`` evita que índices negativos
        ativem a indexação reversa de listas em Python.
        """
        if self.in_range(dx, dy):
            return self.tiles[self.offset_y + dy][self.offset_x + dx]
        return CLEAR

    def get_bounds(self) -> CityRect:
        """
        Retorna o retângulo envolvente (em coordenadas relativas à origem da
        transação) de todos os tiles registrados neste buffer.
        """
        return CityRect(
            -self.offset_x,
            -self.offset_y,
            self.get_width(),
            self.get_height(),
        )

    def get_width(self) -> int:
        """Retorna a largura atual da matriz ``tiles``."""
        return len(self.tiles[0]) if self.tiles else 0

    def get_height(self) -> int:
        """Retorna a altura atual da matriz ``tiles``."""
        return len(self.tiles)

    def in_range(self, dx: int, dy: int) -> bool:
        """Verifica se a coordenada relativa ``(dx, dy)`` já está coberta pela matriz atual."""
        return (
            0 <= self.offset_y + dy < self.get_height()
            and 0 <= self.offset_x + dx < self.get_width()
        )

    def expand_to(self, dx: int, dy: int) -> None:
        """
        Garante que a matriz ``tiles`` comporte a coordenada relativa ``(dx, dy)``,
        expandindo-a à esquerda, direita, acima ou abaixo conforme necessário e
        preenchendo as células novas com ``CLEAR``.

        Quando há expansão à esquerda ou acima (índices negativos), ``offset_x``
        e/ou ``offset_y`` são ajustados para manter todas as entradas anteriores
        alinhadas às suas coordenadas lógicas originais.
        """
        # Primeiro tile gravado: cria matriz 1x1 centrada em (dx, dy)
        if not self.tiles:
            self.tiles = [[CLEAR]]
            self.offset_x = -dx
            self.offset_y = -dy
            return

        # Expande horizontalmente cada linha já existente conforme necessário
        col = self.offset_x + dx
        for i, row in enumerate(self.tiles):
            if col >= len(row):
                # Expansão à direita
                new_len = col + 1
                row.extend([CLEAR] * (new_len - len(row)))
            elif col < 0:
                # Expansão à esquerda: desloca conteúdo existente para a direita
                addl = -col
                self.tiles[i] = [CLEAR] * addl + row

        # Atualiza offset_x apenas uma vez após expandir todas as linhas à esquerda
        if col < 0:
            self.offset_x += -col

        # Expande verticalmente (abaixo ou acima) mantendo a largura atualizada
        width = len(self.tiles[0])
        row_idx = self.offset_y + dy
        if row_idx >= len(self.tiles):
            # Expansão para baixo
            extra_rows = row_idx + 1 - len(self.tiles)
            for _ in range(extra_rows):
                self.tiles.append([CLEAR] * width)
        elif row_idx < 0:
            # Expansão para cima: desloca linhas existentes para baixo e ajusta offset_y
            addl = -row_idx
            new_rows = [[CLEAR] * width for _ in range(addl)]
            self.tiles = new_rows + self.tiles
            self.offset_y += addl

    def make_sound(self, dx: int, dy: int, sound: Sound) -> None:
        """Agenda um efeito sonoro na posição relativa ``(dx, dy)``."""
        self.sounds.append(ToolPreview.SoundInfo(dx, dy, sound))

    def set_tile(self, dx: int, dy: int, tile_value: int) -> None:
        """Registra ``tile_value`` em ``(dx, dy)``, expandindo a matriz se necessário."""
        self.expand_to(dx, dy)
        self.tiles[self.offset_y + dy][self.offset_x + dx] = int(tile_value)

    def spend(self, amount: int) -> None:
        """Soma ``amount`` ao custo monetário total acumulado."""
        self.cost += amount

    def tool_result(self, tr: ToolResult) -> None:
        """Registra um código de resultado explícito em ``tool_result_val``."""
        self.tool_result_val = tr

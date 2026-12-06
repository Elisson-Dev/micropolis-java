# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Contrato central da arquitetura transacional (Command/Transaction) de ferramentas."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .sound import Sound
from .tool_result import ToolResult


class ToolEffectIfc(ABC):
    """
    Interface utilizada pelas ferramentas de edição (``ToolStroke`` e subclasses)
    tanto para gerar pré-visualizações seguras (``ToolPreview``) quanto para
    confirmar atomicamente alterações no mapa (``ToolEffect``).
    """

    @abstractmethod
    def get_tile(self, dx: int, dy: int) -> int:
        """Obtém o ID do tile em ``(dx, dy)`` relativo à origem atual."""

    @abstractmethod
    def make_sound(self, dx: int, dy: int, sound: Sound) -> None:
        """Agenda um efeito sonoro a ser disparado caso a transação seja confirmada."""

    @abstractmethod
    def set_tile(self, dx: int, dy: int, tile_value: int) -> None:
        """Registra um novo valor de tile em ``(dx, dy)`` no buffer da transação."""

    @abstractmethod
    def spend(self, amount: int) -> None:
        """Acumula o custo monetário a ser debitado dos fundos da cidade."""

    @abstractmethod
    def tool_result(self, tr: ToolResult) -> None:
        """Registra um código de resultado explícito para a operação."""

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração das velocidades da simulação urbana."""

from __future__ import annotations

from enum import Enum


class Speed(Enum):
    """
    Velocidades de simulação disponíveis ao jogador.

    Cada nível especifica:
    - ``animation_delay``: intervalo em milissegundos entre ticks de animação;
    - ``sim_steps_per_update``: passos de animação/simulação executados por ciclo.
    """

    PAUSED = (0, 999, 0)
    SLOW = (1, 625, 1)
    NORMAL = (2, 125, 1)
    FAST = (3, 25, 1)
    SUPER_FAST = (4, 25, 5)

    def __init__(self, ordinal: int, delay: int, sim_steps: int) -> None:
        self.ordinal: int = ordinal
        self.animation_delay: int = delay
        self.sim_steps_per_update: int = sim_steps

    @classmethod
    def from_ordinal(cls, ordinal: int) -> Speed:
        """Retorna a constante ``Speed`` correspondente ao índice inteiro (0..4)."""
        for s in cls:
            if s.ordinal == ordinal:
                return s
        return cls.NORMAL

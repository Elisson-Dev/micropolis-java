"""Velocidades de simulação disponíveis."""

from __future__ import annotations

from enum import Enum


class Speed(Enum):
    PAUSED = (999, 0)
    SLOW = (625, 1)
    NORMAL = (125, 1)
    FAST = (25, 1)
    SUPER_FAST = (25, 5)

    def __init__(self, delay: int, sim_steps: int) -> None:
        self.animationDelay = delay
        self.simStepsPerUpdate = sim_steps

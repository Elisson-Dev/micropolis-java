"""Desastres que podem ser disparados manualmente."""

from enum import Enum


class Disaster(Enum):
    MONSTER = "MONSTER"
    FIRE = "FIRE"
    FLOOD = "FLOOD"
    MELTDOWN = "MELTDOWN"
    TORNADO = "TORNADO"
    EARTHQUAKE = "EARTHQUAKE"

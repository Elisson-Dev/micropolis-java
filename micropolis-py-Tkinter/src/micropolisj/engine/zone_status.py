"""Dados exibidos pela ferramenta de consulta de zona."""

from __future__ import annotations


class ZoneStatus:
    def __init__(self) -> None:
        self.building = 0
        self.popDensity = 0
        self.landValue = 0
        self.crimeLevel = 0
        self.pollution = 0
        self.growthRate = 0

"""Problemas urbanos votados na avaliação da cidade."""

from enum import Enum


class CityProblem(Enum):
    CRIME = "CRIME"
    POLLUTION = "POLLUTION"
    HOUSING = "HOUSING"
    TAXES = "TAXES"
    TRAFFIC = "TRAFFIC"
    UNEMPLOYMENT = "UNEMPLOYMENT"
    FIRE = "FIRE"

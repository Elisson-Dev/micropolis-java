# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração dos 7 problemas urbanos avaliados pelos cidadãos em ``CityEval``."""

from __future__ import annotations

from enum import Enum


class CityProblem(Enum):
    """Problemas urbanos que participam da pesquisa de opinião da cidade."""

    CRIME = "CRIME"
    POLLUTION = "POLLUTION"
    HOUSING = "HOUSING"
    TAXES = "TAXES"
    TRAFFIC = "TRAFFIC"
    UNEMPLOYMENT = "UNEMPLOYMENT"
    FIRE = "FIRE"

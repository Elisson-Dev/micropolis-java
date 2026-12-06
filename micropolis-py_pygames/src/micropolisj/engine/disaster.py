# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração dos desastres invocáveis pelo usuário ou disparados pela simulação."""

from __future__ import annotations

from enum import Enum


class Disaster(Enum):
    """Desastres urbanos suportados pelo motor Micropolis."""

    MONSTER = "MONSTER"
    FIRE = "FIRE"
    FLOOD = "FLOOD"
    MELTDOWN = "MELTDOWN"
    TORNADO = "TORNADO"
    EARTHQUAKE = "EARTHQUAKE"

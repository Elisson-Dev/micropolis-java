# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""DTO retornado pela ferramenta de consulta/inspeção de zona (Query Tool)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ZoneStatus:
    """
    Agrupa os índices discretos de diagnóstico de um tile inspecionado:

    - ``building``: código 0..27 da descrição do tile em ``tiles.rc``;
    - ``pop_density``: 1..4 (Baixa a Muito Alta);
    - ``land_value``: 5..8 (Favela/Baixa a Classe Alta);
    - ``crime_level``: 9..12 (Seguro a Perigoso);
    - ``pollution``: 13..16 (Nenhuma a Muito Pesada);
    - ``growth_rate``: 17..20 (Em declínio a Crescimento rápido).
    """

    building: int = 0
    pop_density: int = 0
    land_value: int = 0
    crime_level: int = 0
    pollution: int = 0
    growth_rate: int = 0

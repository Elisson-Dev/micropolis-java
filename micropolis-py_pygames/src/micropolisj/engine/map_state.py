# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Modos de visualização e camadas de sobreposição (overlays) do minimapa."""

from __future__ import annotations

from enum import Enum


class MapState(Enum):
    """
    Opções de filtro e mapas de calor (overlays) exibidos em ``OverlayMapView``.
    Os mnemônicos nos comentários preservam a nomenclatura histórica do Micropolis.
    """

    ALL = "ALL"  # ALMAP
    RESIDENTIAL = "RESIDENTIAL"  # REMAP
    COMMERCIAL = "COMMERCIAL"  # COMAP
    INDUSTRIAL = "INDUSTRIAL"  # INMAP
    TRANSPORT = "TRANSPORT"  # RDMAP
    POPDEN_OVERLAY = "POPDEN_OVERLAY"  # PDMAP
    GROWTHRATE_OVERLAY = "GROWTHRATE_OVERLAY"  # RGMAP
    LANDVALUE_OVERLAY = "LANDVALUE_OVERLAY"  # LVMAP
    CRIME_OVERLAY = "CRIME_OVERLAY"  # CRMAP
    POLLUTE_OVERLAY = "POLLUTE_OVERLAY"  # PLMAP
    TRAFFIC_OVERLAY = "TRAFFIC_OVERLAY"  # TDMAP
    POWER_OVERLAY = "POWER_OVERLAY"  # PRMAP
    FIRE_OVERLAY = "FIRE_OVERLAY"  # FIMAP
    POLICE_OVERLAY = "POLICE_OVERLAY"  # POMAP

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração das mensagens, alertas, relatórios de desastres e marcos da cidade."""

from __future__ import annotations

from enum import Enum


class MicropolisMessage(Enum):
    """
    Mensagens emitidas pelo motor ``Micropolis`` aos ouvintes da interface.

    A propriedade ``use_notification_pane`` indica se a mensagem merece destaque
    no painel de notificações (com recorte do mapa quando localizada) ou se vai
    apenas ao log de mensagens.
    """

    NEED_RES = ("NEED_RES", False)
    NEED_COM = ("NEED_COM", False)
    NEED_IND = ("NEED_IND", False)
    NEED_ROADS = ("NEED_ROADS", False)
    NEED_RAILS = ("NEED_RAILS", False)
    NEED_POWER = ("NEED_POWER", False)
    NEED_STADIUM = ("NEED_STADIUM", False)
    NEED_SEAPORT = ("NEED_SEAPORT", False)
    NEED_AIRPORT = ("NEED_AIRPORT", False)
    HIGH_POLLUTION = ("HIGH_POLLUTION", True)
    HIGH_CRIME = ("HIGH_CRIME", True)
    HIGH_TRAFFIC = ("HIGH_TRAFFIC", False)
    NEED_FIRESTATION = ("NEED_FIRESTATION", False)
    NEED_POLICE = ("NEED_POLICE", False)
    BLACKOUTS = ("BLACKOUTS", False)
    HIGH_TAXES = ("HIGH_TAXES", False)
    ROADS_NEED_FUNDING = ("ROADS_NEED_FUNDING", False)
    FIRE_NEED_FUNDING = ("FIRE_NEED_FUNDING", False)
    POLICE_NEED_FUNDING = ("POLICE_NEED_FUNDING", False)
    FIRE_REPORT = ("FIRE_REPORT", True)
    MONSTER_REPORT = ("MONSTER_REPORT", True)
    TORNADO_REPORT = ("TORNADO_REPORT", True)
    EARTHQUAKE_REPORT = ("EARTHQUAKE_REPORT", True)
    PLANECRASH_REPORT = ("PLANECRASH_REPORT", True)
    SHIPWRECK_REPORT = ("SHIPWRECK_REPORT", True)
    TRAIN_CRASH_REPORT = ("TRAIN_CRASH_REPORT", True)
    COPTER_CRASH_REPORT = ("COPTER_CRASH_REPORT", True)
    HIGH_UNEMPLOYMENT = ("HIGH_UNEMPLOYMENT", False)
    OUT_OF_FUNDS_REPORT = ("OUT_OF_FUNDS_REPORT", False)
    FIREBOMBING_REPORT = ("FIREBOMBING_REPORT", False)
    NEED_PARKS = ("NEED_PARKS", False)
    EXPLOSION_REPORT = ("EXPLOSION_REPORT", False)
    INSUFFICIENT_FUNDS = ("INSUFFICIENT_FUNDS", False)
    BULLDOZE_FIRST = ("BULLDOZE_FIRST", False)
    POP_2K_REACHED = ("POP_2K_REACHED", True)
    POP_10K_REACHED = ("POP_10K_REACHED", True)
    POP_50K_REACHED = ("POP_50K_REACHED", True)
    POP_100K_REACHED = ("POP_100K_REACHED", True)
    POP_500K_REACHED = ("POP_500K_REACHED", True)
    BROWNOUTS_REPORT = ("BROWNOUTS_REPORT", False)
    HEAVY_TRAFFIC_REPORT = ("HEAVY_TRAFFIC_REPORT", False)
    FLOOD_REPORT = ("FLOOD_REPORT", True)
    MELTDOWN_REPORT = ("MELTDOWN_REPORT", True)
    RIOTING_REPORT = ("RIOTING_REPORT", False)
    NO_NUCLEAR_PLANTS = ("NO_NUCLEAR_PLANTS", False)

    def __init__(self, key: str, use_notification_pane: bool) -> None:
        self._key = key
        self.use_notification_pane: bool = use_notification_pane

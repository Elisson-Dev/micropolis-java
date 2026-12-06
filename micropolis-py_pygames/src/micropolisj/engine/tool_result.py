# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Códigos de retorno transacionais da aplicação de ferramentas no mapa."""

from __future__ import annotations

from enum import Enum


class ToolResult(Enum):
    """Resultados possíveis de ``ToolEffect.apply()`` / ``ToolStroke.apply()``."""

    SUCCESS = 1
    NONE = 0
    UH_OH = -1
    INSUFFICIENT_FUNDS = -2

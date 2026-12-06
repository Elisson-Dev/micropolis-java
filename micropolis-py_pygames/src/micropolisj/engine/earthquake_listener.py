# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Interface Observer para notificações de início de terremotos."""

from __future__ import annotations

from abc import ABC, abstractmethod


class EarthquakeListener(ABC):
    """Ouvinte notificado quando um terremoto se inicia na simulação."""

    @abstractmethod
    def earthquake_started(self) -> None:
        """Invocado pelo motor quando um terremoto começa (dispara o tremor na tela)."""

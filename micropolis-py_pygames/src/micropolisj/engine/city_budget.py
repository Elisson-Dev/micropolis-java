# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Estado financeiro interno da cidade ao longo do exercício fiscal."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .micropolis import Micropolis


class CityBudget:
    """
    Mantém o caixa disponível (``total_funds``) e as contas temporárias de
    reserva (*escrow*) para arrecadação de impostos e manutenção de estradas,
    bombeiros e polícia acumuladas ao longo das frações do ano fiscal.
    """

    def __init__(self, city: Micropolis) -> None:
        self._city: Micropolis = city
        self.total_funds: int = 0
        self.tax_fund: int = 0
        self.road_fund_escrow: int = 0
        self.fire_fund_escrow: int = 0
        self.police_fund_escrow: int = 0

"""Caixa e contas *escrow* da cidade."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # evita import circular
    from micropolisj.engine.micropolis import Micropolis


class CityBudget:
    def __init__(self, city: "Micropolis") -> None:
        self.city = city
        self.totalFunds = 0
        self.taxFund = 0
        self.roadFundEscrow = 0
        self.fireFundEscrow = 0
        self.policeFundEscrow = 0

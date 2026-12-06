"""DTO com a projeção orçamentária de um ano."""

from __future__ import annotations


class BudgetNumbers:
    def __init__(self) -> None:
        self.taxRate = 0
        self.taxIncome = 0
        self.operatingExpenses = 0
        self.previousBalance = 0
        self.newBalance = 0
        self.roadRequest = 0
        self.roadFunded = 0
        self.roadPercent = 0.0
        self.fireRequest = 0
        self.fireFunded = 0
        self.firePercent = 0.0
        self.policeRequest = 0
        self.policeFunded = 0
        self.policePercent = 0.0

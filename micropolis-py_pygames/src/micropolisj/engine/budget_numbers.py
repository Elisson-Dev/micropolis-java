# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""DTO com o resumo financeiro anual gerado por ``Micropolis.generate_budget``."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BudgetNumbers:
    """
    Estrutura de dados (DTO) que agrupa a projeção ou fechamento orçamentário
    anual da cidade exibido em ``BudgetDialog``.
    """

    tax_rate: int = 0
    tax_income: int = 0
    operating_expenses: int = 0
    previous_balance: int = 0
    new_balance: int = 0
    road_request: int = 0
    road_funded: int = 0
    road_percent: float = 0.0
    fire_request: int = 0
    fire_funded: int = 0
    fire_percent: float = 0.0
    police_request: int = 0
    police_funded: int = 0
    police_percent: float = 0.0

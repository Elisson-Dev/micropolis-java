# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Níveis de dificuldade do jogo e definição da verba inicial da cidade."""

from __future__ import annotations


class GameLevel:
    """
    Define e valida os níveis de dificuldade do jogo (0 = Fácil, 1 = Médio,
    2 = Difícil) e determina o saldo inicial correspondente.
    """

    MIN_LEVEL: int = 0
    MAX_LEVEL: int = 2

    @classmethod
    def is_valid(cls, lev: int) -> bool:
        """Retorna ``True`` se ``lev`` estiver entre ``MIN_LEVEL`` e ``MAX_LEVEL``."""
        return cls.MIN_LEVEL <= lev <= cls.MAX_LEVEL

    @classmethod
    def get_starting_funds(cls, lev: int) -> int:
        """
        Retorna a verba inicial da cidade conforme a dificuldade:
        - 0 (Fácil): $20.000
        - 1 (Médio): $10.000
        - 2 (Difícil): $5.000
        """
        if lev == 0:
            return 20000
        if lev == 1:
            return 10000
        if lev == 2:
            return 5000
        raise ValueError(f"Nível de dificuldade inesperado: {lev}")

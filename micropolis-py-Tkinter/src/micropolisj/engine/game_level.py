"""Níveis de dificuldade e fundos iniciais."""

from __future__ import annotations


class GameLevel:
    MIN_LEVEL = 0
    MAX_LEVEL = 2

    def __init__(self) -> None:  # classe utilitária, como no Java
        raise TypeError("GameLevel não deve ser instanciada")

    @staticmethod
    def isValid(lev: int) -> bool:  # noqa: N802
        return GameLevel.MIN_LEVEL <= lev <= GameLevel.MAX_LEVEL

    @staticmethod
    def getStartingFunds(lev: int) -> int:  # noqa: N802
        if lev == 0:
            return 20000
        if lev == 1:
            return 10000
        if lev == 2:
            return 5000
        raise RuntimeError(f"unexpected game level: {lev}")

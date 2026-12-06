"""Implementação fiel de ``java.util.Random``.

O motor Java depende da sequência exata do gerador para que mapas e simulações
sejam reproduzíveis.  Usar ``random.Random`` do Python produziria sequências
diferentes para a mesma semente; por isso esta classe implementa o LCG de 48
bits especificado pela API do Java.
"""

from __future__ import annotations

import math
import os
import time
from typing import Optional

_MASK48 = (1 << 48) - 1
_MULTIPLIER = 0x5DEECE66D
_ADDEND = 0xB
_DOUBLE_UNIT = 1.0 / (1 << 53)


class JavaRandom:
    """Subconjunto fiel de ``java.util.Random`` (LCG de 48 bits)."""

    __slots__ = ("_seed", "_have_next_gaussian", "_next_gaussian")

    def __init__(self, seed: Optional[int] = None) -> None:
        if seed is None:
            seed = (int.from_bytes(os.urandom(8), "little", signed=True) ^ time.time_ns()) & ((1 << 64) - 1)
        self._seed = 0
        self._have_next_gaussian = False
        self._next_gaussian = 0.0
        self.setSeed(seed)

    def setSeed(self, seed: int) -> None:  # noqa: N802 (nome Java)
        self._seed = (seed ^ _MULTIPLIER) & _MASK48
        self._have_next_gaussian = False

    def _next(self, bits: int) -> int:
        self._seed = (self._seed * _MULTIPLIER + _ADDEND) & _MASK48
        return self._seed >> (48 - bits)

    def nextInt(self, bound: Optional[int] = None) -> int:  # noqa: N802
        if bound is None:
            value = self._next(32)
            return value - (1 << 32) if value >= (1 << 31) else value
        if bound <= 0:
            raise ValueError("bound must be positive")
        if bound & (bound - 1) == 0:  # potência de dois
            return (bound * self._next(31)) >> 31
        while True:
            bits = self._next(31)
            value = bits % bound
            # Rejeita o valor para evitar viés (mesma condição do Java).
            if bits - value + (bound - 1) < (1 << 31):
                return value

    def nextLong(self) -> int:  # noqa: N802
        # Em Java, ``next(32)`` retorna um int com sinal; a soma é feita em
        # aritmética de 64 bits com extensão de sinal dos dois termos.
        high = self._next(32)
        if high >= (1 << 31):
            high -= 1 << 32
        low = self._next(32)
        if low >= (1 << 31):
            low -= 1 << 32
        return (high << 32) + low

    def nextBoolean(self) -> bool:  # noqa: N802
        return self._next(1) != 0

    def nextDouble(self) -> float:  # noqa: N802
        return ((self._next(26) << 27) + self._next(27)) * _DOUBLE_UNIT

    def nextGaussian(self) -> float:  # noqa: N802
        if self._have_next_gaussian:
            self._have_next_gaussian = False
            return self._next_gaussian

        while True:
            v1 = 2.0 * self.nextDouble() - 1.0
            v2 = 2.0 * self.nextDouble() - 1.0
            s = v1 * v1 + v2 * v2
            if s < 1.0 and s != 0.0:
                break

        multiplier = (-2.0 * math.log(s) / s) ** 0.5
        self._next_gaussian = v2 * multiplier
        self._have_next_gaussian = True
        return v1 * multiplier

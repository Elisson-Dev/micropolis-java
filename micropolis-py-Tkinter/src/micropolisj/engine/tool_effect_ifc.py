"""Contrato transacional usado por todas as ferramentas de construção."""

from __future__ import annotations

from abc import ABC, abstractmethod

from micropolisj.engine.sound import Sound
from micropolisj.engine.tool_result import ToolResult


class ToolEffectIfc(ABC):
    """Interface de leitura/escrita relativa a uma origem implícita.

    As operações de escrita são acumuladas em um buffer (``ToolPreview``) e só
    chegam ao mapa real quando a transação é confirmada.
    """

    @abstractmethod
    def getTile(self, dx: int, dy: int) -> int:  # noqa: N802
        """Retorna o tile na posição relativa ``(dx, dy)``."""

    @abstractmethod
    def makeSound(self, dx: int, dy: int, sound: Sound) -> None:  # noqa: N802
        """Agenda um efeito sonoro relativo à origem."""

    @abstractmethod
    def setTile(self, dx: int, dy: int, tileValue: int) -> None:  # noqa: N802
        """Registra um novo tile na posição relativa."""

    @abstractmethod
    def spend(self, amount: int) -> None:
        """Acumula um valor a ser debitado no commit."""

    @abstractmethod
    def toolResult(self, tr: ToolResult) -> None:  # noqa: N802
        """Registra um resultado explícito para a operação."""

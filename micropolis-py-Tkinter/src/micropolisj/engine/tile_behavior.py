"""Comportamento de simulação de um único tile (Template Method + Strategy)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class TileBehavior(ABC):
    """Classe base abstrata para a simulação de um tile por ciclo do motor.

    ``processTile`` fixa o esqueleto de execução e delega a regra específica
    para ``apply``, implementado pelas subclasses.
    """

    def __init__(self, city: "Micropolis") -> None:
        self.city = city
        self.PRNG = city.PRNG
        self.xpos: int = 0
        self.ypos: int = 0
        self.tile: int = 0

    def processTile(self, xpos: int, ypos: int) -> None:  # noqa: N802 (nome Java)
        """Prepara o contexto do tile e executa a regra concreta."""
        self.xpos = xpos
        self.ypos = ypos
        self.tile = self.city.getTile(xpos, ypos)
        self.apply()

    @abstractmethod
    def apply(self) -> None:
        """Executa a lógica de ativação do tile atual."""
        raise NotImplementedError

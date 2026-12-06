"""Interface Observer de alterações do mapa e dos sprites."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from micropolisj.engine.map_state import MapState
    from micropolisj.engine.sprite import Sprite


class MapListener(ABC):
    @abstractmethod
    def mapOverlayDataChanged(self, overlayDataType: "MapState") -> None:  # noqa: N802
        ...

    @abstractmethod
    def spriteMoved(self, sprite: "Sprite") -> None:  # noqa: N802
        ...

    @abstractmethod
    def tileChanged(self, xpos: int, ypos: int) -> None:  # noqa: N802
        ...

    @abstractmethod
    def wholeMapChanged(self) -> None:  # noqa: N802
        ...

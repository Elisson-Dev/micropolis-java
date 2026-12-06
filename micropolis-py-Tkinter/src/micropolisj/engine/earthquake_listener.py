"""Interface Observer de início de terremoto."""

from __future__ import annotations

from abc import ABC, abstractmethod


class EarthquakeListener(ABC):
    @abstractmethod
    def earthquakeStarted(self) -> None:  # noqa: N802
        ...

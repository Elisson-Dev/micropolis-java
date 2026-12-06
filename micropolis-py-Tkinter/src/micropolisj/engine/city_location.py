"""Par de coordenadas ``(x, y)`` de um tile do mapa."""

from __future__ import annotations


class CityLocation:
    def __init__(self, x: int = 0, y: int = 0) -> None:
        self.x = x
        self.y = y

    def __hash__(self) -> int:
        return self.x * 33 + self.y

    def __eq__(self, obj: object) -> bool:
        if isinstance(obj, CityLocation):
            return self.x == obj.x and self.y == obj.y
        return NotImplemented

    def __repr__(self) -> str:
        return f"({self.x},{self.y})"

    __str__ = __repr__

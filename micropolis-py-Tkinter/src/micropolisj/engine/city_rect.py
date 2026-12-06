"""Retângulo de área no mapa, sem dependência de AWT."""

from __future__ import annotations


class CityRect:
    def __init__(self, x: int = 0, y: int = 0, width: int = 0, height: int = 0) -> None:
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    def __eq__(self, obj: object) -> bool:
        if isinstance(obj, CityRect):
            return (
                self.x == obj.x
                and self.y == obj.y
                and self.width == obj.width
                and self.height == obj.height
            )
        return NotImplemented

    def __repr__(self) -> str:
        return f"[{self.x},{self.y},{self.width}x{self.height}]"

    __str__ = __repr__

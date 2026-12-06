"""Dimensões ``(width, height)`` no mapa, sem dependência de AWT."""

from __future__ import annotations


class CityDimension:
    def __init__(self, width: int = 0, height: int = 0) -> None:
        self.width = width
        self.height = height

    def __hash__(self) -> int:
        return self.width * 33 + self.height

    def __eq__(self, obj: object) -> bool:
        if isinstance(obj, CityDimension):
            return self.width == obj.width and self.height == obj.height
        return NotImplemented

    def __repr__(self) -> str:
        return f"{self.width}x{self.height}"

    __str__ = __repr__

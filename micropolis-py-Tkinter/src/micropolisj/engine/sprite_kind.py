"""Tipos de sprites móveis e seus spritesheets."""

from __future__ import annotations

from enum import Enum


class SpriteKind(Enum):
    TRA = (1, 5)
    COP = (2, 8)
    AIR = (3, 11)
    SHI = (4, 8)
    GOD = (5, 16)
    TOR = (6, 3)
    EXP = (7, 6)
    BUS = (8, 4)

    def __init__(self, object_id: int, num_frames: int) -> None:
        self.objectId = object_id
        self.numFrames = num_frames

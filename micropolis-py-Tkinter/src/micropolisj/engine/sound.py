"""Efeitos sonoros e mapeamento para os arquivos ``.wav``."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Optional

from micropolisj.resources import sounds_dir


class Sound(Enum):
    EXPLOSION_LOW = "explosion-low"
    EXPLOSION_HIGH = "explosion-high"
    EXPLOSION_BOTH = "explosion-low"
    UHUH = "bop"
    SORRY = "bop"
    BUILD = "layzone"
    BULLDOZE = None
    HONKHONK_LOW = "honkhonk-low"
    HONKHONK_MED = "honkhonk-med"
    HONKHONK_HIGH = "honkhonk-high"
    HONKHONK_HI = "honkhonk-hi"
    SIREN = "siren"
    HEAVYTRAFFIC = "heavytraffic"
    MONSTER = "zombie-roar-5"

    def __init__(self, wav_name: Optional[str]) -> None:
        self.wavName = wav_name

    def getAudioFile(self) -> Optional[Path]:  # noqa: N802
        if self.wavName is None:
            return None
        return sounds_dir() / f"{self.wavName}.wav"

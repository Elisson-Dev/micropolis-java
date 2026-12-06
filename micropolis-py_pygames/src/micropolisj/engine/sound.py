# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Enumeração dos efeitos sonoros emitidos pelo motor de simulação."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Optional

from .properties_io import get_project_root


class Sound(Enum):
    """
    Efeitos sonoros produzidos pelos eventos da cidade.

    Mantém o desacoplamento entre lógica e apresentação: o motor apenas notifica
    valores desta enumeração, enquanto a camada Pygame (``MainWindow``) carrega
    em cache e reproduz o arquivo ``.wav`` via ``pygame.mixer.Sound``.
    """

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
        self.wav_name: Optional[str] = wav_name

    def get_audio_file(self) -> Optional[Path]:
        """Localiza o arquivo ``.wav`` em ``resources/sounds/`` ou retorna ``None``."""
        if not self.wav_name:
            return None
        path = get_project_root() / "resources" / "sounds" / f"{self.wav_name}.wav"
        return path if path.is_file() else None

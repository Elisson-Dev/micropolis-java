"""Localização de recursos do projeto.

O projeto Java carregava recursos pelo *classpath* (``/tiles.rc``,
``/sounds/*.wav``, ``/*.properties``).  Nesta conversão os arquivos originais
foram preservados nas pastas ``graphics``, ``resources`` e ``strings`` na raiz
de ``micropolis-py``.  Este módulo centraliza a busca por esses arquivos.
"""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    """Retorna a raiz de ``micropolis-py`` (ou o diretório do executável)."""
    here = Path(__file__).resolve()
    # src/micropolisj/resources.py -> src/micropolisj -> src -> micropolis-py
    root = here.parents[2]
    if (root / "graphics").is_dir() or (root / "resources").is_dir():
        return root
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def asset_path(*parts: str) -> Path:
    """Resolve um recurso tentando as pastas usuais do projeto.

    >>> asset_path("sounds", "bop.wav")
    PosixPath('.../resources/sounds/bop.wav')
    """
    rel = Path(*parts)
    root = project_root()
    candidates = [
        root / rel,
        root / "resources" / rel,
        root / "graphics" / rel,
        root / "strings" / rel,
        root / "src" / "micropolisj" / rel,
    ]
    for path in candidates:
        if path.exists():
            return path
    # Retorna o candidato mais provável para que o erro do chamador cite um
    # caminho útil.
    return root / rel


def resource_path(name: str) -> Path:
    """Resolve um recurso pelo nome, como no classpath Java."""
    name = name.lstrip("/")
    return asset_path(name)


def sounds_dir() -> Path:
    path = project_root() / "resources" / "sounds"
    return path if path.is_dir() else asset_path("sounds")


def strings_dir() -> Path:
    path = project_root() / "strings"
    return path if path.is_dir() else asset_path()


def graphics_dir() -> Path:
    path = project_root() / "graphics"
    return path if path.is_dir() else asset_path()

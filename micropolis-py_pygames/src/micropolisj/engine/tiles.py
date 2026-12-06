# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Repositório global responsável por carregar, indexar e vincular todas as
especificações de tiles (``TileSpec``) a partir de ``graphics/tiles.rc``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from .properties_io import get_project_root, load_properties
from .tile_spec import TileSpec


class Tiles:
    """
    Repositório global de especificações de tiles carregadas em duas passadas
    (padrão *two-pass loading*) a partir de ``graphics/tiles.rc``.

    1. **Primeira passada (parsing):** interpreta cada entrada via
       ``TileSpec.parse`` e popula a tabela por ID (``_tiles``) e por nome
       (``_tiles_by_name``).
    2. **Segunda passada (resolução e vinculação):** resolve referências
       cruzadas (``becomes``, ``onpower``, ``onshutdown``, ``building-part``,
       ``building``) e vincula os tiles periféricos de cada prédio ao seu
       tile central (``owner``).
    """

    _tiles: List[TileSpec] = []
    _tiles_by_name: Dict[str, TileSpec] = {}
    _anim_next_table: Dict[int, int] = {}
    _initialized: bool = False

    @classmethod
    def _ensure_loaded(cls) -> None:
        if not cls._initialized:
            cls.read_tiles()
            cls._initialized = True

    @classmethod
    def _find_tiles_rc(cls) -> Path:
        root = get_project_root()
        candidates = [
            root / "graphics" / "tiles.rc",
            root / "build" / "tiles.rc",
            root / "resources" / "tiles.rc",
        ]
        for path in candidates:
            if path.is_file():
                return path
        raise FileNotFoundError(
            f"Arquivo tiles.rc não encontrado nos caminhos esperados: {candidates}"
        )

    @classmethod
    def read_tiles(cls, recipe_path: Optional[Path] = None) -> None:
        """Executa a carga completa de ``tiles.rc`` em duas passadas."""
        path = recipe_path if recipe_path is not None else cls._find_tiles_rc()
        tiles_rc = load_properties(path, encoding="utf-8")

        tile_names = TileSpec.generate_tile_names(tiles_rc)
        tiles: List[TileSpec] = []
        tiles_by_name: Dict[str, TileSpec] = {}

        # 1ª passada: analisa cada entrada e registra na lista e no dicionário
        for i, tile_name in enumerate(tile_names):
            raw_spec = tiles_rc.get(tile_name)
            if raw_spec is None:
                break
            ts = TileSpec.parse(i, tile_name, raw_spec, tiles_rc)
            tiles_by_name[tile_name] = ts
            tiles.append(ts)

        # 2ª passada: resolve referências cruzadas e vincula membros de prédios ao owner
        for ts in tiles:
            ts.resolve_references(tiles_by_name)
            bi = ts.get_building_info()
            if bi is not None:
                for j, tid in enumerate(bi.members):
                    offx = (-1 if bi.width >= 3 else 0) + (j % bi.width)
                    offy = (-1 if bi.height >= 3 else 0) + (j // bi.width)
                    if tiles[tid].owner is None and (offx != 0 or offy != 0):
                        tiles[tid].owner = ts
                        tiles[tid].owner_offset_x = offx
                        tiles[tid].owner_offset_y = offy

        cls._tiles = tiles
        cls._tiles_by_name = tiles_by_name
        cls._anim_next_table = {
            ts.tile_number: ts.anim_next.tile_number
            for ts in tiles
            if ts.anim_next is not None
        }
        cls._initialized = True

    @classmethod
    def get_anim_next_table(cls) -> Dict[int, int]:
        """Retorna tabela compacta ``{tile_id: next_tile_id}`` para animação rápida de tiles."""
        cls._ensure_loaded()
        return cls._anim_next_table

    @classmethod
    def load(cls, tile_name: str) -> Optional[TileSpec]:
        """Obtém uma especificação de tile pelo nome (chave em ``tiles.rc``)."""
        cls._ensure_loaded()
        return cls._tiles_by_name.get(tile_name)

    @classmethod
    def get(cls, tile_number: int) -> Optional[TileSpec]:
        """Acessa a especificação de um tile pelo seu ID numérico (já mascarado com ``LOMASK``)."""
        cls._ensure_loaded()
        if 0 <= tile_number < len(cls._tiles):
            return cls._tiles[tile_number]
        return None

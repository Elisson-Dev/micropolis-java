# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Gerenciador e cache (padrão *Flyweight / Multiton*) de texturas Pygame de tiles
e sprites animados em cada nível de zoom (8x8, 16x16, 32x32).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import pygame

from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import LOMASK

from .resources import get_resource_path, get_tilesheet_path


class TileImages:
    """
    Mantém em memória as superfícies Pygame pré-recortadas de todos os tiles e
    quadros de sprites para uma dimensão específica de tile (8, 16 ou 32 px).

    Aplica o padrão **Flyweight / Cache**: ``TileImages.get_instance(size)``
    retorna sempre a mesma instância compartilhada para cada ``size``, evitando
    recarga e duplicação de texturas entre o mapa principal e a miniatura do
    ``NotificationPane``.
    """

    _saved_instances: Dict[int, TileImages] = {}

    def __init__(self, size: int) -> None:
        self.tile_width: int = size
        self.tile_height: int = size
        self.images: List[pygame.Surface] = self._load_tile_images(size)
        self.sprite_images: Dict[SpriteKind, Dict[int, pygame.Surface]] = {}
        self._load_sprite_images()

    @classmethod
    def get_instance(cls, size: int) -> TileImages:
        """Retorna a instância Flyweight em cache para ``size`` pixels por tile."""
        if size not in cls._saved_instances:
            cls._saved_instances[size] = cls(size)
        return cls._saved_instances[size]

    @classmethod
    def clear_cache(cls) -> None:
        """Limpa o cache de superfícies (útil em testes ou reinicialização do vídeo)."""
        cls._saved_instances.clear()

    def get_tile_image(self, cell: int) -> pygame.Surface:
        """Retorna a ``pygame.Surface`` do tile mascarado com ``LOMASK``."""
        tile = (cell & LOMASK) % len(self.images)
        return self.images[tile]

    def _load_tile_images(self, src_size: int) -> List[pygame.Surface]:
        """Carrega a tira vertical ``tiles.png`` e fatia cada tile em uma Surface dedicada."""
        sheet_path = get_tilesheet_path(src_size)
        if not sheet_path.is_file():
            # Fallback: gera os spritesheets sob demanda se ainda não existirem em build/
            from micropolisj.build_tool.make_tiles import MakeTiles
            from micropolisj.engine.properties_io import get_project_root

            root = get_project_root()
            maker = MakeTiles(tile_size=src_size, source_dir=root / "graphics")
            maker.generate_from_recipe(root / "graphics" / "tiles.rc", sheet_path.parent)

        ref = pygame.image.load(str(sheet_path))
        has_display = pygame.display.get_surface() is not None
        if has_display:
            ref = ref.convert()

        count = ref.get_height() // src_size
        tiles: List[pygame.Surface] = []
        for i in range(count):
            surf = pygame.Surface((self.tile_width, self.tile_height))
            surf.blit(ref, (0, 0), pygame.Rect(0, i * src_size, src_size, src_size))
            if has_display:
                surf = surf.convert()
            tiles.append(surf)
        return tiles

    def get_sprite_image(self, kind: SpriteKind, frame_number: int) -> Optional[pygame.Surface]:
        """Retorna a ``pygame.Surface`` de um quadro (base-0) do sprite ``kind``."""
        return self.sprite_images.get(kind, {}).get(frame_number)

    def _load_sprite_images(self) -> None:
        """Pré-carrega todos os quadros de cada ``SpriteKind`` na escala atual."""
        for kind in SpriteKind:
            imgs: Dict[int, pygame.Surface] = {}
            for i in range(kind.num_frames):
                img = self._load_sprite_image(kind, i)
                if img is not None:
                    imgs[i] = img
            self.sprite_images[kind] = imgs

    def _load_sprite_image(self, kind: SpriteKind, frame_no: int) -> Optional[pygame.Surface]:
        base = f"obj{kind.object_id}-{frame_no}"
        has_display = pygame.display.get_surface() is not None

        # Prioridade 1: versão específica para o tamanho de tile atual
        sized_path = get_resource_path(f"{base}_{self.tile_width}x{self.tile_height}.png")
        if sized_path.is_file():
            img = pygame.image.load(str(sized_path))
            return img.convert_alpha() if has_display else img

        # Prioridade 2: versão padrão 16x16 redimensionada proporcionalmente
        std_path = get_resource_path(f"{base}.png")
        if not std_path.is_file():
            return None

        img = pygame.image.load(str(std_path))
        if has_display:
            img = img.convert_alpha()

        if self.tile_width == 16 and self.tile_height == 16:
            return img

        dest_w = max(1, img.get_width() * self.tile_width // 16)
        dest_h = max(1, img.get_height() * self.tile_height // 16)
        return pygame.transform.smoothscale(img, (dest_w, dest_h))

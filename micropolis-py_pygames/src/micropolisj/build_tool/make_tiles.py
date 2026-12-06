# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ferramenta de build responsável por compor os *spritesheets* verticais de tiles
(``tiles.png``) e seus respectivos arquivos de índice (``tiles.idx``) a partir
da receita declarativa ``graphics/tiles.rc``.

Suporta geração nas resoluções usadas pelo jogo em Pygame:
- **3x3** (``build/sm``): miniaturas do minimapa;
- **8x8** (``build/8x8``): zoom afastado;
- **16x16** (``build/16x16``): resolução padrão de referência (``STD_SIZE``);
- **32x32** (``build/32x32``): zoom aproximado.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from PIL import Image

from micropolisj.engine.properties_io import load_properties
from micropolisj.engine.tile_spec import TileSpec


@dataclass
class SourceImage:
    """Encapsula uma imagem de origem carregada via Pillow e seu tamanho base de tile."""

    image: Image.Image
    basis_size: int


@dataclass
class FrameSpec:
    """Camada gráfica de um tile organizada como lista encadeada (fundo → topo)."""

    background: Optional[FrameSpec] = None
    image: Optional[SourceImage] = None
    offset_x: int = 0
    offset_y: int = 0


class MakeTiles:
    """
    Compõe os *spritesheets* de tiles ``tiles.png`` e índices ``tiles.idx`` a
    partir de ``graphics/tiles.rc`` usando Pillow (``PIL.Image``), funcionando
    de forma totalmente headless.
    """

    STD_SIZE: int = 16

    def __init__(
        self,
        tile_size: int = STD_SIZE,
        skip_tiles: int = 0,
        count_tiles: int = -1,
        source_dir: Optional[Path] = None,
    ) -> None:
        self.tile_size: int = tile_size
        self.skip_tiles: int = skip_tiles
        self.count_tiles: int = count_tiles
        self.source_dir: Path = source_dir if source_dir is not None else Path.cwd()
        self.staging_dir: Path = self.source_dir / "generated"
        self.loaded_images: Dict[str, SourceImage] = {}

    def generate_from_recipe(self, recipe_file: Path, output_dir: Path) -> None:
        """
        Lê ``tiles.rc``, compõe a tira vertical ``tiles.png`` na resolução
        ``self.tile_size`` e grava o índice textual ``tiles.idx`` em ``output_dir``.
        """
        recipe = load_properties(recipe_file, encoding="utf-8")
        tile_names = TileSpec.generate_tile_names(recipe)
        ntiles = len(tile_names) if self.count_tiles == -1 else self.count_tiles

        # Cria o spritesheet como uma única coluna vertical (tile_size x tile_size*ntiles)
        buf = Image.new("RGBA", (self.tile_size, self.tile_size * ntiles), (0, 0, 0, 255))

        for i in range(ntiles):
            tile_number = self.skip_tiles + i
            if not (0 <= tile_number < len(tile_names)):
                continue

            tile_name = tile_names[tile_number]
            raw_spec = recipe.get(tile_name)
            assert raw_spec is not None

            tile_spec = TileSpec.parse(tile_number, tile_name, raw_spec, recipe)
            ref = self.parse_frame_spec(tile_spec)
            if ref is None:
                continue

            self.draw_to(ref, buf, 0, self.tile_size * i)

        output_dir.mkdir(parents=True, exist_ok=True)

        # Converte para RGB opaco (compatível com o formato clássico sem canal alfa)
        output_file = output_dir / "tiles.png"
        print(f"Generating tiles array: {output_file}")
        buf.convert("RGB").save(output_file, format="PNG")

        index_file = output_dir / "tiles.idx"
        print(f"Generating tiles index: {index_file}")
        self.write_index_file(tile_names, index_file)

    @staticmethod
    def write_index_file(tile_names: list[str], index_file: Path) -> None:
        """Grava ``tiles.idx`` associando cada nome de tile ao seu índice vertical."""
        with index_file.open("w", encoding="utf-8") as out:
            for i, name in enumerate(tile_names):
                out.write(f"{name} {i}\n")

    def draw_to(self, ref: FrameSpec, dest_img: Image.Image, dest_x: int, dest_y: int) -> None:
        """
        Desenha recursivamente a pilha de camadas ``FrameSpec`` (da camada base
        até o topo) na posição ``(dest_x, dest_y)`` do spritesheet de saída.
        """
        if ref.background is not None:
            self.draw_to(ref.background, dest_img, dest_x, dest_y)

        assert ref.image is not None
        source_img = ref.image
        basis = source_img.basis_size

        sx0 = ref.offset_x * basis // self.STD_SIZE
        sy0 = ref.offset_y * basis // self.STD_SIZE
        sx1 = (ref.offset_x + self.STD_SIZE) * basis // self.STD_SIZE
        sy1 = (ref.offset_y + self.STD_SIZE) * basis // self.STD_SIZE

        crop = source_img.image.crop((sx0, sy0, sx1, sy1))
        if crop.size != (self.tile_size, self.tile_size):
            # Usa NEAREST ao ampliar pixel art (32x32) e BILINEAR ao reduzir (8x8 / 3x3)
            resample = (
                Image.Resampling.NEAREST
                if self.tile_size > basis
                else Image.Resampling.BILINEAR
            )
            crop = crop.resize((self.tile_size, self.tile_size), resample=resample)

        dest_img.alpha_composite(crop, dest=(dest_x, dest_y))

    def parse_frame_spec(self, spec: TileSpec) -> Optional[FrameSpec]:
        """Converte a lista de camadas de imagem de ``spec`` em pilha ``FrameSpec``."""
        result: Optional[FrameSpec] = None
        for layer_str in spec.get_images():
            parts = layer_str.split("@", 1)
            img = self.load_image(parts[0])
            off_x = 0
            off_y = 0
            if len(parts) >= 2:
                coords = parts[1].split(",")
                if len(coords) >= 1 and coords[0]:
                    off_x = int(coords[0])
                if len(coords) >= 2 and coords[1]:
                    off_y = int(coords[1])
            result = FrameSpec(background=result, image=img, offset_x=off_x, offset_y=off_y)
        return result

    @staticmethod
    def find_inkscape() -> Path:
        """Localiza o executável do Inkscape para rasterização opcional de SVGs."""
        found = shutil.which("inkscape")
        if found:
            return Path(found)
        for candidate in (
            Path("/usr/bin/inkscape"),
            Path(r"C:\Program Files\Inkscape\inkscape.exe"),
            Path(r"C:\Program Files (x86)\Inkscape\inkscape.exe"),
        ):
            if candidate.exists():
                return candidate
        raise RuntimeError("INKSCAPE não instalado (ou não encontrado no PATH)")

    def render_svg(self, file_name: str, svg_file: Path) -> Path:
        """Rasteriza um arquivo SVG via Inkscape com cache em ``generated/``."""
        png_file = self.staging_dir / f"{file_name}_{self.tile_size}x{self.tile_size}.png"
        if png_file.exists() and png_file.stat().st_mtime > svg_file.stat().st_mtime:
            return png_file

        inkscape_bin = self.find_inkscape()
        print(f"Generating raster image: {png_file}")
        png_file.parent.mkdir(parents=True, exist_ok=True)
        if png_file.exists():
            png_file.unlink()

        dpi = self.tile_size * 90.0 / self.STD_SIZE
        cmd = [
            str(inkscape_bin),
            f"--export-dpi={dpi}",
            f"--export-filename={png_file}",
            str(svg_file),
        ]
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Inkscape retornou código de saída {res.returncode}")
        if not png_file.exists():
            raise FileNotFoundError(f"Arquivo rasterizado não encontrado: {png_file}")
        return png_file

    def load_image(self, file_name: str) -> SourceImage:
        """Retorna a ``SourceImage`` do cache ou carrega do disco sob demanda."""
        if file_name not in self.loaded_images:
            self.loaded_images[file_name] = self._load_image_real(file_name)
        return self.loaded_images[file_name]

    def _open_rgba(self, path: Path) -> Image.Image:
        with Image.open(path) as img:
            return img.convert("RGBA")

    def _load_image_real(self, file_name: str) -> SourceImage:
        """
        Localiza a melhor variante gráfica para ``file_name`` na resolução alvo:
        1. ``<nome>_LxL.svg``
        2. ``<nome>.svg``
        3. ``<nome>_LxL.png``
        4. ``<nome>.png`` (escala padrão 16x16)
        """
        png_file: Optional[Path] = None
        sized_suffix = f"_{self.tile_size}x{self.tile_size}"

        svg_sized = self.source_dir / f"{file_name}{sized_suffix}.svg"
        svg_generic = self.source_dir / f"{file_name}.svg"
        if svg_sized.is_file():
            png_file = self.render_svg(file_name, svg_sized)
        elif svg_generic.is_file():
            png_file = self.render_svg(file_name, svg_generic)

        if png_file is not None and png_file.is_file():
            return SourceImage(self._open_rgba(png_file), self.tile_size)

        png_sized = self.source_dir / f"{file_name}{sized_suffix}.png"
        if png_sized.is_file():
            return SourceImage(self._open_rgba(png_sized), self.tile_size)

        png_generic = self.source_dir / f"{file_name}.png"
        if png_generic.is_file():
            return SourceImage(self._open_rgba(png_generic), self.STD_SIZE)

        raise FileNotFoundError(
            f"Arquivo gráfico não encontrado em {self.source_dir}: {file_name}.{{svg,png}}"
        )


def main(argv: Optional[list[str]] = None) -> int:
    """Ponto de entrada CLI da ferramenta ``MakeTiles``."""
    parser = argparse.ArgumentParser(
        description="Gera spritesheets tiles.png e tiles.idx a partir de tiles.rc"
    )
    parser.add_argument("recipe_file", type=Path, help="Caminho para graphics/tiles.rc")
    parser.add_argument("output_dir", type=Path, help="Diretório de saída dos spritesheets")
    parser.add_argument(
        "--tile-size",
        type=int,
        default=int(os.environ.get("TILE_SIZE", MakeTiles.STD_SIZE)),
        help="Tamanho em pixels de cada tile (ex.: 3, 8, 16, 32)",
    )
    parser.add_argument(
        "--skip-tiles",
        type=int,
        default=int(os.environ.get("SKIP_TILES", 0)),
        help="Quantidade inicial de tiles a ignorar",
    )
    parser.add_argument(
        "--tile-count",
        type=int,
        default=int(os.environ.get("TILE_COUNT", -1)),
        help="Quantidade máxima de tiles a gerar (-1 = todos)",
    )
    args = parser.parse_args(argv)

    maker = MakeTiles(
        tile_size=args.tile_size,
        skip_tiles=args.skip_tiles,
        count_tiles=args.tile_count,
        source_dir=args.recipe_file.resolve().parent,
    )
    maker.generate_from_recipe(args.recipe_file.resolve(), args.output_dir.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())

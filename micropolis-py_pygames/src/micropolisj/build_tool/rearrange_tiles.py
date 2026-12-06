# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Utilitário auxiliar de manutenção gráfica para reorganizar um spritesheet de
tiles 16x16 em uma grade bidimensional compacta com 16 colunas.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from PIL import Image


class RearrangeTiles:
    """
    Reorganiza folhas de tiles 16x16 (como a tira vertical gerada por
    ``MakeTiles``) em uma grade de ``DEST_COLUMNS`` colunas para facilitar a
    visualização e edição manual em editores gráficos.
    """

    DEST_COLUMNS: int = 16
    TILE_SIZE: int = 16

    @classmethod
    def rearrange(cls, input_file: Path, output_file: Path) -> None:
        """Lê ``input_file``, remapeia cada bloco 16x16 e grava o PNG em ``output_file``."""
        with Image.open(input_file) as src:
            src_img = src.convert("RGB")

        src_cols = src_img.width // cls.TILE_SIZE
        src_rows = src_img.height // cls.TILE_SIZE
        ntiles = src_rows * src_cols

        dest_cols = cls.DEST_COLUMNS
        dest_rows = (ntiles + dest_cols - 1) // dest_cols
        buf = Image.new(
            "RGB", (cls.TILE_SIZE * dest_cols, cls.TILE_SIZE * dest_rows), (0, 0, 0)
        )

        for i in range(ntiles):
            src_row = i // src_cols
            src_col = i % src_cols
            dest_row = i // dest_cols
            dest_col = i % dest_cols

            crop = src_img.crop(
                (
                    src_col * cls.TILE_SIZE,
                    src_row * cls.TILE_SIZE,
                    (src_col + 1) * cls.TILE_SIZE,
                    (src_row + 1) * cls.TILE_SIZE,
                )
            )
            buf.paste(crop, (dest_col * cls.TILE_SIZE, dest_row * cls.TILE_SIZE))

        output_file.parent.mkdir(parents=True, exist_ok=True)
        buf.save(output_file, format="PNG")


def main(argv: Optional[list[str]] = None) -> int:
    """Ponto de entrada CLI do utilitário ``RearrangeTiles``."""
    parser = argparse.ArgumentParser(
        description="Reorganiza um spritesheet 16x16 em grade de 16 colunas"
    )
    parser.add_argument("input_file", type=Path, help="Imagem PNG de entrada")
    parser.add_argument("output_file", type=Path, help="Imagem PNG de saída")
    args = parser.parse_args(argv)
    RearrangeTiles.rearrange(args.input_file, args.output_file)
    return 0


if __name__ == "__main__":
    sys.exit(main())

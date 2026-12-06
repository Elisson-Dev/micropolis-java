"""Reorganização de spritesheets 16x16 (equivalente a ``RearrangeTiles``).

Lê uma imagem composta por tiles de 16x16 pixels e remapeia os tiles em
sequência para uma grade com :attr:`RearrangeTiles.DEST_COLUMNS` colunas.

Uso::

    python -m micropolisj.build_tool.rearrange_tiles entrada.png saida.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:  # Pillow é opcional; só é exigido ao executar a ferramenta.
    from PIL import Image
except ImportError:  # pragma: no cover - depende do ambiente
    Image = None  # type: ignore[assignment]


class RearrangeTiles:
    """Rearranja um spritesheet de tiles 16x16 em uma grade de 16 colunas."""

    DEST_COLUMNS = 16
    TILE_SIZE = 16

    @classmethod
    def main(cls, argv: list[str] | None = None) -> None:
        if argv is None:
            argv = sys.argv[1:]

        parser = argparse.ArgumentParser(
            description="Rearrange a 16x16 tile spritesheet into a 16-column grid",
        )
        parser.add_argument("input_file", help="source spritesheet image")
        parser.add_argument("output_file", help="destination PNG file")
        args = parser.parse_args(argv)

        cls.rearrange(Path(args.input_file), Path(args.output_file))

    @classmethod
    def rearrange(cls, inputFile: Path, outputFile: Path) -> None:  # noqa: N802, N803
        if Image is None:
            raise RuntimeError("Pillow is required to rearrange tiles (pip install Pillow)")

        with Image.open(inputFile) as src_image:
            src = src_image.convert("RGBA")

        tile_size = cls.TILE_SIZE
        src_cols = src.width // tile_size
        src_rows = src.height // tile_size
        ntiles = src_rows * src_cols
        if src_cols <= 0 or ntiles <= 0:
            raise ValueError(f"Image is too small: {inputFile}")

        dest_cols = cls.DEST_COLUMNS
        dest_rows = (ntiles + dest_cols - 1) // dest_cols

        buf = Image.new(
            "RGB",
            (tile_size * dest_cols, tile_size * dest_rows),
            (0, 0, 0),
        )

        for i in range(ntiles):
            src_row = i // src_cols
            src_col = i % src_cols
            dest_row = i // dest_cols
            dest_col = i % dest_cols

            box = (
                src_col * tile_size,
                src_row * tile_size,
                (src_col + 1) * tile_size,
                (src_row + 1) * tile_size,
            )
            tile = src.crop(box)
            buf.paste(
                tile,
                (dest_col * tile_size, dest_row * tile_size),
                tile,
            )

        outputFile.parent.mkdir(parents=True, exist_ok=True)
        buf.save(outputFile, "PNG")


def main(argv: list[str] | None = None) -> None:
    """Ponto de entrada do utilitário de reorganização."""
    RearrangeTiles.main(argv)


if __name__ == "__main__":
    main()

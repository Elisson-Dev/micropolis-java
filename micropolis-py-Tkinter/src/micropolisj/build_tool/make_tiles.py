"""Composição dos spritesheets de tiles (equivalente a ``MakeTiles``).

Lê a receita ``graphics/tiles.rc`` e empilha os tiles verticalmente em
``tiles.png``, gravando também o índice ``tiles.idx``.  As resoluções
suportadas são 3x3, 8x8, 16x16 e 32x32, selecionadas por ``--tile-size``
(no Java: ``-Dtile_size=...``).

Uso::

    python -m micropolisj.build_tool.make_tiles graphics/tiles.rc build/16x16
    python -m micropolisj.build_tool.make_tiles --tile-size 8 graphics/tiles.rc build/8x8

As imagens de origem podem ser PNG ou SVG; SVG exige o Inkscape instalado.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:  # Pillow é opcional; só é exigido ao executar a ferramenta.
    from PIL import Image
except ImportError:  # pragma: no cover - depende do ambiente
    Image = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Leitura de arquivos .properties (receita tiles.rc)
# ---------------------------------------------------------------------------

def _unescape(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= n:
            break
        esc = text[i]
        if esc == "t":
            out.append("\t")
            i += 1
        elif esc == "n":
            out.append("\n")
            i += 1
        elif esc == "r":
            out.append("\r")
            i += 1
        elif esc == "f":
            out.append("\f")
            i += 1
        elif esc == "u":
            hexa = text[i + 1:i + 5]
            if len(hexa) != 4:
                raise ValueError("Invalid unicode escape in recipe")
            out.append(chr(int(hexa, 16)))
            i += 5
        else:
            out.append(esc)
            i += 1
    return "".join(out)


def _logical_lines(text: str):
    current: str | None = None
    for raw in text.split("\n"):
        if raw.endswith("\r"):
            raw = raw[:-1]
        line = raw.lstrip(" \t\f")
        if current is None:
            if not line or line[0] in "#!":
                continue
            current = line
        else:
            current += line

        backslashes = len(current) - len(current.rstrip("\\"))
        if backslashes % 2 == 1:
            current = current[:-1]
        else:
            yield current
            current = None

    if current is not None:
        yield current


def _split_key_value(line: str) -> tuple[str, str]:
    key: list[str] = []
    i = 0
    n = len(line)
    escaped = False
    while i < n:
        ch = line[i]
        if escaped:
            key.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\":
            key.append(ch)
            escaped = True
            i += 1
            continue
        if ch in "=:" or ch in " \t\f":
            break
        key.append(ch)
        i += 1

    while i < n and line[i] in " \t\f":
        i += 1
    if i < n and line[i] in "=:":
        i += 1
        while i < n and line[i] in " \t\f":
            i += 1

    return _unescape("".join(key)), _unescape(line[i:])


def loadProperties(path: Path) -> dict[str, str]:  # noqa: N802 - nome Java
    """Lê a receita em UTF-8 no formato ``java.util.Properties``."""
    text = path.read_text(encoding="utf-8")
    props: dict[str, str] = {}
    for line in _logical_lines(text):
        key, value = _split_key_value(line)
        props[key] = value
    return props


# ---------------------------------------------------------------------------
# Especificação de tile (versão mínima de TileSpec para a ferramenta)
# ---------------------------------------------------------------------------

class TileSpec:
    """Subconjunto de ``TileSpec`` necessário para compor as imagens."""

    class Scanner:
        """Analisador léxico de uma linha da receita ``tiles.rc``."""

        def __init__(self, text: str) -> None:
            self.str = text
            self.off = 0

        def _skipWhitespace(self) -> None:  # noqa: N802
            while self.off < len(self.str) and self.str[self.off].isspace():
                self.off += 1

        def peekChar(self) -> str:  # noqa: N802
            self._skipWhitespace()
            return self.str[self.off] if self.off < len(self.str) else ""

        def eatChar(self, ch: str) -> None:  # noqa: N802
            self._skipWhitespace()
            assert self.off < len(self.str) and self.str[self.off] == ch
            self.off += 1

        def readAttributeKey(self) -> str:  # noqa: N802
            self._skipWhitespace()
            start = self.off
            while self.off < len(self.str):
                ch = self.str[self.off]
                if ch == "-" or ch.isalnum():
                    self.off += 1
                else:
                    break
            return self.str[start:self.off]

        def readAttributeValue(self) -> str:  # noqa: N802
            return self._readString()

        def readImageSpec(self) -> str:  # noqa: N802
            return self._readString()

        def _readString(self) -> str:
            self._skipWhitespace()
            end_quote = ""
            if self.peekChar() == '"':
                self.off += 1
                end_quote = '"'

            start = self.off
            while self.off < len(self.str):
                ch = self.str[self.off]
                if end_quote and ch == end_quote:
                    end = self.off
                    self.off += 1
                    return self.str[start:end]
                if not end_quote and (ch.isspace() or ch in ")|"):
                    return self.str[start:self.off]
                self.off += 1
            return self.str[start:]

        def hasMore(self) -> bool:  # noqa: N802
            return self.peekChar() != ""

    def __init__(self, tileNumber: int, tileName: str) -> None:  # noqa: N803
        self.tileNumber = tileNumber
        self.name = tileName
        self.attributes: dict[str, str] = {}
        self.images: list[str] = []

    @classmethod
    def parse(
        cls,
        tileNumber: int,  # noqa: N803
        tileName: str,  # noqa: N803
        inStr: str,  # noqa: N803
        tilesRc: dict[str, str],  # noqa: N803
    ) -> "TileSpec":
        ts = cls(tileNumber, tileName)
        ts.load(inStr, tilesRc)
        return ts

    def getAttribute(self, key: str) -> str | None:  # noqa: N802
        return self.attributes.get(key)

    def getBooleanAttribute(self, key: str) -> bool:  # noqa: N802
        return self.attributes.get(key) == "true"

    def getImages(self) -> list[str]:  # noqa: N802
        return list(self.images)

    def load(self, inStr: str, tilesRc: dict[str, str]) -> None:  # noqa: N803
        scanner = TileSpec.Scanner(inStr)
        while scanner.hasMore():
            ch = scanner.peekChar()
            if ch == "(":
                scanner.eatChar("(")
                key = scanner.readAttributeKey()
                value = "true"
                if scanner.peekChar() == "=":
                    scanner.eatChar("=")
                    value = scanner.readAttributeValue()
                scanner.eatChar(")")

                if key not in self.attributes:
                    self.attributes[key] = value
                    parent = tilesRc.get(key)
                    if parent is not None:
                        self.load(parent, tilesRc)
                else:
                    self.attributes[key] = value
            elif ch in "|,":
                scanner.eatChar(ch)
            else:
                self.images.append(scanner.readImageSpec())


def generateTileNames(recipe: dict[str, str]) -> list[str]:  # noqa: N802
    """Ordena os nomes: primeiro ``0, 1, 2...`` e depois as demais chaves."""
    names: list[str] = [""] * len(recipe)
    count = 0
    i = 0
    while str(i) in recipe:
        names[count] = str(i)
        count += 1
        i += 1
    natural_number_tiles = count

    for name in recipe.keys():
        if name.isascii() and name.isdigit():
            x = int(name)
            if 0 <= x < natural_number_tiles:
                continue
        names[count] = name
        count += 1

    assert count == len(names)
    return names


# ---------------------------------------------------------------------------
# Ferramenta
# ---------------------------------------------------------------------------

class MakeTiles:
    """Compõe ``tiles.png``/``tiles.idx`` a partir de ``tiles.rc``."""

    tileData: dict[str, str] = {}
    loadedImages: dict[str, "MakeTiles.SourceImage"] = {}
    UTF8 = "utf-8"

    SKIP_TILES = 0
    COUNT_TILES = -1

    STD_SIZE = 16
    TILE_SIZE = STD_SIZE

    stagingDir = Path("generated")
    imageSearchPath: list[Path] = [Path(".")]

    class SourceImage:
        def __init__(self, image, basisSize: int) -> None:  # noqa: N803
            self.image = image
            self.basisSize = basisSize

    class FrameSpec:
        def __init__(self) -> None:
            self.background: "MakeTiles.FrameSpec | None" = None
            self.image: "MakeTiles.SourceImage | None" = None
            self.offsetX = 0
            self.offsetY = 0

    # -- entrada ----------------------------------------------------------

    @classmethod
    def main(cls, argv: list[str] | None = None) -> None:
        if argv is None:
            argv = sys.argv[1:]

        java_props: dict[str, str] = {}
        rest: list[str] = []
        for arg in argv:
            if arg.startswith("-D") and "=" in arg:
                key, value = arg[2:].split("=", 1)
                java_props[key] = value
            else:
                rest.append(arg)

        parser = argparse.ArgumentParser(
            description="Compose MicropolisJ tile spritesheets from tiles.rc",
        )
        parser.add_argument("recipe_file", help="path to graphics/tiles.rc")
        parser.add_argument("output_dir", help="directory for tiles.png/tiles.idx")
        parser.add_argument("--tile-size", "--tile_size", dest="tile_size",
                            type=int, default=None, help="tile size (3, 8, 16, 32)")
        parser.add_argument("--skip-tiles", "--skip_tiles", dest="skip_tiles",
                            type=int, default=None)
        parser.add_argument("--tile-count", "--tile_count", dest="tile_count",
                            type=int, default=None)
        args = parser.parse_args(rest)

        def from_java(name: str) -> int | None:
            value = java_props.get(name)
            return int(value) if value is not None else None

        tile_size = args.tile_size if args.tile_size is not None else from_java("tile_size")
        skip_tiles = args.skip_tiles if args.skip_tiles is not None else from_java("skip_tiles")
        tile_count = args.tile_count if args.tile_count is not None else from_java("tile_count")

        if tile_size is not None:
            cls.TILE_SIZE = tile_size
        if skip_tiles is not None:
            cls.SKIP_TILES = skip_tiles
        if tile_count is not None:
            cls.COUNT_TILES = tile_count

        cls.generateFromRecipe(Path(args.recipe_file), Path(args.output_dir))

    # -- composição -------------------------------------------------------

    @classmethod
    def generateFromRecipe(cls, recipeFile: Path, outputDir: Path) -> None:  # noqa: N802, N803
        if Image is None:
            raise RuntimeError("Pillow is required to generate tiles (pip install Pillow)")

        recipe = loadProperties(recipeFile)
        cls.imageSearchPath = [recipeFile.parent, Path(".")]
        cls.loadedImages.clear()

        tileNames = generateTileNames(recipe)
        ntiles = len(tileNames) if cls.COUNT_TILES == -1 else cls.COUNT_TILES

        buf = Image.new(
            "RGB",
            (cls.TILE_SIZE, cls.TILE_SIZE * ntiles),
            (0, 0, 0),
        )

        for i in range(ntiles):
            tile_number = cls.SKIP_TILES + i
            if not (0 <= tile_number < len(tileNames)):
                continue

            tile_name = tileNames[tile_number]
            raw_spec = recipe.get(tile_name)
            assert raw_spec is not None

            tile_spec = TileSpec.parse(tile_number, tile_name, raw_spec, recipe)
            ref = cls.parseFrameSpec(tile_spec)
            if ref is None:
                continue

            cls.drawTo(ref, buf, 0, cls.TILE_SIZE * i)

        outputDir.mkdir(parents=True, exist_ok=True)

        output_file = outputDir / "tiles.png"
        print("Generating tiles array: " + str(output_file))
        buf.save(output_file, "PNG")

        index_file = outputDir / "tiles.idx"
        print("Generating tiles index: " + str(index_file))
        cls.writeIndexFile(tileNames, index_file)

    @staticmethod
    def writeIndexFile(tileNames: list[str], indexFile: Path) -> None:  # noqa: N802, N803
        with indexFile.open("w", encoding="utf-8", newline="\n") as out:
            for i, name in enumerate(tileNames):
                out.write(f"{name} {i}\n")

    @classmethod
    def drawTo(cls, ref: "MakeTiles.FrameSpec", buf, destX: int, destY: int) -> None:  # noqa: N802, N803
        if ref.background is not None:
            cls.drawTo(ref.background, buf, destX, destY)

        source_img = ref.image
        assert source_img is not None
        basis = source_img.basisSize

        x0 = ref.offsetX * basis // cls.STD_SIZE
        y0 = ref.offsetY * basis // cls.STD_SIZE
        x1 = (ref.offsetX + cls.STD_SIZE) * basis // cls.STD_SIZE
        y1 = (ref.offsetY + cls.STD_SIZE) * basis // cls.STD_SIZE

        tile = source_img.image.crop((x0, y0, x1, y1))
        if tile.size != (cls.TILE_SIZE, cls.TILE_SIZE):
            tile = tile.resize((cls.TILE_SIZE, cls.TILE_SIZE), Image.NEAREST)
        if tile.mode != "RGBA":
            tile = tile.convert("RGBA")

        buf.paste(tile, (destX, destY), tile)

    @staticmethod
    def parseFrameSpec(spec: TileSpec) -> "MakeTiles.FrameSpec | None":  # noqa: N802
        result: MakeTiles.FrameSpec | None = None

        for layer_str in spec.getImages():
            rv = MakeTiles.FrameSpec()
            rv.background = result
            result = rv

            parts = layer_str.split("@", 1)
            rv.image = MakeTiles.loadImage(parts[0])

            if len(parts) >= 2:
                coords = parts[1].split(",")
                if len(coords) >= 1:
                    rv.offsetX = int(coords[0])
                if len(coords) >= 2:
                    rv.offsetY = int(coords[1])

        return result

    # -- imagens ----------------------------------------------------------

    @staticmethod
    def findInkscape() -> Path:  # noqa: N802
        exe_name = "inkscape"
        if sys.platform.startswith("win"):
            exe_name += ".exe"

        found = shutil.which(exe_name)
        if found:
            return Path(found)

        paths_to_try = [
            Path("/usr/bin"),
            Path("c:/Program Files/Inkscape"),
            Path("c:/Program Files (x86)/Inkscape"),
        ]
        for p in paths_to_try:
            f = p / exe_name
            if f.exists():
                return f
        raise RuntimeError("INKSCAPE not installed (or not found)")

    @classmethod
    def renderSvg(cls, fileName: str, svgFile: Path) -> Path:  # noqa: N802, N803
        png_file = cls.stagingDir / (
            Path(fileName).name + "_" + str(cls.TILE_SIZE) + "x"
            + str(cls.TILE_SIZE) + ".png"
        )
        if png_file.exists() and png_file.stat().st_mtime > svgFile.stat().st_mtime:
            return png_file

        inkscape = cls.findInkscape()
        print("Generating raster image: " + str(png_file))
        png_file.parent.mkdir(parents=True, exist_ok=True)
        if png_file.exists():
            png_file.unlink()

        dpi = cls.TILE_SIZE * 90.0 / cls.STD_SIZE
        commands = [
            [
                str(inkscape),
                f"--export-dpi={dpi}",
                f"--export-filename={png_file}",
                str(svgFile),
            ],
            [
                str(inkscape),
                f"--export-dpi={dpi}",
                f"--export-png={png_file}",
                str(svgFile),
            ],
        ]

        exit_value = 1
        for cmdline in commands:
            proc = subprocess.run(cmdline, check=False)
            exit_value = proc.returncode
            if exit_value == 0 and png_file.exists():
                break

        if exit_value != 0:
            raise RuntimeError("Helper exit status: " + str(exit_value))
        if not png_file.exists():
            raise RuntimeError("File not found: " + str(png_file))
        return png_file

    @classmethod
    def loadImage(cls, fileName: str) -> "MakeTiles.SourceImage":  # noqa: N802, N803
        if fileName not in cls.loadedImages:
            cls.loadedImages[fileName] = cls.loadImageReal(fileName)
        return cls.loadedImages[fileName]

    @classmethod
    def _findFile(cls, name: str) -> Path | None:
        candidate = Path(name)
        if candidate.is_absolute():
            return candidate if candidate.exists() else None
        for directory in cls.imageSearchPath:
            p = Path(directory) / candidate
            if p.exists():
                return p
        return None

    @classmethod
    def loadImageReal(cls, fileName: str) -> "MakeTiles.SourceImage":  # noqa: N802, N803
        size = cls.TILE_SIZE
        std = cls.STD_SIZE

        def open_png(path: Path, basis: int) -> "MakeTiles.SourceImage":
            assert Image is not None
            with Image.open(path) as img:
                return cls.SourceImage(img.convert("RGBA"), basis)

        # Prioridade 1 e 2: SVG específico da resolução ou SVG genérico.
        for svg_name in (f"{fileName}_{size}x{size}.svg", f"{fileName}.svg"):
            svg_file = cls._findFile(svg_name)
            if svg_file is not None:
                png_file = cls.renderSvg(fileName, svg_file)
                return open_png(png_file, size)

        # Prioridade 3: PNG específico da resolução alvo.
        png_file = cls._findFile(f"{fileName}_{size}x{size}.png")
        if png_file is not None:
            return open_png(png_file, size)

        # Prioridade 4: PNG genérico na escala padrão (16x16).
        png_file = cls._findFile(f"{fileName}.png")
        if png_file is not None:
            return open_png(png_file, std)

        raise OSError("File not found: " + fileName + ".{svg,png}")


def main(argv: list[str] | None = None) -> None:
    """Ponto de entrada da ferramenta de geração de tiles."""
    MakeTiles.main(argv)


if __name__ == "__main__":
    main()

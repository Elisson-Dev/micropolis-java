"""Cache *flyweight* de imagens de tiles e sprites.

Equivalente a ``micropolisj.gui.TileImages``.  O projeto Java carrega folhas de
sprites ``tiles.png`` já compostas pelo utilitário de build.  Nesta conversão
os PNGs continuam em ``graphics/``; quando a folha composta não existe, ela é
gerada em memória a partir de ``graphics/tiles.rc`` com Pillow.

As imagens visíveis ao Tkinter são criadas sob demanda (``PhotoImage``) e
mantidas em cache para não serem recolhidas pelo *garbage collector*.
"""

from __future__ import annotations

import colorsys
from typing import Dict, List, Optional, Tuple

try:  # Pillow é opcional (extra ``gui``)
    from PIL import Image, ImageTk

    _PIL_AVAILABLE = True
except Exception:  # pragma: no cover - depende do ambiente
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]
    _PIL_AVAILABLE = False

try:  # tkinter é stdlib, mas pode não existir em builds mínimos
    import tkinter as tk
except Exception:  # pragma: no cover
    tk = None  # type: ignore[assignment]

from micropolisj import resources
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import LOMASK
from micropolisj.engine.tiles import Tiles, tiles as _tileSpecs


def _find_sheet_resource(size: int):
    """Localiza uma folha ``tiles.png`` pronta, se existir em disco."""
    names = [f"{size}x{size}/tiles.png"]
    if size == 3:
        names.insert(0, "sm/tiles.png")

    for name in names:
        path = resources.resource_path(name)
        if path.exists():
            return path
    return None


def _parse_layer(spec: str) -> Optional[Tuple[str, int, int]]:
    """Interpreta ``arquivo@offsetX,offsetY`` (offsets na escala 16x16)."""
    spec = spec.strip()
    if not spec or spec.startswith("("):
        return None

    name, sep, offset = spec.partition("@")
    if not name:
        return None

    ox = oy = 0
    if sep and offset:
        parts = offset.split(",")
        try:
            ox = int(parts[0])
            if len(parts) > 1:
                oy = int(parts[1])
        except ValueError:
            return None
    return name, ox, oy


def _solid_hex(index: int) -> str:
    """Cor determinística usada no fallback sem Pillow."""
    hue = ((index * 47) % 360) / 360.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.35, 0.80)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


class TileImages:
    """Imagens de tiles e sprites para um determinado nível de zoom."""

    #: Cache de instâncias (padrão Flyweight - uma por tamanho de tile).
    savedInstances: Dict[int, "TileImages"] = {}

    def __init__(self, size: int) -> None:
        self.TILE_WIDTH = size
        self.TILE_HEIGHT = size

        #: Imagens de tiles (PIL.Image quando Pillow existe; None no fallback).
        self.images: List[object] = []
        #: Folha vertical composta (PIL.Image) ou None.
        self.tileSheet = None
        #: Cache de PhotoImage por índice de tile.
        self._tilePhotos: Dict[int, object] = {}
        #: Sprites em PIL/tk, indexados por tipo e quadro.
        self.spriteImages: Dict[SpriteKind, Dict[int, object]] = {}
        self._spritePhotos: Dict[Tuple[SpriteKind, int], object] = {}
        self._missingSprites = set()
        self._sourceCache: Dict[Tuple[str, int], Optional[object]] = {}

        self.images = self.loadTileImages(
            f"/{size}x{size}/tiles.png", size
        )
        self.loadSpriteImages()

    # ------------------------------------------------------------------
    # Instância compartilhada
    # ------------------------------------------------------------------
    @classmethod
    def getInstance(cls, size: int) -> "TileImages":  # noqa: N802 (nome Java)
        """Retorna (criando sob demanda) a instância para ``size``."""
        if size not in cls.savedInstances:
            cls.savedInstances[size] = cls(size)
        return cls.savedInstances[size]

    # ------------------------------------------------------------------
    # Tiles
    # ------------------------------------------------------------------
    def getTileImage(self, cell: int) -> Optional[object]:  # noqa: N802
        """Retorna a imagem Tk correspondente à célula do mapa."""
        count = len(self.images)
        if count == 0:
            return self._fallbackTilePhoto((cell & LOMASK) % 1024)

        tile = (cell & LOMASK) % count
        if tile not in self._tilePhotos:
            img = self.images[tile]
            if img is None:
                img = self._solidTile(tile)
            if img is None:
                self._tilePhotos[tile] = self._fallbackTilePhoto(tile)
            else:
                self._tilePhotos[tile] = self._toPhoto(img)
        return self._tilePhotos[tile]

    def getPilTileImage(self, cell: int):
        """Versão em PIL (``None`` quando Pillow não está disponível)."""
        if not _PIL_AVAILABLE or not self.images:
            return None
        tile = (cell & LOMASK) % len(self.images)
        img = self.images[tile]
        if img is None:
            img = self._solidTile(tile)
        return img

    def loadTileImages(self, resourceName: str, srcSize: int) -> List[object]:  # noqa: N802
        """Carrega ou gera a folha vertical de ``tiles.png``."""
        if not _PIL_AVAILABLE:
            # Sem Pillow não há composição; as imagens são criadas por
            # getTileImage() como quadrados coloridos.
            self.tileSheet = None
            return []

        path = _find_sheet_resource(srcSize)
        if path is None:
            path = resources.resource_path(resourceName)
        if not path.exists() and srcSize == 3:
            path = resources.resource_path("sm/tiles.png")

        if path.exists():
            with Image.open(path) as im:
                sheet = im.convert("RGBA")
        else:
            sheet = self._generateTileSheet(srcSize)

        self.tileSheet = sheet
        count = max(1, sheet.height // srcSize)
        return [
            sheet.crop((0, i * srcSize, srcSize, (i + 1) * srcSize))
            for i in range(count)
        ]

    def _generateTileSheet(self, size: int):  # noqa: N802
        """Compõe ``tiles.png`` a partir da receita ``graphics/tiles.rc``."""
        count = max(len(_tileSpecs), 1)
        sheet = Image.new("RGBA", (size, size * count), (0, 0, 0, 255))

        for index in range(count):
            spec = Tiles.get(index)
            if spec is None:
                continue

            tile = Image.new("RGBA", (size, size), (0, 0, 0, 255))
            for layer in spec.getImages():
                parsed = _parse_layer(layer)
                if parsed is None:
                    continue
                name, ox, oy = parsed
                source = self._loadSourceImage(name, size)
                if source is None:
                    continue

                img, basis = source
                left = int(ox * basis / 16)
                top = int(oy * basis / 16)
                right = int((ox + 16) * basis / 16)
                bottom = int((oy + 16) * basis / 16)
                crop = img.crop((left, top, right, bottom))
                if crop.size != (size, size):
                    crop = crop.resize((size, size), Image.NEAREST)
                tile.alpha_composite(crop)

            sheet.paste(tile, (0, index * size))

        return sheet

    def _loadSourceImage(self, name: str, size: int):  # noqa: N802
        """Carrega uma imagem de origem priorizando a variante ``_LxL``."""
        key = (name, size)
        if key in self._sourceCache:
            return self._sourceCache[key]

        result = None
        candidates = [
            (f"{name}_{size}x{size}.png", size),
            (f"{name}.png", 16),
        ]
        for filename, basis in candidates:
            path = resources.resource_path(filename)
            if not path.exists():
                # As imagens de tiles vivem em graphics/, mas resource_path
                # também procura em resources/.
                path = resources.asset_path("graphics", filename)
            if path.exists():
                try:
                    with Image.open(path) as im:
                        result = (im.convert("RGBA"), basis)
                except OSError:
                    result = None
                break

        self._sourceCache[key] = result
        return result

    def _solidTile(self, tile: int):  # noqa: N802
        if not _PIL_AVAILABLE:
            return None
        color = _solid_hex(tile)
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        return Image.new("RGBA", (self.TILE_WIDTH, self.TILE_HEIGHT), rgb + (255,))

    def _fallbackTilePhoto(self, tile: int):  # noqa: N802
        key = tile
        if key in self._tilePhotos:
            return self._tilePhotos[key]
        if tk is None:
            raise RuntimeError("Tkinter não está disponível para criar imagens")
        try:
            photo = tk.PhotoImage(width=self.TILE_WIDTH, height=self.TILE_HEIGHT)
            photo.put(_solid_hex(tile), to=(0, 0, self.TILE_WIDTH, self.TILE_HEIGHT))
        except Exception as exc:  # sem root Tk
            raise RuntimeError(
                "É necessário um root Tkinter antes de criar imagens de tiles"
            ) from exc
        self._tilePhotos[key] = photo
        return photo

    # ------------------------------------------------------------------
    # Sprites
    # ------------------------------------------------------------------
    def getSpriteImage(self, kind: SpriteKind, frameNumber: int):  # noqa: N802
        """Retorna a imagem Tk de um quadro de sprite, ou ``None``."""
        key = (kind, frameNumber)
        if key in self._spritePhotos:
            return self._spritePhotos[key]
        if key in self._missingSprites:
            return None

        frames = self.spriteImages.get(kind, {})
        img = frames.get(frameNumber)
        if img is None:
            img = self.loadSpriteImage(kind, frameNumber)
            if img is None:
                self._missingSprites.add(key)
                return None
            frames[frameNumber] = img

        if tk is not None and isinstance(img, tk.PhotoImage):
            photo = img
        else:
            photo = self._toPhoto(img)
        self._spritePhotos[key] = photo
        return photo

    def loadSpriteImages(self) -> None:  # noqa: N802
        """Pré-carrega os quadros de animação de cada ``SpriteKind``."""
        self.spriteImages = {}
        for kind in SpriteKind:
            frames = {}
            for i in range(kind.numFrames):
                img = self.loadSpriteImage(kind, i)
                if img is not None:
                    frames[i] = img
            self.spriteImages[kind] = frames

    def loadSpriteImage(self, kind: SpriteKind, frameNo: int):  # noqa: N802
        """Carrega um quadro individual de sprite."""
        base = f"obj{kind.objectId}-{frameNo}"

        path = resources.resource_path(
            f"{base}_{self.TILE_WIDTH}x{self.TILE_HEIGHT}.png"
        )
        dedicated = path.exists()

        if not dedicated:
            path = resources.resource_path(f"{base}.png")
            if not path.exists():
                return None

        if not _PIL_AVAILABLE:
            if tk is None:
                return None
            try:
                photo = tk.PhotoImage(file=str(path))
            except Exception:
                return None
            if dedicated or (self.TILE_WIDTH == 16 and self.TILE_HEIGHT == 16):
                return photo
            # Escala inteira simples para o fallback sem Pillow.
            zoom = self.TILE_WIDTH // 16
            if zoom >= 2:
                try:
                    return photo.zoom(zoom)
                except Exception:
                    return photo
            if self.TILE_WIDTH < 16:
                try:
                    return photo.subsample(max(1, 16 // max(1, self.TILE_WIDTH)))
                except Exception:
                    return photo
            return photo

        try:
            with Image.open(path) as im:
                img = im.convert("RGBA")
        except OSError:
            return None

        if dedicated:
            return img
        if self.TILE_WIDTH == 16 and self.TILE_HEIGHT == 16:
            return img

        dest_width = img.width * self.TILE_WIDTH // 16
        dest_height = img.height * self.TILE_HEIGHT // 16
        return img.resize((max(1, dest_width), max(1, dest_height)), Image.NEAREST)

    # ------------------------------------------------------------------
    # Conversão para PhotoImage
    # ------------------------------------------------------------------
    def _toPhoto(self, image):  # noqa: N802
        if ImageTk is None:
            raise RuntimeError(
                "Pillow (PIL.ImageTk) é necessário para exibir imagens no Tkinter"
            )
        try:
            return ImageTk.PhotoImage(image)
        except Exception as exc:
            raise RuntimeError(
                "É necessário um root Tkinter antes de criar imagens de tiles"
            ) from exc

    def dispose(self) -> None:
        """Liberta as imagens Tk associadas a esta instância."""
        self._tilePhotos.clear()
        self._spritePhotos.clear()

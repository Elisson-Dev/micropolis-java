"""Área principal de desenho interativo do mapa da cidade.

Equivalente a ``micropolisj.gui.MicropolisDrawingArea``.  No lugar de um
``JComponent`` com ``paintComponent``, esta classe é um ``tk.Canvas`` que
mantém um item de imagem por tile.  Implementa ``MapListener`` para repintar
apenas as regiões afectadas e oferece zoom (8/16/32), *panning* com o botão
do meio e o efeito de tremor do terremoto.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Dict, List, Optional, Set, Tuple

import tkinter as tk

from micropolisj import resources
from micropolisj.engine import tile_constants as tc
from micropolisj.engine.city_dimension import CityDimension
from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.map_listener import MapListener
from micropolisj.engine.micropolis_tool import MicropolisTool
from micropolisj.engine.tile_constants import CLEAR, LOMASK
from micropolisj.engine.tool_preview import ToolPreview
from micropolisj.gui.color_parser import alpha_of, parseColor
from micropolisj.gui.tile_images import TileImages

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis
    from micropolisj.engine.sprite import Sprite


_GUI_STRINGS: Optional[Dict[str, str]] = None


def _unescape_properties(value: str) -> str:
    """Interpreta os escapes mais comuns do formato ``Properties``."""
    out: List[str] = []
    i = 0
    n = len(value)
    while i < n:
        ch = value[i]
        if ch != "\\" or i + 1 >= n:
            out.append(ch)
            i += 1
            continue
        i += 1
        esc = value[i]
        if esc == "t":
            out.append("\t")
        elif esc == "n":
            out.append("\n")
        elif esc == "r":
            out.append("\r")
        elif esc == "u" and i + 4 < n:
            try:
                out.append(chr(int(value[i + 1:i + 5], 16)))
                i += 5
                continue
            except ValueError:
                out.append(esc)
        else:
            out.append(esc)
        i += 1
    return "".join(out)


def _load_gui_strings() -> Dict[str, str]:
    """Carrega ``strings/GuiStrings.properties`` sem depender de MainWindow."""
    global _GUI_STRINGS
    if _GUI_STRINGS is not None:
        return _GUI_STRINGS

    result: Dict[str, str] = {}
    path = resources.strings_dir() / "GuiStrings.properties"
    if not path.exists():
        _GUI_STRINGS = result
        return result

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            lines = stream.read().splitlines()
    except OSError:
        _GUI_STRINGS = result
        return result

    logical: List[str] = []
    pending = ""
    for physical in lines:
        line = physical.lstrip()
        if not pending and (not line or line[0] in "#!"):
            continue
        backslashes = 0
        i = len(line) - 1
        while i >= 0 and line[i] == "\\":
            backslashes += 1
            i -= 1
        if backslashes % 2 == 1:
            pending += line[:-1] + " "
            continue
        logical.append(pending + line)
        pending = ""
    if pending:
        logical.append(pending)

    for line in logical:
        if not line or line[0] in "#!":
            continue
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch in "=:" or ch.isspace():
                break
            i += 1
        key = _unescape_properties(line[:i])
        while i < n and line[i].isspace():
            i += 1
        if i < n and line[i] in "=:":
            i += 1
            while i < n and line[i].isspace():
                i += 1
        result[key] = _unescape_properties(line[i:])

    _GUI_STRINGS = result
    return result


class MicropolisDrawingArea(tk.Canvas, MapListener):
    """Canvas principal do mapa, observador do motor ``Micropolis``."""

    PREFERRED_VIEWPORT_SIZE = CityDimension(640, 640)
    DEFAULT_TILE_SIZE = 16
    SHAKE_STEPS = 40

    class ToolCursor:
        """Rectângulo e cores do cursor da ferramenta activa."""

        def __init__(
            self,
            rect: Optional[CityRect] = None,
            borderColor=None,
            fillColor=None,
        ) -> None:
            self.rect = rect if rect is not None else CityRect()
            self.borderColor = borderColor
            self.fillColor = fillColor

        def __eq__(self, obj: object) -> bool:
            if isinstance(obj, MicropolisDrawingArea.ToolCursor):
                return (
                    self.rect == obj.rect
                    and self.borderColor == obj.borderColor
                    and self.fillColor == obj.fillColor
                )
            return NotImplemented

        __hash__ = None  # type: ignore[assignment]

    def __init__(
        self,
        engine: "Micropolis",
        master: Optional[tk.Misc] = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("background", "#000000")
        kwargs.setdefault("highlightthickness", 0)
        kwargs.setdefault("borderwidth", 0)
        super().__init__(master, **kwargs)

        self.m: "Micropolis" = engine
        self.blinkUnpoweredZones = True
        self.unpoweredZones: Set[Tuple[int, int]] = set()
        self.blink = False
        self.blinkTimer = None
        self.toolCursor: Optional["MicropolisDrawingArea.ToolCursor"] = None
        self.toolPreview: Optional[ToolPreview] = None
        self.shakeStep = 0
        self.dragging = False
        self.dragX = 0
        self.dragY = 0

        self.TILE_WIDTH = self.DEFAULT_TILE_SIZE
        self.TILE_HEIGHT = self.DEFAULT_TILE_SIZE
        self.tileImages: Optional[TileImages] = None

        self._tile_items: Dict[Tuple[int, int], int] = {}
        self._sprite_items: Dict[int, List[int]] = {}
        self._content_width = 0
        self._content_height = 0

        if self.m is not None:
            self.m.addMapListener(self)

        # Zoom / desenho inicial.
        self.selectTileSize(self.DEFAULT_TILE_SIZE)

        # Panning com o botão do meio (BUTTON2 no Java/AWT).
        self.bind("<ButtonPress-2>", self._on_button2_press)
        self.bind("<B2-Motion>", self._on_b2_motion)
        self.bind("<ButtonRelease-2>", self._on_button2_release)

        # Ciclo de vida do temporizador de piscamento.
        self.bind("<Map>", lambda _ev: self.startBlinkTimer(), add="+")
        self.bind("<Unmap>", lambda _ev: self.stopBlinkTimer(), add="+")
        self.bind("<Destroy>", lambda _ev: self.stopBlinkTimer(), add="+")
        self.startBlinkTimer()

    # ------------------------------------------------------------------
    # Tamanho / zoom
    # ------------------------------------------------------------------
    def selectTileSize(self, newTileSize: int) -> None:  # noqa: N802 (nome Java)
        """Troca o nível de zoom e reconstrói a área desenhada."""
        self.tileImages = TileImages.getInstance(int(newTileSize))
        self.TILE_WIDTH = self.tileImages.TILE_WIDTH
        self.TILE_HEIGHT = self.tileImages.TILE_HEIGHT
        self._rebuild()

    def getTileSize(self) -> int:  # noqa: N802
        """Largura actual de um tile em pixels."""
        return self.TILE_WIDTH

    def getCityLocation(self, x: int, y: int) -> CityLocation:  # noqa: N802
        """Converte coordenadas em pixels para coordenadas de tile."""
        return CityLocation(x // self.TILE_WIDTH, y // self.TILE_HEIGHT)

    def getPreferredSize(self) -> CityDimension:  # noqa: N802
        return CityDimension(
            self.TILE_WIDTH * self.m.getWidth(),
            self.TILE_HEIGHT * self.m.getHeight(),
        )

    def getPreferredScrollableViewportSize(self) -> CityDimension:  # noqa: N802
        return CityDimension(
            self.PREFERRED_VIEWPORT_SIZE.width,
            self.PREFERRED_VIEWPORT_SIZE.height,
        )

    # ------------------------------------------------------------------
    # Motor
    # ------------------------------------------------------------------
    def setEngine(self, newEngine: "Micropolis") -> None:  # noqa: N802
        """Passa a observar um novo motor."""
        if newEngine is None:
            raise ValueError("newEngine não pode ser None")

        if self.m is not None:
            self.m.removeMapListener(self)
        self.m = newEngine
        self.m.addMapListener(self)
        self._rebuild()

    # ------------------------------------------------------------------
    # Camada de tiles / sprites / cursor
    # ------------------------------------------------------------------
    def _rebuild(self) -> None:
        """Reconstrói todos os itens do canvas para o tamanho actual."""
        if self.m is None:
            return
        self.delete("all")
        self._tile_items.clear()
        self._sprite_items.clear()
        self.unpoweredZones.clear()

        self._content_width = self.TILE_WIDTH * self.m.getWidth()
        self._content_height = self.TILE_HEIGHT * self.m.getHeight()
        self.configure(
            scrollregion=(0, 0, self._content_width, self._content_height)
        )

        width = self.m.getWidth()
        height = self.m.getHeight()
        for y in range(height):
            for x in range(width):
                self._create_tile_item(x, y)

        self._redraw_sprites()
        self._draw_overlay()

    def _create_tile_item(self, x: int, y: int) -> None:
        cell = self._drawableTile(x, y, self.m.getTile(x, y))
        image = self.tileImages.getTileImage(cell) if self.tileImages else None
        if image is None:
            item = self.create_image(
                x * self.TILE_WIDTH,
                y * self.TILE_HEIGHT,
                anchor="nw",
                tags=("tile",),
            )
        else:
            item = self.create_image(
                x * self.TILE_WIDTH,
                y * self.TILE_HEIGHT,
                anchor="nw",
                image=image,
                tags=("tile",),
            )
        self._tile_items[(x, y)] = item

    def _update_tile(self, x: int, y: int) -> None:
        item = self._tile_items.get((x, y))
        if item is None:
            return

        cell = self._drawableTile(x, y, self.m.getTile(x, y))
        image = self.tileImages.getTileImage(cell) if self.tileImages else None
        if image is not None:
            try:
                self.itemconfigure(item, image=image)
            except tk.TclError:
                return

        offset = 0
        if self.shakeStep != 0:
            offset = self.getShakeModifier(y)
        self.coords(
            item,
            x * self.TILE_WIDTH + offset,
            y * self.TILE_HEIGHT,
        )

    def _drawableTile(self, x: int, y: int, cell: int) -> int:  # noqa: N802
        """Aplica piscamento de energia e pré-visualização da ferramenta."""
        masked = cell & LOMASK
        if (
            self.blinkUnpoweredZones
            and tc.isZoneCenter(masked)
            and not self.m.isTilePowered(x, y)
        ):
            self.unpoweredZones.add((x, y))
            if self.blink:
                cell = tc.LIGHTNINGBOLT

        if self.toolPreview is not None:
            preview = self.toolPreview.getTile(x, y)
            if preview != CLEAR:
                cell = preview

        return cell

    def _redraw_sprites(self) -> None:
        for item in self.find_withtag("sprite"):
            self.delete(item)
        self._sprite_items.clear()

        for sprite in self.m.allSprites():
            if not sprite.isVisible():
                continue
            self._drawSprite(sprite)

    def _drawSprite(self, sprite: "Sprite") -> None:  # noqa: N802
        px = (sprite.x + sprite.offx) * self.TILE_WIDTH // 16
        py = (sprite.y + sprite.offy) * self.TILE_HEIGHT // 16

        image = None
        if self.tileImages is not None:
            image = self.tileImages.getSpriteImage(sprite.kind, sprite.frame - 1)

        ids: List[int] = []
        if image is not None:
            ids.append(
                self.create_image(
                    px, py, anchor="nw", image=image, tags=("sprite",)
                )
            )
        else:
            # Depuração: quadro inexistente aparece como quadrado vermelho.
            ids.append(
                self.create_rectangle(
                    px,
                    py,
                    px + 16,
                    py + 16,
                    fill="#ff0000",
                    outline="",
                    tags=("sprite",),
                )
            )
            ids.append(
                self.create_text(
                    px,
                    py,
                    text=str(sprite.frame - 1),
                    anchor="nw",
                    fill="#ffffff",
                    tags=("sprite",),
                )
            )
        self._sprite_items[id(sprite)] = ids

    def _draw_overlay(self) -> None:
        for item in self.find_withtag("overlay"):
            self.delete(item)

        cursor = self.toolCursor
        if cursor is None or cursor.rect is None:
            return

        x0 = cursor.rect.x * self.TILE_WIDTH
        x1 = (cursor.rect.x + cursor.rect.width) * self.TILE_WIDTH
        y0 = cursor.rect.y * self.TILE_HEIGHT
        y1 = (cursor.rect.y + cursor.rect.height) * self.TILE_HEIGHT

        # Contornos preto/branco para relevo.
        self._fill_canvas_rect(x0 - 1, y0 - 1, x1 - (x0 - 1), 1, "#000000")
        self._fill_canvas_rect(x0 - 1, y0, 1, y1 - y0, "#000000")
        self._fill_canvas_rect(x0 - 3, y1 + 3, x1 + 4 - (x0 - 3), 1, "#000000")
        self._fill_canvas_rect(x1 + 3, y0 - 3, 1, y1 + 3 - (y0 - 3), "#000000")

        self._fill_canvas_rect(x0 - 4, y0 - 4, x1 + 4 - (x0 - 4), 1, "#ffffff")
        self._fill_canvas_rect(x0 - 4, y0 - 3, 1, (y1 + 4) - (y0 - 3), "#ffffff")
        self._fill_canvas_rect(x0 - 1, y1, x1 + 1 - (x0 - 1), 1, "#ffffff")
        self._fill_canvas_rect(x1, y0 - 1, 1, y1 - (y0 - 1), "#ffffff")

        if cursor.borderColor is not None:
            self._fill_canvas_rect(
                x0 - 3, y0 - 3, x1 + 1 - (x0 - 3), 2, cursor.borderColor
            )
            self._fill_canvas_rect(
                x1 + 1, y0 - 3, 2, y1 + 1 - (y0 - 3), cursor.borderColor
            )
            self._fill_canvas_rect(
                x0 - 1, y1 + 1, x1 + 3 - (x0 - 1), 2, cursor.borderColor
            )
            self._fill_canvas_rect(
                x0 - 3, y0 - 1, 2, y1 + 3 - (y0 - 1), cursor.borderColor
            )

        if cursor.fillColor is not None and alpha_of(cursor.fillColor) > 0:
            self._fill_canvas_rect(
                x0, y0, x1 - x0, y1 - y0, cursor.fillColor
            )

    def _fill_canvas_rect(self, x: int, y: int, w: int, h: int, color) -> None:
        if w <= 0 or h <= 0:
            return
        alpha = alpha_of(color)
        if alpha == 0:
            return
        stipple = ""
        if alpha < 128:
            stipple = "gray25"
        elif alpha < 255:
            stipple = "gray50"
        try:
            self.create_rectangle(
                x,
                y,
                x + w - 1,
                y + h - 1,
                fill=str(color),
                outline="",
                stipple=stipple,
                tags=("overlay",),
            )
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Cursor e pré-visualização da ferramenta
    # ------------------------------------------------------------------
    def setToolCursor(self, newRect, tool: Optional[MicropolisTool] = None) -> None:  # noqa: N802
        """Actualiza o cursor da ferramenta.

        Pode ser chamado como ``setToolCursor(rect, tool)`` (cores vindas de
        ``GuiStrings.properties``) ou ``setToolCursor(cursor)``.
        """
        if tool is not None or isinstance(newRect, CityRect):
            strings = _load_gui_strings()
            name = tool.name if tool is not None else ""
            border_key = f"tool.{name}.border"
            fill_key = f"tool.{name}.bgcolor"
            border = parseColor(
                strings.get(border_key, strings.get("tool.*.border", "#ffffff"))
            )
            fill = parseColor(
                strings.get(fill_key, strings.get("tool.*.bgcolor", "rgba(0,0,0,0)"))
            )
            cursor = MicropolisDrawingArea.ToolCursor(
                newRect, borderColor=border, fillColor=fill
            )
        else:
            cursor = newRect

        if self.toolCursor is cursor:
            return
        if self.toolCursor is not None and self.toolCursor == cursor:
            return

        old = self.toolCursor
        if old is not None:
            self._repaint_region(self._cursor_bounds(old))

        self.toolCursor = cursor
        if cursor is not None:
            self._repaint_region(self._cursor_bounds(cursor))
        self._draw_overlay()

    def _cursor_bounds(self, cursor: "MicropolisDrawingArea.ToolCursor") -> CityRect:
        b = cursor.rect
        return CityRect(
            b.x * self.TILE_WIDTH - 4,
            b.y * self.TILE_HEIGHT - 4,
            b.width * self.TILE_WIDTH + 8,
            b.height * self.TILE_HEIGHT + 8,
        )

    def setToolPreview(self, newPreview: Optional[ToolPreview]) -> None:  # noqa: N802
        if self.toolPreview is not None:
            self._repaint_region(self._preview_bounds(self.toolPreview))

        self.toolPreview = newPreview
        if self.toolPreview is not None:
            self._repaint_region(self._preview_bounds(self.toolPreview))

    def _preview_bounds(self, preview: ToolPreview) -> CityRect:
        b = preview.getBounds()
        return CityRect(
            b.x * self.TILE_WIDTH,
            b.y * self.TILE_HEIGHT,
            b.width * self.TILE_WIDTH,
            b.height * self.TILE_HEIGHT,
        )

    # ------------------------------------------------------------------
    # Scrollable (paridade de API)
    # ------------------------------------------------------------------
    def getScrollableBlockIncrement(self, visibleRect: CityRect, orientation, direction: int) -> int:  # noqa: N802
        if orientation in (1, "vertical", "VERTICAL"):
            return visibleRect.height
        return visibleRect.width

    def getScrollableTracksViewportWidth(self) -> bool:  # noqa: N802
        return False

    def getScrollableTracksViewportHeight(self) -> bool:  # noqa: N802
        return False

    def getScrollableUnitIncrement(self, visibleRect: CityRect, orientation, direction: int) -> int:  # noqa: N802
        if orientation in (1, "vertical", "VERTICAL"):
            return self.TILE_HEIGHT * 3
        return self.TILE_WIDTH * 3

    # ------------------------------------------------------------------
    # Regiões / repintura
    # ------------------------------------------------------------------
    def getSpriteBounds(self, sprite: "Sprite", x: int, y: int) -> CityRect:  # noqa: N802
        return CityRect(
            (x + sprite.offx) * self.TILE_WIDTH // 16,
            (y + sprite.offy) * self.TILE_HEIGHT // 16,
            sprite.width * self.TILE_WIDTH // 16,
            sprite.height * self.TILE_HEIGHT // 16,
        )

    def getTileBounds(self, xpos: int, ypos: int) -> CityRect:  # noqa: N802
        return CityRect(
            xpos * self.TILE_WIDTH,
            ypos * self.TILE_HEIGHT,
            self.TILE_WIDTH,
            self.TILE_HEIGHT,
        )

    def _repaint_region(self, rect: CityRect) -> None:
        if self.m is None or not self._tile_items:
            return

        x0 = max(0, rect.x // self.TILE_WIDTH)
        y0 = max(0, rect.y // self.TILE_HEIGHT)
        x1 = min(
            self.m.getWidth(),
            1 + (rect.x + rect.width - 1) // self.TILE_WIDTH,
        )
        y1 = min(
            self.m.getHeight(),
            1 + (rect.y + rect.height - 1) // self.TILE_HEIGHT,
        )

        for y in range(y0, y1):
            for x in range(x0, x1):
                self._update_tile(x, y)

    def repaint(self, rect=None) -> None:
        """Marca uma região (ou o mapa inteiro) para redesenho."""
        if rect is None:
            self._rebuild()
            return
        if isinstance(rect, (tuple, list)) and len(rect) == 4:
            rect = CityRect(*rect)
        self._repaint_region(rect)
        self._draw_overlay()

    def paintComponent(self, event=None) -> None:  # noqa: N802
        """Equivalente ao ``paintComponent`` do Swing: redesenha tudo."""
        self._rebuild()

    # ------------------------------------------------------------------
    # MapListener
    # ------------------------------------------------------------------
    def mapOverlayDataChanged(self, overlayDataType) -> None:  # noqa: N802
        # Overlays de dados são responsabilidade do minimapa.
        return

    def spriteMoved(self, sprite: "Sprite") -> None:  # noqa: N802
        self._redraw_sprites()

    def tileChanged(self, xpos: int, ypos: int) -> None:  # noqa: N802
        self._update_tile(xpos, ypos)
        self._draw_overlay()

    def wholeMapChanged(self) -> None:  # noqa: N802
        self._rebuild()

    # ------------------------------------------------------------------
    # Panning
    # ------------------------------------------------------------------
    def startDrag(self, x: int, y: int) -> None:  # noqa: N802
        self.dragging = True
        self.dragX = x
        self.dragY = y

    def endDrag(self, x: int, y: int) -> None:  # noqa: N802
        self.dragging = False

    def continueDrag(self, x: int, y: int) -> None:  # noqa: N802
        dx = x - self.dragX
        dy = y - self.dragY
        self._scroll_pixels(-dx, -dy)

    def _on_button2_press(self, event) -> None:
        self.startDrag(event.x, event.y)

    def _on_b2_motion(self, event) -> None:
        if not self.dragging:
            return
        self.continueDrag(event.x, event.y)
        self.dragX = event.x
        self.dragY = event.y

    def _on_button2_release(self, event) -> None:
        self.endDrag(event.x, event.y)

    def _scroll_pixels(self, dx: int, dy: int) -> None:
        if self._content_width <= 0 or self._content_height <= 0:
            return

        x0, _ = self.xview()
        y0, _ = self.yview()
        nx = (x0 * self._content_width + dx) / self._content_width
        ny = (y0 * self._content_height + dy) / self._content_height
        self.xview_moveto(max(0.0, min(1.0, nx)))
        self.yview_moveto(max(0.0, min(1.0, ny)))

    # ------------------------------------------------------------------
    # API usada pelo OverlayMapView para sincronizar o viewport
    # ------------------------------------------------------------------
    def get_visible_rect(self) -> CityRect:
        """Região actualmente visível, em pixels de canvas."""
        try:
            x = int(self.canvasx(0))
            y = int(self.canvasy(0))
            w = max(1, self.winfo_width())
            h = max(1, self.winfo_height())
        except tk.TclError:
            return CityRect(0, 0, 0, 0)
        return CityRect(x, y, w, h)

    # Alias com o nome Java de ``Rectangle``/viewport.
    getVisibleRect = get_visible_rect

    def get_viewport_extent(self) -> CityDimension:
        try:
            return CityDimension(
                max(1, self.winfo_width()), max(1, self.winfo_height())
            )
        except tk.TclError:
            return CityDimension(0, 0)

    def get_view_size(self) -> CityDimension:
        return CityDimension(self._content_width, self._content_height)

    def set_view_position(self, x: int, y: int) -> None:
        if self._content_width <= 0 or self._content_height <= 0:
            return
        self.xview_moveto(max(0.0, min(1.0, x / self._content_width)))
        self.yview_moveto(max(0.0, min(1.0, y / self._content_height)))

    # ------------------------------------------------------------------
    # Piscamento de zonas sem energia
    # ------------------------------------------------------------------
    def doBlink(self) -> None:  # noqa: N802
        if not self.unpoweredZones:
            return

        # Copia e limpa antes de redesenhar: _drawableTile volta a registar
        # as zonas que continuam sem energia para o próximo ciclo.
        zones = list(self.unpoweredZones)
        self.unpoweredZones.clear()
        self.blink = not self.blink
        for x, y in zones:
            self._update_tile(x, y)

    def startBlinkTimer(self) -> None:  # noqa: N802
        if self.blinkTimer is None:
            try:
                self.blinkTimer = self.after(500, self._blink_tick)
            except tk.TclError:
                self.blinkTimer = None

    def stopBlinkTimer(self) -> None:  # noqa: N802
        if self.blinkTimer is not None:
            try:
                self.after_cancel(self.blinkTimer)
            except tk.TclError:
                pass
            self.blinkTimer = None

    def _blink_tick(self) -> None:
        self.blinkTimer = None
        self.doBlink()
        self.startBlinkTimer()

    # ------------------------------------------------------------------
    # Terremoto
    # ------------------------------------------------------------------
    def shake(self, i: int) -> None:
        """Actualiza o passo do tremor e reposiciona os tiles."""
        self.shakeStep = i
        self._apply_shake()

    def _apply_shake(self) -> None:
        for (x, y), item in self._tile_items.items():
            offset = 0
            if self.shakeStep != 0:
                offset = self.getShakeModifier(y)
            try:
                self.coords(
                    item,
                    x * self.TILE_WIDTH + offset,
                    y * self.TILE_HEIGHT,
                )
            except tk.TclError:
                return

    def getShakeModifier(self, row: int) -> int:  # noqa: N802
        value = 4.0 * math.sin((self.shakeStep + row // 2) / 2.0)
        return int(math.floor(value + 0.5))


# Aliases convenientes para quem importa apenas o módulo.
ToolCursor = MicropolisDrawingArea.ToolCursor

# Nomes de métodos auxiliares do Java mantidos como aliases públicos.
MicropolisDrawingArea.drawSprite = MicropolisDrawingArea._drawSprite

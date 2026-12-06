"""Minimapa panorâmico com filtros e overlays de mapa de calor.

Equivalente a ``micropolisj.gui.OverlayMapView``.  O minimapa é desenhado a
3x3 pixels por tile numa imagem Pillow (ou em rectângulos Tk quando Pillow não
está disponível) e sincroniza um ou mais ``MicropolisDrawingArea`` através de
``ConnectedView``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional, Tuple

import tkinter as tk

from micropolisj import resources
from micropolisj.engine import tile_constants as tc
from micropolisj.engine.city_dimension import CityDimension
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.map_listener import MapListener
from micropolisj.engine.map_state import MapState
from micropolisj.engine.tile_constants import CLEAR, LOMASK
from micropolisj.gui.tile_images import TileImages

try:  # Pillow é opcional
    from PIL import Image, ImageDraw, ImageTk

    _PIL_AVAILABLE = True
except Exception:  # pragma: no cover - depende do ambiente
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]
    _PIL_AVAILABLE = False

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis
    from micropolisj.engine.sprite import Sprite
    from micropolisj.gui.micropolis_drawing_area import MicropolisDrawingArea


class _Insets:
    """Equivalente mínimo de ``java.awt.Insets`` (sem bordas no canvas)."""

    def __init__(self, top: int = 0, left: int = 0, bottom: int = 0, right: int = 0) -> None:
        self.top = top
        self.left = left
        self.bottom = bottom
        self.right = right


def _point_xy(point) -> Tuple[int, int]:
    if hasattr(point, "x") and hasattr(point, "y"):
        return int(point.x), int(point.y)
    return int(point[0]), int(point[1])


def _hex_color(rgb: int) -> str:
    return f"#{rgb & 0xffffff:06x}"


class OverlayMapView(tk.Canvas, MapListener):
    """Miniatura interactiva do mapa com overlays temáticos."""

    #: Atlas de miniaturas 3x3 (PIL.Image), carregado sob demanda.
    tileArrayImage = None

    TILE_WIDTH = 3
    TILE_HEIGHT = 3
    TILE_OFFSET_Y = 3

    VAL_LOW = "#bfbfbf"
    VAL_MEDIUM = "#ffff00"
    VAL_HIGH = "#ff7f00"
    VAL_VERYHIGH = "#ff0000"
    VAL_PLUS = "#007f00"
    VAL_VERYPLUS = "#00e600"
    VAL_MINUS = "#ff7f00"
    VAL_VERYMINUS = "#ffff00"

    UNPOWERED = 0x6666E6
    POWERED = 0xFF0000
    CONDUCTIVE = 0xBFBFBF

    def __init__(
        self,
        _engine: Optional["Micropolis"] = None,
        master: Optional[tk.Misc] = None,
        **kwargs,
    ) -> None:
        # Compatibilidade com MainWindow, que cria o minimapa antes de
        # fornecer o motor (o vínculo é feito em connectView/setEngine).
        if master is None and isinstance(_engine, tk.Misc):
            master = _engine
            _engine = None

        kwargs.setdefault("background", "#000000")
        kwargs.setdefault("highlightthickness", 0)
        kwargs.setdefault("borderwidth", 0)
        super().__init__(master, **kwargs)

        self.engine: Optional["Micropolis"] = _engine
        self.views: List["OverlayMapView.ConnectedView"] = []
        self.mapState = MapState.ALL
        self.tileImages = TileImages.getInstance(self.TILE_WIDTH)

        self._image_item: Optional[int] = None
        self._photo = None
        self._base_cache = None
        self._base_dirty = True
        self._last_view_rects: List[Tuple[int, int, int, int]] = []
        self._poll_id = None
        self._repaint_pending = False

        if OverlayMapView.tileArrayImage is None:
            OverlayMapView.tileArrayImage = getattr(
                self.tileImages, "tileSheet", None
            )

        self.bind("<ButtonPress-1>", self._onMousePressed)
        self.bind("<B1-Motion>", self._onMouseDragged)
        self.bind("<Destroy>", self._on_destroy, add="+")

        if _engine is not None:
            self.setEngine(_engine)
        self._schedule_poll()

    # ------------------------------------------------------------------
    # Motor / estado
    # ------------------------------------------------------------------
    def getEngine(self) -> "Micropolis":  # noqa: N802
        return self.engine

    def setEngine(self, newEngine: "Micropolis") -> None:  # noqa: N802
        if newEngine is None:
            raise ValueError("newEngine não pode ser None")

        if self.engine is not None:
            self.engine.removeMapListener(self)
        self.engine = newEngine
        self.engine.addMapListener(self)

        self._update_scrollregion()
        self._invalidate()
        self.repaint()
        self.engine.calculateCenterMass()
        self.dragViewToCityCenter()

    def getMapState(self) -> MapState:  # noqa: N802
        return self.mapState

    def setMapState(self, newState: MapState) -> None:  # noqa: N802
        if self.mapState == newState:
            return
        self.mapState = newState
        self._invalidate()
        self.repaint()

    def getInsets(self) -> _Insets:  # noqa: N802
        return _Insets()

    def getPreferredSize(self) -> CityDimension:  # noqa: N802
        insets = self.getInsets()
        width = self.engine.getWidth() if self.engine is not None else 0
        height = self.engine.getHeight() if self.engine is not None else 0
        return CityDimension(
            insets.left + insets.right + self.TILE_WIDTH * width,
            insets.top + insets.bottom + self.TILE_HEIGHT * height,
        )

    def _update_scrollregion(self) -> None:
        if self.engine is None:
            self.configure(scrollregion=(0, 0, 0, 0))
            return
        self.configure(
            scrollregion=(
                0,
                0,
                self.TILE_WIDTH * self.engine.getWidth(),
                self.TILE_HEIGHT * self.engine.getHeight(),
            )
        )

    def _invalidate(self) -> None:
        self._base_dirty = True

    # ------------------------------------------------------------------
    # Carregamento de imagens
    # ------------------------------------------------------------------
    @staticmethod
    def loadImage(resourceName: str):  # noqa: N802
        """Carrega uma imagem de recurso em RGB (ou ``None`` sem Pillow)."""
        if not _PIL_AVAILABLE:
            return None
        path = resources.resource_path(resourceName)
        if not path.exists():
            return None
        try:
            with Image.open(path) as im:
                return im.convert("RGB")
        except OSError:
            return None

    # ------------------------------------------------------------------
    # Escalas de cor
    # ------------------------------------------------------------------
    def getCI(self, x: int):  # noqa: N802
        """Escala térmica de intensidade; ``None`` abaixo de 50."""
        if x < 50:
            return None
        if x < 100:
            return self.VAL_LOW
        if x < 150:
            return self.VAL_MEDIUM
        if x < 200:
            return self.VAL_HIGH
        return self.VAL_VERYHIGH

    def getCI_rog(self, x: int):  # noqa: N802
        """Escala divergente da taxa de crescimento."""
        if x > 100:
            return self.VAL_VERYPLUS
        if x > 20:
            return self.VAL_PLUS
        if x < -100:
            return self.VAL_VERYMINUS
        if x < -20:
            return self.VAL_MINUS
        return None

    # ------------------------------------------------------------------
    # Overlays de grade grossa
    # ------------------------------------------------------------------
    def _maybeDrawRect(self, draw, col, x: int, y: int, width: int, height: int) -> None:  # noqa: N802
        if col is not None:
            draw.rectangle((x, y, x + width - 1, y + height - 1), fill=col)

    def drawPollutionMap(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.pollutionMem):
            for x, value in enumerate(row):
                self._maybeDrawRect(draw, self.getCI(10 + value), x * 6, y * 6, 6, 6)

    def drawCrimeMap(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.crimeMem):
            for x, value in enumerate(row):
                self._maybeDrawRect(draw, self.getCI(value), x * 6, y * 6, 6, 6)

    def drawPopDensity(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.popDensity):
            for x, value in enumerate(row):
                self._maybeDrawRect(draw, self.getCI(value), x * 6, y * 6, 6, 6)

    def drawRateOfGrowth(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.rateOGMem):
            for x, value in enumerate(row):
                self._maybeDrawRect(
                    draw, self.getCI_rog(value), x * 24, y * 24, 24, 24
                )

    def drawFireRadius(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.fireRate):
            for x, value in enumerate(row):
                self._maybeDrawRect(draw, self.getCI(value), x * 24, y * 24, 24, 24)

    def drawPoliceRadius(self, draw) -> None:  # noqa: N802
        for y, row in enumerate(self.engine.policeMapEffect):
            for x, value in enumerate(row):
                self._maybeDrawRect(draw, self.getCI(value), x * 24, y * 24, 24, 24)

    # ------------------------------------------------------------------
    # Overlays por tile
    # ------------------------------------------------------------------
    def _fill_tile(self, img, x: int, y: int, color) -> None:
        draw = ImageDraw.Draw(img)
        draw.rectangle(
            (
                x * self.TILE_WIDTH,
                y * self.TILE_HEIGHT,
                x * self.TILE_WIDTH + self.TILE_WIDTH - 1,
                y * self.TILE_HEIGHT + self.TILE_HEIGHT - 1,
            ),
            fill=color,
        )

    def checkPower(self, img, x: int, y: int, rawTile: int) -> int:  # noqa: N802
        tile = rawTile & LOMASK

        if tile <= 63:
            return tile
        if tc.isZoneCenter(tile):
            color = self.POWERED if (rawTile & tc.PWRBIT) != 0 else self.UNPOWERED
        elif tc.isConductive(tile):
            color = self.CONDUCTIVE
        else:
            return tc.DIRT

        self._fill_tile(img, x, y, _hex_color(color))
        return -1

    def checkLandValueOverlay(self, img, xpos: int, ypos: int, tile: int) -> int:  # noqa: N802
        value = self.engine.getLandValue(xpos, ypos)
        color = self.getCI(value)
        if color is None:
            return tile
        self._fill_tile(img, xpos, ypos, color)
        return CLEAR

    def checkTrafficOverlay(self, img, xpos: int, ypos: int, tile: int) -> int:  # noqa: N802
        density = self.engine.getTrafficDensity(xpos, ypos)
        color = self.getCI(density)
        if color is None:
            return tile
        self._fill_tile(img, xpos, ypos, color)
        return CLEAR

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def paintTile(self, img, x: int, y: int, tile: int) -> None:  # noqa: N802
        """Copia a miniatura 3x3 de ``tile`` para a imagem de destino."""
        if tile < 0:
            return
        tile_img = self.tileImages.getPilTileImage(tile)
        if tile_img is None:
            return
        if tile_img.size != (self.TILE_WIDTH, self.TILE_HEIGHT):
            tile_img = tile_img.resize((self.TILE_WIDTH, self.TILE_HEIGHT))
        img.paste(tile_img.convert("RGB"), (x * self.TILE_WIDTH, y * self.TILE_HEIGHT))

    def _render_base(self):
        width = self.engine.getWidth()
        height = self.engine.getHeight()
        img = Image.new(
            "RGB",
            (width * self.TILE_WIDTH, height * self.TILE_HEIGHT),
            (0, 0, 0),
        )

        state = self.mapState
        get_raw = getattr(self.engine, "getTileRaw", None)
        for y in range(height):
            for x in range(width):
                # getTileRaw preserva PWRBIT, necessário para POWER_OVERLAY.
                raw = get_raw(x, y) if get_raw is not None else self.engine.getTile(x, y)
                tile = raw & LOMASK

                if state == MapState.RESIDENTIAL:
                    if tc.isZoneAny(tile) and not tc.isResidentialZoneAny(tile):
                        tile = tc.DIRT
                elif state == MapState.COMMERCIAL:
                    if tc.isZoneAny(tile) and not tc.isCommercialZone(tile):
                        tile = tc.DIRT
                elif state == MapState.INDUSTRIAL:
                    if tc.isZoneAny(tile) and not tc.isIndustrialZone(tile):
                        tile = tc.DIRT
                elif state == MapState.POWER_OVERLAY:
                    tile = self.checkPower(img, x, y, raw)
                elif state in (MapState.TRANSPORT, MapState.TRAFFIC_OVERLAY):
                    if (
                        tc.isConstructed(tile)
                        and not tc.isRoadAny(tile)
                        and not tc.isRailAny(tile)
                    ):
                        tile = tc.DIRT
                    if state == MapState.TRAFFIC_OVERLAY:
                        tile = self.checkTrafficOverlay(img, x, y, tile)
                elif state == MapState.LANDVALUE_OVERLAY:
                    tile = self.checkLandValueOverlay(img, x, y, tile)

                if tile != -1:
                    self.paintTile(img, x, y, tile)

        draw = ImageDraw.Draw(img)
        if state == MapState.POLICE_OVERLAY:
            self.drawPoliceRadius(draw)
        elif state == MapState.FIRE_OVERLAY:
            self.drawFireRadius(draw)
        elif state == MapState.CRIME_OVERLAY:
            self.drawCrimeMap(draw)
        elif state == MapState.POLLUTE_OVERLAY:
            self.drawPollutionMap(draw)
        elif state == MapState.GROWTHRATE_OVERLAY:
            self.drawRateOfGrowth(draw)
        elif state == MapState.POPDEN_OVERLAY:
            self.drawPopDensity(draw)

        return img

    def paintComponent(self, event=None) -> None:  # noqa: N802
        """Redesenha o minimapa (equivalente ao ``paintComponent``)."""
        if self.engine is None:
            return

        if not _PIL_AVAILABLE:
            self._paint_fallback()
            self._draw_view_rects()
            return

        if self._base_dirty or self._base_cache is None:
            self._base_cache = self._render_base()
            self._base_dirty = False
            self._update_photo()

        self._draw_view_rects()

    def _update_photo(self) -> None:
        if ImageTk is None or self._base_cache is None:
            return
        try:
            self._photo = ImageTk.PhotoImage(self._base_cache)
        except Exception as exc:  # sem root Tk
            raise RuntimeError(
                "É necessário um root Tkinter antes de desenhar o minimapa"
            ) from exc

        if self._image_item is None:
            self._image_item = self.create_image(
                0, 0, anchor="nw", image=self._photo, tags=("minimap",)
            )
        else:
            self.itemconfigure(self._image_item, image=self._photo)
        self.tag_lower("minimap")

    def _paint_fallback(self) -> None:
        """Desenho simplificado sem Pillow: um rectângulo por tile."""
        for item in self.find_withtag("minimap-fallback"):
            self.delete(item)

        width = self.engine.getWidth()
        height = self.engine.getHeight()
        for y in range(height):
            for x in range(width):
                tile = self.engine.getTile(x, y) & LOMASK
                hue = (tile * 47) % 360
                color = f"#{int(60 + (hue % 160)):02x}{int(80 + (hue % 120)):02x}{int(90 + ((hue * 3) % 120)):02x}"
                self.create_rectangle(
                    x * self.TILE_WIDTH,
                    y * self.TILE_HEIGHT,
                    x * self.TILE_WIDTH + self.TILE_WIDTH,
                    y * self.TILE_HEIGHT + self.TILE_HEIGHT,
                    fill=color,
                    outline="",
                    tags=("minimap-fallback",),
                )

    def repaint(self) -> None:
        """Agenda uma repintura (coalescendo vários eventos num só ciclo)."""
        if self._repaint_pending:
            return
        self._repaint_pending = True
        try:
            self.after_idle(self._do_repaint)
        except tk.TclError:
            self._repaint_pending = False

    def _do_repaint(self) -> None:
        self._repaint_pending = False
        try:
            if self.winfo_exists():
                self.paintComponent()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Sincronização do viewport
    # ------------------------------------------------------------------
    def _visible_rect(self, cv: "OverlayMapView.ConnectedView") -> CityRect:
        scroll = cv.scrollPane
        if scroll is not None:
            try:
                viewport = scroll.getViewport()
                return viewport.getViewRect()
            except Exception:
                pass
        view = cv.view
        if view is None:
            return CityRect(0, 0, 0, 0)
        if hasattr(view, "get_visible_rect"):
            return view.get_visible_rect()
        try:
            return CityRect(
                int(view.canvasx(0)),
                int(view.canvasy(0)),
                max(1, view.winfo_width()),
                max(1, view.winfo_height()),
            )
        except Exception:
            return CityRect(0, 0, 0, 0)

    def getViewRect(self, cv: "OverlayMapView.ConnectedView") -> CityRect:  # noqa: N802
        raw = self._visible_rect(cv)
        tile_size = cv.view.getTileSize() if cv.view is not None else 16
        if tile_size <= 0:
            tile_size = 16
        return CityRect(
            raw.x * self.TILE_WIDTH // tile_size,
            raw.y * self.TILE_HEIGHT // tile_size,
            raw.width * self.TILE_WIDTH // tile_size,
            raw.height * self.TILE_HEIGHT // tile_size,
        )

    def _view_extent(self, cv: "OverlayMapView.ConnectedView") -> CityDimension:
        if cv.view is not None and hasattr(cv.view, "get_viewport_extent"):
            return cv.view.get_viewport_extent()
        try:
            return cv.scrollPane.getViewport().getExtentSize()
        except Exception:
            return CityDimension(0, 0)

    def _view_size(self, cv: "OverlayMapView.ConnectedView") -> CityDimension:
        if cv.view is not None and hasattr(cv.view, "get_view_size"):
            return cv.view.get_view_size()
        try:
            return cv.scrollPane.getViewport().getViewSize()
        except Exception:
            return CityDimension(0, 0)

    def dragViewTo(self, p) -> None:  # noqa: N802
        """Centra o mapa principal no ponto ``p`` do minimapa."""
        if not self.views:
            return

        cv = self.views[0]
        view = cv.view
        if view is None:
            return

        px, py = _point_xy(p)
        extent = self._view_extent(cv)
        map_size = self._view_size(cv)
        tile_size = view.getTileSize()

        nx = px * tile_size // self.TILE_WIDTH - extent.width // 2
        ny = py * tile_size // self.TILE_HEIGHT - extent.height // 2
        nx = max(0, min(nx, map_size.width - extent.width))
        ny = max(0, min(ny, map_size.height - extent.height))

        if hasattr(view, "set_view_position"):
            view.set_view_position(nx, ny)
        else:
            try:
                view.xview_moveto(nx / max(1, map_size.width))
                view.yview_moveto(ny / max(1, map_size.height))
            except Exception:
                pass

    def _draw_view_rects(self) -> None:
        self.delete("viewrect")
        rects: List[Tuple[int, int, int, int]] = []

        for cv in self.views:
            rect = self.getViewRect(cv)
            rects.append((rect.x, rect.y, rect.width, rect.height))
            for dx, dy, color in (
                (-2, -2, "#ffffff"),
                (0, 0, "#000000"),
                (-1, -1, "#ffff00"),
            ):
                self.create_rectangle(
                    rect.x + dx,
                    rect.y + dy,
                    rect.x + rect.width + 2 + dx,
                    rect.y + rect.height + 2 + dy,
                    outline=color,
                    fill="",
                    tags=("viewrect",),
                )

        self._last_view_rects = rects
        self.tag_raise("viewrect")

    def _sync_view_rects(self) -> None:
        rects = []
        for cv in self.views:
            rect = self.getViewRect(cv)
            rects.append((rect.x, rect.y, rect.width, rect.height))
        if rects != self._last_view_rects:
            self._draw_view_rects()

    def _schedule_poll(self) -> None:
        try:
            self._poll_id = self.after(200, self._poll)
        except tk.TclError:
            self._poll_id = None

    def _poll(self) -> None:
        self._poll_id = None
        try:
            if self.winfo_exists():
                self._sync_view_rects()
        except tk.TclError:
            return
        self._schedule_poll()

    def _on_destroy(self, _event=None) -> None:
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        self._repaint_pending = False

    # ------------------------------------------------------------------
    # Scrollable (paridade de API)
    # ------------------------------------------------------------------
    def getPreferredScrollableViewportSize(self) -> CityDimension:  # noqa: N802
        return CityDimension(120, 120)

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
            return self.TILE_HEIGHT
        return self.TILE_WIDTH

    # ------------------------------------------------------------------
    # MapListener
    # ------------------------------------------------------------------
    def mapOverlayDataChanged(self, overlayDataType: MapState) -> None:  # noqa: N802
        self._invalidate()
        self.repaint()

    def spriteMoved(self, sprite: "Sprite") -> None:  # noqa: N802
        return

    def tileChanged(self, xpos: int, ypos: int) -> None:  # noqa: N802
        self._invalidate()
        self.repaint()

    def wholeMapChanged(self) -> None:  # noqa: N802
        if self.engine is None:
            return
        self._invalidate()
        self._update_scrollregion()
        self.repaint()
        self.engine.calculateCenterMass()
        self.dragViewToCityCenter()

    # ------------------------------------------------------------------
    # Centro de massa / ligações
    # ------------------------------------------------------------------
    def dragViewToCityCenter(self) -> None:  # noqa: N802
        if self.engine is None:
            return
        self.dragViewTo(
            (
                self.TILE_WIDTH * self.engine.centerMassX + 1,
                self.TILE_HEIGHT * self.engine.centerMassY + 1,
            )
        )

    class ConnectedView:
        """Vínculo entre o minimapa e um ``MicropolisDrawingArea``."""

        def __init__(
            self,
            view: "MicropolisDrawingArea",
            scrollPane=None,
            parent: Optional["OverlayMapView"] = None,
        ) -> None:
            self.parent = parent
            self.view = view
            self.scrollPane = scrollPane
            self._bind_events()

        def _bind_events(self) -> None:
            if self.view is None or not hasattr(self.view, "bind"):
                return
            for sequence in (
                "<Configure>",
                "<ButtonRelease-1>",
                "<B1-Motion>",
                "<ButtonRelease-2>",
                "<B2-Motion>",
                "<MouseWheel>",
                "<ButtonRelease-3>",
            ):
                try:
                    self.view.bind(sequence, self.stateChanged, add="+")
                except Exception:
                    pass

        def stateChanged(self, ev=None) -> None:  # noqa: N802
            if self.parent is not None:
                self.parent._sync_view_rects()

    def connectView(self, view: "MicropolisDrawingArea", scrollPane=None) -> None:  # noqa: N802
        # MainWindow pode criar o minimapa antes do motor; ao ligar a vista
        # principal, adopta-se o motor dela.
        if self.engine is None:
            engine = getattr(view, "m", None)
            if engine is not None:
                self.setEngine(engine)

        cv = OverlayMapView.ConnectedView(view, scrollPane, parent=self)
        self.views.append(cv)
        self._draw_view_rects()

    # ------------------------------------------------------------------
    # Mouse
    # ------------------------------------------------------------------
    def _onMousePressed(self, ev) -> None:  # noqa: N802
        if getattr(ev, "num", 1) == 1:
            self.dragViewTo((ev.x, ev.y))

    def _onMouseDragged(self, ev) -> None:  # noqa: N802
        self.dragViewTo((ev.x, ev.y))

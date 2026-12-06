"""Painel retrátil de notificações e consulta de zonas.

Equivalente ao ``NotificationPane`` do MicropolisJ.  Mostra mensagens da
cidade com uma miniatura do mapa ou a ficha de status de um tile consultado.
"""

from __future__ import annotations

import re
import tkinter as tk
from typing import TYPE_CHECKING, Any, Optional

from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.zone_status import ZoneStatus

if TYPE_CHECKING:  # pragma: no cover
    from micropolisj.engine.micropolis import Micropolis


# ----------------------------------------------------------------------
# Internacionalização
# ----------------------------------------------------------------------
class _Bundle:
    def __init__(self, data: dict[str, str]) -> None:
        self._data = data

    def getString(self, key: str) -> str:  # noqa: N802
        return self._data.get(key, key)


_BUNDLES: dict[str, Any] = {}


def _get_bundle(name: str):
    if name in _BUNDLES:
        return _BUNDLES[name]

    attr = {
        "GuiStrings": "strings",
        "CityStrings": "cityStrings",
        "CityMessages": "cityMessageStrings",
        "StatusMessages": "statusStrings",
    }.get(name)
    try:
        from micropolisj.gui.main_window import MainWindow

        bundle = getattr(MainWindow, attr, None) if attr else None
        if bundle is not None:
            _BUNDLES[name] = bundle
            return bundle
    except Exception:
        pass

    data: dict[str, str] = {}
    try:
        from micropolisj.resources import strings_dir

        with open(strings_dir() / f"{name}.properties", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line[0] in "#!" or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                data[key.strip()] = value.strip()
    except OSError:
        pass

    bundle = _Bundle(data)
    _BUNDLES[name] = bundle
    return bundle


def _get(bundle, key: str) -> str:
    getter = getattr(bundle, "getString", None)
    if getter is not None:
        try:
            return str(getter(key))
        except Exception:
            pass
    if isinstance(bundle, dict):
        return str(bundle.get(key, key))
    return key


def _parse_color(value: str) -> str:
    """Converte as cores dos bundles em formato aceito pelo Tk."""
    parser = None
    try:
        from micropolisj.gui.color_parser import ColorParser

        parser = getattr(ColorParser, "parseColor", None)
    except Exception:
        try:
            from micropolisj.gui.color_parser import parseColor as parser  # type: ignore
        except Exception:
            parser = None

    if parser is not None:
        try:
            result = parser(value)
            if isinstance(result, str):
                if result.startswith("#") and len(result) >= 7:
                    return result[:7]
                return result
            if isinstance(result, (tuple, list)) and len(result) >= 3:
                return "#%02x%02x%02x" % (
                    int(result[0]),
                    int(result[1]),
                    int(result[2]),
                )
        except Exception:
            pass

    if value.startswith("#") and len(value) >= 7:
        return value[:7]
    if value.startswith("rgba(") and value.endswith(")"):
        try:
            parts = [p.strip() for p in value[5:-1].split(",")]
            return "#%02x%02x%02x" % (
                int(parts[0]),
                int(parts[1]),
                int(parts[2]),
            )
        except Exception:
            pass
    return "#000000"


def _html_to_text(value: str) -> str:
    value = re.sub(r"(?i)<br\s*/?>", "\n", value)
    value = re.sub(r"(?i)</p\s*>", "\n", value)
    value = re.sub(r"<[^>]+>", "", value)
    return value.strip()


class NotificationPane(tk.Frame):
    """Painel de notificações e de consulta de zonas."""

    VIEWPORT_SIZE = (160, 160)
    QUERY_COLOR = "#ffa500"  # new Color(255,165,0)

    def __init__(self, engine=None, master=None, **kwargs) -> None:
        # Aceita ``NotificationPane(engine, master)`` e a ordem usada pela
        # janela principal, ``NotificationPane(master, engine)``.
        if isinstance(engine, tk.Misc) and not isinstance(master, tk.Misc):
            engine, master = master, engine
        super().__init__(master, **kwargs)

        self.strings = _get_bundle("GuiStrings")
        self.mstrings = _get_bundle("CityMessages")
        self.s_strings = _get_bundle("StatusMessages")
        self.infoPane: Optional[tk.Widget] = None
        self._shown = False

        self.headerLbl = tk.Label(
            self,
            relief=tk.RAISED,
            bd=1,
            anchor="center",
            bg="#d9d9d9",
        )
        self.headerLbl.pack(side=tk.TOP, fill=tk.X)

        dismissBtn = tk.Button(
            self,
            text=_get(self.strings, "notification.dismiss"),
            command=self.onDismissClicked,
        )
        dismissBtn.pack(side=tk.BOTTOM, fill=tk.X)

        self.mainPane = tk.Frame(self)
        self.mainPane.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        viewportContainer = tk.Frame(self.mainPane, bd=1, relief=tk.SOLID)
        viewportContainer.pack(side=tk.LEFT, padx=4, pady=8)
        viewportContainer.pack_propagate(False)
        viewportContainer.configure(
            width=self.VIEWPORT_SIZE[0] + 2,
            height=self.VIEWPORT_SIZE[1] + 2,
        )

        self.mapViewport = tk.Frame(
            viewportContainer,
            width=self.VIEWPORT_SIZE[0],
            height=self.VIEWPORT_SIZE[1],
            bg="black",
        )
        self.mapViewport.pack(fill=tk.BOTH, expand=True)
        self.mapViewport.pack_propagate(False)

        self.mapView = self._makeMapView(engine)

        self.pack_forget()

    # ------------------------------------------------------------------
    def _makeMapView(self, engine: Optional["Micropolis"]) -> tk.Widget:
        """Cria uma visão de mapa; usa ``OverlayMapView`` quando disponível."""
        widget: tk.Widget
        try:
            from micropolisj.gui.overlay_map_view import OverlayMapView

            widget = OverlayMapView(engine, master=self.mapViewport)
        except Exception:
            widget = tk.Canvas(
                self.mapViewport,
                width=self.VIEWPORT_SIZE[0],
                height=self.VIEWPORT_SIZE[1],
                bg="black",
                highlightthickness=0,
            )
        widget.pack(fill=tk.BOTH, expand=True)
        return widget

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            if not self.winfo_manager():
                self.pack(fill=tk.X)
            self._shown = True
        else:
            self.pack_forget()
            self._shown = False

    def onDismissClicked(self) -> None:  # noqa: N802
        self.setVisible(False)

    # ------------------------------------------------------------------
    def setPicture(
        self,
        engine: Optional["Micropolis"],
        xpos: int,
        ypos: int,
    ) -> None:  # noqa: N802
        setEngine = getattr(self.mapView, "setEngine", None)
        if callable(setEngine):
            try:
                setEngine(engine)
            except Exception:
                pass

        # Se a visão for rolável, centraliza no tile informado.
        getTileBounds = getattr(self.mapView, "getTileBounds", None)
        if callable(getTileBounds):
            try:
                rect = getTileBounds(xpos, ypos)
                width, height = self.VIEWPORT_SIZE
                self._centerOn(
                    rect.x + rect.width / 2 - width / 2,
                    rect.y + rect.height / 2 - height / 2,
                )
            except Exception:
                pass

    def _centerOn(self, x: float, y: float) -> None:
        getTileSize = getattr(self.mapView, "getTileSize", None)
        tileSize = 16
        if callable(getTileSize):
            try:
                tileSize = int(getTileSize())
            except Exception:
                pass

        # ``OverlayMapView`` usa 3 pixels por tile; para uma visão maior,
        # apenas move a origem quando o widget suporta ``xview_moveto``.
        for name, value in (("xview_moveto", x), ("yview_moveto", y)):
            move = getattr(self.mapViewport, name, None)
            if callable(move):
                try:
                    total = max(1.0, self.mapViewport.winfo_width() * tileSize / 3.0)
                    move(max(0.0, value / total))
                except Exception:
                    pass

    # ------------------------------------------------------------------
    def showMessage(
        self,
        engine: Optional["Micropolis"],
        msg: MicropolisMessage,
        xpos: int,
        ypos: int,
    ) -> None:  # noqa: N802
        self.setPicture(engine, xpos, ypos)
        self._clearInfo()

        name = getattr(msg, "name", str(msg))
        self.headerLbl.configure(text=_get(self.mstrings, name + ".title"))
        self.headerLbl.configure(
            bg=_parse_color(_get(self.mstrings, name + ".color"))
        )

        detail = _html_to_text(_get(self.mstrings, name + ".detail"))
        myLabel = tk.Label(
            self.mainPane,
            text=detail,
            justify=tk.LEFT,
            anchor="nw",
            wraplength=320,
        )
        myLabel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.infoPane = myLabel

        self.setVisible(True)

    def showZoneStatus(
        self,
        engine: Optional["Micropolis"],
        xpos: int,
        ypos: int,
        zone: ZoneStatus,
    ) -> None:  # noqa: N802
        self.headerLbl.configure(
            text=_get(self.strings, "notification.query_hdr"),
            bg=self.QUERY_COLOR,
        )

        buildingStr = (
            _get(self.s_strings, "zone." + str(zone.building))
            if zone.building != -1
            else ""
        )
        popDensityStr = _get(self.s_strings, "status." + str(zone.popDensity))
        landValueStr = _get(self.s_strings, "status." + str(zone.landValue))
        crimeLevelStr = _get(self.s_strings, "status." + str(zone.crimeLevel))
        pollutionStr = _get(self.s_strings, "status." + str(zone.pollution))
        growthRateStr = _get(self.s_strings, "status." + str(zone.growthRate))

        self.setPicture(engine, xpos, ypos)
        self._clearInfo()

        p = tk.Frame(self.mainPane)
        p.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.infoPane = p

        rows = [
            ("notification.zone_lbl", buildingStr),
            ("notification.density_lbl", popDensityStr),
            ("notification.value_lbl", landValueStr),
            ("notification.crime_lbl", crimeLevelStr),
            ("notification.pollution_lbl", pollutionStr),
            ("notification.growth_lbl", growthRateStr),
        ]
        for row, (labelKey, value) in enumerate(rows):
            tk.Label(
                p,
                text=_get(self.strings, labelKey),
                anchor="w",
            ).grid(row=row, column=0, sticky="w", padx=(0, 8))
            tk.Label(p, text=value, anchor="w").grid(
                row=row, column=1, sticky="w"
            )

        p.columnconfigure(1, weight=1)
        p.rowconfigure(len(rows), weight=1)
        self.setVisible(True)

    def _clearInfo(self) -> None:
        if self.infoPane is not None:
            try:
                self.infoPane.destroy()
            except tk.TclError:
                pass
            self.infoPane = None

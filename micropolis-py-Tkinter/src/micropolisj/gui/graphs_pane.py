"""Gráficos históricos da cidade.

Equivalente ao ``GraphsPane`` do MicropolisJ, com janelas de 10 e 120 anos.
O desenho vetorial do Swing foi traduzido para itens de ``tk.Canvas``.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound

if TYPE_CHECKING:  # pragma: no cover
    from micropolisj.engine.micropolis import Micropolis

try:  # A interface pode não existir durante a conversão incremental.
    from micropolisj.engine.micropolis import Micropolis as _MicropolisBase

    _ListenerBase = _MicropolisBase.Listener
    CENSUSRATE = _MicropolisBase.CENSUSRATE
except Exception:  # pragma: no cover
    _ListenerBase = object
    # Taxa de amostragem do censo (mesmo valor de Micropolis.CENSUSRATE).
    CENSUSRATE = 4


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
    """Converte ``#RRGGBB``/``rgba(...)`` em uma cor aceita pelo Tk."""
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
                return result
            if isinstance(result, (tuple, list)) and len(result) >= 3:
                return "#%02x%02x%02x" % (int(result[0]), int(result[1]), int(result[2]))
        except Exception:
            pass

    if value.startswith("#") and len(value) == 7:
        return value
    if value.startswith("rgba(") and value.endswith(")"):
        try:
            parts = [p.strip() for p in value[5:-1].split(",")]
            r, g, b = (int(parts[0]), int(parts[1]), int(parts[2]))
            return "#%02x%02x%02x" % (r, g, b)
        except Exception:
            pass
    return "#000000"


class TimePeriod(Enum):
    TEN_YEARS = "TEN_YEARS"
    ONETWENTY_YEARS = "ONETWENTY_YEARS"


class GraphData(Enum):
    RESPOP = "RESPOP"
    COMPOP = "COMPOP"
    INDPOP = "INDPOP"
    MONEY = "MONEY"
    CRIME = "CRIME"
    POLLUTION = "POLLUTION"


class GraphsPane(tk.Frame, _ListenerBase):
    """Painel de séries históricas da cidade."""

    LEFT_MARGIN = 4
    RIGHT_MARGIN = 4
    TOP_MARGIN = 2
    BOTTOM_MARGIN = 2
    LEGEND_PADDING = 6

    def __init__(self, engine=None, master=None, **kwargs) -> None:
        # Aceita ``GraphsPane(engine, master)`` e ``GraphsPane(master, engine)``.
        if isinstance(engine, tk.Misc) and not isinstance(master, tk.Misc):
            engine, master = master, engine
        super().__init__(master, **kwargs)

        self.engine = engine
        self.strings = _get_bundle("GuiStrings")
        self.dataBtns: dict[GraphData, tk.BooleanVar] = {}

        if self.engine is not None and hasattr(self.engine, "addListener"):
            self.engine.addListener(self)

        dismissBtn = tk.Button(
            self,
            text=_get(self.strings, "dismiss_graph"),
            command=self.onDismissClicked,
        )
        dismissBtn.pack(side=tk.BOTTOM, fill=tk.X)

        b1 = tk.Frame(self)
        b1.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        toolsPane = tk.Frame(b1)
        toolsPane.pack(side=tk.LEFT, fill=tk.Y, padx=2, pady=2)

        self.periodVar = tk.IntVar(value=0)
        self.tenYearsBtn = tk.Radiobutton(
            toolsPane,
            text=_get(self.strings, "ten_years"),
            variable=self.periodVar,
            value=0,
            indicatoron=False,
            command=lambda: self.setTimePeriod(TimePeriod.TEN_YEARS),
        )
        self.tenYearsBtn.grid(row=0, column=0, columnspan=2, sticky="ew", pady=1)

        self.onetwentyYearsBtn = tk.Radiobutton(
            toolsPane,
            text=_get(self.strings, "onetwenty_years"),
            variable=self.periodVar,
            value=1,
            indicatoron=False,
            command=lambda: self.setTimePeriod(TimePeriod.ONETWENTY_YEARS),
        )
        self.onetwentyYearsBtn.grid(row=1, column=0, columnspan=2, sticky="ew", pady=1)

        # A área de gráficos é criada antes dos botões porque o comando dos
        # checkbuttons referencia ``self.graphArea``.
        self.graphArea = self.GraphArea(self, b1)

        positions = [
            (GraphData.RESPOP, 2, 0),
            (GraphData.COMPOP, 3, 0),
            (GraphData.INDPOP, 4, 0),
            (GraphData.MONEY, 2, 1),
            (GraphData.CRIME, 3, 1),
            (GraphData.POLLUTION, 4, 1),
        ]
        for graph, row, col in positions:
            btn = self.makeDataBtn(graph)
            btn.grid(
                row=row,
                column=col,
                sticky="ew",
                padx=1,
                pady=1,
                in_=toolsPane,
            )

        self.graphArea.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Configuração inicial: 10 anos, Dinheiro e Poluição ativos.
        self.setTimePeriod(TimePeriod.TEN_YEARS)
        self.dataBtns[GraphData.MONEY].set(True)
        self.dataBtns[GraphData.POLLUTION].set(True)

    # ------------------------------------------------------------------
    def setEngine(self, newEngine: Optional["Micropolis"]) -> None:  # noqa: N802
        if self.engine is not None and hasattr(self.engine, "removeListener"):
            self.engine.removeListener(self)
        self.engine = newEngine
        if self.engine is not None:
            if hasattr(self.engine, "addListener"):
                self.engine.addListener(self)
            self.graphArea.repaint()

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            if not self.winfo_manager():
                self.pack(fill=tk.BOTH, expand=True)
        else:
            self.pack_forget()

    def onDismissClicked(self) -> None:  # noqa: N802
        self.setVisible(False)

    # ------------------------------------------------------------------
    # Micropolis.Listener
    # ------------------------------------------------------------------
    def cityMessage(self, message: MicropolisMessage, loc: CityLocation) -> None:  # noqa: N802
        pass

    def citySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
        pass

    def demandChanged(self) -> None:  # noqa: N802
        pass

    def evaluationChanged(self) -> None:  # noqa: N802
        pass

    def fundsChanged(self) -> None:  # noqa: N802
        pass

    def optionsChanged(self) -> None:  # noqa: N802
        pass

    def censusChanged(self) -> None:  # noqa: N802
        self.graphArea.repaint()

    # ------------------------------------------------------------------
    def makeDataBtn(self, graph: GraphData) -> tk.Checkbutton:  # noqa: N802
        label = _get(self.strings, "graph_label." + graph.name)
        color = _parse_color(_get(self.strings, "graph_color." + graph.name))
        var = tk.BooleanVar(value=False)
        self.dataBtns[graph] = var
        return tk.Checkbutton(
            self,
            text=label,
            variable=var,
            command=self.graphArea.repaint,
            fg=color,
            anchor="w",
        )

    def getHistoryMax(self) -> int:  # noqa: N802
        maximum = 0
        for graph in GraphData:
            for pos in range(240):
                maximum = max(maximum, self.getHistoryValue(graph, pos))
        return maximum

    def getHistoryValue(self, graph: GraphData, pos: int) -> int:  # noqa: N802
        if self.engine is None:
            return 0
        history = getattr(self.engine, "history", None)
        if history is None:
            return 0
        attr = {
            GraphData.RESPOP: "res",
            GraphData.COMPOP: "com",
            GraphData.INDPOP: "ind",
            GraphData.MONEY: "money",
            GraphData.CRIME: "crime",
            GraphData.POLLUTION: "pollution",
        }[graph]
        values = getattr(history, attr, None)
        if values is None or pos < 0 or pos >= len(values):
            return 0
        return int(values[pos])

    def setTimePeriod(self, period: TimePeriod) -> None:  # noqa: N802
        self.periodVar.set(1 if period == TimePeriod.ONETWENTY_YEARS else 0)
        self.tenYearsBtn.configure(
            relief=tk.SUNKEN if period == TimePeriod.TEN_YEARS else tk.RAISED
        )
        self.onetwentyYearsBtn.configure(
            relief=tk.SUNKEN if period == TimePeriod.ONETWENTY_YEARS else tk.RAISED
        )
        self.graphArea.repaint()

    # ------------------------------------------------------------------
    class GraphArea(tk.Canvas):
        """Área de plotagem das séries, com grade, curvas e legendas."""

        def __init__(self, outer: "GraphsPane", master=None, **kwargs) -> None:
            kwargs.setdefault("width", 420)
            kwargs.setdefault("height", 240)
            kwargs.setdefault("bg", "white")
            kwargs.setdefault("highlightthickness", 1)
            kwargs.setdefault("highlightbackground", "#666666")
            super().__init__(master, **kwargs)
            self.outer = outer
            self._pending = False
            self._font = tkfont.nametofont("TkDefaultFont")
            self.bind("<Configure>", lambda _evt: self.repaint())

        def repaint(self) -> None:
            if self._pending:
                return
            self._pending = True
            try:
                self.after_idle(self._doRepaint)
            except tk.TclError:
                self._pending = False
                self.paintComponent()

        def _doRepaint(self) -> None:
            self._pending = False
            self.paintComponent()

        # Mantém o nome do método Java.
        def paintComponent(self, _gr=None) -> None:  # noqa: N802
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self.delete("all")

            width = max(1, self.winfo_width())
            height = max(1, self.winfo_height())
            self.create_rectangle(0, 0, width, height, fill="white", outline="")

            engine = self.outer.engine
            if engine is None:
                return

            fm = self._font
            lineHeight = fm.metrics("linespace")
            ascent = fm.metrics("ascent")

            strings = self.outer.strings
            maxLabelWidth = 0
            for gd in GraphData:
                adv = fm.measure(_get(strings, "graph_label." + gd.name))
                maxLabelWidth = max(maxLabelWidth, adv)

            leftEdge = self.outer.LEFT_MARGIN
            topEdge = self.outer.TOP_MARGIN + lineHeight * 2
            bottomEdge = height - self.outer.BOTTOM_MARGIN
            rightEdge = (
                width
                - self.outer.RIGHT_MARGIN
                - maxLabelWidth
                - self.outer.LEGEND_PADDING
            )
            if rightEdge <= leftEdge or bottomEdge <= topEdge:
                return

            self.create_line(leftEdge, topEdge, rightEdge, topEdge, fill="black")
            self.create_line(leftEdge, bottomEdge, rightEdge, bottomEdge, fill="black")

            isOneTwenty = self.outer.periodVar.get() == 1
            unitPeriod = 12 * CENSUSRATE if isOneTwenty else CENSUSRATE
            hashPeriod = 10 * unitPeriod if isOneTwenty else 12 * unitPeriod
            history = getattr(engine, "history", None)
            cityTime = int(getattr(history, "cityTime", 0)) if history else 0
            startTime = (int(cityTime / unitPeriod) - 119) * unitPeriod

            xInterval = (rightEdge - leftEdge) / 120.0
            for i in range(120):
                t = startTime + i * unitPeriod
                if hashPeriod == 0 or t % hashPeriod != 0:
                    continue
                year = 1900 + int(t / (12 * CENSUSRATE))
                numHashes = int(t / hashPeriod)
                x = round(leftEdge + i * xInterval)
                y = (
                    self.outer.TOP_MARGIN
                    + (lineHeight if numHashes % 2 == 0 else 0)
                    + ascent
                )
                self.create_text(x, y, text=str(year), anchor="n", fill="black")
                self.create_line(x, topEdge, x, bottomEdge, fill="black")

            H = 239 if isOneTwenty else 119
            scale = max(256.0, float(self.outer.getHistoryMax()))
            paths: dict[GraphData, list[float]] = {}
            pointsByGraph: dict[GraphData, list[tuple[float, float]]] = {}

            for gd in GraphData:
                if not self.outer.dataBtns[gd].get():
                    continue
                points: list[tuple[float, float]] = []
                for i in range(120):
                    xp = leftEdge + i * xInterval
                    value = self.outer.getHistoryValue(gd, H - i)
                    yp = bottomEdge - value * (bottomEdge - topEdge) / scale
                    points.append((xp, yp))
                pointsByGraph[gd] = points
                paths[gd] = [points[-1][0], points[-1][1]] if points else [0.0, 0.0]

            # Ordena de baixo para cima (maior Y primeiro) para empilhar legendas.
            myGraphs = sorted(
                pointsByGraph.keys(),
                key=lambda g: -paths[g][1],
            )

            lbottom = bottomEdge
            for gd in myGraphs:
                points = pointsByGraph[gd]
                if not points:
                    continue
                labelStr = _get(strings, "graph_label." + gd.name)
                color = _parse_color(_get(strings, "graph_color." + gd.name))

                flat = [coord for point in points for coord in point]
                self.create_line(*flat, fill=color, width=2)

                x = rightEdge + self.outer.LEGEND_PADDING
                y = round(points[-1][1] + ascent / 2)
                y = min(lbottom, y)
                lbottom = y - ascent

                # Sombra colorida (dois deslocamentos) e texto preto.
                self.create_text(x - 1, y, text=labelStr, anchor="w", fill=color)
                self.create_text(x, y - 1, text=labelStr, anchor="w", fill=color)
                self.create_text(x, y, text=labelStr, anchor="w", fill="black")

"""Indicador RCI (demanda Residencial, Comercial e Industrial).

Equivalente ao componente Swing ``DemandIndicator``.  Em Tkinter é um
``tk.Canvas`` que desenha a imagem de fundo ``demandg.png`` e três barras
verticais proporcionais às válvulas do motor.
"""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING, Optional

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound
from micropolisj.resources import resource_path

if TYPE_CHECKING:  # pragma: no cover - apenas para anotação
    from micropolisj.engine.micropolis import Micropolis

try:  # A interface pode não existir durante a conversão incremental.
    from micropolisj.engine.micropolis import Micropolis as _MicropolisBase

    _ListenerBase = _MicropolisBase.Listener
except Exception:  # pragma: no cover
    _ListenerBase = object


class DemandIndicator(tk.Canvas, _ListenerBase):
    """Medidor clássico de demanda R/C/I."""

    # Dimensões da imagem ``demandg.png`` (39x47 no recurso original).
    MY_SIZE = (39, 47)

    UPPER_EDGE = 19
    LOWER_EDGE = 28
    MAX_LENGTH = 16
    RES_LEFT = 8
    COM_LEFT = 17
    IND_LEFT = 26
    BAR_WIDTH = 6

    _backgroundCache: Optional[tk.PhotoImage] = None

    def __init__(self, master=None, **kwargs) -> None:
        kwargs.setdefault("width", self.MY_SIZE[0])
        kwargs.setdefault("height", self.MY_SIZE[1])
        kwargs.setdefault("highlightthickness", 0)
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("bg", "black")
        super().__init__(master, **kwargs)

        self.engine: Optional["Micropolis"] = None
        self.backgroundImage = self.loadImage("/demandg.png")
        self._redrawPending = False
        self.bind("<Configure>", lambda _evt: self.redraw())

    # ------------------------------------------------------------------
    # Recursos gráficos
    # ------------------------------------------------------------------
    @staticmethod
    def loadImage(resourceName: str) -> Optional[tk.PhotoImage]:  # noqa: N802
        """Carrega uma imagem do projeto como ``tk.PhotoImage``."""
        try:
            image = tk.PhotoImage(file=str(resource_path(resourceName)))
        except Exception:
            return None
        DemandIndicator._backgroundCache = image
        return image

    def getMinimumSize(self):  # noqa: N802
        return self.MY_SIZE

    def getPreferredSize(self):  # noqa: N802
        return self.MY_SIZE

    def getMaximumSize(self):  # noqa: N802
        return self.MY_SIZE

    # ------------------------------------------------------------------
    # Motor observado
    # ------------------------------------------------------------------
    def setEngine(self, newEngine: Optional["Micropolis"]) -> None:  # noqa: N802
        if self.engine is not None and hasattr(self.engine, "removeListener"):
            self.engine.removeListener(self)

        self.engine = newEngine

        if self.engine is not None and hasattr(self.engine, "addListener"):
            self.engine.addListener(self)
        self.repaint()

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def repaint(self) -> None:
        """Agenda uma repintura, como o ``repaint()`` do Swing."""
        if self._redrawPending:
            return
        self._redrawPending = True
        try:
            self.after_idle(self._doRepaint)
        except tk.TclError:
            self._redrawPending = False
            self.redraw()

    def _doRepaint(self) -> None:
        self._redrawPending = False
        self.redraw()

    def paintComponent(self, _gr=None) -> None:  # noqa: N802
        """Equivalente ao ``paintComponent`` do Swing."""
        self.redraw()

    def redraw(self) -> None:
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.delete("all")

        if self.backgroundImage is not None:
            self.create_image(0, 0, image=self.backgroundImage, anchor="nw")

        if self.engine is None:
            return

        # Barra residencial
        resValve = self._getValve("getResValve", "resValve")
        ry0 = self.LOWER_EDGE if resValve <= 0 else self.UPPER_EDGE
        ry1 = ry0 - int(resValve / 100)
        if ry1 - ry0 > self.MAX_LENGTH:
            ry1 = ry0 + self.MAX_LENGTH
        if ry1 - ry0 < -self.MAX_LENGTH:
            ry1 = ry0 - self.MAX_LENGTH

        # Barra comercial
        comValve = self._getValve("getComValve", "comValve")
        cy0 = self.LOWER_EDGE if comValve <= 0 else self.UPPER_EDGE
        cy1 = cy0 - int(comValve / 100)

        # Barra industrial
        indValve = self._getValve("getIndValve", "indValve")
        iy0 = self.LOWER_EDGE if indValve <= 0 else self.UPPER_EDGE
        iy1 = iy0 - int(indValve / 100)

        self._drawBar(self.RES_LEFT, ry0, ry1, "green")
        self._drawBar(self.COM_LEFT, cy0, cy1, "blue")
        self._drawBar(self.IND_LEFT, iy0, iy1, "yellow")

    def _getValve(self, methodName: str, attrName: str) -> int:  # noqa: N802
        method = getattr(self.engine, methodName, None)
        if method is not None:
            try:
                return int(method())
            except Exception:
                pass
        return int(getattr(self.engine, attrName, 0))

    def _drawBar(self, left: int, y0: int, y1: int, color: str) -> None:  # noqa: N802
        if y0 == y1:
            return
        top = min(y0, y1)
        height = abs(y1 - y0)
        self.create_rectangle(
            left,
            top,
            left + self.BAR_WIDTH - 1,
            top + height,
            fill=color,
            outline="black",
        )

    # ------------------------------------------------------------------
    # Micropolis.Listener
    # ------------------------------------------------------------------
    def demandChanged(self) -> None:  # noqa: N802
        self.repaint()

    def cityMessage(self, message: MicropolisMessage, loc: CityLocation) -> None:  # noqa: N802
        pass

    def citySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
        pass

    def censusChanged(self) -> None:  # noqa: N802
        pass

    def evaluationChanged(self) -> None:  # noqa: N802
        pass

    def fundsChanged(self) -> None:  # noqa: N802
        pass

    def optionsChanged(self) -> None:  # noqa: N802
        pass

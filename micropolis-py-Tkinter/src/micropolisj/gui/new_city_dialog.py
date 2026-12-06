"""Diálogo de criação/carregamento de cidade.

Equivalente ao ``NewCityDialog`` do MicropolisJ.  Permite pré-visualizar
terrenos gerados por ``MapGenerator``, navegar entre mapas, escolher o nível
de dificuldade, carregar um arquivo ``.cty`` e iniciar a partida.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import filedialog
from typing import TYPE_CHECKING, Any, Optional

from micropolisj.engine.game_level import GameLevel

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


def _extension() -> str:
    try:
        from micropolisj.gui.main_window import MainWindow

        value = getattr(MainWindow, "EXTENSION", None)
        if value:
            return str(value)
    except Exception:
        pass
    return "cty"


class NewCityDialog(tk.Toplevel):
    """Janela modal de criação de cidade."""

    def __init__(self, owner, showCancelOption: bool, **kwargs) -> None:  # noqa: N803
        super().__init__(owner, **kwargs)

        self.owner = owner
        self.strings = _get_bundle("GuiStrings")
        self.setTitle(_get(self.strings, "welcome.caption"))

        from micropolisj.engine.map_generator import MapGenerator
        from micropolisj.engine.micropolis import Micropolis

        self._Micropolis = Micropolis
        self._MapGenerator = MapGenerator

        self.previousMaps: list["Micropolis"] = []
        self.nextMaps: list["Micropolis"] = []
        self.levelBtns: dict[int, tk.Radiobutton] = {}

        p1 = tk.Frame(self, padx=20, pady=10)
        p1.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Gera o primeiro terreno para pré-visualização.
        self.engine = Micropolis()
        MapGenerator(self.engine).generateNewCity()

        self.mapPane = self._makeMapPane(p1)
        self.mapPane.pack(side=tk.LEFT)

        p2 = tk.Frame(p1)
        p2.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        levelBox = tk.Frame(p2, padx=10)
        levelBox.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.levelVar = tk.IntVar(master=self, value=GameLevel.MIN_LEVEL)
        for lev in range(GameLevel.MIN_LEVEL, GameLevel.MAX_LEVEL + 1):
            radioBtn = tk.Radiobutton(
                levelBox,
                text=_get(self.strings, "menu.difficulty." + str(lev)),
                variable=self.levelVar,
                value=lev,
                command=lambda level=lev: self.setGameLevel(level),
                anchor="w",
            )
            radioBtn.pack(side=tk.TOP, fill=tk.X)
            self.levelBtns[lev] = radioBtn
        self.setGameLevel(GameLevel.MIN_LEVEL)

        # Barra inferior de ações.
        buttonPane = tk.Frame(self)
        buttonPane.pack(side=tk.BOTTOM, fill=tk.X)

        btn = tk.Button(
            buttonPane,
            text=_get(self.strings, "welcome.previous_map"),
            command=self.onPreviousMapClicked,
            state=tk.DISABLED,
        )
        btn.pack(side=tk.LEFT, padx=2, pady=4)
        self.previousMapBtn = btn

        playBtn = tk.Button(
            buttonPane,
            text=_get(self.strings, "welcome.play_this_map"),
            command=self.onPlayClicked,
        )
        playBtn.pack(side=tk.LEFT, padx=2, pady=4)

        tk.Button(
            buttonPane,
            text=_get(self.strings, "welcome.next_map"),
            command=self.onNextMapClicked,
        ).pack(side=tk.LEFT, padx=2, pady=4)

        tk.Button(
            buttonPane,
            text=_get(self.strings, "welcome.load_city"),
            command=self.onLoadCityClicked,
        ).pack(side=tk.LEFT, padx=2, pady=4)

        if showCancelOption:
            tk.Button(
                buttonPane,
                text=_get(self.strings, "welcome.cancel"),
                command=self.onCancelClicked,
            ).pack(side=tk.LEFT, padx=2, pady=4)
        else:
            tk.Button(
                buttonPane,
                text=_get(self.strings, "welcome.quit"),
                command=self.onQuitClicked,
            ).pack(side=tk.LEFT, padx=2, pady=4)

        self.bind("<Return>", lambda _evt: self.onPlayClicked())
        self.bind("<Escape>", lambda _evt: self.dispose())
        self.protocol("WM_DELETE_WINDOW", self.dispose)

        if owner is not None:
            try:
                self.transient(owner)
            except Exception:
                pass

        self.update_idletasks()

    # ------------------------------------------------------------------
    def _makeMapPane(self, parent: tk.Widget) -> tk.Widget:  # noqa: N802
        try:
            from micropolisj.gui.overlay_map_view import OverlayMapView

            return OverlayMapView(self.engine, master=parent)
        except Exception:
            canvas = tk.Canvas(
                parent,
                width=240,
                height=240,
                bg="#336633",
                highlightthickness=1,
                highlightbackground="#666666",
            )
            canvas.create_text(
                120,
                120,
                text="Map preview",
                fill="white",
            )
            return canvas

    def setTitle(self, title: str) -> None:  # noqa: N802
        self.title(title)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            self.deiconify()
        else:
            self.withdraw()

    def dispose(self) -> None:
        try:
            self.destroy()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    def onPreviousMapClicked(self) -> None:  # noqa: N802
        if not self.previousMaps:
            return

        self.nextMaps.append(self.engine)
        self.engine = self.previousMaps.pop()
        self._setMapEngine(self.engine)

        self.previousMapBtn.configure(
            state=tk.NORMAL if self.previousMaps else tk.DISABLED
        )

    def onNextMapClicked(self) -> None:  # noqa: N802
        if not self.nextMaps:
            m = self._Micropolis()
            self._MapGenerator(m).generateNewCity()
            self.nextMaps.append(m)

        self.previousMaps.append(self.engine)
        self.engine = self.nextMaps.pop()
        self._setMapEngine(self.engine)

        self.previousMapBtn.configure(state=tk.NORMAL)

    def _setMapEngine(self, engine: "Micropolis") -> None:  # noqa: N802
        setEngine = getattr(self.mapPane, "setEngine", None)
        if callable(setEngine):
            try:
                setEngine(engine)
            except Exception:
                pass

    def onLoadCityClicked(self) -> None:  # noqa: N802
        try:
            extension = _extension()
            fileName = filedialog.askopenfilename(  # noqa: N806
                parent=self,
                title=_get(self.strings, "welcome.load_city"),
                filetypes=[
                    (_get(self.strings, "cty_file"), "*." + extension),
                    ("All files", "*.*"),
                ],
            )
            if fileName:
                newEngine = self._Micropolis()
                newEngine.load(fileName)
                self.startPlaying(newEngine, fileName)
        except Exception as exc:  # noqa: BLE001 - equivale ao catch(Exception)
            print(exc, file=sys.stderr)
            try:
                from tkinter import messagebox

                messagebox.showerror(
                    _get(self.strings, "main.error_caption"),
                    str(exc),
                    parent=self,
                )
            except Exception:
                pass

    def startPlaying(self, newEngine: "Micropolis", fileName) -> None:  # noqa: N802
        win = self.owner if self.owner is not None else self.master
        if win is not None and hasattr(win, "setEngine"):
            win.setEngine(newEngine)
            try:
                win.currentFile = fileName
            except Exception:
                pass
            makeClean = getattr(win, "makeClean", None)  # noqa: N802
            if callable(makeClean):
                makeClean()
        self.dispose()

    def onPlayClicked(self) -> None:  # noqa: N802
        self.engine.setGameLevel(self.getSelectedGameLevel())
        self.engine.setFunds(GameLevel.getStartingFunds(self.engine.gameLevel))
        self.startPlaying(self.engine, None)

    def onCancelClicked(self) -> None:  # noqa: N802
        self.dispose()

    def onQuitClicked(self) -> None:  # noqa: N802
        sys.exit(0)

    # ------------------------------------------------------------------
    def getSelectedGameLevel(self) -> int:  # noqa: N802
        try:
            return int(self.levelVar.get())
        except (tk.TclError, ValueError):
            return GameLevel.MIN_LEVEL

    def setGameLevel(self, level: int) -> None:  # noqa: N802
        for lev, button in self.levelBtns.items():
            if lev == level:
                button.select()
            else:
                button.deselect()
        self.levelVar.set(level)

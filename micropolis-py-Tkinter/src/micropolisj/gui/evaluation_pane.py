"""Painel de avaliação anual da cidade.

Equivalente ao ``EvaluationPane`` do MicropolisJ.  Exibe opinião pública,
estatísticas demográficas e a pontuação da cidade, atualizando-se quando o
motor dispara ``evaluationChanged``.
"""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING, Any, Optional

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_problem import CityProblem
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound

if TYPE_CHECKING:  # pragma: no cover
    from micropolisj.engine.micropolis import Micropolis

try:  # A interface pode não existir durante a conversão incremental.
    from micropolisj.engine.micropolis import Micropolis as _MicropolisBase

    _ListenerBase = _MicropolisBase.Listener
except Exception:  # pragma: no cover
    _ListenerBase = object


# ----------------------------------------------------------------------
# Internacionalização (ResourceBundle)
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

        path = strings_dir() / f"{name}.properties"
        with open(path, encoding="utf-8") as fh:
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


def _format_funds(funds: int) -> str:
    try:
        from micropolisj.gui.main_window import MainWindow

        formatter = getattr(MainWindow, "formatFunds", None)
        if formatter is not None:
            return formatter(int(funds))
    except Exception:
        pass
    return "${:,}".format(int(funds))


def _format_percent(fraction: float) -> str:
    return f"{fraction * 100:g}%"


class EvaluationPane(tk.Frame, _ListenerBase):
    """Painel com opinião pública, estatísticas e pontuação da cidade."""

    def __init__(self, _engine=None, master=None, **kwargs) -> None:
        # Aceita tanto ``EvaluationPane(engine, master)`` (ordem Java)
        # quanto ``EvaluationPane(master, engine)`` usada pela janela principal.
        if isinstance(_engine, tk.Misc) and not isinstance(master, tk.Misc):
            _engine, master = master, _engine
        super().__init__(master, **kwargs)

        self.engine: Optional["Micropolis"] = None
        self.gstrings = _get_bundle("GuiStrings")

        dismissBtn = tk.Button(
            self,
            text=_get(self.gstrings, "dismiss-evaluation"),
            command=self.onDismissClicked,
        )
        dismissBtn.pack(side=tk.BOTTOM, fill=tk.X)

        b1 = tk.Frame(self)
        b1.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        publicPane = self.makePublicOpinionPane()
        publicPane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        separator = tk.Frame(b1, width=1, bd=0, bg="#999999")
        separator.pack(side=tk.LEFT, fill=tk.Y, padx=4)

        statsPane = self.makeStatisticsPane()
        statsPane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.setEngine(_engine)

    # ------------------------------------------------------------------
    def setEngine(self, newEngine: Optional["Micropolis"]) -> None:  # noqa: N802
        if self.engine is not None and hasattr(self.engine, "removeListener"):
            self.engine.removeListener(self)
        self.engine = newEngine
        if self.engine is not None:
            if hasattr(self.engine, "addListener"):
                self.engine.addListener(self)
            self.loadEvaluation()

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            if not self.winfo_manager():
                self.pack(fill=tk.BOTH, expand=True)
        else:
            self.pack_forget()

    def onDismissClicked(self) -> None:  # noqa: N802
        self.setVisible(False)

    # ------------------------------------------------------------------
    # Construção da interface
    # ------------------------------------------------------------------
    def makePublicOpinionPane(self) -> tk.Frame:  # noqa: N802
        me = tk.Frame(self)

        headerLbl = tk.Label(
            me,
            text=_get(self.gstrings, "public-opinion"),
            font=("TkDefaultFont", 10, "bold"),
            anchor="n",
        )
        headerLbl.grid(row=0, column=0, columnspan=2, sticky="n", pady=(0, 3))

        tk.Label(
            me,
            text=_get(self.gstrings, "public-opinion-1"),
            anchor="n",
            justify=tk.CENTER,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=3)

        tk.Label(
            me,
            text=_get(self.gstrings, "public-opinion-2"),
            anchor="n",
            justify=tk.CENTER,
        ).grid(row=4, column=0, columnspan=2, sticky="ew", pady=3)

        tk.Label(
            me,
            text=_get(self.gstrings, "public-opinion-yes"),
            anchor="e",
        ).grid(row=2, column=0, sticky="e", padx=(0, 4))

        tk.Label(
            me,
            text=_get(self.gstrings, "public-opinion-no"),
            anchor="e",
        ).grid(row=3, column=0, sticky="e", padx=(0, 4))

        self.yesLbl = tk.Label(me, anchor="w")
        self.yesLbl.grid(row=2, column=1, sticky="w", padx=(4, 0))
        self.noLbl = tk.Label(me, anchor="w")
        self.noLbl.grid(row=3, column=1, sticky="w", padx=(4, 0))

        # Até quatro problemas mais votados.
        NUM_PROBS = 4
        self.voterProblemLbl = []
        self.voterCountLbl = []
        for i in range(NUM_PROBS):
            row = 5 + i
            problemLbl = tk.Label(me, anchor="e")
            problemLbl.grid(row=row, column=0, sticky="e", padx=(0, 4))
            countLbl = tk.Label(me, anchor="w")
            countLbl.grid(row=row, column=1, sticky="w", padx=(4, 0))
            self.voterProblemLbl.append(problemLbl)
            self.voterCountLbl.append(countLbl)

        me.columnconfigure(0, weight=1)
        me.columnconfigure(1, weight=1)
        me.rowconfigure(999, weight=1)
        return me

    def makeStatisticsPane(self) -> tk.Frame:  # noqa: N802
        me = tk.Frame(self)

        headerLbl = tk.Label(
            me,
            text=_get(self.gstrings, "statistics-head"),
            font=("TkDefaultFont", 10, "bold"),
            anchor="n",
        )
        headerLbl.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 3))

        tk.Label(
            me,
            text=_get(self.gstrings, "city-score-head"),
            anchor="w",
        ).grid(row=20, column=0, columnspan=2, sticky="ew", pady=(9, 3))

        self.popLbl = self._addStatRow(me, 1, "stats-population")
        self.deltaLbl = self._addStatRow(me, 2, "stats-net-migration")

        # Linha adicional "(last year)" sem valor associado.
        tk.Label(
            me,
            text=_get(self.gstrings, "stats-last-year"),
            anchor="e",
        ).grid(row=3, column=0, sticky="e", padx=(0, 4))
        tk.Label(me, text="").grid(row=3, column=1, sticky="w", padx=(4, 0))

        self.assessLbl = self._addStatRow(me, 4, "stats-assessed-value")
        self.cityClassLbl = self._addStatRow(me, 5, "stats-category")
        self.gameLevelLbl = self._addStatRow(me, 6, "stats-game-level")

        self.scoreLbl = self._addStatRow(me, 21, "city-score-current")
        self.scoreDeltaLbl = self._addStatRow(me, 22, "city-score-change")

        me.columnconfigure(0, weight=1)
        me.columnconfigure(1, weight=1)
        me.rowconfigure(999, weight=1)
        return me

    def _addStatRow(self, parent: tk.Frame, row: int, labelKey: str) -> tk.Label:  # noqa: N802
        tk.Label(
            parent,
            text=_get(self.gstrings, labelKey),
            anchor="e",
        ).grid(row=row, column=0, sticky="e", padx=(0, 4))
        value = tk.Label(parent, anchor="w")
        value.grid(row=row, column=1, sticky="w", padx=(4, 0))
        return value

    # ------------------------------------------------------------------
    # Micropolis.Listener
    # ------------------------------------------------------------------
    def cityMessage(self, message: MicropolisMessage, loc: CityLocation) -> None:  # noqa: N802
        pass

    def citySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
        pass

    def censusChanged(self) -> None:  # noqa: N802
        pass

    def demandChanged(self) -> None:  # noqa: N802
        pass

    def fundsChanged(self) -> None:  # noqa: N802
        pass

    def optionsChanged(self) -> None:  # noqa: N802
        pass

    def evaluationChanged(self) -> None:  # noqa: N802
        self.loadEvaluation()

    # ------------------------------------------------------------------
    def loadEvaluation(self) -> None:  # noqa: N802
        if self.engine is None:
            return
        evaluation = getattr(self.engine, "evaluation", None)
        if evaluation is None:
            return

        cityStrings = _get_bundle("CityStrings")

        self.yesLbl.configure(text=_format_percent(0.01 * getattr(evaluation, "cityYes", 0)))
        self.noLbl.configure(text=_format_percent(0.01 * getattr(evaluation, "cityNo", 0)))

        problemOrder = getattr(evaluation, "problemOrder", []) or []
        problemVotes = getattr(evaluation, "problemVotes", {}) or {}
        for i, problemLbl in enumerate(self.voterProblemLbl):
            problem: Optional[CityProblem] = (
                problemOrder[i] if i < len(problemOrder) else None
            )
            numVotes = problemVotes.get(problem, 0) if problem is not None else 0

            if numVotes != 0:
                problemName = getattr(problem, "name", str(problem))
                problemLbl.configure(
                    text=_get(cityStrings, "problem." + problemName)
                )
                problemLbl.grid()
                self.voterCountLbl[i].configure(
                    text=_format_percent(0.01 * numVotes)
                )
                self.voterCountLbl[i].grid()
            else:
                problemLbl.grid_remove()
                self.voterCountLbl[i].grid_remove()

        self.popLbl.configure(text=f"{int(getattr(evaluation, 'cityPop', 0)):,}")
        self.deltaLbl.configure(text=f"{int(getattr(evaluation, 'deltaCityPop', 0)):,}")
        self.assessLbl.configure(
            text=_format_funds(getattr(evaluation, "cityAssValue", 0))
        )
        self.cityClassLbl.configure(
            text=self.getCityClassName(getattr(evaluation, "cityClass", 0))
        )
        self.gameLevelLbl.configure(
            text=self.getGameLevelName(getattr(self.engine, "gameLevel", 0))
        )
        self.scoreLbl.configure(
            text=f"{int(getattr(evaluation, 'cityScore', 0)):,}"
        )
        self.scoreDeltaLbl.configure(
            text=f"{int(getattr(evaluation, 'deltaCityScore', 0)):,}"
        )

    @staticmethod
    def getCityClassName(cityClass: int) -> str:  # noqa: N802
        return _get(_get_bundle("CityStrings"), "class." + str(cityClass))

    @staticmethod
    def getGameLevelName(gameLevel: int) -> str:  # noqa: N802
        return _get(_get_bundle("CityStrings"), "level." + str(gameLevel))

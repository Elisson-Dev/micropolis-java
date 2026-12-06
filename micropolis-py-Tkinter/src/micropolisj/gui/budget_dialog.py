"""Diálogo de orçamento anual da cidade.

Equivalente ao ``BudgetDialog`` do MicropolisJ.  Usa ``tk.Spinbox`` para a
alíquota de impostos e ``tk.Scale`` para os percentuais de financiamento de
estradas, polícia e bombeiros.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from typing import TYPE_CHECKING, Any, Optional

from micropolisj.engine.speed import Speed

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


def _format_funds(funds: int) -> str:
    try:
        from micropolisj.gui.main_window import MainWindow

        formatter = getattr(MainWindow, "formatFunds", None)
        if formatter is not None:
            return formatter(int(funds))
    except Exception:
        pass
    return "${:,}".format(int(funds))


def _format_game_date(cityTime: int) -> str:  # noqa: N802
    try:
        from micropolisj.gui.main_window import MainWindow

        formatter = getattr(MainWindow, "formatGameDate", None)
        if formatter is not None:
            return formatter(int(cityTime))
    except Exception:
        pass

    year = 1900 + int(cityTime / 48)
    month = (cityTime % 48) // 4 + 1
    day = (cityTime % 4) * 7 + 1
    try:
        date = datetime.date(year, month, day)
        return date.strftime("%b %Y")
    except ValueError:
        return f"{month:02d}/{year}"


class BudgetDialog(tk.Toplevel):
    """Janela de edição do orçamento municipal."""

    def __init__(self, owner, engine: "Micropolis", **kwargs) -> None:
        super().__init__(owner, **kwargs)

        self.engine = engine
        self.strings = _get_bundle("GuiStrings")
        self._updating = False

        self.setTitle(_get(self.strings, "budgetdlg.title"))
        self.origTaxRate = int(getattr(engine, "cityTax", 7))
        self.origRoadPct = float(getattr(engine, "roadPercent", 1.0))
        self.origFirePct = float(getattr(engine, "firePercent", 1.0))
        self.origPolicePct = float(getattr(engine, "policePercent", 1.0))

        # Controles de entrada.
        self.taxRateVar = tk.IntVar(master=self, value=7)
        self.roadFundVar = tk.IntVar(master=self, value=100)
        self.fireFundVar = tk.IntVar(master=self, value=100)
        self.policeFundVar = tk.IntVar(master=self, value=100)

        self.taxRateEntry = tk.Spinbox(
            self,
            from_=0,
            to=20,
            increment=1,
            width=5,
            textvariable=self.taxRateVar,
        )
        self.roadFundEntry = self._makeSlider(self.roadFundVar)
        self.fireFundEntry = self._makeSlider(self.fireFundVar)
        self.policeFundEntry = self._makeSlider(self.policeFundVar)

        self.taxRateVar.trace_add("write", lambda *_a: self.applyChange())
        for var in (self.roadFundVar, self.fireFundVar, self.policeFundVar):
            var.trace_add("write", lambda *_a: self.applyChange())

        # Opções.
        self.autoBudgetVar = tk.BooleanVar(
            master=self, value=bool(getattr(engine, "autoBudget", False))
        )
        self.pauseVar = tk.BooleanVar(
            master=self,
            value=getattr(engine, "simSpeed", None) == Speed.PAUSED,
        )
        self.autoBudgetBtn = tk.Checkbutton(
            self,
            text=_get(self.strings, "budgetdlg.auto_budget"),
            variable=self.autoBudgetVar,
            anchor="w",
        )
        self.pauseBtn = tk.Checkbutton(
            self,
            text=_get(self.strings, "budgetdlg.pause_game"),
            variable=self.pauseVar,
            anchor="w",
        )

        mainBox = tk.Frame(self)
        mainBox.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._mainBox = mainBox

        self.makeTaxPane().pack(side=tk.TOP, fill=tk.X)
        self._makeSeparator(mainBox).pack(side=tk.TOP, fill=tk.X)

        self.makeFundingRatesPane().pack(side=tk.TOP, fill=tk.X)
        self._makeSeparator(mainBox).pack(side=tk.TOP, fill=tk.X)

        self.makeBalancePane().pack(side=tk.TOP, fill=tk.X)
        self._makeSeparator(mainBox).pack(side=tk.TOP, fill=tk.X)

        self.makeOptionsPane().pack(side=tk.TOP, fill=tk.X)

        buttonPane = tk.Frame(self)
        buttonPane.pack(side=tk.BOTTOM, fill=tk.X)

        continueBtn = tk.Button(
            buttonPane,
            text=_get(self.strings, "budgetdlg.continue"),
            command=self.onContinueClicked,
        )
        continueBtn.pack(side=tk.LEFT, padx=4, pady=4)

        resetBtn = tk.Button(
            buttonPane,
            text=_get(self.strings, "budgetdlg.reset"),
            command=self.onResetClicked,
        )
        resetBtn.pack(side=tk.LEFT, padx=4, pady=4)

        self.loadBudgetNumbers(True)
        self.setAutoRequestFocus_compat(False)
        self.setDefaultCloseOperation_dispose()
        self.bind("<Escape>", lambda _evt: self.dispose())
        if owner is not None:
            try:
                self.transient(owner)
            except Exception:
                pass

    # ------------------------------------------------------------------
    def _makeSlider(self, variable: tk.IntVar) -> tk.Scale:  # noqa: N802
        return tk.Scale(
            self,
            from_=0,
            to=100,
            orient=tk.HORIZONTAL,
            showvalue=False,
            resolution=1,
            length=80,
            variable=variable,
        )

    @staticmethod
    def _makeSeparator(parent: tk.Widget) -> tk.Frame:  # noqa: N802
        return tk.Frame(parent, height=1, bd=0, bg="#999999")

    # ------------------------------------------------------------------
    def applyChange(self) -> None:  # noqa: N802
        if self._updating:
            return
        try:
            newTaxRate = int(self.taxRateVar.get())
            newRoadPct = int(self.roadFundVar.get())
            newPolicePct = int(self.policeFundVar.get())
            newFirePct = int(self.fireFundVar.get())
        except (tk.TclError, ValueError):
            return

        self.engine.cityTax = newTaxRate
        self.engine.roadPercent = newRoadPct / 100.0
        self.engine.policePercent = newPolicePct / 100.0
        self.engine.firePercent = newFirePct / 100.0

        self.loadBudgetNumbers(False)

    def loadBudgetNumbers(self, updateEntries: bool) -> None:  # noqa: N802
        if self.engine is None:
            return
        b = self.engine.generateBudget()
        if updateEntries:
            self._updating = True
            try:
                self.taxRateVar.set(int(getattr(b, "taxRate", 0)))
                self.roadFundVar.set(round(float(getattr(b, "roadPercent", 0.0)) * 100.0))
                self.policeFundVar.set(
                    round(float(getattr(b, "policePercent", 0.0)) * 100.0)
                )
                self.fireFundVar.set(round(float(getattr(b, "firePercent", 0.0)) * 100.0))
            finally:
                self._updating = False

        self.taxRevenueLbl.configure(text=_format_funds(getattr(b, "taxIncome", 0)))
        self.roadFundRequest.configure(text=_format_funds(getattr(b, "roadRequest", 0)))
        self.roadFundAlloc.configure(text=_format_funds(getattr(b, "roadFunded", 0)))
        self.policeFundRequest.configure(
            text=_format_funds(getattr(b, "policeRequest", 0))
        )
        self.policeFundAlloc.configure(
            text=_format_funds(getattr(b, "policeFunded", 0))
        )
        self.fireFundRequest.configure(text=_format_funds(getattr(b, "fireRequest", 0)))
        self.fireFundAlloc.configure(text=_format_funds(getattr(b, "fireFunded", 0)))

    @staticmethod
    def adjustSliderSize(slider: tk.Scale) -> None:  # noqa: N802
        slider.configure(length=80)

    # ------------------------------------------------------------------
    def setTitle(self, title: str) -> None:  # noqa: N802
        self.title(title)

    def setAutoRequestFocus_compat(self, value: bool) -> None:  # noqa: N802
        # Compatibilidade com o método refletivo do Java; no Tk não é preciso.
        pass

    def setDefaultCloseOperation_dispose(self) -> None:  # noqa: N802
        self.protocol("WM_DELETE_WINDOW", self.dispose)

    def dispose(self) -> None:
        try:
            self.destroy()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Construção das seções
    # ------------------------------------------------------------------
    def makeTaxPane(self) -> tk.Frame:  # noqa: N802
        pane = tk.Frame(self._mainBox)
        tk.Label(pane, text="", anchor="w").grid(row=0, column=0, sticky="w")
        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.tax_rate_hdr"),
            anchor="e",
        ).grid(row=0, column=1, sticky="e", padx=2)
        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.annual_receipts_hdr"),
            anchor="e",
        ).grid(row=0, column=2, sticky="e", padx=2)

        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.tax_revenue"),
            anchor="w",
        ).grid(row=1, column=0, sticky="w")
        self.taxRateEntry.grid(
            row=1, column=1, sticky="e", padx=2, pady=2, in_=pane
        )
        self.taxRevenueLbl = tk.Label(pane, anchor="e")
        self.taxRevenueLbl.grid(row=1, column=2, sticky="e", padx=2)

        pane.columnconfigure(0, weight=1)
        pane.columnconfigure(1, weight=1)
        pane.columnconfigure(2, weight=1)
        return pane

    def makeFundingRatesPane(self) -> tk.Frame:  # noqa: N802
        pane = tk.Frame(self._mainBox)

        tk.Label(pane, text="", anchor="w").grid(row=0, column=0, sticky="w")
        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.funding_level_hdr"),
            anchor="e",
        ).grid(row=0, column=1, sticky="e", padx=2)
        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.requested_hdr"),
            anchor="e",
        ).grid(row=0, column=2, sticky="e", padx=2)
        tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.allocation_hdr"),
            anchor="e",
        ).grid(row=0, column=3, sticky="e", padx=2)

        self.roadFundRequest = tk.Label(pane, anchor="e")
        self.roadFundAlloc = tk.Label(pane, anchor="e")
        self.policeFundRequest = tk.Label(pane, anchor="e")
        self.policeFundAlloc = tk.Label(pane, anchor="e")
        self.fireFundRequest = tk.Label(pane, anchor="e")
        self.fireFundAlloc = tk.Label(pane, anchor="e")

        rows = [
            ("budgetdlg.road_fund", self.roadFundEntry,
             self.roadFundRequest, self.roadFundAlloc),
            ("budgetdlg.police_fund", self.policeFundEntry,
             self.policeFundRequest, self.policeFundAlloc),
            ("budgetdlg.fire_fund", self.fireFundEntry,
             self.fireFundRequest, self.fireFundAlloc),
        ]
        for row, (labelKey, slider, requestLbl, allocLbl) in enumerate(rows, start=1):
            tk.Label(
                pane,
                text=_get(self.strings, labelKey),
                anchor="w",
            ).grid(row=row, column=0, sticky="w", pady=1)
            slider.grid(row=row, column=1, sticky="e", padx=2, in_=pane)
            requestLbl.grid(row=row, column=2, sticky="e", padx=2)
            allocLbl.grid(row=row, column=3, sticky="e", padx=2)

        pane.columnconfigure(0, weight=1)
        pane.columnconfigure(1, weight=1)
        pane.columnconfigure(2, weight=3)
        pane.columnconfigure(3, weight=3)
        return pane

    def makeOptionsPane(self) -> tk.Frame:  # noqa: N802
        pane = tk.Frame(self._mainBox)
        self.autoBudgetBtn.pack(in_=pane, side=tk.LEFT, fill=tk.X, expand=True)
        self.pauseBtn.pack(in_=pane, side=tk.LEFT, fill=tk.X, expand=True)
        return pane

    def makeBalancePane(self) -> tk.Frame:  # noqa: N802
        pane = tk.Frame(self._mainBox)

        headFont = ("TkDefaultFont", 9, "italic")
        thLbl = tk.Label(
            pane,
            text=_get(self.strings, "budgetdlg.period_ending"),
            anchor="w",
            fg="magenta",
            font=headFont,
        )
        thLbl.grid(row=0, column=0, sticky="w")

        labels = [
            "budgetdlg.cash_begin",
            "budgetdlg.taxes_collected",
            "budgetdlg.capital_expenses",
            "budgetdlg.operating_expenses",
            "budgetdlg.cash_end",
        ]
        for row, key in enumerate(labels, start=1):
            tk.Label(
                pane,
                text=_get(self.strings, key),
                anchor="w",
            ).grid(row=row, column=0, sticky="w")

        financialHistory = getattr(self.engine, "financialHistory", []) or []
        for i in range(2):
            if i + 1 >= len(financialHistory):
                break

            f = financialHistory[i]
            fPrior = financialHistory[i + 1]
            cashFlow = f.totalFunds - fPrior.totalFunds
            capExpenses = -(cashFlow - f.taxIncome + f.operatingExpenses)

            col = i + 1
            tk.Label(
                pane,
                text=_format_game_date(f.cityTime - 1),
                anchor="e",
                fg="magenta",
                font=headFont,
            ).grid(row=0, column=col, sticky="e", padx=4)

            values = [
                fPrior.totalFunds,
                f.taxIncome,
                capExpenses,
                f.operatingExpenses,
                f.totalFunds,
            ]
            for row, value in enumerate(values, start=1):
                tk.Label(
                    pane,
                    text=_format_funds(value),
                    anchor="e",
                ).grid(row=row, column=col, sticky="e", padx=4)

        pane.columnconfigure(0, weight=1)
        return pane

    # ------------------------------------------------------------------
    def onContinueClicked(self) -> None:  # noqa: N802
        autoBudget = bool(self.autoBudgetVar.get())
        if autoBudget != bool(getattr(self.engine, "autoBudget", False)):
            if hasattr(self.engine, "toggleAutoBudget"):
                self.engine.toggleAutoBudget()
            else:
                self.engine.autoBudget = autoBudget

        paused = bool(self.pauseVar.get())
        if paused and getattr(self.engine, "simSpeed", None) != Speed.PAUSED:
            self.engine.setSpeed(Speed.PAUSED)
        elif not paused and getattr(self.engine, "simSpeed", None) == Speed.PAUSED:
            self.engine.setSpeed(Speed.NORMAL)

        self.dispose()

    def onResetClicked(self) -> None:  # noqa: N802
        self.engine.cityTax = self.origTaxRate
        self.engine.roadPercent = self.origRoadPct
        self.engine.firePercent = self.origFirePct
        self.engine.policePercent = self.origPolicePct
        self.loadBudgetNumbers(True)

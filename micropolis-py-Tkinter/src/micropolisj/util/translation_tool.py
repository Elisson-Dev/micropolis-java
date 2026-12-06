"""Ferramenta gráfica de tradução (equivalente a ``TranslationTool``).

Versão ``tkinter`` da janela Swing original. Ela carrega os bundles em
:class:`StringsModel`, exibe/edita as traduções em
:class:`TranslatedStringsTable` e permite adicionar/remover locales, testar o
jogo com um locale e gravar os arquivos ``.properties``.
"""

from __future__ import annotations

import locale as _locale
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from micropolisj.resources import project_root
from micropolisj.util.strings_model import StringsModel
from micropolisj.util.translated_strings_table import TranslatedStringsTable


class TranslationTool(tk.Tk):
    """Janela principal da ferramenta de tradução."""

    def __init__(self) -> None:
        super().__init__()

        self.title("MicropolisJ Translation Tool")

        try:
            # Modelo carregando o conjunto base (code == None, coluna "C").
            self.stringsModel = StringsModel()
            self.stringsModel.addLocale(None)
        except OSError as e:
            messagebox.showerror("Error", str(e), parent=self)
            self.destroy()
            raise SystemExit(1)

        self.stringsTable = TranslatedStringsTable(self.stringsModel, self)
        self.stringsTable.pack(fill="both", expand=True)

        buttonPane = ttk.Frame(self, padding=(4, 4))
        buttonPane.pack(fill="x")

        addBtn = ttk.Button(buttonPane, text="Add Locale...",
                            command=self.onAddLocaleClicked)
        addBtn.pack(side="left", padx=2)

        self.removeBtn = ttk.Button(buttonPane, text="Remove Locale",
                                    command=self.onRemoveLocaleClicked)
        self.removeBtn.pack(side="left", padx=2)

        self.testBtn = ttk.Button(buttonPane, text="Test",
                                  command=self.onTestClicked)
        self.testBtn.pack(side="left", padx=2)

        self.submitBtn = ttk.Button(buttonPane, text="Submit",
                                    command=self.onSubmitClicked)
        self.submitBtn.pack(side="left", padx=2)

        self.updateButtonsEnabled()

        self.geometry("1000x600")
        self.protocol("WM_DELETE_WINDOW", self.closeWindow)

    # -- ações da janela ---------------------------------------------------

    def closeWindow(self) -> None:  # noqa: N802
        self.maybeSave()
        self.destroy()

    def getMicropolisJarFile(self) -> Path:  # noqa: N802
        """Equivalente Python: diretório raiz usado como ``classpath``."""
        return project_root()

    def onTestClicked(self) -> None:  # noqa: N802
        self.maybeSave()

        code = self.pickLocale(
            "Which locale do you want to test?",
            "Test Locale",
        )
        if code is None:
            return

        # Decompõe idioma[_PAIS[_variante]].
        parts = code.split("_")
        selLanguage = parts[0] if len(parts) >= 1 else ""
        selCountry = parts[1] if len(parts) >= 2 else ""
        selVariant = parts[2] if len(parts) >= 3 else ""

        src_dir = Path(__file__).resolve().parents[2]
        env = os.environ.copy()
        env["MICROPOLISJ_LOCALE"] = code
        env["MICROPOLISJ_IGNORE_LANGUAGE_PREF"] = "true"
        env["PYTHONPATH"] = os.pathsep.join(
            [str(src_dir), str(self.stringsModel.workingDirectory)]
            + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
        )
        if selLanguage:
            lang = selLanguage
            if selCountry:
                lang += "_" + selCountry
            if selVariant:
                lang += "." + selVariant
            env["LANGUAGE"] = selLanguage
            env["LANG"] = lang + ".UTF-8"

        try:
            subprocess.Popen(
                [sys.executable, "-m", "micropolisj.main"],
                cwd=str(project_root()),
                env=env,
            )
        except OSError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def maybeSave(self) -> None:  # noqa: N802
        try:
            self.stringsModel.save()
        except OSError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def onAddLocaleClicked(self) -> None:  # noqa: N802
        self.maybeSave()

        lastLanguage, lastCountry, lastVariant = self._defaultLocaleParts()
        values = self._askLocaleDetails(
            "Add Locale",
            lastLanguage,
            lastCountry,
            lastVariant,
        )
        if values is None:
            return

        lastLanguage, lastCountry, lastVariant = values
        try:
            if len(lastLanguage) == 0:
                raise ValueError("Language is required")

            code = lastLanguage
            if len(lastCountry) != 0:
                code += "_" + lastCountry
                if len(lastVariant) != 0:
                    code += "_" + lastVariant
            elif len(lastVariant) != 0:
                raise ValueError("Cannot specify variant without a country code.")

            self.stringsModel.addLocale(code)
            self.stringsTable.reload()
            self.updateButtonsEnabled()
        except (OSError, ValueError) as e:
            messagebox.showerror("Error", str(e), parent=self)

    def updateButtonsEnabled(self) -> None:  # noqa: N802
        count = len(self.stringsModel.getAllLocaleCodes())
        state = "normal" if count > 1 else "disabled"
        for button in (self.removeBtn, self.testBtn, self.submitBtn):
            button.configure(state=state)

    def pickLocale(self, message: str, dlgTitle: str) -> str | None:  # noqa: N802
        locales = [
            code for code in self.stringsModel.getAllLocaleCodes()
            if code is not None
        ]

        if len(locales) == 1:
            return locales[0]
        if len(locales) == 0:
            return None

        return self._askChoice(message, dlgTitle, locales, len(locales) - 1)

    def onRemoveLocaleClicked(self) -> None:  # noqa: N802
        self.maybeSave()
        code = self.pickLocale(
            "Which locale do you want to remove?",
            "Remove Locale",
        )
        if code is not None:
            self.stringsModel.removeLocale(code)
            self.stringsTable.reload()
            self.updateButtonsEnabled()

    def onSubmitClicked(self) -> None:  # noqa: N802
        self.maybeSave()
        code = self.pickLocale(
            "Which locale do you want to submit?",
            "Submit Locale",
        )
        if code is None:
            return

        msg = "Your translated strings have been saved to\n"
        msg += str(self.stringsModel.workingDirectory / "micropolisj") + "\n"
        msg += "as:\n"
        for file in self.stringsModel.FILES:
            msg += " * " + file + "_" + code + ".properties\n"
        msg += "\n"
        msg += "Submit these files to the Micropolis website\n"
        msg += "https://code.google.com/p/micropolis\n"
        msg += '(Open a new "Issue" and attach the files to the issue.)'

        messagebox.showinfo("Submit Locale", msg, parent=self)

    # -- diálogos auxiliares ----------------------------------------------

    @staticmethod
    def _defaultLocaleParts() -> tuple[str, str, str]:
        name = _locale.getlocale()[0] or os.environ.get("LC_ALL") \
            or os.environ.get("LANG") or ""
        name = name.split(".", 1)[0]
        parts = name.split("_") if name else [""]
        return (
            parts[0] if len(parts) >= 1 else "",
            parts[1] if len(parts) >= 2 else "",
            parts[2] if len(parts) >= 3 else "",
        )

    def _askLocaleDetails(
        self,
        title: str,
        language: str,
        country: str,
        variant: str,
    ) -> tuple[str, str, str] | None:
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.resizable(False, False)
        dlg.grab_set()

        ttk.Label(dlg, text="Language").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        lang_entry = ttk.Entry(dlg)
        lang_entry.insert(0, language)
        lang_entry.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(dlg, text="Country").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        country_entry = ttk.Entry(dlg)
        country_entry.insert(0, country)
        country_entry.grid(row=1, column=1, padx=6, pady=4)

        ttk.Label(dlg, text="Variant (optional)").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        variant_entry = ttk.Entry(dlg)
        variant_entry.insert(0, variant)
        variant_entry.grid(row=2, column=1, padx=6, pady=4)

        result: list[tuple[str, str, str] | None] = [None]

        def on_ok() -> None:
            result[0] = (
                lang_entry.get(),
                country_entry.get(),
                variant_entry.get(),
            )
            dlg.destroy()

        def on_cancel() -> None:
            dlg.destroy()

        buttons = ttk.Frame(dlg)
        buttons.grid(row=3, column=0, columnspan=2, pady=(4, 8))
        ttk.Button(buttons, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=on_cancel).pack(side="left", padx=4)

        dlg.bind("<Return>", lambda _e: on_ok())
        dlg.bind("<Escape>", lambda _e: on_cancel())
        self._centerWindow(dlg)
        lang_entry.focus_set()
        self.wait_window(dlg)
        return result[0]

    def _askChoice(
        self,
        message: str,
        title: str,
        choices: list[str],
        initial_index: int,
    ) -> str | None:
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.resizable(False, False)
        dlg.grab_set()

        ttk.Label(dlg, text=message).grid(row=0, column=0, padx=8, pady=(8, 4), sticky="w")
        combo = ttk.Combobox(dlg, values=choices, state="readonly", width=24)
        combo.current(initial_index)
        combo.grid(row=1, column=0, padx=8, pady=4)

        result: list[str | None] = [None]

        def on_ok() -> None:
            result[0] = combo.get()
            dlg.destroy()

        def on_cancel() -> None:
            dlg.destroy()

        buttons = ttk.Frame(dlg)
        buttons.grid(row=2, column=0, pady=(4, 8))
        ttk.Button(buttons, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=on_cancel).pack(side="left", padx=4)

        dlg.bind("<Return>", lambda _e: on_ok())
        dlg.bind("<Escape>", lambda _e: on_cancel())
        self._centerWindow(dlg)
        combo.focus_set()
        self.wait_window(dlg)
        return result[0]

    def _centerWindow(self, window: tk.Toplevel) -> None:  # noqa: N802
        window.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - window.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - window.winfo_height()) // 2
        window.geometry(f"+{max(x, 0)}+{max(y, 0)}")


def main() -> None:
    """Ponto de entrada independente da ferramenta de tradução."""
    TranslationTool().mainloop()


if __name__ == "__main__":
    main()

"""Histórico de mensagens da cidade.

Equivalente ao ``MessagesPane`` (``JTextPane`` somente leitura).  Cada aviso
disparado pelo motor é localizado em ``CityMessages`` e anexado ao final do
``tk.Text``.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from micropolisj.engine.micropolis_message import MicropolisMessage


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


class MessagesPane(tk.Text):
    """Painel rolável de mensagens da cidade (somente leitura)."""

    def __init__(self, master=None, **kwargs) -> None:
        kwargs.setdefault("wrap", tk.WORD)
        kwargs.setdefault("height", 6)
        kwargs.setdefault("state", tk.DISABLED)
        super().__init__(master, **kwargs)
        self.cityMessageStrings = _get_bundle("CityMessages")

    def appendCityMessage(self, message: MicropolisMessage) -> None:  # noqa: N802
        name = getattr(message, "name", str(message))
        self.appendMessageText(_get(self.cityMessageStrings, name))

    def appendMessageText(self, messageText: str) -> None:  # noqa: N802
        if not messageText:
            return
        wasDisabled = str(self.cget("state")) == str(tk.DISABLED)
        if wasDisabled:
            self.configure(state=tk.NORMAL)

        current = self.get("1.0", "end-1c")
        if current:
            self.insert(tk.END, "\n")
        self.insert(tk.END, messageText)
        self.see(tk.END)

        if wasDisabled:
            self.configure(state=tk.DISABLED)

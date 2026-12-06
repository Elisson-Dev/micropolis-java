"""Janela principal do MicropolisJ em Tkinter.

Equivalente a ``micropolisj.gui.MainWindow``.  A classe concentra os menus,
a barra de ferramentas, a área de desenho do mapa, o minimapa, os painéis de
mensagens/notificações/avaliação/gráficos e o laço de simulação.

Os componentes visuais específicos são importados tardiamente para evitar
dependências circulares enquanto os demais módulos da GUI são convertidos.
"""

from __future__ import annotations

import calendar
import importlib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Optional

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.city_rect import CityRect
from micropolisj.engine.disaster import Disaster
from micropolisj.engine.earthquake_listener import EarthquakeListener
from micropolisj.engine.game_level import GameLevel
from micropolisj.engine.map_state import MapState
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound
from micropolisj.engine.speed import Speed
from micropolisj.engine.tool_result import ToolResult
from micropolisj.resources import resource_path, strings_dir

try:  # O motor pode ainda não ter sido convertido.
    from micropolisj.engine.micropolis import Micropolis as _MicropolisClass
    _MicropolisListener = getattr(_MicropolisClass, "Listener", None)
except Exception:  # pragma: no cover - depende do andamento da conversão
    _MicropolisClass = None
    _MicropolisListener = None


class _FallbackListener:
    """Interface estrutural usada quando ``Micropolis.Listener`` não existe.

    Os métodos vazios permitem que ``MainWindow`` seja instanciada mesmo que o
    motor Python ainda não tenha sido gerado.  A classe não é abstrata para
    evitar que a janela fique inutilizável durante a conversão.
    """

    def cityMessage(self, message: Any, loc: Any) -> None:  # noqa: N802
        pass

    def citySound(self, sound: Any, loc: Any) -> None:  # noqa: N802
        pass

    def censusChanged(self) -> None:  # noqa: N802
        pass

    def demandChanged(self) -> None:  # noqa: N802
        pass

    def evaluationChanged(self) -> None:  # noqa: N802
        pass

    def fundsChanged(self) -> None:  # noqa: N802
        pass

    def optionsChanged(self) -> None:  # noqa: N802
        pass


_ListenerBase = _MicropolisListener if _MicropolisListener is not None else _FallbackListener


# ---------------------------------------------------------------------------
# Leitura de arquivos .properties (ResourceBundle)
# ---------------------------------------------------------------------------

_PROPERTY_ESCAPES = {
    "t": "\t",
    "n": "\n",
    "r": "\r",
    "f": "\f",
    "\\": "\\",
    " ": " ",
    ":": ":",
    "=": "=",
    "#": "#",
    "!": "!",
}


def _unescape_property(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch != "\\" or i + 1 >= n:
            out.append(ch)
            i += 1
            continue
        nxt = text[i + 1]
        if nxt == "u" and i + 5 < n:
            try:
                out.append(chr(int(text[i + 2 : i + 6], 16)))
                i += 6
                continue
            except ValueError:
                pass
        out.append(_PROPERTY_ESCAPES.get(nxt, nxt))
        i += 2
    return "".join(out)


def _split_property(line: str) -> tuple[str, str]:
    escaped = False
    for i, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch in "=:":
            return line[:i].strip(), line[i + 1 :].lstrip()
        if ch.isspace():
            j = i
            while j < len(line) and line[j].isspace():
                j += 1
            if j < len(line) and line[j] in "=:":
                return line[:i].strip(), line[j + 1 :].lstrip()
            return line[:i].strip(), line[j:]
    return line.strip(), ""


def _read_properties(path: Path) -> dict[str, str]:
    """Lê um arquivo ``.properties`` no formato aceito pelo Java."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    except UnicodeDecodeError:
        raw = path.read_text(encoding="utf-8", errors="replace")

    logical: list[str] = []
    pending = ""
    for physical in raw.splitlines():
        line = physical.rstrip("\r")
        if not pending and (not line.strip() or line.lstrip().startswith(("!", "#"))):
            continue
        if pending:
            line = line.lstrip()
        # Linhas de continuação terminam com uma barra ímpar.
        if line.endswith("\\") and not line.endswith("\\\\"):
            pending += line[:-1]
            continue
        logical.append(pending + line)
        pending = ""
    if pending:
        logical.append(pending)

    result: dict[str, str] = {}
    for line in logical:
        line = line.strip()
        if not line or line.startswith(("!", "#")):
            continue
        key, value = _split_property(line)
        if not key:
            continue
        result[_unescape_property(key)] = _unescape_property(value)
    return result


def _norm_language(code: Optional[str]) -> str:
    return (code or "").strip().replace("_", "-")


def _system_language_code() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var)
        if not value:
            continue
        value = value.split(".", 1)[0].strip()
        if not value or value in ("C", "POSIX"):
            continue
        return value.replace("_", "-")
    return "en"


def _language_tags(code: str) -> list[str]:
    norm = _norm_language(code)
    if not norm:
        return []
    tags = [norm, norm.lower()]
    base = norm.split("-", 1)[0].lower()
    if base not in tags:
        tags.append(base)
    # Mantém a ordem e remove duplicatas.
    seen: set[str] = set()
    out: list[str] = []
    for tag in tags:
        if tag and tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


def _bundle_files(base_name: str, code: str) -> list[Path]:
    directory = strings_dir()
    files: list[Path] = []
    base = directory / f"{base_name}.properties"
    if base.exists():
        files.append(base)
    for tag in _language_tags(code):
        for suffix in (".properties", ".utf8"):
            candidate = directory / f"{base_name}_{tag}{suffix}"
            if candidate.exists():
                files.append(candidate)
                return files
            # Nomes de arquivo podem estar em caixa mista (ex.: pt_BR).
            candidate = directory / f"{base_name}_{tag.replace('-', '_')}{suffix}"
            if candidate.exists():
                files.append(candidate)
                return files
    return files


class _StringBundle:
    """Substituto mínimo de ``java.util.ResourceBundle``."""

    def __init__(self, values: Optional[dict[str, str]] = None) -> None:
        self._values = dict(values or {})

    def getString(self, key: str) -> str:  # noqa: N802
        return self._values.get(key, key)

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self._values.get(key, default)

    def containsKey(self, key: str) -> bool:  # noqa: N802
        return key in self._values

    def keySet(self) -> set[str]:  # noqa: N802
        return set(self._values)

    def __contains__(self, key: object) -> bool:
        return key in self._values

    def __getitem__(self, key: str) -> str:
        return self._values[key]

    def __repr__(self) -> str:
        return f"_StringBundle({len(self._values)} keys)"


def _load_bundle(base_name: str, code: str) -> _StringBundle:
    values: dict[str, str] = {}
    for path in _bundle_files(base_name, code):
        values.update(_read_properties(path))
    return _StringBundle(values)


# ---------------------------------------------------------------------------
# Preferências do usuário (equivalente simplificado a java.util.prefs)
# ---------------------------------------------------------------------------

_PREFERENCES_LOCK = None


def _preferences_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "micropolisj" / "preferences.json"


def _read_preferences() -> dict[str, Any]:
    path = _preferences_path()
    try:
        with path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_preferences(data: dict[str, Any]) -> None:
    path = _preferences_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
    except OSError:
        pass


def _pref_get(key: str, default: Any = None) -> Any:
    return _read_preferences().get(key, default)


def _pref_put(key: str, value: Any) -> None:
    data = _read_preferences()
    data[key] = value
    _write_preferences(data)


# ---------------------------------------------------------------------------
# Formatação no estilo java.text.MessageFormat
# ---------------------------------------------------------------------------

_MESSAGE_TOKEN = re.compile(r"\{(\d+)(?:,([a-z]+)(?:,([^{}]+))?)?\}")


def _format_date_value(value: Any, style: str = "MMM yyyy") -> str:
    if isinstance(value, (tuple, list)) and len(value) >= 3:
        year, month, day = int(value[0]), int(value[1]), int(value[2])
    else:
        year, month, day = 1900, 1, 1

    months_pt = [
        "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
        "Jul", "Ago", "Set", "Out", "Nov", "Dez",
    ]
    months_fr = [
        "janv.", "févr.", "mars", "avr.", "mai", "juin",
        "juil.", "août", "sept.", "oct.", "nov.", "déc.",
    ]
    months_de = [
        "Jan", "Feb", "Mär", "Apr", "Mai", "Jun",
        "Jul", "Aug", "Sep", "Okt", "Nov", "Dez",
    ]
    months_sv = [
        "jan", "feb", "mar", "apr", "maj", "jun",
        "jul", "aug", "sep", "okt", "nov", "dec",
    ]
    lang = _norm_language(getattr(MainWindow, "currentLanguageCode", ""))
    base = (lang.split("-", 1)[0] if lang else "en").lower()
    table = {
        "pt": months_pt,
        "fr": months_fr,
        "de": months_de,
        "sv": months_sv,
    }.get(base)
    if table is None:
        table = list(calendar.month_abbr[1:])
    month_index = max(0, min(11, month - 1))

    result = style
    result = result.replace("yyyy", f"{year:04d}")
    result = result.replace("yy", f"{year % 100:02d}")
    result = result.replace("MMMM", table[month_index])
    result = result.replace("MMM", table[month_index])
    result = result.replace("MM", f"{month:02d}")
    result = result.replace("dd", f"{day:02d}")
    return result


def _format_message(pattern: str, *args: Any) -> str:
    def replace(match: re.Match[str]) -> str:
        index = int(match.group(1))
        if index >= len(args):
            return match.group(0)
        value = args[index]
        kind = match.group(2)
        style = match.group(3)
        if kind == "number":
            try:
                return f"{int(value):,}"
            except (TypeError, ValueError):
                return str(value)
        if kind == "date":
            return _format_date_value(value, style or "MMM yyyy")
        return str(value)

    return _MESSAGE_TOKEN.sub(replace, pattern)


class LanguageOption:
    """Descritor de um idioma disponível no menu ``Opções -> Idioma``."""

    def __init__(self, code: str, displayName: str) -> None:  # noqa: N803
        self.code = code
        self.displayName = displayName


# ---------------------------------------------------------------------------
# Janela principal
# ---------------------------------------------------------------------------


class MainWindow(tk.Tk, _ListenerBase, EarthquakeListener):
    """Janela principal e controlador da interface Tkinter do MicropolisJ."""

    EXTENSION = "cty"
    SOUNDS_PREF = "enable_sounds"
    LANGUAGE_PREF = "language"

    SYSTEM_DEFAULT_LOCALE = _system_language_code()
    NO_FALLBACK_CONTROL = object()

    SUPPORTED_LANGUAGES = [
        LanguageOption("en", "English"),
        LanguageOption("pt-BR", "Português (Brasil)"),
        LanguageOption("de", "Deutsch"),
        LanguageOption("fr", "Français"),
        LanguageOption("sv", "Svenska"),
    ]

    currentLanguageCode = ""
    strings: _StringBundle = _StringBundle()
    cityStrings: _StringBundle = _StringBundle()
    cityMessageStrings: _StringBundle = _StringBundle()
    statusStrings: _StringBundle = _StringBundle()
    PRODUCT_NAME = "MicropolisJ"
    appIcon = None

    # ------------------------------------------------------------------
    # Idiomas
    # ------------------------------------------------------------------
    @staticmethod
    def applySavedLanguage() -> None:  # noqa: N802
        saved = ""
        ignore = os.environ.get("MICROPOLISJ_IGNORE_LANGUAGE_PREF", "")
        if ignore.lower() not in ("1", "true", "yes"):
            saved = str(_pref_get(MainWindow.LANGUAGE_PREF, "") or "")
        MainWindow.applyLanguage(saved)

    @staticmethod
    def applyLanguage(langCode: str) -> None:  # noqa: N802
        normalized = _norm_language(langCode)
        bundle_code = normalized or MainWindow.SYSTEM_DEFAULT_LOCALE
        MainWindow.currentLanguageCode = normalized
        MainWindow.strings = _load_bundle("GuiStrings", bundle_code)
        MainWindow.cityStrings = _load_bundle("CityStrings", bundle_code)
        MainWindow.cityMessageStrings = _load_bundle("CityMessages", bundle_code)
        MainWindow.statusStrings = _load_bundle("StatusMessages", bundle_code)
        MainWindow.PRODUCT_NAME = MainWindow.strings.getString("PRODUCT")

    # ------------------------------------------------------------------
    # Construção / ciclo de vida
    # ------------------------------------------------------------------
    def __init__(self, engine: Any = None) -> None:
        super().__init__()

        self.engine = engine if engine is not None else self._new_engine()

        self.drawingArea: Any = None
        self.drawingAreaScroll: Any = None
        self.demandInd: Any = None
        self.messagesPane: Any = None
        self.mapLegendLbl: Any = None
        self.mapView: Any = None
        self.notificationPane: Any = None
        self.evaluationPane: Any = None
        self.graphsPane: Any = None
        self.dateLbl: Any = None
        self.fundsLbl: Any = None
        self.popLbl: Any = None
        self.currentToolLbl: Any = None
        self.currentToolCostLbl: Any = None
        self.toolBtns: dict[Any, Any] = {}
        self.mapStateMenuItems: dict[MapState, Any] = {}
        self.currentTool = None
        self.currentFile: Optional[Path] = None
        self.doSounds = bool(_pref_get(self.SOUNDS_PREF, True))
        self.dirty1 = False
        self.dirty2 = False
        self.lastSavedTime = 0.0
        self.autoBudgetPending = False

        self.toolStroke = None
        self.lastX = 0
        self.lastY = 0

        self.simTimer: Optional[str] = None
        self.shakeTimer: Optional[str] = None
        self.currentEarthquake: Optional[EarthquakeStepper] = None
        self._closing = False
        self._photo_cache: dict[str, Any] = {}
        self._toolbar_button_parent: Any = None
        self._map_legend_image: Any = None

        self._load_app_icon()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.closeWindow)

        self._wire_engine_components()
        self._register_self_listeners(self.engine)

        self.reloadFunds()
        self.reloadOptions()
        self.startTimer()
        self.updateDateLabel()
        self.makeClean()

    def _new_engine(self) -> Any:
        from micropolisj.engine.micropolis import Micropolis

        return Micropolis()

    def _load_app_icon(self) -> None:
        icon = self._load_photo("micropolism.png")
        if icon is not None:
            self.appIcon = icon
            try:
                self.iconphoto(True, icon)
            except tk.TclError:
                pass

    def _build_ui(self) -> None:
        self.title(self.PRODUCT_NAME)
        self.geometry("1100x720")
        self.minsize(800, 500)

        self.mapStateVar = tk.StringVar(master=self, value=MapState.ALL.name)
        self.body = tk.Frame(self)
        self.body.pack(fill="both", expand=True)

        self.makeMenu()
        self.leftPane = tk.Frame(self.body)
        self.leftPane.pack(side="left", fill="y", padx=(4, 0), pady=4)

        self.toolBar = self.makeToolbar()
        self.toolBar.pack(side="left", fill="y", padx=4, pady=4)

        self.centerPane = tk.Frame(self.body)
        self.centerPane.pack(side="left", fill="both", expand=True, padx=(0, 4), pady=4)
        self.centerPane.rowconfigure(0, weight=1)
        self.centerPane.columnconfigure(0, weight=1)

        self._build_drawing_area()
        self._build_left_pane()
        self._build_eval_graphs()
        self._bind_shortcuts()

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------
    def makeMenu(self) -> None:  # noqa: N802
        self.menuBar = tk.Menu(self)
        try:
            self.config(menu=self.menuBar)
        except tk.TclError:
            pass

        self.autoBudgetVar = tk.BooleanVar(
            master=self, value=bool(getattr(self.engine, "autoBudget", False))
        )
        self.autoBulldozeVar = tk.BooleanVar(
            master=self, value=bool(getattr(self.engine, "autoBulldoze", False))
        )
        self.disastersVar = tk.BooleanVar(
            master=self, value=not bool(getattr(self.engine, "noDisasters", False))
        )
        self.soundsVar = tk.BooleanVar(master=self, value=self.doSounds)
        self.priorityVar = tk.StringVar(
            master=self,
            value=getattr(getattr(self.engine, "simSpeed", Speed.NORMAL), "name", "NORMAL"),
        )
        self.difficultyVar = tk.IntVar(
            master=self, value=int(getattr(self.engine, "gameLevel", GameLevel.MIN_LEVEL))
        )
        self.languageVar = tk.StringVar(master=self, value=self.currentLanguageCode)

        # Jogo ---------------------------------------------------------
        gameMenu = self._add_menu(self.menuBar, "menu.game")
        self._add_menu_item(
            gameMenu, "command", self._t("menu.game.new"), "menu.game.new",
            self.onNewCityClicked,
        )
        self._add_menu_item(
            gameMenu, "command", self._t("menu.game.load"), "menu.game.load",
            self.onLoadGameClicked,
        )
        self._add_menu_item(
            gameMenu, "command", self._t("menu.game.save"), "menu.game.save",
            self.onSaveCityClicked,
        )
        self._add_menu_item(
            gameMenu, "command", self._t("menu.game.save_as"), "menu.game.save_as",
            self.onSaveCityAsClicked,
        )
        gameMenu.add_separator()
        self._add_menu_item(
            gameMenu, "command", self._t("menu.game.exit"), "menu.game.exit",
            self.closeWindow,
        )

        # Opções -------------------------------------------------------
        optionsMenu = self._add_menu(self.menuBar, "menu.options")
        levelMenu = self._add_menu(optionsMenu, "menu.difficulty")
        self.difficultyMenuItems: dict[int, Any] = {}
        for level in range(GameLevel.MIN_LEVEL, GameLevel.MAX_LEVEL + 1):
            item = self._add_menu_item(
                levelMenu,
                "radio",
                self._t(f"menu.difficulty.{level}"),
                f"menu.difficulty.{level}",
                lambda lev=level: self.onDifficultyClicked(lev),
                variable=self.difficultyVar,
                value=level,
            )
            self.difficultyMenuItems[level] = item

        self.autoBudgetMenuItem = self._add_menu_item(
            optionsMenu, "check", self._t("menu.options.auto_budget"),
            "menu.options.auto_budget", self.onAutoBudgetClicked,
            variable=self.autoBudgetVar,
        )
        self.autoBulldozeMenuItem = self._add_menu_item(
            optionsMenu, "check", self._t("menu.options.auto_bulldoze"),
            "menu.options.auto_bulldoze", self.onAutoBulldozeClicked,
            variable=self.autoBulldozeVar,
        )
        self.disastersMenuItem = self._add_menu_item(
            optionsMenu, "check", self._t("menu.options.disasters"),
            "menu.options.disasters", self.onDisastersClicked,
            variable=self.disastersVar,
        )
        self.soundsMenuItem = self._add_menu_item(
            optionsMenu, "check", self._t("menu.options.sound"),
            "menu.options.sound", self.onSoundClicked,
            variable=self.soundsVar,
        )

        languageMenu = self._add_menu(optionsMenu, "menu.language")
        self.languageMenuItems: dict[str, Any] = {}
        item = self._add_menu_item(
            languageMenu, "radio", self._t("menu.language.default"),
            "menu.language", lambda: self.onLanguageClicked(""),
            variable=self.languageVar, value="",
        )
        self.languageMenuItems[""] = item
        languageMenu.add_separator()
        for lang in self.SUPPORTED_LANGUAGES:
            item = self._add_menu_item(
                languageMenu, "radio", lang.displayName, "",
                lambda code=lang.code: self.onLanguageClicked(code),
                variable=self.languageVar, value=lang.code,
            )
            self.languageMenuItems[lang.code] = item

        optionsMenu.add_separator()
        self._add_menu_item(
            optionsMenu, "command", self._t("menu.options.zoom_in"),
            "menu.options.zoom_in", lambda: self.doZoom(1),
        )
        self._add_menu_item(
            optionsMenu, "command", self._t("menu.options.zoom_out"),
            "menu.options.zoom_out", lambda: self.doZoom(-1),
        )

        # Desastres ----------------------------------------------------
        disastersMenu = self._add_menu(self.menuBar, "menu.disasters")
        for disaster in (
            Disaster.MONSTER,
            Disaster.FIRE,
            Disaster.FLOOD,
            Disaster.MELTDOWN,
            Disaster.TORNADO,
            Disaster.EARTHQUAKE,
        ):
            self._add_menu_item(
                disastersMenu,
                "command",
                self._t(f"menu.disasters.{disaster.name}"),
                f"menu.disasters.{disaster.name}",
                lambda d=disaster: self.onInvokeDisasterClicked(d),
            )

        # Velocidade ---------------------------------------------------
        priorityMenu = self._add_menu(self.menuBar, "menu.speed")
        self.priorityMenuItems: dict[Speed, Any] = {}
        for speed in (Speed.SUPER_FAST, Speed.FAST, Speed.NORMAL, Speed.SLOW, Speed.PAUSED):
            item = self._add_menu_item(
                priorityMenu,
                "radio",
                self._t(f"menu.speed.{speed.name}"),
                f"menu.speed.{speed.name}",
                lambda spd=speed: self.onPriorityClicked(spd),
                variable=self.priorityVar,
                value=speed.name,
            )
            self.priorityMenuItems[speed] = item

        # Janelas ------------------------------------------------------
        windowsMenu = self._add_menu(self.menuBar, "menu.windows")
        self._add_menu_item(
            windowsMenu, "command", self._t("menu.windows.budget"),
            "menu.windows.budget", self.onViewBudgetClicked,
        )
        self._add_menu_item(
            windowsMenu, "command", self._t("menu.windows.evaluation"),
            "menu.windows.evaluation", self.onViewEvaluationClicked,
        )
        self._add_menu_item(
            windowsMenu, "command", self._t("menu.windows.graph"),
            "menu.windows.graph", self.onViewGraphClicked,
        )

        # Ajuda --------------------------------------------------------
        helpMenu = self._add_menu(self.menuBar, "menu.help")
        self._add_menu_item(
            helpMenu, "command", self._t("menu.help.launch-translation-tool"),
            "menu.help.launch-translation-tool", self.onLaunchTranslationToolClicked,
        )
        self._add_menu_item(
            helpMenu, "command", self._t("menu.help.about"),
            "menu.help.about", self.onAboutClicked,
        )

    def _add_menu(self, parent: tk.Menu, prefix: str) -> tk.Menu:
        label = self._t(prefix)
        menu = tk.Menu(parent, tearoff=0)
        parent.add_cascade(label=label, menu=menu)
        index = parent.index("end")
        key = self.strings.get(prefix + ".key")
        if key and index is not None:
            self._apply_underline(parent, int(index), str(key), label)
        return menu

    def _add_menu_item(
        self,
        menu: tk.Menu,
        kind: str,
        label: str,
        prefix: str,
        command: Optional[Callable[..., Any]] = None,
        variable: Any = None,
        value: Any = None,
    ) -> tuple[tk.Menu, Optional[int]]:
        wrapped = self.wrapActionListener(command) if command is not None else None
        if kind == "check":
            menu.add_checkbutton(label=label, variable=variable, command=wrapped)
        elif kind == "radio":
            menu.add_radiobutton(
                label=label, variable=variable, value=value, command=wrapped
            )
        else:
            menu.add_command(label=label, command=wrapped)
        index = menu.index("end")
        ref = (menu, int(index) if index is not None else None)
        self.setupKeys(ref, prefix)
        return ref

    def setupKeys(self, menuItem: Any, prefix: str) -> None:  # noqa: N802
        """Aplica mnemônico/atalho do bundle ao item de menu informado."""
        if not isinstance(menuItem, tuple) or len(menuItem) != 2:
            return
        menu, index = menuItem
        if index is None:
            return
        key = self.strings.get(prefix + ".key")
        if key:
            try:
                label = str(menu.entrycget(index, "label"))
                self._apply_underline(menu, int(index), str(key), label)
            except tk.TclError:
                pass
        shortcut = self.strings.get(prefix + ".shortcut")
        if shortcut:
            try:
                menu.entryconfigure(index, accelerator=self._shortcut_display(shortcut))
            except tk.TclError:
                pass

    @staticmethod
    def _apply_underline(menu: tk.Menu, index: int, key: str, label: str) -> None:
        pos = label.lower().find(key.lower())
        if pos >= 0:
            try:
                menu.entryconfigure(index, underline=pos)
            except tk.TclError:
                pass

    @staticmethod
    def _shortcut_display(shortcut: str) -> str:
        parts = shortcut.replace("+", " ").split()
        if not parts:
            return ""
        name_map = {
            "PLUS": "+",
            "MINUS": "-",
            "EQUALS": "=",
            "ADD": "+",
            "SUBTRACT": "-",
        }
        mods: list[str] = []
        for part in parts[:-1]:
            low = part.lower()
            if low in ("ctrl", "control"):
                mods.append("Ctrl")
            elif low == "shift":
                mods.append("Shift")
            elif low == "alt":
                mods.append("Alt")
            else:
                mods.append(part)
        key = parts[-1]
        key = name_map.get(key.upper(), key)
        return "+".join(mods + [key])

    # ------------------------------------------------------------------
    # Barra de ferramentas
    # ------------------------------------------------------------------
    def makeToolbar(self) -> tk.Frame:  # noqa: N802
        self.toolBtns = {}
        toolBar = tk.Frame(self.body, bd=1, relief="raised")
        self.toolBar = toolBar
        gridBox = tk.Frame(toolBar)
        gridBox.pack(fill="both", expand=True, padx=2, pady=2)

        self.currentToolLbl = tk.Label(gridBox, text=" ")
        self.currentToolLbl.pack(anchor="n", pady=(8, 0))
        self.currentToolCostLbl = tk.Label(gridBox, text=" ")
        self.currentToolCostLbl.pack(anchor="n", pady=(0, 10))

        groups = [
            ("BULLDOZER", "WIRE", "PARK"),
            ("ROADS", "RAIL"),
            ("RESIDENTIAL", "COMMERCIAL", "INDUSTRIAL"),
            ("FIRE", "QUERY", "POLICE"),
            ("POWERPLANT", "NUCLEAR"),
            ("STADIUM", "SEAPORT"),
            ("AIRPORT",),
        ]
        for group in groups:
            row = tk.Frame(gridBox)
            row.pack(anchor="n")
            self._toolbar_button_parent = row
            for tool_name in group:
                button = self.makeToolBtn(self._get_tool(tool_name))
                if button is not None:
                    button.pack(side="left", padx=1, pady=1)

        self._toolbar_button_parent = None
        return toolBar

    @staticmethod
    def _get_tool(name: str) -> Any:
        try:
            from micropolisj.engine.micropolis_tool import MicropolisTool

            return getattr(MicropolisTool, name)
        except Exception:
            return MicropolisToolReference(name)

    def makeToolBtn(self, tool: Any) -> Any:  # noqa: N802
        name = getattr(tool, "name", str(tool))
        icon_key = f"tool.{name}.icon"
        selected_key = f"tool.{name}.selected_icon"
        icon_name = self.strings.get(icon_key) or f"/graphics/tools/{name.lower()}.png"
        selected_name = self.strings.get(selected_key) or icon_name
        tip_text = self.strings.get(f"tool.{name}.tip") or name

        normal_image = self._load_photo(icon_name)
        selected_image = self._load_photo(selected_name)
        if normal_image is None:
            normal_image = selected_image
        if selected_image is None:
            selected_image = normal_image

        parent = self._toolbar_button_parent
        if parent is None:
            parent = self.toolBar if hasattr(self, "toolBar") else self.body
        btn = tk.Button(
            parent,
            image=normal_image,
            text="" if normal_image is not None else name,
            width=34 if normal_image is not None else 8,
            height=34 if normal_image is not None else 1,
            bd=0,
            relief="flat",
            takefocus=0,
            command=lambda t=tool: self.selectTool(t),
        )
        if normal_image is not None:
            btn.image = normal_image  # type: ignore[attr-defined]
        self.toolBtns[tool] = btn
        self._toolBtnImages = getattr(self, "_toolBtnImages", {})
        self._toolBtnImages[tool] = (normal_image, selected_image)
        try:
            btn.configure(tooltip=tip_text)
        except tk.TclError:
            pass
        return btn

    def selectTool(self, newTool: Any) -> None:  # noqa: N802
        btn = self.toolBtns.get(newTool)
        if btn is None:
            return
        if self.currentTool is not None and self.currentTool != newTool:
            old = self.toolBtns.get(self.currentTool)
            if old is not None:
                normal, _ = getattr(self, "_toolBtnImages", {}).get(
                    self.currentTool, (None, None)
                )
                try:
                    old.configure(relief="flat")
                    if normal is not None:
                        old.configure(image=normal)
                        old.image = normal  # type: ignore[attr-defined]
                except tk.TclError:
                    pass
        try:
            btn.configure(relief="sunken")
            _, selected = getattr(self, "_toolBtnImages", {}).get(newTool, (None, None))
            if selected is not None:
                btn.configure(image=selected)
                btn.image = selected  # type: ignore[attr-defined]
        except tk.TclError:
            pass

        if newTool == self.currentTool:
            return
        self.currentTool = newTool

        name = getattr(newTool, "name", str(newTool))
        display = self.strings.get(f"tool.{name}.name") or name
        if self.currentToolLbl is not None:
            self.currentToolLbl.configure(text=display)
        try:
            cost = int(newTool.getToolCost())
        except Exception:
            cost = 0
        if self.currentToolCostLbl is not None:
            self.currentToolCostLbl.configure(text=self.formatFunds(cost) if cost else " ")

    # ------------------------------------------------------------------
    # Painéis
    # ------------------------------------------------------------------
    def _build_left_pane(self) -> None:
        self.leftPane.columnconfigure(0, weight=1)
        self.leftPane.rowconfigure(2, weight=1)

        topRow = tk.Frame(self.leftPane)
        topRow.grid(row=0, column=0, sticky="ew", padx=4, pady=4)

        self.demandInd = self._create_component(
            "demand_indicator", "DemandIndicator", topRow
        )
        if self.demandInd is not None:
            self.demandInd.pack(side="left", anchor="sw")
        else:
            tk.Label(topRow, text="RCI", width=10, height=5, relief="groove").pack(
                side="left", anchor="sw"
            )

        dateFunds = self.makeDateFunds(topRow)
        dateFunds.pack(side="left", anchor="sw", padx=(20, 4))

        mapContainer = tk.Frame(self.leftPane, bd=1, relief="solid")
        mapContainer.grid(row=1, column=0, sticky="ew")

        mapMenu = tk.Frame(mapContainer)
        mapMenu.pack(side="top", fill="x")
        zonesBtn = tk.Menubutton(mapMenu, text=self._t("menu.zones"), relief="raised")
        zonesMenu = tk.Menu(zonesBtn, tearoff=0)
        zonesBtn.configure(menu=zonesMenu)
        zonesBtn.pack(side="left")
        self._activeMapMenu = zonesMenu
        self.makeMapStateMenuItem("menu.zones.ALL", MapState.ALL, zonesMenu)
        self.makeMapStateMenuItem("menu.zones.RESIDENTIAL", MapState.RESIDENTIAL, zonesMenu)
        self.makeMapStateMenuItem("menu.zones.COMMERCIAL", MapState.COMMERCIAL, zonesMenu)
        self.makeMapStateMenuItem("menu.zones.INDUSTRIAL", MapState.INDUSTRIAL, zonesMenu)
        self.makeMapStateMenuItem("menu.zones.TRANSPORT", MapState.TRANSPORT, zonesMenu)

        overlaysBtn = tk.Menubutton(mapMenu, text=self._t("menu.overlays"), relief="raised")
        overlaysMenu = tk.Menu(overlaysBtn, tearoff=0)
        overlaysBtn.configure(menu=overlaysMenu)
        overlaysBtn.pack(side="left")
        self._activeMapMenu = overlaysMenu
        for state in (
            MapState.POPDEN_OVERLAY,
            MapState.GROWTHRATE_OVERLAY,
            MapState.LANDVALUE_OVERLAY,
            MapState.CRIME_OVERLAY,
            MapState.POLLUTE_OVERLAY,
            MapState.TRAFFIC_OVERLAY,
            MapState.POWER_OVERLAY,
            MapState.FIRE_OVERLAY,
            MapState.POLICE_OVERLAY,
        ):
            self.makeMapStateMenuItem(f"menu.overlays.{state.name}", state, overlaysMenu)

        self.mapLegendLbl = tk.Label(mapMenu, anchor="e")
        self.mapLegendLbl.pack(side="right", padx=2)

        self.mapView = self._create_component("overlay_map_view", "OverlayMapView", mapContainer)
        if self.mapView is not None:
            self.mapView.pack(side="top", fill="both", expand=True)
            try:
                self.mapView.configure(width=240, height=200)
            except tk.TclError:
                pass
        else:
            tk.Label(mapContainer, text="Minimap", width=30, height=12).pack(
                fill="both", expand=True
            )

        messagesFrame = tk.Frame(self.leftPane, bd=1, relief="sunken")
        messagesFrame.grid(row=2, column=0, sticky="nsew", pady=(4, 0))
        messagesFrame.rowconfigure(0, weight=1)
        messagesFrame.columnconfigure(0, weight=1)

        self.messagesPane = self._create_component("messages_pane", "MessagesPane", messagesFrame)
        if self.messagesPane is not None:
            self.messagesPane.grid(row=0, column=0, sticky="nsew")
            try:
                scrollbar = ttk.Scrollbar(
                    messagesFrame, orient="vertical", command=self.messagesPane.yview
                )
                scrollbar.grid(row=0, column=1, sticky="ns")
                self.messagesPane.configure(yscrollcommand=scrollbar.set)
            except (AttributeError, tk.TclError):
                pass
        else:
            tk.Label(messagesFrame, text="Messages", anchor="nw").grid(
                row=0, column=0, sticky="nsew"
            )

        notificationHolder = tk.Frame(self.leftPane)
        notificationHolder.grid(row=3, column=0, sticky="ew", pady=(4, 0))
        self.notificationPane = self._create_component(
            "notification_pane", "NotificationPane", notificationHolder, self.engine
        )
        if self.notificationPane is not None:
            self.notificationPane.pack(fill="x")
            self._set_visible(self.notificationPane, False)

        if self.mapView is not None and self.drawingArea is not None:
            try:
                self.mapView.connectView(self.drawingArea, self.drawingAreaScroll)
            except Exception:
                pass

        self.setMapState(MapState.ALL)

    def _build_drawing_area(self) -> None:
        self.drawingAreaScroll = tk.Frame(self.centerPane)
        self.drawingAreaScroll.grid(row=0, column=0, sticky="nsew")
        self.drawingAreaScroll.rowconfigure(0, weight=1)
        self.drawingAreaScroll.columnconfigure(0, weight=1)

        self.drawingArea = self._create_component(
            "micropolis_drawing_area", "MicropolisDrawingArea", self.drawingAreaScroll, self.engine
        )
        if self.drawingArea is None:
            self.drawingArea = tk.Canvas(
                self.drawingAreaScroll, background="#000000", width=640, height=640
            )
        self.drawingArea.grid(row=0, column=0, sticky="nsew")

        hbar = ttk.Scrollbar(self.drawingAreaScroll, orient="horizontal")
        vbar = ttk.Scrollbar(self.drawingAreaScroll, orient="vertical")
        hbar.grid(row=1, column=0, sticky="ew")
        vbar.grid(row=0, column=1, sticky="ns")
        try:
            self.drawingArea.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)
            hbar.configure(command=self.drawingArea.xview)
            vbar.configure(command=self.drawingArea.yview)
        except (AttributeError, tk.TclError):
            hbar.grid_remove()
            vbar.grid_remove()

        self._bind_drawing_events()

    def _build_eval_graphs(self) -> None:
        self.evalGraphsBox = tk.Frame(self.centerPane)
        self.evalGraphsBox.grid(row=1, column=0, sticky="ew")

        self.graphsPane = self._create_component(
            "graphs_pane", "GraphsPane", self.evalGraphsBox, self.engine
        )
        if self.graphsPane is not None:
            self.graphsPane.pack(fill="x")
            self._set_visible(self.graphsPane, False)

        self.evaluationPane = self._create_component(
            "evaluation_pane", "EvaluationPane", self.evalGraphsBox, self.engine
        )
        if self.evaluationPane is not None:
            self.evaluationPane.pack(fill="x")
            self._set_visible(self.evaluationPane, False)

    def makeDateFunds(self, parent: Any = None) -> tk.Frame:  # noqa: N802
        pane = tk.Frame(parent if parent is not None else self.leftPane)
        pane.columnconfigure(0, weight=1)
        pane.columnconfigure(1, weight=1)

        tk.Label(pane, text=self._t("main.date_label"), anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        self.dateLbl = tk.Label(pane, anchor="e")
        self.dateLbl.grid(row=0, column=1, sticky="e")

        tk.Label(pane, text=self._t("main.funds_label"), anchor="w").grid(
            row=1, column=0, sticky="w"
        )
        self.fundsLbl = tk.Label(pane, anchor="e")
        self.fundsLbl.grid(row=1, column=1, sticky="e")

        tk.Label(pane, text=self._t("main.population_label"), anchor="w").grid(
            row=2, column=0, sticky="w"
        )
        self.popLbl = tk.Label(pane, anchor="e")
        self.popLbl.grid(row=2, column=1, sticky="e")
        return pane

    # ------------------------------------------------------------------
    # Minimapa
    # ------------------------------------------------------------------
    def makeMapStateMenuItem(  # noqa: N802
        self, stringPrefix: str, state: MapState, menu: Optional[tk.Menu] = None
    ) -> Any:
        target = menu if menu is not None else self._activeMapMenu
        label = self._t(stringPrefix)
        target.add_radiobutton(
            label=label,
            variable=self.mapStateVar,
            value=state.name,
            command=self.wrapActionListener(lambda s=state: self.setMapState(s)),
        )
        index = target.index("end")
        ref = (target, int(index) if index is not None else None)
        self.setupKeys(ref, stringPrefix)
        self.mapStateMenuItems[state] = ref
        return ref

    def setMapState(self, state: MapState) -> None:  # noqa: N802
        try:
            current = self.mapView.getMapState() if self.mapView is not None else None
            if current is not None:
                self.mapStateMenuItems.get(current)
        except Exception:
            pass
        self.mapStateVar.set(state.name)
        if self.mapView is not None:
            try:
                self.mapView.setMapState(state)
            except Exception:
                pass
        self.setMapLegend(state)

    def setMapLegend(self, state: MapState) -> None:  # noqa: N802
        if self.mapLegendLbl is None:
            return
        key = f"legend_image.{state.name}"
        image = None
        if self.strings.containsKey(key):
            image = self._load_photo(self.strings.getString(key))
        if image is not None:
            self._map_legend_image = image
            self.mapLegendLbl.configure(image=image, text="")
        else:
            self._map_legend_image = None
            self.mapLegendLbl.configure(image="", text="")

    # ------------------------------------------------------------------
    # Atalhos e eventos de mouse
    # ------------------------------------------------------------------
    def _bind_shortcuts(self) -> None:
        for sequence in ("<plus>", "<equal>", "<KP_Add>"):
            self.bind(sequence, lambda event=None: self.doZoom(1))
        for sequence in ("<minus>", "<KP_Subtract>"):
            self.bind(sequence, lambda event=None: self.doZoom(-1))
        self.bind("<Escape>", lambda event=None: self.onEscapePressed())
        self.bind("<Control-n>", lambda event=None: self.onNewCityClicked())
        self.bind("<Control-o>", lambda event=None: self.onLoadGameClicked())
        self.bind("<Control-s>", lambda event=None: self.onSaveCityClicked())

    def _bind_drawing_events(self) -> None:
        if self.drawingArea is None:
            return
        bindings = {
            "<ButtonPress-1>": self.onToolDown,
            "<ButtonRelease-1>": self.onToolUp,
            "<B1-Motion>": self.onToolDrag,
            "<Motion>": self.onToolHover,
            "<Leave>": self.onToolExited,
            "<ButtonPress-3>": self.onToolDown,
            "<Button-4>": self.onMouseWheelMoved,
            "<Button-5>": self.onMouseWheelMoved,
            "<MouseWheel>": self.onMouseWheelMoved,
        }
        for sequence, handler in bindings.items():
            try:
                self.drawingArea.bind(sequence, handler, add="+")
            except (AttributeError, tk.TclError):
                pass

    def onMouseWheelMoved(self, evt: Any) -> None:  # noqa: N802
        try:
            if getattr(evt, "num", None) == 4:
                self.doZoom(1, (evt.x, evt.y))
                return
            if getattr(evt, "num", None) == 5:
                self.doZoom(-1, (evt.x, evt.y))
                return
            delta = int(getattr(evt, "delta", 0))
            self.doZoom(1 if delta > 0 else -1, (evt.x, evt.y))
        except Exception as exc:
            self.showErrorMessage(exc)

    def onToolDown(self, ev: Any) -> None:  # noqa: N802
        try:
            button = getattr(ev, "num", getattr(ev, "button", None))
            loc = self._city_location(ev)
            if loc is None:
                return
            if button == 3:
                self.doQueryTool(loc.x, loc.y)
                return
            if button != 1 or self.currentTool is None:
                return

            if self._tool_name(self.currentTool) == "QUERY":
                self.doQueryTool(loc.x, loc.y)
                self.toolStroke = None
            else:
                self.toolStroke = self.currentTool.beginStroke(
                    self.engine, loc.x, loc.y
                )
                self.previewTool()

            self.lastX = loc.x
            self.lastY = loc.y
        except Exception as exc:
            self.showErrorMessage(exc)

    def onToolUp(self, ev: Any) -> None:  # noqa: N802
        try:
            if self.toolStroke is not None:
                self._call_if_present(self.drawingArea, "setToolPreview", None)
                loc = self.toolStroke.getLocation()
                result = self.toolStroke.apply()
                self.showToolResult(loc, result)
                self.toolStroke = None

            self.onToolHover(ev)

            if self.autoBudgetPending:
                self.autoBudgetPending = False
                self.showBudgetWindow(True)
        except Exception as exc:
            self.showErrorMessage(exc)

    def previewTool(self) -> None:  # noqa: N802
        if self.toolStroke is None or self.currentTool is None:
            return
        self._call_if_present(
            self.drawingArea, "setToolCursor", self.toolStroke.getBounds(), self.currentTool
        )
        self._call_if_present(
            self.drawingArea, "setToolPreview", self.toolStroke.getPreview()
        )

    def onToolDrag(self, ev: Any) -> None:  # noqa: N802
        try:
            if self.currentTool is None:
                return
            loc = self._city_location(ev)
            if loc is None or (loc.x == self.lastX and loc.y == self.lastY):
                return
            if self.toolStroke is not None:
                self.toolStroke.dragTo(loc.x, loc.y)
                self.previewTool()
            elif self._tool_name(self.currentTool) == "QUERY":
                self.doQueryTool(loc.x, loc.y)
            self.lastX = loc.x
            self.lastY = loc.y
        except Exception as exc:
            self.showErrorMessage(exc)

    def onToolHover(self, ev: Any) -> None:  # noqa: N802
        try:
            if self.currentTool is None or self._tool_name(self.currentTool) == "QUERY":
                self._call_if_present(self.drawingArea, "setToolCursor", None)
                return
            loc = self._city_location(ev)
            if loc is None:
                return
            x, y = loc.x, loc.y
            width = self._tool_dim(self.currentTool, "getWidth")
            height = self._tool_dim(self.currentTool, "getHeight")
            if width >= 3:
                x -= 1
            if height >= 3:
                y -= 1
            self._call_if_present(
                self.drawingArea, "setToolCursor", CityRect(x, y, width, height), self.currentTool
            )
        except Exception as exc:
            self.showErrorMessage(exc)

    def onToolExited(self, ev: Any = None) -> None:  # noqa: N802
        try:
            self._call_if_present(self.drawingArea, "setToolCursor", None)
        except Exception as exc:
            self.showErrorMessage(exc)

    def onEscapePressed(self) -> None:  # noqa: N802
        if self.toolStroke is not None:
            self.toolStroke = None
            self._call_if_present(self.drawingArea, "setToolPreview", None)
            self._call_if_present(self.drawingArea, "setToolCursor", None)
        else:
            self._set_visible(self.notificationPane, False)

    def doQueryTool(self, xpos: int, ypos: int) -> None:  # noqa: N802
        if not self._engine_call("testBounds", xpos, ypos):
            return
        zone = self._engine_call("queryZoneStatus", xpos, ypos)
        if self.notificationPane is not None:
            self._call_if_present(
                self.notificationPane, "showZoneStatus", self.engine, xpos, ypos, zone
            )

    def showToolResult(self, loc: CityLocation, result: ToolResult) -> None:  # noqa: N802
        if result == ToolResult.SUCCESS:
            sound = (
                Sound.BULLDOZE
                if self._tool_name(self.currentTool) == "BULLDOZER"
                else Sound.BUILD
            )
            self.citySound(sound, loc)
            self.dirty1 = True
        elif result == ToolResult.UH_OH:
            self._append_city_message(MicropolisMessage.BULLDOZE_FIRST)
            self.citySound(Sound.UHUH, loc)
        elif result == ToolResult.INSUFFICIENT_FUNDS:
            self._append_city_message(MicropolisMessage.INSUFFICIENT_FUNDS)
            self.citySound(Sound.SORRY, loc)

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------
    def doZoom(self, dir: int, mousePt: Any = None) -> None:  # noqa: N802
        if self.drawingArea is None:
            return
        try:
            oldZoom = int(self.drawingArea.getTileSize())
        except Exception:
            return
        newZoom = oldZoom // 2 if dir < 0 else oldZoom * 2
        newZoom = max(8, min(32, newZoom))
        if oldZoom == newZoom:
            return

        fractions = (0.0, 0.0)
        try:
            fractions = (self.drawingArea.xview()[0], self.drawingArea.yview()[0])
        except (AttributeError, tk.TclError, IndexError):
            pass

        try:
            self.drawingArea.selectTileSize(newZoom)
        except Exception:
            return
        try:
            self.drawingArea.xview_moveto(max(0.0, min(1.0, fractions[0])))
            self.drawingArea.yview_moveto(max(0.0, min(1.0, fractions[1])))
        except (AttributeError, tk.TclError):
            pass

    # ------------------------------------------------------------------
    # Novo jogo, abrir e salvar
    # ------------------------------------------------------------------
    def onNewCityClicked(self) -> None:  # noqa: N802
        if self.maybeSaveCity():
            self.doNewCity(False)

    def doNewCity(self, firstTime: bool) -> None:  # noqa: N802
        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        try:
            dialog = self._create_dialog(
                "new_city_dialog", "NewCityDialog", not firstTime
            )
            if dialog is None:
                messagebox.showinfo(
                    self.PRODUCT_NAME,
                    "NewCityDialog ainda não foi convertido.",
                    parent=self,
                )
                return
            self._show_dialog(dialog)
        except Exception as exc:
            self.showErrorMessage(exc)
        finally:
            if timer_enabled and self.engine is not None:
                self.startTimer()

    def onSaveCityClicked(self) -> bool:  # noqa: N802
        if self.currentFile is None:
            return self.onSaveCityAsClicked()

        try:
            self.engine.save(Path(self.currentFile))
            self.makeClean()
            return True
        except TypeError:
            try:
                self.engine.save(str(self.currentFile))
                self.makeClean()
                return True
            except Exception as exc:
                self.showErrorMessage(exc)
                return False
        except Exception as exc:
            self.showErrorMessage(exc)
            return False

    def onSaveCityAsClicked(self) -> bool:  # noqa: N802
        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        try:
            file_path = filedialog.asksaveasfilename(
                parent=self,
                title=self._t("menu.game.save_as"),
                defaultextension="." + self.EXTENSION,
                filetypes=[(self._t("cty_file"), "*." + self.EXTENSION), ("All files", "*.*")],
            )
            if not file_path:
                return False
            if not file_path.lower().endswith("." + self.EXTENSION):
                file_path += "." + self.EXTENSION
            self.currentFile = Path(file_path)
            try:
                self.engine.save(self.currentFile)
            except TypeError:
                self.engine.save(str(self.currentFile))
            self.makeClean()
            return True
        except Exception as exc:
            self.showErrorMessage(exc)
            return False
        finally:
            if timer_enabled and self.engine is not None:
                self.startTimer()

    def onLoadGameClicked(self) -> None:  # noqa: N802
        if not self.maybeSaveCity():
            return

        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        try:
            file_path = filedialog.askopenfilename(
                parent=self,
                title=self._t("menu.game.load"),
                filetypes=[(self._t("cty_file"), "*." + self.EXTENSION), ("All files", "*.*")],
            )
            if file_path:
                new_engine = self._new_engine()
                try:
                    new_engine.load(Path(file_path))
                except TypeError:
                    new_engine.load(file_path)
                self.setEngine(new_engine)
                self.currentFile = Path(file_path)
                self.makeClean()
        except Exception as exc:
            self.showErrorMessage(exc)
        finally:
            if timer_enabled and self.engine is not None:
                self.startTimer()

    # ------------------------------------------------------------------
    # Estado, título e salvamento pendente
    # ------------------------------------------------------------------
    def setEngine(self, newEngine: Any) -> None:  # noqa: N802
        if self.engine is not None:
            self._unregister_self_listeners(self.engine)

        self.engine = newEngine

        if self.engine is not None:
            self._register_self_listeners(self.engine)

        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        self.stopEarthquake()

        for component in (
            self.drawingArea,
            self.mapView,
            self.evaluationPane,
            self.demandInd,
            self.graphsPane,
        ):
            self._set_component_engine(component, self.engine)

        self.reloadFunds()
        self.reloadOptions()
        self._set_visible(self.notificationPane, False)

        if timer_enabled and self.engine is not None:
            self.startTimer()

    def needsSaved(self) -> bool:  # noqa: N802
        if self.dirty1:
            return True
        if not self.dirty2:
            return False
        return (time.time() * 1000.0 - self.lastSavedTime) > 30000

    def maybeSaveCity(self) -> bool:  # noqa: N802
        if not self.needsSaved():
            return True

        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        try:
            response = messagebox.askyesnocancel(
                self.PRODUCT_NAME,
                self._t("main.save_query"),
                parent=self,
            )
            if response is None:
                return False
            if response:
                return bool(self.onSaveCityClicked())
            return True
        finally:
            if timer_enabled and self.engine is not None:
                self.startTimer()

    def closeWindow(self) -> None:  # noqa: N802
        if self.maybeSaveCity():
            self._closing = True
            if self.isTimerActive():
                self.stopTimer()
            self.destroy()

    def updateTitle(self) -> None:  # noqa: N802
        if self.currentFile is not None:
            name = Path(self.currentFile).name
            suffix = "." + self.EXTENSION
            if name.lower().endswith(suffix):
                name = name[: -len(suffix)]
            title = _format_message(self._t("main.caption_named_city"), name)
        else:
            title = self._t("main.caption_unnamed_city")
        self.title(title)

    def makeClean(self) -> None:  # noqa: N802
        self.dirty1 = False
        self.dirty2 = False
        self.lastSavedTime = time.time() * 1000.0
        self.updateTitle()

    # ------------------------------------------------------------------
    # Opções, dificuldade e velocidade
    # ------------------------------------------------------------------
    def onAutoBudgetClicked(self) -> None:  # noqa: N802
        self.dirty1 = True
        self._engine_call("toggleAutoBudget")
        self.reloadOptions()

    def onAutoBulldozeClicked(self) -> None:  # noqa: N802
        self.dirty1 = True
        self._engine_call("toggleAutoBulldoze")
        self.reloadOptions()

    def onDisastersClicked(self) -> None:  # noqa: N802
        self.dirty1 = True
        self._engine_call("toggleDisasters")
        self.reloadOptions()

    def onSoundClicked(self) -> None:  # noqa: N802
        self.doSounds = not self.doSounds
        _pref_put(self.SOUNDS_PREF, self.doSounds)
        self.reloadOptions()

    def onLanguageClicked(self, langCode: str) -> None:  # noqa: N802
        normalized = _norm_language(langCode)
        if normalized == self.currentLanguageCode:
            self.reloadOptions()
            return

        _pref_put(self.LANGUAGE_PREF, normalized)
        self.applyLanguage(normalized)
        self._rebuild_ui()

    def onDifficultyClicked(self, newDifficulty: int) -> None:  # noqa: N802
        self._engine_call("setGameLevel", newDifficulty)

    def onPriorityClicked(self, newSpeed: Speed) -> None:  # noqa: N802
        if self.isTimerActive():
            self.stopTimer()
        self._engine_call("setSpeed", newSpeed)
        self.startTimer()

    def onInvokeDisasterClicked(self, disaster: Disaster) -> None:  # noqa: N802
        self.dirty1 = True
        if disaster == Disaster.FIRE:
            self._engine_call("makeFire")
        elif disaster == Disaster.FLOOD:
            self._engine_call("makeFlood")
        elif disaster == Disaster.MONSTER:
            self._engine_call("makeMonster")
        elif disaster == Disaster.MELTDOWN:
            if not self._engine_call("makeMeltdown"):
                self._append_city_message(MicropolisMessage.NO_NUCLEAR_PLANTS)
        elif disaster == Disaster.TORNADO:
            self._engine_call("makeTornado")
        elif disaster == Disaster.EARTHQUAKE:
            self._engine_call("makeEarthquake")

    def reloadFunds(self) -> None:  # noqa: N802
        if self.fundsLbl is None or self.engine is None:
            return
        try:
            funds = int(self.engine.budget.totalFunds)
        except Exception:
            funds = 0
        self.fundsLbl.configure(text=self.formatFunds(funds))

    def reloadOptions(self) -> None:  # noqa: N802
        if self.engine is None:
            return
        try:
            self.autoBudgetVar.set(bool(getattr(self.engine, "autoBudget", False)))
            self.autoBulldozeVar.set(bool(getattr(self.engine, "autoBulldoze", False)))
            self.disastersVar.set(not bool(getattr(self.engine, "noDisasters", False)))
            self.soundsVar.set(self.doSounds)
            speed = getattr(self.engine, "simSpeed", Speed.NORMAL)
            self.priorityVar.set(getattr(speed, "name", str(speed)))
            self.difficultyVar.set(int(getattr(self.engine, "gameLevel", GameLevel.MIN_LEVEL)))
            self.languageVar.set(self.currentLanguageCode)
        except tk.TclError:
            pass

    def updateDateLabel(self) -> None:  # noqa: N802
        if self.engine is None or self.dateLbl is None:
            return
        try:
            city_time = int(self.engine.cityTime)
        except Exception:
            city_time = 0
        self.dateLbl.configure(text=self.formatGameDate(city_time))
        try:
            population = int(self.engine.getCityPopulation())
        except Exception:
            population = 0
        if self.popLbl is not None:
            self.popLbl.configure(text=f"{population:,}")

    # ------------------------------------------------------------------
    # Callbacks do motor (Micropolis.Listener)
    # ------------------------------------------------------------------
    def cityMessage(self, m: MicropolisMessage, p: Optional[CityLocation]) -> None:  # noqa: N802
        self._append_city_message(m)
        if getattr(m, "useNotificationPane", False) and p is not None:
            if self.notificationPane is not None:
                self._call_if_present(
                    self.notificationPane, "showMessage", self.engine, m, p.x, p.y
                )

    def fundsChanged(self) -> None:  # noqa: N802
        self.reloadFunds()

    def optionsChanged(self) -> None:  # noqa: N802
        self.reloadOptions()

    def citySound(self, sound: Sound, loc: CityLocation) -> None:  # noqa: N802
        if not self.doSounds:
            return
        try:
            audio = sound.getAudioFile()
        except Exception:
            return
        if audio is None:
            return

        # Mantém a execução silenciosa quando não há mixer; não interrompe a
        # simulação por causa de áudio.
        try:
            import winsound  # type: ignore

            winsound.PlaySound(
                str(audio), winsound.SND_FILENAME | winsound.SND_ASYNC
            )
            return
        except Exception:
            pass

        try:
            if shutil.which("aplay"):
                subprocess.Popen(
                    ["aplay", "-q", str(audio)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception:
            pass

    def censusChanged(self) -> None:  # noqa: N802
        pass

    def demandChanged(self) -> None:  # noqa: N802
        pass

    def evaluationChanged(self) -> None:  # noqa: N802
        pass

    # ------------------------------------------------------------------
    # Janelas inferiores / orçamento
    # ------------------------------------------------------------------
    def onViewBudgetClicked(self) -> None:  # noqa: N802
        self.dirty1 = True
        self.showBudgetWindow(False)

    def onViewEvaluationClicked(self) -> None:  # noqa: N802
        self._set_visible(self.evaluationPane, True)

    def onViewGraphClicked(self) -> None:  # noqa: N802
        self._set_visible(self.graphsPane, True)

    def showAutoBudget(self) -> None:  # noqa: N802
        if self.toolStroke is None:
            self.showBudgetWindow(True)
        else:
            self.autoBudgetPending = True

    def showBudgetWindow(self, isEndOfYear: bool) -> None:  # noqa: N802
        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        try:
            dialog = self._create_dialog("budget_dialog", "BudgetDialog", self.engine)
            if dialog is None:
                messagebox.showinfo(
                    self.PRODUCT_NAME,
                    "BudgetDialog ainda não foi convertido.",
                    parent=self,
                )
                return
            self._show_dialog(dialog)
        except Exception as exc:
            self.showErrorMessage(exc)
        finally:
            if timer_enabled and self.engine is not None:
                self.startTimer()

    # ------------------------------------------------------------------
    # Temporizadores (root.after)
    # ------------------------------------------------------------------
    def startTimer(self) -> None:  # noqa: N802
        if self.engine is None or self.isTimerActive():
            return
        speed = getattr(self.engine, "simSpeed", Speed.NORMAL)
        if speed == Speed.PAUSED:
            return

        if self.currentEarthquake is not None:
            interval = max(1, 3000 // self._shake_steps())
            self.shakeTimer = self.after(interval, self._shake_tick)
            return

        delay = max(1, int(getattr(speed, "animationDelay", 125)))
        self.simTimer = self.after(delay, self._sim_tick)

    def _sim_tick(self) -> None:
        self.simTimer = None
        if self.engine is None or self._closing:
            return
        try:
            speed = getattr(self.engine, "simSpeed", Speed.NORMAL)
            count = max(1, int(getattr(speed, "simStepsPerUpdate", 1)))
            for _ in range(count):
                self.engine.animate()
                if not bool(getattr(self.engine, "autoBudget", True)):
                    try:
                        if self.engine.isBudgetTime():
                            self.showAutoBudget()
                            break
                    except Exception:
                        pass
            else:
                self.updateDateLabel()
                self.dirty2 = True
        except Exception as exc:
            self.showErrorMessage(exc)
        finally:
            if (
                not self._closing
                and self.engine is not None
                and getattr(self.engine, "simSpeed", Speed.NORMAL) != Speed.PAUSED
                and self.currentEarthquake is None
                and self.simTimer is None
            ):
                delay = max(1, int(getattr(self.engine.simSpeed, "animationDelay", 125)))
                self.simTimer = self.after(delay, self._sim_tick)

    def _shake_tick(self) -> None:
        self.shakeTimer = None
        if self.currentEarthquake is None or self._closing:
            if self.engine is not None and not self._closing:
                self.startTimer()
            return
        self.currentEarthquake.oneStep()
        if self.currentEarthquake.count == 0:
            self.currentEarthquake = None
            self.startTimer()
            return
        interval = max(1, 3000 // self._shake_steps())
        self.shakeTimer = self.after(interval, self._shake_tick)

    def stopTimer(self) -> None:  # noqa: N802
        for attr in ("simTimer", "shakeTimer"):
            timer_id = getattr(self, attr, None)
            if timer_id is not None:
                try:
                    self.after_cancel(timer_id)
                except Exception:
                    pass
                setattr(self, attr, None)

    def isTimerActive(self) -> bool:  # noqa: N802
        return self.simTimer is not None or self.shakeTimer is not None

    def onWindowClosed(self, ev: Any = None) -> None:  # noqa: N802
        if self.isTimerActive():
            self.stopTimer()

    # ------------------------------------------------------------------
    # Terremotos
    # ------------------------------------------------------------------
    def earthquakeStarted(self) -> None:  # noqa: N802
        if self.isTimerActive():
            self.stopTimer()
        self.currentEarthquake = EarthquakeStepper(self)
        self.currentEarthquake.oneStep()
        self.startTimer()

    def stopEarthquake(self) -> None:  # noqa: N802
        self._call_if_present(self.drawingArea, "shake", 0)
        self.currentEarthquake = None

    def _shake_steps(self) -> int:
        try:
            from micropolisj.gui.micropolis_drawing_area import MicropolisDrawingArea

            return max(1, int(getattr(MicropolisDrawingArea, "SHAKE_STEPS", 8)))
        except Exception:
            return 8

    # ------------------------------------------------------------------
    # Idioma: reconstrução da interface
    # ------------------------------------------------------------------
    def _rebuild_ui(self) -> None:
        timer_enabled = self.isTimerActive()
        if timer_enabled:
            self.stopTimer()
        self.stopEarthquake()

        saved_file = self.currentFile
        saved_dirty1, saved_dirty2 = self.dirty1, self.dirty2
        saved_last = self.lastSavedTime
        saved_pending = self.autoBudgetPending
        saved_tool = self.currentTool
        try:
            saved_map_state = self.mapView.getMapState() if self.mapView else MapState.ALL
        except Exception:
            saved_map_state = MapState.ALL
        try:
            saved_tile_size = int(self.drawingArea.getTileSize())
        except Exception:
            saved_tile_size = 16
        try:
            saved_view = (self.drawingArea.xview()[0], self.drawingArea.yview()[0])
        except Exception:
            saved_view = (0.0, 0.0)
        try:
            eval_visible = bool(self.evaluationPane and self.evaluationPane.winfo_ismapped())
            graphs_visible = bool(self.graphsPane and self.graphsPane.winfo_ismapped())
        except Exception:
            eval_visible = graphs_visible = False
        saved_messages = self._get_messages_text()
        try:
            saved_geometry = self.geometry()
        except tk.TclError:
            saved_geometry = ""

        # Remove os observadores antigos antes de destruir os componentes.
        notification_map = getattr(self.notificationPane, "mapView", None)
        for component in (self.drawingArea, self.mapView, notification_map):
            if component is not None:
                self._engine_call("removeMapListener", component)
        for component in (self.demandInd, self.graphsPane, self.evaluationPane):
            if component is not None:
                self._engine_call("removeListener", component)

        try:
            self.config(menu="")
        except tk.TclError:
            pass
        try:
            if getattr(self, "menuBar", None) is not None:
                self.menuBar.destroy()
        except tk.TclError:
            pass
        try:
            if getattr(self, "body", None) is not None:
                self.body.destroy()
        except tk.TclError:
            pass

        self._clear_bundle_caches()
        self.toolBtns = {}
        self.mapStateMenuItems = {}
        self.drawingArea = None
        self.mapView = None
        self.demandInd = None
        self.messagesPane = None
        self.notificationPane = None
        self.evaluationPane = None
        self.graphsPane = None

        self._build_ui()
        self._wire_engine_components()
        self.reloadFunds()
        self.reloadOptions()

        self.currentFile = saved_file
        self.dirty1, self.dirty2 = saved_dirty1, saved_dirty2
        self.lastSavedTime = saved_last
        self.autoBudgetPending = saved_pending
        self.updateTitle()

        if saved_tool is not None:
            self.selectTool(saved_tool)
        self.setMapState(saved_map_state)
        try:
            if int(self.drawingArea.getTileSize()) != saved_tile_size:
                self.drawingArea.selectTileSize(saved_tile_size)
        except Exception:
            pass
        self._set_visible(self.evaluationPane, eval_visible)
        self._set_visible(self.graphsPane, graphs_visible)
        self._set_messages_text(saved_messages)
        try:
            self.drawingArea.xview_moveto(max(0.0, min(1.0, saved_view[0])))
            self.drawingArea.yview_moveto(max(0.0, min(1.0, saved_view[1])))
        except Exception:
            pass
        if saved_geometry:
            try:
                self.geometry(saved_geometry)
            except tk.TclError:
                pass

        if timer_enabled and self.engine is not None:
            self.startTimer()

    # ------------------------------------------------------------------
    # Diálogos auxiliares / tradução / sobre
    # ------------------------------------------------------------------
    def onLaunchTranslationToolClicked(self) -> None:  # noqa: N802
        if not self.maybeSaveCity():
            return
        try:
            module = importlib.import_module("micropolisj.util.translation_tool")
            tool_cls = getattr(module, "TranslationTool")
            self.withdraw()
            try:
                tool = tool_cls()
            except TypeError:
                tool = tool_cls(self)
            if hasattr(tool, "mainloop") and isinstance(tool, tk.Tk):
                tool.mainloop()
            else:
                self._show_dialog(tool)
        except Exception as exc:
            messagebox.showinfo(
                self.PRODUCT_NAME,
                "A ferramenta de tradução ainda não está disponível.\n\n"
                + str(exc),
                parent=self,
            )
        finally:
            try:
                self.deiconify()
            except tk.TclError:
                pass

    def onAboutClicked(self) -> None:  # noqa: N802
        version = "1.0"
        version_text = self._t("main.version_string")
        version_text = _format_message(version_text, version)
        version_text = version_text.replace("%java.version%", sys.version.split()[0])
        version_text = version_text.replace("%java.vendor%", "Python")
        details = re.sub(r"<[^>]+>", "", self._t("main.about_text"))
        details = details.replace("\\\n", "\n").replace("\\", "")
        messagebox.showinfo(
            self._t("main.about_caption"),
            version_text + "\n\n" + details.strip(),
            parent=self,
        )

    def showErrorMessage(self, e: BaseException) -> None:  # noqa: N802
        if isinstance(e, BaseException):
            message = "".join(
                traceback.format_exception(type(e), e, e.__traceback__)
            )
        else:
            message = str(e)
        print(message, file=sys.stderr)
        try:
            messagebox.showerror(
                self._t("main.error_unexpected"),
                f"{e}\n\n{message[-2000:]}",
                parent=self,
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------------------
    @staticmethod
    def formatFunds(funds: int) -> str:  # noqa: N802
        return _format_message(MainWindow.strings.getString("funds"), int(funds))

    @staticmethod
    def formatGameDate(cityTime: int) -> str:  # noqa: N802
        city_time = int(cityTime)
        # Java trunca a divisão em direção a zero; ``//`` arredonda para
        # baixo quando o valor é negativo.
        years = int(city_time / 48)
        remainder = city_time - years * 48
        months = int(remainder / 4)
        year = 1900 + years
        month = months + 1
        day = (remainder - months * 4) * 7 + 1
        return _format_message(
            MainWindow.strings.getString("citytime"), (year, month, day)
        )

    def wrapActionListener(self, l: Callable[..., Any]) -> Callable[..., Any]:  # noqa: N802
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            try:
                return l(*args, **kwargs)
            except Exception as exc:
                self.showErrorMessage(exc)
                return None

        return wrapped

    def _t(self, key: str) -> str:
        return MainWindow.strings.getString(key)

    @staticmethod
    def _clear_bundle_caches() -> None:
        """Descarta caches de strings mantidos pelos módulos da GUI.

        Cada módulo guarda o bundle resolvido em ``_BUNDLES``; ao trocar de
        idioma é necessário forçar nova consulta a ``MainWindow.strings``.
        """
        for module_name in (
            "budget_dialog",
            "evaluation_pane",
            "graphs_pane",
            "messages_pane",
            "new_city_dialog",
            "notification_pane",
            "micropolis_drawing_area",
        ):
            try:
                module = importlib.import_module(f"micropolisj.gui.{module_name}")
            except Exception:
                continue
            cache = getattr(module, "_BUNDLES", None)
            if isinstance(cache, dict):
                cache.clear()
            # O canvas de desenho usa um cache próprio (``_GUI_STRINGS``).
            if module_name == "micropolis_drawing_area":
                try:
                    module._GUI_STRINGS = None
                except Exception:
                    pass

    def _load_photo(self, name: str) -> Any:
        if not name:
            return None
        key = name.lstrip("/")
        if key in self._photo_cache:
            return self._photo_cache[key]
        path = resource_path(key)
        try:
            image = tk.PhotoImage(master=self, file=str(path))
        except Exception:
            return None
        self._photo_cache[key] = image
        return image

    def _create_component(
        self,
        module_name: str,
        class_name: str,
        parent: Any,
        engine: Any = None,
    ) -> Any:
        try:
            module = importlib.import_module(f"micropolisj.gui.{module_name}")
            cls = getattr(module, class_name)
        except Exception:
            return None

        attempts: list[Callable[[], Any]] = []
        if engine is not None:
            attempts.extend(
                [
                    lambda: cls(engine, master=parent),
                    lambda: cls(engine, parent),
                    lambda: cls(parent, engine),
                    lambda: cls(parent, engine=engine),
                ]
            )
        else:
            attempts.extend(
                [
                    lambda: cls(master=parent),
                    lambda: cls(parent),
                    lambda: cls(),
                ]
            )

        last_error: Optional[BaseException] = None
        for attempt in attempts:
            try:
                return attempt()
            except TypeError as exc:
                last_error = exc
            except Exception:
                raise
        if last_error is not None:
            raise last_error
        return None

    def _create_dialog(self, module_name: str, class_name: str, *args: Any) -> Any:
        try:
            module = importlib.import_module(f"micropolisj.gui.{module_name}")
            cls = getattr(module, class_name)
        except Exception:
            return None

        attempts: list[Callable[[], Any]] = [
            lambda: cls(self, *args),
            lambda: cls(*args, self),
            lambda: cls(*args, master=self),
            lambda: cls(*args),
        ]
        last_error: Optional[BaseException] = None
        for attempt in attempts:
            try:
                return attempt()
            except TypeError as exc:
                last_error = exc
            except Exception:
                raise
        if last_error is not None:
            raise last_error
        return None

    def _show_dialog(self, dialog: Any) -> None:
        if dialog is None:
            return
        try:
            dialog.transient(self)
        except Exception:
            pass
        try:
            if hasattr(dialog, "setModal"):
                dialog.setModal(True)
        except Exception:
            pass
        try:
            dialog.grab_set()
        except Exception:
            pass
        try:
            if hasattr(dialog, "setVisible"):
                dialog.setVisible(True)
        except Exception:
            pass
        try:
            if dialog.winfo_exists():
                self.wait_window(dialog)
        except Exception:
            pass

    def _wire_engine_components(self) -> None:
        if self.engine is None:
            return
        for component in (self.demandInd, self.mapView):
            self._set_component_engine(component, self.engine)

    @staticmethod
    def _set_component_engine(component: Any, engine: Any) -> None:
        if component is None:
            return
        for method_name in ("setEngine", "set_engine"):
            method = getattr(component, method_name, None)
            if callable(method):
                try:
                    method(engine)
                except Exception:
                    pass
                return

    def _register_self_listeners(self, engine: Any) -> None:
        if engine is None:
            return
        self._engine_call_on(engine, "addListener", self)
        self._engine_call_on(engine, "addEarthquakeListener", self)

    def _unregister_self_listeners(self, engine: Any) -> None:
        if engine is None:
            return
        self._engine_call_on(engine, "removeListener", self)
        self._engine_call_on(engine, "removeEarthquakeListener", self)

    def _engine_method(self, name: str) -> Optional[Callable[..., Any]]:
        if self.engine is None:
            return None
        method = getattr(self.engine, name, None)
        if callable(method):
            return method
        snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
        method = getattr(self.engine, snake, None)
        return method if callable(method) else None

    def _engine_call(self, name: str, *args: Any) -> Any:
        method = self._engine_method(name)
        if method is None:
            return None
        return method(*args)

    @staticmethod
    def _engine_call_on(engine: Any, name: str, *args: Any) -> Any:
        if engine is None:
            return None
        method = getattr(engine, name, None)
        if not callable(method):
            snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
            method = getattr(engine, snake, None)
        if callable(method):
            try:
                return method(*args)
            except Exception:
                return None
        return None

    @staticmethod
    def _call_if_present(component: Any, name: str, *args: Any) -> Any:
        if component is None:
            return None
        method = getattr(component, name, None)
        if not callable(method):
            snake = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
            method = getattr(component, snake, None)
        if callable(method):
            try:
                return method(*args)
            except Exception:
                return None
        return None

    @staticmethod
    def _set_visible(component: Any, visible: bool) -> None:
        if component is None:
            return
        setter = getattr(component, "setVisible", None)
        if callable(setter):
            try:
                setter(visible)
                return
            except Exception:
                pass
        try:
            manager = component.winfo_manager()
        except Exception:
            manager = ""
        if visible:
            if not manager:
                try:
                    component.pack(fill="x")
                except Exception:
                    pass
        else:
            if manager:
                try:
                    component.pack_forget()
                except Exception:
                    pass

    def _city_location(self, ev: Any) -> Optional[CityLocation]:
        if self.drawingArea is None:
            return None
        try:
            loc = self.drawingArea.getCityLocation(ev.x, ev.y)
            if isinstance(loc, CityLocation):
                return loc
            if hasattr(loc, "x") and hasattr(loc, "y"):
                return CityLocation(int(loc.x), int(loc.y))
        except Exception:
            pass
        try:
            tile_size = int(self.drawingArea.getTileSize())
            x = int(self.drawingArea.canvasx(ev.x) // tile_size)
            y = int(self.drawingArea.canvasy(ev.y) // tile_size)
            return CityLocation(x, y)
        except Exception:
            return None

    @staticmethod
    def _tool_name(tool: Any) -> str:
        return getattr(tool, "name", str(tool))

    @staticmethod
    def _tool_dim(tool: Any, method_name: str) -> int:
        method = getattr(tool, method_name, None)
        if callable(method):
            try:
                return int(method())
            except Exception:
                pass
        return 1

    def _get_messages_text(self) -> str:
        if self.messagesPane is None:
            return ""
        for name in ("getText", "get_text"):
            method = getattr(self.messagesPane, name, None)
            if callable(method):
                try:
                    return str(method())
                except Exception:
                    pass
        try:
            return str(self.messagesPane.get("1.0", "end-1c"))
        except Exception:
            return ""

    def _set_messages_text(self, text: str) -> None:
        if self.messagesPane is None or not text:
            return
        for name in ("setText", "set_text"):
            method = getattr(self.messagesPane, name, None)
            if callable(method):
                try:
                    method(text)
                    return
                except Exception:
                    pass
        try:
            self.messagesPane.delete("1.0", "end")
            self.messagesPane.insert("1.0", text)
        except Exception:
            pass

    def _append_city_message(self, message: MicropolisMessage) -> None:
        if self.messagesPane is not None:
            self._call_if_present(self.messagesPane, "appendCityMessage", message)

    # Aliases no estilo Java/Swing ---------------------------------------
    def getEngine(self) -> Any:  # noqa: N802
        return self.engine

    def setTitle(self, title: str) -> None:  # noqa: N802
        self.title(title)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            self.deiconify()
        else:
            self.withdraw()

    def dispose(self) -> None:  # noqa: N802
        self._closing = True
        if self.isTimerActive():
            self.stopTimer()
        self.destroy()


class MicropolisToolReference:
    """Resolve ``MicropolisTool`` tardiamente a partir do nome Java.

    A enumeração ainda pode não existir durante a conversão; os métodos usados
    pela janela são mínimos e delegam à enumeração real quando disponível.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self._tool: Any = None
        try:
            from micropolisj.engine.micropolis_tool import MicropolisTool

            self._tool = getattr(MicropolisTool, name)
        except Exception:
            self._tool = None

    def __getattr__(self, item: str) -> Any:
        if self._tool is None:
            raise AttributeError(item)
        return getattr(self._tool, item)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, MicropolisToolReference):
            return self.name == other.name
        if self._tool is not None:
            return self._tool == other
        return self.name == getattr(other, "name", None)

    def __hash__(self) -> int:
        return hash(self.name)

    def __repr__(self) -> str:
        return f"MicropolisToolReference({self.name})"


class EarthquakeStepper:
    """Controlador do tremor de tela durante um terremoto."""

    def __init__(self, window: MainWindow) -> None:
        self.window = window
        self.count = 0

    def oneStep(self) -> None:  # noqa: N802
        self.count = (self.count + 1) % self.window._shake_steps()
        self.window._call_if_present(self.window.drawingArea, "shake", self.count)


# Inicializa os bundles de strings no equivalente ao bloco ``static`` Java.
MainWindow.applySavedLanguage()

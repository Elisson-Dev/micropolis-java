"""Modelo tabular de traduções (equivalente a ``StringsModel`` do Java).

As linhas representam chaves dos quatro *resource bundles* listados em
:attr:`StringsModel.FILES`; a coluna ``0`` mostra o identificador da chave e
as colunas seguintes mostram as traduções de cada ``Locale`` carregado.

Os arquivos ``.properties`` são lidos e gravados no formato clássico do
``java.util.Properties``: ISO-8859-1 com sequências de escape ``\\uXXXX``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

from micropolisj.resources import strings_dir


# ---------------------------------------------------------------------------
# Propriedades no formato java.util.Properties
# ---------------------------------------------------------------------------

def _unescape(text: str) -> str:
    """Decodifica escapes de uma linha ``.properties`` (``\\t``, ``\\uXXXX``...)."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue

        i += 1
        if i >= n:
            break
        esc = text[i]
        if esc == "t":
            out.append("\t")
            i += 1
        elif esc == "n":
            out.append("\n")
            i += 1
        elif esc == "r":
            out.append("\r")
            i += 1
        elif esc == "f":
            out.append("\f")
            i += 1
        elif esc == "u":
            hexa = text[i + 1:i + 5]
            if len(hexa) != 4:
                raise ValueError("Invalid unicode escape in properties file")
            out.append(chr(int(hexa, 16)))
            i += 5
        else:
            # Java descarta a barra invertida em escapes desconhecidos.
            out.append(esc)
            i += 1
    return "".join(out)


def _logical_lines(text: str) -> Iterable[str]:
    """Junta linhas de continuação (barra invertida no fim) e ignora comentários."""
    current: str | None = None
    for raw in text.split("\n"):
        if raw.endswith("\r"):
            raw = raw[:-1]
        line = raw.lstrip(" \t\f")

        if current is None:
            if not line or line[0] in "#!":
                continue
            current = line
        else:
            current += line

        # Conta barras invertidas finais: número ímpar indica continuação.
        backslashes = len(current) - len(current.rstrip("\\"))
        if backslashes % 2 == 1:
            current = current[:-1]
        else:
            yield current
            current = None

    if current is not None:
        yield current


def _split_key_value(line: str) -> tuple[str, str]:
    """Separa chave e valor respeitando escapes e os separadores ``=``/``:``."""
    key: list[str] = []
    i = 0
    n = len(line)
    escaped = False

    while i < n:
        ch = line[i]
        if escaped:
            key.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\":
            key.append(ch)
            escaped = True
            i += 1
            continue
        if ch in "=:" or ch in " \t\f":
            break
        key.append(ch)
        i += 1

    while i < n and line[i] in " \t\f":
        i += 1
    if i < n and line[i] in "=:":
        i += 1
        while i < n and line[i] in " \t\f":
            i += 1

    return _unescape("".join(key)), _unescape(line[i:])


def load_properties(path: Path) -> dict[str, str]:
    """Lê um arquivo ``.properties`` (ISO-8859-1) preservando a ordem."""
    text = path.read_text(encoding="latin-1")
    props: dict[str, str] = {}
    for line in _logical_lines(text):
        key, value = _split_key_value(line)
        props[key] = value
    return props


def _escape(text: str, escape_space: bool) -> str:
    """Aplica os escapes usados por ``Properties.store``."""
    out: list[str] = []
    for i, ch in enumerate(text):
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\f":
            out.append("\\f")
        elif ch in "=:#!":
            out.append("\\" + ch)
        elif ch == " " and (escape_space or i == 0):
            out.append("\\ ")
        elif code < 0x20 or code > 0x7E:
            out.append("\\u%04X" % code)
        else:
            out.append(ch)
    return "".join(out)


def store_properties(
    path: Path,
    props: dict[str, str],
    comment: str | None = None,
) -> None:
    """Grava um arquivo ``.properties`` no formato ISO-8859-1 do Java."""
    lines: list[str] = []
    if comment:
        for comment_line in comment.splitlines() or [""]:
            lines.append("#" + comment_line)
    for key, value in props.items():
        lines.append(_escape(key, True) + "=" + _escape(value, False))
    path.write_text("\n".join(lines) + "\n", encoding="latin-1", newline="\n")


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------

class StringsModel:
    """Modelo de tabela com as chaves traduzíveis e as traduções carregadas."""

    class MyLocaleInfo:
        """Propriedades de um ``Locale`` carregado e seu estado de modificação."""

        def __init__(self, code: str | None) -> None:
            self.code = code
            self.propsMap: dict[str, dict[str, str]] = {}
            self.dirty = False

    class StringInfo:
        """Referência a uma chave de texto: bundle de origem + identificador."""

        def __init__(self, file: str, id: str) -> None:  # noqa: A002 - nome Java
            self.file = file
            self.id = id

    #: Bundles do pacote ``micropolisj`` com textos traduzíveis.
    FILES = (
        "CityMessages",
        "CityStrings",
        "GuiStrings",
        "StatusMessages",
    )

    def __init__(self) -> None:
        self.workingDirectory: Path = Path.home() / "micropolis-translations"
        self.strings: list[StringsModel.StringInfo] = []
        self.locales: list[StringsModel.MyLocaleInfo] = []
        self._listeners: list[Callable[[], None]] = []

        loaded: list[StringsModel.StringInfo] = []
        for file in self.FILES:
            self.loadStrings(file, loaded)
        self.strings = loaded

    # -- carregamento -----------------------------------------------------

    @staticmethod
    def _bundledFile(file: str, localeCode: str | None) -> Path:
        name = file + ("_" + localeCode if localeCode is not None else "") + ".properties"
        return strings_dir() / name

    @staticmethod
    def loadStrings(file: str, ss: list[StringsModel.StringInfo]) -> None:
        """Lê as chaves de um bundle base, em ordem alfabética."""
        path = StringsModel._bundledFile(file, None)
        if not path.is_file():
            raise FileNotFoundError(path)
        props = load_properties(path)
        for prop_name in sorted(props.keys()):
            ss.append(StringsModel.StringInfo(file, prop_name))

    def getPFile(self, file: str, localeCode: str | None) -> Path:
        """Caminho do arquivo local (no diretório de trabalho do usuário)."""
        d = self.workingDirectory / "micropolisj"
        name = file + ("_" + localeCode if localeCode is not None else "") + ".properties"
        return d / name

    def addLocale(self, localeCode: str | None) -> None:
        """Carrega um ``Locale`` (bundle empacotado + traduções locais)."""
        li = StringsModel.MyLocaleInfo(localeCode)
        for file in self.FILES:
            p: dict[str, str] = {}
            bundled = self._bundledFile(file, localeCode)
            if bundled.is_file():
                p.update(load_properties(bundled))

            local = self.getPFile(file, localeCode)
            if local.is_file():
                p.update(load_properties(local))
            li.propsMap[file] = p

        self.locales.append(li)
        self.fireTableStructureChanged()

    def removeLocale(self, localeCode: str) -> None:
        """Remove as colunas do ``Locale`` informado (apenas em memória)."""
        assert localeCode is not None
        found = False
        for i in range(len(self.locales) - 1, -1, -1):
            if self.locales[i].code == localeCode:
                del self.locales[i]
                found = True
        if found:
            self.fireTableStructureChanged()

    def getAllLocaleCodes(self) -> list[str | None]:
        """Códigos dos locales carregados, na ordem das colunas."""
        return [loc.code for loc in self.locales]

    # -- API de tabela ----------------------------------------------------

    def getValueAt(self, row: int, col: int) -> str | None:  # noqa: N802
        if col == 0:
            return self.strings[row].id
        si = self.strings[row]
        loc = self.locales[col - 1]
        return loc.propsMap[si.file].get(si.id)

    def getRowCount(self) -> int:  # noqa: N802
        return len(self.strings)

    def getColumnCount(self) -> int:  # noqa: N802
        return 1 + len(self.locales)

    def getColumnClass(self, col: int):  # noqa: N802
        return str

    def getColumnName(self, col: int) -> str:  # noqa: N802
        if col == 0:
            return "String"
        loc = self.locales[col - 1]
        return loc.code if loc.code is not None else "C"

    def isCellEditable(self, row: int, col: int) -> bool:  # noqa: N802
        if col == 0:
            return False
        return self.locales[col - 1].code is not None

    def setValueAt(self, aValue: object, row: int, col: int) -> None:  # noqa: N802
        if col == 0:
            return
        si = self.strings[row]
        loc = self.locales[col - 1]
        loc.propsMap[si.file][si.id] = "" if aValue is None else str(aValue)
        loc.dirty = True
        self.fireTableDataChanged()

    # -- notificações -----------------------------------------------------

    def addTableModelListener(self, listener: Callable[[], None]) -> None:  # noqa: N802
        self._listeners.append(listener)

    def removeTableModelListener(self, listener: Callable[[], None]) -> None:  # noqa: N802
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def fireTableStructureChanged(self) -> None:  # noqa: N802
        self._notify()

    def fireTableDataChanged(self) -> None:  # noqa: N802
        self._notify()

    # -- gravação ---------------------------------------------------------

    def makeDirectories(self, f: Path) -> None:  # noqa: N802
        f.parent.mkdir(parents=True, exist_ok=True)

    def save(self) -> None:
        """Grava os quatro bundles de todos os locales modificados."""
        for loc in self.locales:
            if not loc.dirty:
                continue
            for file in self.FILES:
                p = loc.propsMap[file]
                f = self.getPFile(file, loc.code)
                self.makeDirectories(f)
                store_properties(f, p, loc.code)
            loc.dirty = False

"""Repositório global das especificações de tiles (``graphics/tiles.rc``).

O carregamento ocorre uma única vez, no import do módulo, em duas passadas:
primeiro todas as entradas são interpretadas, depois as referências cruzadas
(``becomes``, ``onpower``, ``onshutdown``, ``building-part`` e ``building``) são
resolvidas e os tiles periféricos de cada edifício recebem seu ``owner``.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from micropolisj.engine.tile_spec import TileSpec
from micropolisj.resources import asset_path, resource_path

UTF8 = "utf-8"

#: Especificações indexadas pelo número do tile.
tiles: List[TileSpec] = []

#: Especificações indexadas pelo nome da entrada em ``tiles.rc``.
tilesByName: Dict[str, TileSpec] = {}


def _tiles_rc_path():
    path = asset_path("graphics", "tiles.rc")
    if path.exists():
        return path
    return resource_path("tiles.rc")


def _unescape(text: str) -> str:
    """Processa os escapes do formato ``java.util.Properties``."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c != "\\" or i + 1 >= n:
            out.append(c)
            i += 1
            continue
        i += 1
        e = text[i]
        if e == "t":
            out.append("\t")
            i += 1
        elif e == "n":
            out.append("\n")
            i += 1
        elif e == "r":
            out.append("\r")
            i += 1
        elif e == "f":
            out.append("\f")
            i += 1
        elif e == "u" and i + 4 < n:
            try:
                out.append(chr(int(text[i + 1:i + 5], 16)))
                i += 5
            except ValueError:
                out.append(e)
                i += 1
        else:
            out.append(e)
            i += 1
    return "".join(out)


def _endsWithContinuation(line: str) -> bool:
    count = 0
    i = len(line) - 1
    while i >= 0 and line[i] == "\\":
        count += 1
        i -= 1
    return count % 2 == 1


def _load_properties(path) -> Dict[str, str]:
    """Lê um arquivo no formato ``Properties`` preservando a ordem das chaves."""
    recipe: Dict[str, str] = {}

    with open(path, "r", encoding=UTF8) as f:
        lines = f.read().splitlines()

    logical: List[str] = []
    pending = ""
    for physical in lines:
        line = physical.lstrip()
        if not pending and (not line or line[0] in "#!"):
            continue
        if _endsWithContinuation(line):
            pending += line[:-1] + " "
            continue
        logical.append(pending + line)
        pending = ""
    if pending:
        logical.append(pending)

    for line in logical:
        line = line.lstrip()
        if not line or line[0] in "#!":
            continue

        # Separa a chave do valor; '=' ':' ou espaço em branco terminam a chave.
        key_chars = []
        i = 0
        n = len(line)
        while i < n:
            c = line[i]
            if c == "\\" and i + 1 < n:
                key_chars.append(c)
                key_chars.append(line[i + 1])
                i += 2
                continue
            if c in "=:" or c.isspace():
                break
            key_chars.append(c)
            i += 1

        key = _unescape("".join(key_chars))

        # Pula espaços e um único separador '=' ou ':'.
        while i < n and line[i].isspace():
            i += 1
        if i < n and line[i] in "=:":
            i += 1
            while i < n and line[i].isspace():
                i += 1

        value = _unescape(line[i:])
        recipe[key] = value

    return recipe


def readTiles() -> None:
    """Executa a carga completa de ``tiles.rc`` em duas passadas."""
    tilesRc = _load_properties(_tiles_rc_path())

    tileNames = TileSpec.generateTileNames(tilesRc)
    loaded: List[Optional[TileSpec]] = [None] * len(tileNames)

    # 1ª passada: interpreta cada entrada.
    for i, tileName in enumerate(tileNames):
        rawSpec = tilesRc.get(tileName)
        if rawSpec is None:
            break

        ts = TileSpec.parse(i, tileName, rawSpec, tilesRc)
        tilesByName[tileName] = ts
        loaded[i] = ts

    # 2ª passada: resolve referências e propaga o vínculo de "owner".
    for i, ts in enumerate(loaded):
        if ts is None:
            continue
        ts.resolveReferences(tilesByName)

        bi = ts.getBuildingInfo()
        if bi is not None:
            for j, tid in enumerate(bi.members):
                offx = (-1 if bi.width >= 3 else 0) + j % bi.width
                offy = (-1 if bi.height >= 3 else 0) + j // bi.width

                member = loaded[tid]
                if (
                    member is not None
                    and member.owner is None
                    and (offx != 0 or offy != 0)
                ):
                    member.owner = ts
                    member.ownerOffsetX = offx
                    member.ownerOffsetY = offy

    tiles[:] = loaded  # type: ignore[arg-type]


class Tiles:
    """Fachada estática equivalente à classe ``Tiles`` do Java."""

    @staticmethod
    def load(tileName: str) -> Optional[TileSpec]:
        return tilesByName.get(tileName)

    @staticmethod
    def get(tileNumber: int) -> Optional[TileSpec]:
        if 0 <= tileNumber < len(tiles):
            return tiles[tileNumber]
        return None

    @staticmethod
    def checkTiles() -> None:
        # Reservado para validações futuras.
        for _ in tiles:
            pass


def _initialize() -> None:
    try:
        readTiles()
        Tiles.checkTiles()
    except OSError as e:
        raise RuntimeError(e) from e


_initialize()

# Mantém os campos e métodos estáticos visíveis também na classe.
Tiles.tiles = tiles
Tiles.tilesByName = tilesByName
Tiles.UTF8 = UTF8
Tiles.readTiles = staticmethod(readTiles)

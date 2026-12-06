"""Especificação de um tile carregada de ``graphics/tiles.rc``."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from micropolisj.engine.city_dimension import CityDimension

_NUMBERED_TILE_RE = re.compile(r"\d+$")


class TileSpec:
    """Metadados gráficos e comportamentais de um tipo de tile."""

    def __init__(self, tileNumber: int, tileName: str) -> None:
        self.tileNumber = tileNumber
        self.name = tileName
        self.animNext: Optional["TileSpec"] = None
        self.onPower: Optional["TileSpec"] = None
        self.onShutdown: Optional["TileSpec"] = None
        self.canBulldoze = False
        self.canBurn = False
        self.canConduct = False
        self.overWater = False
        self.zone = False
        self.owner: Optional["TileSpec"] = None
        self.ownerOffsetX = 0
        self.ownerOffsetY = 0
        self.buildingInfo: Optional["TileSpec.BuildingInfo"] = None
        self.attributes: Dict[str, str] = {}
        self.images: List[str] = []

    @staticmethod
    def parse(
        tileNumber: int,
        tileName: str,
        inStr: str,
        tilesRc: Dict[str, str],
    ) -> "TileSpec":
        ts = TileSpec(tileNumber, tileName)
        ts.load(inStr, tilesRc)
        return ts

    def getAttribute(self, key: str) -> Optional[str]:
        return self.attributes.get(key)

    def getBooleanAttribute(self, key: str) -> bool:
        v = self.getAttribute(key)
        return v is not None and v == "true"

    class BuildingInfo:
        """Geometria de um edifício multiparte."""

        def __init__(self) -> None:
            self.width = 0
            self.height = 0
            self.members: List[int] = []

    def getBuildingInfo(self) -> Optional["TileSpec.BuildingInfo"]:
        return self.buildingInfo

    def resolveBuildingInfo(self, tileMap: Dict[str, "TileSpec"]) -> None:
        tmp = self.getAttribute("building")
        if tmp is None:
            return

        bi = TileSpec.BuildingInfo()

        p2 = tmp.split("x")
        bi.width = int(p2[0])
        bi.height = int(p2[1])

        bi.members = [0] * (bi.width * bi.height)
        startTile = self.tileNumber
        # Em edifícios com lado >= 3 o tile central fica em (1, 1).
        if bi.width >= 3:
            startTile -= 1
        if bi.height >= 3:
            startTile -= bi.width

        for row in range(bi.height):
            for col in range(bi.width):
                bi.members[row * bi.width + col] = startTile
                startTile += 1

        self.buildingInfo = bi

    def getBuildingSize(self) -> Optional[CityDimension]:
        if self.buildingInfo is not None:
            return CityDimension(
                self.buildingInfo.width,
                self.buildingInfo.height,
            )
        return None

    def getDescriptionNumber(self) -> int:
        v = self.getAttribute("description")
        if v is not None and v.startswith("#"):
            return int(v[1:])
        if self.owner is not None:
            return self.owner.getDescriptionNumber()
        return -1

    def getImages(self) -> List[str]:
        return list(self.images)

    def getPollutionValue(self) -> int:
        v = self.getAttribute("pollution")
        if v is not None:
            return int(v)
        elif self.owner is not None:
            return self.owner.getPollutionValue()
        else:
            return 0

    def getPopulation(self) -> int:
        v = self.getAttribute("population")
        if v is not None:
            return int(v)
        else:
            return 0

    def load(self, inStr: str, tilesRc: Dict[str, str]) -> None:
        scanner = TileSpec.Scanner(inStr)

        while scanner.hasMore():
            ch = scanner.peekChar()

            if ch == ord("("):
                # Atributo na forma (chave) ou (chave=valor).
                scanner.eatChar(ord("("))
                k = scanner.readAttributeKey()
                v = "true"
                if scanner.peekChar() == ord("="):
                    scanner.eatChar(ord("="))
                    v = scanner.readAttributeValue()
                scanner.eatChar(ord(")"))

                if k not in self.attributes:
                    self.attributes[k] = v
                    # Herança: se a chave existe como macro em tiles.rc,
                    # expande recursivamente os atributos/imagens dela.
                    sup = tilesRc.get(k)
                    if sup is not None:
                        self.load(sup, tilesRc)
                else:
                    self.attributes[k] = v

            elif ch == ord("|") or ch == ord(","):
                scanner.eatChar(ch)

            else:
                self.images.append(scanner.readImageSpec())

        self.canBulldoze = self.getBooleanAttribute("bulldozable")
        self.canBurn = not self.getBooleanAttribute("noburn")
        self.canConduct = self.getBooleanAttribute("conducts")
        self.overWater = self.getBooleanAttribute("overwater")
        self.zone = self.getBooleanAttribute("zone")

    class Scanner:
        """Léxer simples usado por :meth:`TileSpec.load`."""

        def __init__(self, str_: str) -> None:
            self.str = str_
            self.off = 0

        def _skipWhitespace(self) -> None:
            while self.off < len(self.str) and self.str[self.off].isspace():
                self.off += 1

        def peekChar(self) -> int:
            self._skipWhitespace()
            if self.off < len(self.str):
                return ord(self.str[self.off])
            return -1

        def eatChar(self, ch: int) -> None:
            self._skipWhitespace()
            assert ord(self.str[self.off]) == ch
            self.off += 1

        def readAttributeKey(self) -> Optional[str]:
            self._skipWhitespace()

            start = self.off
            while (
                self.off < len(self.str)
                and (
                    self.str[self.off] == "-"
                    or self.str[self.off].isalnum()
                )
            ):
                self.off += 1

            if self.off != start:
                return self.str[start:self.off]
            return None

        def readAttributeValue(self) -> str:
            return self._readString()

        def readImageSpec(self) -> str:
            return self._readString()

        def _readString(self) -> str:
            self._skipWhitespace()

            endQuote = 0
            if self.peekChar() == ord('"'):
                self.off += 1
                endQuote = ord('"')

            start = self.off
            while self.off < len(self.str):
                c = self.str[self.off]
                if endQuote != 0 and c == chr(endQuote):
                    end = self.off
                    self.off += 1
                    return self.str[start:end]
                elif endQuote == 0 and (
                    c.isspace() or c == ")" or c == "|"
                ):
                    return self.str[start:self.off]
                self.off += 1
            return self.str[start:]

        def hasMore(self) -> bool:
            return self.peekChar() != -1

    def __str__(self) -> str:
        return "{tile:" + self.name + "}"

    __repr__ = __str__

    def isNumberedTile(self) -> bool:
        return _NUMBERED_TILE_RE.fullmatch(self.name) is not None

    def resolveReferences(self, tileMap: Dict[str, "TileSpec"]) -> None:
        tmp = self.getAttribute("becomes")
        if tmp is not None:
            self.animNext = tileMap.get(tmp)
        tmp = self.getAttribute("onpower")
        if tmp is not None:
            self.onPower = tileMap.get(tmp)
        tmp = self.getAttribute("onshutdown")
        if tmp is not None:
            self.onShutdown = tileMap.get(tmp)
        tmp = self.getAttribute("building-part")
        if tmp is not None:
            self.handleBuildingPart(tmp, tileMap)

        self.resolveBuildingInfo(tileMap)

    def handleBuildingPart(
        self, text: str, tileMap: Dict[str, "TileSpec"]
    ) -> None:
        parts = text.split(",")
        if len(parts) != 3:
            raise RuntimeError("Invalid building-part specification")

        self.owner = tileMap.get(parts[0])
        self.ownerOffsetX = int(parts[1])
        self.ownerOffsetY = int(parts[2])

        assert self.owner is not None
        assert self.ownerOffsetX != 0 or self.ownerOffsetY != 0

    @staticmethod
    def generateTileNames(recipe: Dict[str, str]) -> List[str]:
        ntiles = len(recipe)
        tileNames: List[str] = [""] * ntiles
        ntiles = 0

        # Primeiro a sequência contígua 0, 1, 2, ...
        i = 0
        while str(i) in recipe:
            tileNames[ntiles] = str(i)
            ntiles += 1
            i += 1
        naturalNumberTiles = ntiles

        # Depois as demais chaves (macros/numéricas esparsas).
        for n in recipe.keys():
            if _NUMBERED_TILE_RE.fullmatch(n) is not None:
                x = int(n)
                if 0 <= x < naturalNumberTiles:
                    continue
            tileNames[ntiles] = n
            ntiles += 1

        assert ntiles == len(tileNames)
        return tileNames

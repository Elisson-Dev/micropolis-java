"""Nomes simbólicos dos tiles, máscaras de bits e consultas auxiliares.

Cada célula do mapa é um inteiro de 16 bits: os 10 bits inferiores
(``LOMASK``) guardam o ID do tile e o bit 15 (``PWRBIT``) indica se o tile está
energizado.  Os demais bits de status não são usados neste porte.
"""

from __future__ import annotations

from typing import Optional

from micropolisj.engine.city_dimension import CityDimension
from micropolisj.engine.tiles import Tiles


class TileConstants:
    """Constantes e funções utilitárias de tiles (equivalente a ``TileConstants``)."""

    #
    # IDs de terreno, infraestrutura, zonas e animações
    #
    CLEAR = -1
    DIRT = 0
    RIVER = 2
    REDGE = 3
    CHANNEL = 4
    RIVEDGE = 5
    FIRSTRIVEDGE = 5
    LASTRIVEDGE = 20
    TREEBASE = 21
    WOODS_LOW = TREEBASE
    WOODS = 37
    WOODS_HIGH = 39
    WOODS2 = 40
    WOODS5 = 43
    RUBBLE = 44
    LASTRUBBLE = 47
    FLOOD = 48
    LASTFLOOD = 51
    RADTILE = 52
    FIRE = 56
    ROADBASE = 64
    HBRIDGE = 64
    VBRIDGE = 65
    ROADS = 66
    ROADS2 = 67
    ROADS3 = 68
    ROADS4 = 69
    ROADS5 = 70
    ROADS6 = 71
    ROADS7 = 72
    ROADS8 = 73
    ROADS9 = 74
    ROADS10 = 75
    INTERSECTION = 76
    HROADPOWER = 77
    VROADPOWER = 78
    BRWH = 79
    LTRFBASE = 80
    BRWV = 95
    HTRFBASE = 144
    LASTROAD = 206
    POWERBASE = 208
    HPOWER = 208
    VPOWER = 209
    LHPOWER = 210
    LVPOWER = 211
    LVPOWER2 = 212
    LVPOWER3 = 213
    LVPOWER4 = 214
    LVPOWER5 = 215
    LVPOWER6 = 216
    LVPOWER7 = 217
    LVPOWER8 = 218
    LVPOWER9 = 219
    LVPOWER10 = 220
    RAILHPOWERV = 221
    RAILVPOWERH = 222
    LASTPOWER = 222
    RAILBASE = 224
    HRAIL = 224
    VRAIL = 225
    LHRAIL = 226
    LVRAIL = 227
    LVRAIL2 = 228
    LVRAIL3 = 229
    LVRAIL4 = 230
    LVRAIL5 = 231
    LVRAIL6 = 232
    LVRAIL7 = 233
    LVRAIL8 = 234
    LVRAIL9 = 235
    LVRAIL10 = 236
    HRAILROAD = 237
    VRAILROAD = 238
    LASTRAIL = 238
    RESBASE = 240
    RESCLR = 244
    HOUSE = 249
    LHTHR = 249
    HHTHR = 260
    RZB = 265
    HOSPITAL = 409
    CHURCH = 418
    COMBASE = 423
    COMCLR = 427
    CZB = 436
    INDBASE = 612
    INDCLR = 616
    IZB = 625
    PORTBASE = 693
    PORT = 698
    AIRPORT = 716
    POWERPLANT = 750
    FIRESTATION = 765
    POLICESTATION = 774
    STADIUM = 784
    FULLSTADIUM = 800
    NUCLEAR = 816
    LASTZONE = 826
    LIGHTNINGBOLT = 827
    HBRDG0 = 828
    HBRDG1 = 829
    HBRDG2 = 830
    HBRDG3 = 831
    FOUNTAIN = 840
    TINYEXP = 860
    LASTTINYEXP = 867
    FOOTBALLGAME1 = 932
    FOOTBALLGAME2 = 940
    VBRDG0 = 948
    VBRDG1 = 949
    VBRDG2 = 950
    VBRDG3 = 951
    LAST_TILE = 956

    #
    # Máscaras e bits de status
    #
    PWRBIT = 32768
    ALLBITS = 64512
    LOMASK = 1023

    def __init__(self) -> None:  # impede instanciação
        raise TypeError("TileConstants não pode ser instanciada")

    @staticmethod
    def canAutoBulldozeRRW(tileValue: int) -> bool:
        return (
            (FIRSTRIVEDGE <= tileValue <= LASTRUBBLE)
            or (TINYEXP <= tileValue <= LASTTINYEXP)
        )

    @staticmethod
    def canAutoBulldozeZ(tileValue: int) -> bool:
        if (
            (FIRSTRIVEDGE <= tileValue <= LASTRUBBLE)
            or (POWERBASE + 2 <= tileValue <= POWERBASE + 12)
            or (TINYEXP <= tileValue <= LASTTINYEXP)
        ):
            return True
        return False

    @staticmethod
    def getTileBehavior(tile: int):
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        return ts.getAttribute("behavior") if ts is not None else None

    @staticmethod
    def getDescriptionNumber(tile: int) -> int:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        if ts is not None:
            return ts.getDescriptionNumber()
        return -1

    @staticmethod
    def getPollutionValue(tile: int) -> int:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec.getPollutionValue() if spec is not None else 0

    @staticmethod
    def isAnimated(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.animNext is not None

    @staticmethod
    def isArsonable(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return (
            not TileConstants.isZoneCenter(tile)
            and tile >= LHTHR
            and tile <= LASTZONE
        )

    @staticmethod
    def isBridge(tile: int) -> bool:
        return TileConstants.isRoad(tile) and not TileConstants.isCombustible(tile)

    @staticmethod
    def isCombustible(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.canBurn

    @staticmethod
    def isConductive(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.canConduct

    @staticmethod
    def isIndestructible(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return tile >= RUBBLE and tile < ROADBASE

    @staticmethod
    def isIndestructible2(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return tile >= FLOOD and tile < ROADBASE

    @staticmethod
    def isOverWater(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.overWater

    @staticmethod
    def isRubble(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return RUBBLE <= tile <= LASTRUBBLE

    @staticmethod
    def isTree(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return WOODS_LOW <= tile <= WOODS_HIGH

    @staticmethod
    def isVulnerable(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        if (
            tile < RESBASE
            or tile > LASTZONE
            or TileConstants.isZoneCenter(tile)
        ):
            return False
        return True

    @staticmethod
    def checkWet(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return (
            tile == POWERBASE
            or tile == POWERBASE + 1
            or tile == RAILBASE
            or tile == RAILBASE + 1
            or tile == BRWH
            or tile == BRWV
        )

    @staticmethod
    def getZoneSizeFor(tile: int) -> Optional[CityDimension]:
        assert TileConstants.isZoneCenter(tile)
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec.getBuildingSize() if spec is not None else None

    @staticmethod
    def isConstructed(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return tile >= 0 and tile >= ROADBASE

    @staticmethod
    def isRiverEdge(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return FIRSTRIVEDGE <= tile <= LASTRIVEDGE

    @staticmethod
    def isDozeable(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.canBulldoze

    @staticmethod
    def isFloodable(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return tile == DIRT or (
            TileConstants.isDozeable(tile) and TileConstants.isCombustible(tile)
        )

    @staticmethod
    def isRoad(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return ROADBASE <= tile < POWERBASE

    @staticmethod
    def isRoadAny(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return (
            (ROADBASE <= tile < POWERBASE)
            or tile == HRAILROAD
            or tile == VRAILROAD
        )

    @staticmethod
    def isRoadDynamic(tile: int) -> bool:
        tmp = TileConstants.neutralizeRoad(tile)
        return ROADS <= tmp <= INTERSECTION

    @staticmethod
    def roadConnectsEast(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            (tile == VRAILROAD or (ROADBASE <= tile <= VROADPOWER))
            and tile != VROADPOWER
            and tile != HRAILROAD
            and tile != VBRIDGE
        )

    @staticmethod
    def roadConnectsNorth(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            (tile == HRAILROAD or (ROADBASE <= tile <= VROADPOWER))
            and tile != HROADPOWER
            and tile != VRAILROAD
            and tile != ROADBASE
        )

    @staticmethod
    def roadConnectsSouth(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            (tile == HRAILROAD or (ROADBASE <= tile <= VROADPOWER))
            and tile != HROADPOWER
            and tile != VRAILROAD
            and tile != ROADBASE
        )

    @staticmethod
    def roadConnectsWest(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            (tile == VRAILROAD or (ROADBASE <= tile <= VROADPOWER))
            and tile != VROADPOWER
            and tile != HRAILROAD
            and tile != VBRIDGE
        )

    @staticmethod
    def isRail(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return RAILBASE <= tile < RESBASE

    @staticmethod
    def isRailAny(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return (
            (RAILBASE <= tile < RESBASE)
            or tile == RAILHPOWERV
            or tile == RAILVPOWERH
        )

    @staticmethod
    def isRailDynamic(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return LHRAIL <= tile <= LVRAIL10

    @staticmethod
    def railConnectsEast(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            RAILHPOWERV <= tile <= VRAILROAD
            and tile != RAILVPOWERH
            and tile != VRAILROAD
            and tile != VRAIL
        )

    @staticmethod
    def railConnectsNorth(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            RAILHPOWERV <= tile <= VRAILROAD
            and tile != RAILHPOWERV
            and tile != HRAILROAD
            and tile != HRAIL
        )

    @staticmethod
    def railConnectsSouth(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            RAILHPOWERV <= tile <= VRAILROAD
            and tile != RAILHPOWERV
            and tile != HRAILROAD
            and tile != HRAIL
        )

    @staticmethod
    def railConnectsWest(tile: int) -> bool:
        tile = TileConstants.neutralizeRoad(tile)
        return (
            RAILHPOWERV <= tile <= VRAILROAD
            and tile != RAILVPOWERH
            and tile != VRAILROAD
            and tile != VRAIL
        )

    @staticmethod
    def isWireDynamic(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return LHPOWER <= tile <= LVPOWER10

    @staticmethod
    def wireConnectsEast(tile: int) -> bool:
        ntile = TileConstants.neutralizeRoad(tile)
        return (
            TileConstants.isConductive(tile)
            and ntile != HPOWER
            and ntile != HROADPOWER
            and ntile != RAILHPOWERV
        )

    @staticmethod
    def wireConnectsNorth(tile: int) -> bool:
        ntile = TileConstants.neutralizeRoad(tile)
        return (
            TileConstants.isConductive(tile)
            and ntile != VPOWER
            and ntile != VROADPOWER
            and ntile != RAILVPOWERH
        )

    @staticmethod
    def wireConnectsSouth(tile: int) -> bool:
        ntile = TileConstants.neutralizeRoad(tile)
        return (
            TileConstants.isConductive(tile)
            and ntile != VPOWER
            and ntile != VROADPOWER
            and ntile != RAILVPOWERH
        )

    @staticmethod
    def wireConnectsWest(tile: int) -> bool:
        ntile = TileConstants.neutralizeRoad(tile)
        return (
            TileConstants.isConductive(tile)
            and ntile != HPOWER
            and ntile != HROADPOWER
            and ntile != RAILHPOWERV
        )

    @staticmethod
    def isCommercialZone(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        if ts is not None:
            if ts.owner is not None:
                ts = ts.owner
            return ts.getBooleanAttribute("commercial-zone")
        return False

    @staticmethod
    def isHospitalOrChurch(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return HOSPITAL <= tile < COMBASE

    @staticmethod
    def isIndustrialZone(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        if ts is not None:
            if ts.owner is not None:
                ts = ts.owner
            return ts.getBooleanAttribute("industrial-zone")
        return False

    @staticmethod
    def isResidentialClear(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return RESBASE <= tile <= RESBASE + 8

    @staticmethod
    def isResidentialZone(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return RESBASE <= tile < HOSPITAL

    @staticmethod
    def isResidentialZoneAny(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        if ts is not None:
            if ts.owner is not None:
                ts = ts.owner
            return ts.getBooleanAttribute("residential-zone")
        return False

    @staticmethod
    def isZoneAny(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        return tile >= RESBASE

    @staticmethod
    def isZoneCenter(tile: int) -> bool:
        assert (tile & LOMASK) == tile

        spec = Tiles.get(tile)
        return spec is not None and spec.zone

    @staticmethod
    def neutralizeRoad(tile: int) -> int:
        assert (tile & LOMASK) == tile

        if ROADBASE <= tile <= LASTROAD:
            tile = ((tile - ROADBASE) & 0xF) + ROADBASE
        return tile

    @staticmethod
    def residentialZonePop(tile: int) -> int:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        return ts.getPopulation()

    @staticmethod
    def commercialZonePop(tile: int) -> int:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        return ts.getPopulation() // 8

    @staticmethod
    def industrialZonePop(tile: int) -> int:
        assert (tile & LOMASK) == tile

        ts = Tiles.get(tile)
        return ts.getPopulation() // 8


#
# Tabelas de auto-conexão (máscara de 4 bits: Norte=1, Leste=2, Sul=4, Oeste=8)
#
RoadTable = [
    TileConstants.ROADS, TileConstants.ROADS2, TileConstants.ROADS, TileConstants.ROADS3,
    TileConstants.ROADS2, TileConstants.ROADS2, TileConstants.ROADS4, TileConstants.ROADS8,
    TileConstants.ROADS, TileConstants.ROADS6, TileConstants.ROADS, TileConstants.ROADS7,
    TileConstants.ROADS5, TileConstants.ROADS10, TileConstants.ROADS9, TileConstants.INTERSECTION,
]

RailTable = [
    TileConstants.LHRAIL, TileConstants.LVRAIL, TileConstants.LHRAIL, TileConstants.LVRAIL2,
    TileConstants.LVRAIL, TileConstants.LVRAIL, TileConstants.LVRAIL3, TileConstants.LVRAIL7,
    TileConstants.LHRAIL, TileConstants.LVRAIL5, TileConstants.LHRAIL, TileConstants.LVRAIL6,
    TileConstants.LVRAIL4, TileConstants.LVRAIL9, TileConstants.LVRAIL8, TileConstants.LVRAIL10,
]

WireTable = [
    TileConstants.LHPOWER, TileConstants.LVPOWER, TileConstants.LHPOWER, TileConstants.LVPOWER2,
    TileConstants.LVPOWER, TileConstants.LVPOWER, TileConstants.LVPOWER3, TileConstants.LVPOWER7,
    TileConstants.LHPOWER, TileConstants.LVPOWER5, TileConstants.LHPOWER, TileConstants.LVPOWER6,
    TileConstants.LVPOWER4, TileConstants.LVPOWER9, TileConstants.LVPOWER8, TileConstants.LVPOWER10,
]

# As tabelas também ficam disponíveis como atributos da classe.
TileConstants.RoadTable = RoadTable
TileConstants.RailTable = RailTable
TileConstants.WireTable = WireTable

# Reexporta constantes, tabelas e métodos estáticos no nível do módulo, para
# que tanto ``TileConstants.LOMASK``/``TileConstants.isZoneCenter(...)`` quanto
# o estilo Java ``from ... import LOMASK``/``isZoneCenter(...)`` funcionem.
for _name, _value in list(vars(TileConstants).items()):
    if _name.isupper() or _name in ("RoadTable", "RailTable", "WireTable"):
        globals()[_name] = _value
    elif isinstance(_value, staticmethod):
        globals()[_name] = getattr(TileConstants, _name)
del _name, _value

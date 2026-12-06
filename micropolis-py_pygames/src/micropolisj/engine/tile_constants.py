# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Define os nomes simbólicos (IDs numéricos) dos tiles do mapa, as máscaras de
bits de estado e as funções auxiliares para consultar atributos e conexões dos
tiles na simulação.

Codificação de cada célula do mapa (inteiro de 16 bits sem sinal):
- Bits 0..9 (``LOMASK = 0x03FF = 1023``): ID numérico puro do tile em ``tiles.rc``.
- Bits 10..15 (``ALLBITS = 0xFC00 = 64512``): flags de status; apenas o bit 15
  (``PWRBIT = 0x8000 = 32768``) indica se o tile está energizado.
"""

from __future__ import annotations

from typing import Optional

from .city_dimension import CityDimension
from .tiles import Tiles

# ---------------------------------------------------------------------------
# Mapeamento de IDs de terreno, infraestrutura, zonas e animações
# ---------------------------------------------------------------------------

CLEAR: int = -1
DIRT: int = 0
RIVER: int = 2
REDGE: int = 3
CHANNEL: int = 4
RIVEDGE: int = 5
FIRSTRIVEDGE: int = 5
LASTRIVEDGE: int = 20
TREEBASE: int = 21
WOODS_LOW: int = TREEBASE
WOODS: int = 37
WOODS_HIGH: int = 39
WOODS2: int = 40
WOODS5: int = 43
RUBBLE: int = 44
LASTRUBBLE: int = 47
FLOOD: int = 48
LASTFLOOD: int = 51
RADTILE: int = 52
FIRE: int = 56
ROADBASE: int = 64
HBRIDGE: int = 64
VBRIDGE: int = 65
ROADS: int = 66
ROADS2: int = 67
ROADS3: int = 68
ROADS4: int = 69
ROADS5: int = 70
ROADS6: int = 71
ROADS7: int = 72
ROADS8: int = 73
ROADS9: int = 74
ROADS10: int = 75
INTERSECTION: int = 76
HROADPOWER: int = 77
VROADPOWER: int = 78
BRWH: int = 79
LTRFBASE: int = 80
BRWV: int = 95
HTRFBASE: int = 144
LASTROAD: int = 206
POWERBASE: int = 208
HPOWER: int = 208
VPOWER: int = 209
LHPOWER: int = 210
LVPOWER: int = 211
LVPOWER2: int = 212
LVPOWER3: int = 213
LVPOWER4: int = 214
LVPOWER5: int = 215
LVPOWER6: int = 216
LVPOWER7: int = 217
LVPOWER8: int = 218
LVPOWER9: int = 219
LVPOWER10: int = 220
RAILHPOWERV: int = 221
RAILVPOWERH: int = 222
LASTPOWER: int = 222
RAILBASE: int = 224
HRAIL: int = 224
VRAIL: int = 225
LHRAIL: int = 226
LVRAIL: int = 227
LVRAIL2: int = 228
LVRAIL3: int = 229
LVRAIL4: int = 230
LVRAIL5: int = 231
LVRAIL6: int = 232
LVRAIL7: int = 233
LVRAIL8: int = 234
LVRAIL9: int = 235
LVRAIL10: int = 236
HRAILROAD: int = 237
VRAILROAD: int = 238
LASTRAIL: int = 238
RESBASE: int = 240
RESCLR: int = 244
HOUSE: int = 249
LHTHR: int = 249
HHTHR: int = 260
RZB: int = 265
HOSPITAL: int = 409
CHURCH: int = 418
COMBASE: int = 423
COMCLR: int = 427
CZB: int = 436
INDBASE: int = 612
INDCLR: int = 616
IZB: int = 625
PORTBASE: int = 693
PORT: int = 698
AIRPORT: int = 716
POWERPLANT: int = 750
FIRESTATION: int = 765
POLICESTATION: int = 774
STADIUM: int = 784
FULLSTADIUM: int = 800
NUCLEAR: int = 816
LASTZONE: int = 826
LIGHTNINGBOLT: int = 827
HBRDG0: int = 828
HBRDG1: int = 829
HBRDG2: int = 830
HBRDG3: int = 831
FOUNTAIN: int = 840
TINYEXP: int = 860
LASTTINYEXP: int = 867
FOOTBALLGAME1: int = 932
FOOTBALLGAME2: int = 940
VBRDG0: int = 948
VBRDG1: int = 949
VBRDG2: int = 950
VBRDG3: int = 951
LAST_TILE: int = 956

# Tabelas de lookup (máscara 4 bits: Norte=1, Leste=2, Sul=4, Oeste=8)
ROAD_TABLE: tuple[int, ...] = (
    ROADS, ROADS2, ROADS, ROADS3,
    ROADS2, ROADS2, ROADS4, ROADS8,
    ROADS, ROADS6, ROADS, ROADS7,
    ROADS5, ROADS10, ROADS9, INTERSECTION,
)

RAIL_TABLE: tuple[int, ...] = (
    LHRAIL, LVRAIL, LHRAIL, LVRAIL2,
    LVRAIL, LVRAIL, LVRAIL3, LVRAIL7,
    LHRAIL, LVRAIL5, LHRAIL, LVRAIL6,
    LVRAIL4, LVRAIL9, LVRAIL8, LVRAIL10,
)

WIRE_TABLE: tuple[int, ...] = (
    LHPOWER, LVPOWER, LHPOWER, LVPOWER2,
    LVPOWER, LVPOWER, LVPOWER3, LVPOWER7,
    LHPOWER, LVPOWER5, LHPOWER, LVPOWER6,
    LVPOWER4, LVPOWER9, LVPOWER8, LVPOWER10,
)

# Máscaras e bits de status (bits 10..15)
PWRBIT: int = 32768   # 0x8000 (bit 15: energizado)
ALLBITS: int = 64512  # 0xFC00 (6 bits superiores)
LOMASK: int = 1023    # 0x03FF (10 bits inferiores: ID do tile)


# ---------------------------------------------------------------------------
# Funções auxiliares de consulta de atributos e conexões
# ---------------------------------------------------------------------------

def can_auto_bulldoze_rrw(tile_value: int) -> bool:
    """Verifica se o tile pode ser auto-demolido ao traçar estrada, trilho ou fio."""
    return (FIRSTRIVEDGE <= tile_value <= LASTRUBBLE) or (
        TINYEXP <= tile_value <= LASTTINYEXP
    )


def can_auto_bulldoze_z(tile_value: int) -> bool:
    """Verifica se o tile pode ser auto-demolido ao posicionar uma zona ou edifício."""
    return (
        (FIRSTRIVEDGE <= tile_value <= LASTRUBBLE)
        or (POWERBASE + 2 <= tile_value <= POWERBASE + 12)
        or (TINYEXP <= tile_value <= LASTTINYEXP)
    )


def get_tile_behavior(tile: int) -> Optional[str]:
    """Retorna o nome do atributo ``behavior`` em ``tiles.rc`` para o tile puro."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    return ts.get_attribute("behavior") if ts is not None else None


def get_description_number(tile: int) -> int:
    """Retorna o índice numérico de descrição do tile (usado em ``ZoneStatus``)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    return ts.get_description_number() if ts is not None else -1


def get_pollution_value(tile: int) -> int:
    """Retorna a poluição emitida pelo tile (herdando do ``owner`` se aplicável)."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec.get_pollution_value() if spec is not None else 0


def is_animated(tile: int) -> bool:
    """Verifica se o tile faz parte de uma cadeia animada (``becomes``)."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.anim_next is not None


def is_arsonable(tile: int) -> bool:
    """Verifica se o tile pode ser alvo de incêndio espontâneo (``set_fire``)."""
    assert (tile & LOMASK) == tile
    return (not is_zone_center(tile)) and (LHTHR <= tile <= LASTZONE)


def is_bridge(tile: int) -> bool:
    """Verifica se o tile é uma ponte rodoviária sobre água."""
    return is_road(tile) and not is_combustible(tile)


def is_combustible(tile: int) -> bool:
    """Verifica se o tile é combustível (pode pegar fogo)."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.can_burn


def is_conductive(tile: int) -> bool:
    """Verifica se o tile conduz eletricidade na rede de distribuição."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.can_conduct


def is_indestructible(tile: int) -> bool:
    """Verifica se o tile bloqueia reparo de zona (escombro, enchente, radiação ou fogo)."""
    assert (tile & LOMASK) == tile
    return RUBBLE <= tile < ROADBASE


def is_indestructible2(tile: int) -> bool:
    """Verifica se o tile bloqueia ``zone_plop`` (enchente, radiação ou fogo)."""
    assert (tile & LOMASK) == tile
    return FLOOD <= tile < ROADBASE


def is_over_water(tile: int) -> bool:
    """Verifica se o tile representa uma estrutura construída sobre água."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.over_water


def is_rubble(tile: int) -> bool:
    """Verifica se o tile é escombro/entulho."""
    assert (tile & LOMASK) == tile
    return RUBBLE <= tile <= LASTRUBBLE


def is_tree(tile: int) -> bool:
    """Verifica se o tile é árvore/floresta."""
    assert (tile & LOMASK) == tile
    return WOODS_LOW <= tile <= WOODS_HIGH


def is_vulnerable(tile: int) -> bool:
    """Verifica se o tile é vulnerável a danos durante terremotos."""
    assert (tile & LOMASK) == tile
    if tile < RESBASE or tile > LASTZONE or is_zone_center(tile):
        return False
    return True


def check_wet(tile: int) -> bool:
    """Verifica se o tile sobre água deve reverter a rio ao ser demolido."""
    assert (tile & LOMASK) == tile
    return tile in (POWERBASE, POWERBASE + 1, RAILBASE, RAILBASE + 1, BRWH, BRWV)


def get_zone_size_for(tile: int) -> Optional[CityDimension]:
    """Retorna as dimensões (largura x altura) da zona cujo centro é ``tile``."""
    assert is_zone_center(tile)
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec.get_building_size() if spec is not None else None


def is_constructed(tile: int) -> bool:
    """Verifica se o tile representa obra construída pelo jogador (ID >= ``ROADBASE``)."""
    assert (tile & LOMASK) == tile
    return tile >= ROADBASE


def is_river_edge(tile: int) -> bool:
    """Verifica se o tile é margem de rio."""
    assert (tile & LOMASK) == tile
    return FIRSTRIVEDGE <= tile <= LASTRIVEDGE


def is_dozeable(tile: int) -> bool:
    """Verifica se o tile pode ser demolido com a escavadeira."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.can_bulldoze


def is_floodable(tile: int) -> bool:
    """Verifica se o tile pode ser alagado durante uma enchente."""
    assert (tile & LOMASK) == tile
    return tile == DIRT or (is_dozeable(tile) and is_combustible(tile))


def is_road(tile: int) -> bool:
    """Verifica se o tile pertence à faixa exclusiva de estradas (sem passagens de nível)."""
    assert (tile & LOMASK) == tile
    return ROADBASE <= tile < POWERBASE


def is_road_any(tile: int) -> bool:
    """Verifica se veículos rodoviários trafegam neste tile (inclui passagens de nível)."""
    assert (tile & LOMASK) == tile
    return (ROADBASE <= tile < POWERBASE) or tile in (HRAILROAD, VRAILROAD)


def is_road_dynamic(tile: int) -> bool:
    """Verifica se o tile é estrada comum que se auto-conecta via ``ROAD_TABLE``."""
    tmp = neutralize_road(tile)
    return ROADS <= tmp <= INTERSECTION


def road_connects_east(tile: int) -> bool:
    """Verifica se o tile aceita conexão rodoviária pelo lado Leste."""
    tile = neutralize_road(tile)
    return (
        (tile == VRAILROAD or (ROADBASE <= tile <= VROADPOWER))
        and tile != VROADPOWER
        and tile != HRAILROAD
        and tile != VBRIDGE
    )


def road_connects_north(tile: int) -> bool:
    """Verifica se o tile aceita conexão rodoviária pelo lado Norte."""
    tile = neutralize_road(tile)
    return (
        (tile == HRAILROAD or (ROADBASE <= tile <= VROADPOWER))
        and tile != HROADPOWER
        and tile != VRAILROAD
        and tile != ROADBASE
    )


def road_connects_south(tile: int) -> bool:
    """Verifica se o tile aceita conexão rodoviária pelo lado Sul."""
    tile = neutralize_road(tile)
    return (
        (tile == HRAILROAD or (ROADBASE <= tile <= VROADPOWER))
        and tile != HROADPOWER
        and tile != VRAILROAD
        and tile != ROADBASE
    )


def road_connects_west(tile: int) -> bool:
    """Verifica se o tile aceita conexão rodoviária pelo lado Oeste."""
    tile = neutralize_road(tile)
    return (
        (tile == VRAILROAD or (ROADBASE <= tile <= VROADPOWER))
        and tile != VROADPOWER
        and tile != HRAILROAD
        and tile != VBRIDGE
    )


def is_rail(tile: int) -> bool:
    """Verifica se o tile pertence à faixa principal de ferrovias."""
    assert (tile & LOMASK) == tile
    return RAILBASE <= tile < RESBASE


def is_rail_any(tile: int) -> bool:
    """Verifica se trens podem circular neste tile (inclui cruzamentos com fios)."""
    assert (tile & LOMASK) == tile
    return (RAILBASE <= tile < RESBASE) or tile in (RAILHPOWERV, RAILVPOWERH)


def is_rail_dynamic(tile: int) -> bool:
    """Verifica se o trilho se auto-conecta via ``RAIL_TABLE``."""
    assert (tile & LOMASK) == tile
    return LHRAIL <= tile <= LVRAIL10


def rail_connects_east(tile: int) -> bool:
    """Verifica conexão ferroviária pelo lado Leste."""
    tile = neutralize_road(tile)
    return (
        RAILHPOWERV <= tile <= VRAILROAD
        and tile != RAILVPOWERH
        and tile != VRAILROAD
        and tile != VRAIL
    )


def rail_connects_north(tile: int) -> bool:
    """Verifica conexão ferroviária pelo lado Norte."""
    tile = neutralize_road(tile)
    return (
        RAILHPOWERV <= tile <= VRAILROAD
        and tile != RAILHPOWERV
        and tile != HRAILROAD
        and tile != HRAIL
    )


def rail_connects_south(tile: int) -> bool:
    """Verifica conexão ferroviária pelo lado Sul."""
    tile = neutralize_road(tile)
    return (
        RAILHPOWERV <= tile <= VRAILROAD
        and tile != RAILHPOWERV
        and tile != HRAILROAD
        and tile != HRAIL
    )


def rail_connects_west(tile: int) -> bool:
    """Verifica conexão ferroviária pelo lado Oeste."""
    tile = neutralize_road(tile)
    return (
        RAILHPOWERV <= tile <= VRAILROAD
        and tile != RAILVPOWERH
        and tile != VRAILROAD
        and tile != VRAIL
    )


def is_wire_dynamic(tile: int) -> bool:
    """Verifica se a linha elétrica se auto-conecta via ``WIRE_TABLE``."""
    assert (tile & LOMASK) == tile
    return LHPOWER <= tile <= LVPOWER10


def wire_connects_east(tile: int) -> bool:
    """Verifica conexão visual de linha elétrica pelo lado Leste."""
    ntile = neutralize_road(tile)
    return is_conductive(tile) and ntile not in (HPOWER, HROADPOWER, RAILHPOWERV)


def wire_connects_north(tile: int) -> bool:
    """Verifica conexão visual de linha elétrica pelo lado Norte."""
    ntile = neutralize_road(tile)
    return is_conductive(tile) and ntile not in (VPOWER, VROADPOWER, RAILVPOWERH)


def wire_connects_south(tile: int) -> bool:
    """Verifica conexão visual de linha elétrica pelo lado Sul."""
    ntile = neutralize_road(tile)
    return is_conductive(tile) and ntile not in (VPOWER, VROADPOWER, RAILVPOWERH)


def wire_connects_west(tile: int) -> bool:
    """Verifica conexão visual de linha elétrica pelo lado Oeste."""
    ntile = neutralize_road(tile)
    return is_conductive(tile) and ntile not in (HPOWER, HROADPOWER, RAILHPOWERV)


def is_commercial_zone(tile: int) -> bool:
    """Verifica se o tile pertence a uma zona comercial (direta ou via ``owner``)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    if ts is not None:
        if ts.owner is not None:
            ts = ts.owner
        return ts.get_boolean_attribute("commercial-zone")
    return False


def is_hospital_or_church(tile: int) -> bool:
    """Verifica se o tile pertence a um hospital ou igreja."""
    assert (tile & LOMASK) == tile
    return HOSPITAL <= tile < COMBASE


def is_industrial_zone(tile: int) -> bool:
    """Verifica se o tile pertence a uma zona industrial (direta ou via ``owner``)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    if ts is not None:
        if ts.owner is not None:
            ts = ts.owner
        return ts.get_boolean_attribute("industrial-zone")
    return False


def is_residential_clear(tile: int) -> bool:
    """Verifica se o tile faz parte de uma zona residencial vazia (3x3)."""
    assert (tile & LOMASK) == tile
    return RESBASE <= tile <= RESBASE + 8


def is_residential_zone(tile: int) -> bool:
    """Verifica se o tile pertence a uma zona residencial (excluindo hospital/igreja)."""
    assert (tile & LOMASK) == tile
    return RESBASE <= tile < HOSPITAL


def is_residential_zone_any(tile: int) -> bool:
    """Verifica se o tile tem o atributo ``residential-zone`` (inclui hospital/igreja)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    if ts is not None:
        if ts.owner is not None:
            ts = ts.owner
        return ts.get_boolean_attribute("residential-zone")
    return False


def is_zone_any(tile: int) -> bool:
    """Verifica se o tile pertence a qualquer zona ou edificação (ID >= ``RESBASE``)."""
    assert (tile & LOMASK) == tile
    return tile >= RESBASE


def is_zone_center(tile: int) -> bool:
    """Verifica se o tile é o centro (âncora) de uma zona ou edificação."""
    assert (tile & LOMASK) == tile
    spec = Tiles.get(tile)
    return spec is not None and spec.zone


def neutralize_road(tile: int) -> int:
    """Converte estradas com animação de tráfego leve/pesado de volta ao ID base sem tráfego."""
    assert (tile & LOMASK) == tile
    if ROADBASE <= tile <= LASTROAD:
        tile = ((tile - ROADBASE) & 0xF) + ROADBASE
    return tile


def residential_zone_pop(tile: int) -> int:
    """Retorna o nível populacional de um tile central residencial desenvolvido (16..40)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    assert ts is not None
    return ts.get_population()


def commercial_zone_pop(tile: int) -> int:
    """Retorna o nível populacional comercial (0..5)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    assert ts is not None
    return ts.get_population() // 8


def industrial_zone_pop(tile: int) -> int:
    """Retorna o nível populacional industrial (0..4)."""
    assert (tile & LOMASK) == tile
    ts = Tiles.get(tile)
    assert ts is not None
    return ts.get_population() // 8


class TileConstants:
    """Namespace de classe expondo todas as constantes e funções auxiliares de tiles."""

    CLEAR = CLEAR
    DIRT = DIRT
    RIVER = RIVER
    REDGE = REDGE
    CHANNEL = CHANNEL
    RIVEDGE = RIVEDGE
    FIRSTRIVEDGE = FIRSTRIVEDGE
    LASTRIVEDGE = LASTRIVEDGE
    TREEBASE = TREEBASE
    WOODS_LOW = WOODS_LOW
    WOODS = WOODS
    WOODS_HIGH = WOODS_HIGH
    WOODS2 = WOODS2
    WOODS5 = WOODS5
    RUBBLE = RUBBLE
    LASTRUBBLE = LASTRUBBLE
    FLOOD = FLOOD
    LASTFLOOD = LASTFLOOD
    RADTILE = RADTILE
    FIRE = FIRE
    ROADBASE = ROADBASE
    HBRIDGE = HBRIDGE
    VBRIDGE = VBRIDGE
    ROADS = ROADS
    ROADS2 = ROADS2
    INTERSECTION = INTERSECTION
    HROADPOWER = HROADPOWER
    VROADPOWER = VROADPOWER
    BRWH = BRWH
    LTRFBASE = LTRFBASE
    BRWV = BRWV
    HTRFBASE = HTRFBASE
    LASTROAD = LASTROAD
    POWERBASE = POWERBASE
    HPOWER = HPOWER
    VPOWER = VPOWER
    LHPOWER = LHPOWER
    LVPOWER = LVPOWER
    LVPOWER2 = LVPOWER2
    LVPOWER10 = LVPOWER10
    RAILHPOWERV = RAILHPOWERV
    RAILVPOWERH = RAILVPOWERH
    LASTPOWER = LASTPOWER
    RAILBASE = RAILBASE
    HRAIL = HRAIL
    VRAIL = VRAIL
    LHRAIL = LHRAIL
    LVRAIL = LVRAIL
    LVRAIL2 = LVRAIL2
    LVRAIL10 = LVRAIL10
    HRAILROAD = HRAILROAD
    VRAILROAD = VRAILROAD
    LASTRAIL = LASTRAIL
    RESBASE = RESBASE
    RESCLR = RESCLR
    HOUSE = HOUSE
    LHTHR = LHTHR
    HHTHR = HHTHR
    RZB = RZB
    HOSPITAL = HOSPITAL
    CHURCH = CHURCH
    COMBASE = COMBASE
    COMCLR = COMCLR
    CZB = CZB
    INDBASE = INDBASE
    INDCLR = INDCLR
    IZB = IZB
    PORTBASE = PORTBASE
    PORT = PORT
    AIRPORT = AIRPORT
    POWERPLANT = POWERPLANT
    FIRESTATION = FIRESTATION
    POLICESTATION = POLICESTATION
    STADIUM = STADIUM
    FULLSTADIUM = FULLSTADIUM
    NUCLEAR = NUCLEAR
    LASTZONE = LASTZONE
    LIGHTNINGBOLT = LIGHTNINGBOLT
    HBRDG0 = HBRDG0
    HBRDG1 = HBRDG1
    HBRDG2 = HBRDG2
    HBRDG3 = HBRDG3
    FOUNTAIN = FOUNTAIN
    TINYEXP = TINYEXP
    LASTTINYEXP = LASTTINYEXP
    FOOTBALLGAME1 = FOOTBALLGAME1
    FOOTBALLGAME2 = FOOTBALLGAME2
    VBRDG0 = VBRDG0
    VBRDG1 = VBRDG1
    VBRDG2 = VBRDG2
    VBRDG3 = VBRDG3
    LAST_TILE = LAST_TILE
    ROAD_TABLE = ROAD_TABLE
    RAIL_TABLE = RAIL_TABLE
    WIRE_TABLE = WIRE_TABLE
    PWRBIT = PWRBIT
    ALLBITS = ALLBITS
    LOMASK = LOMASK

    can_auto_bulldoze_rrw = staticmethod(can_auto_bulldoze_rrw)
    can_auto_bulldoze_z = staticmethod(can_auto_bulldoze_z)
    get_tile_behavior = staticmethod(get_tile_behavior)
    get_description_number = staticmethod(get_description_number)
    get_pollution_value = staticmethod(get_pollution_value)
    is_animated = staticmethod(is_animated)
    is_arsonable = staticmethod(is_arsonable)
    is_bridge = staticmethod(is_bridge)
    is_combustible = staticmethod(is_combustible)
    is_conductive = staticmethod(is_conductive)
    is_indestructible = staticmethod(is_indestructible)
    is_indestructible2 = staticmethod(is_indestructible2)
    is_over_water = staticmethod(is_over_water)
    is_rubble = staticmethod(is_rubble)
    is_tree = staticmethod(is_tree)
    is_vulnerable = staticmethod(is_vulnerable)
    check_wet = staticmethod(check_wet)
    get_zone_size_for = staticmethod(get_zone_size_for)
    is_constructed = staticmethod(is_constructed)
    is_river_edge = staticmethod(is_river_edge)
    is_dozeable = staticmethod(is_dozeable)
    is_floodable = staticmethod(is_floodable)
    is_road = staticmethod(is_road)
    is_road_any = staticmethod(is_road_any)
    is_road_dynamic = staticmethod(is_road_dynamic)
    road_connects_east = staticmethod(road_connects_east)
    road_connects_north = staticmethod(road_connects_north)
    road_connects_south = staticmethod(road_connects_south)
    road_connects_west = staticmethod(road_connects_west)
    is_rail = staticmethod(is_rail)
    is_rail_any = staticmethod(is_rail_any)
    is_rail_dynamic = staticmethod(is_rail_dynamic)
    rail_connects_east = staticmethod(rail_connects_east)
    rail_connects_north = staticmethod(rail_connects_north)
    rail_connects_south = staticmethod(rail_connects_south)
    rail_connects_west = staticmethod(rail_connects_west)
    is_wire_dynamic = staticmethod(is_wire_dynamic)
    wire_connects_east = staticmethod(wire_connects_east)
    wire_connects_north = staticmethod(wire_connects_north)
    wire_connects_south = staticmethod(wire_connects_south)
    wire_connects_west = staticmethod(wire_connects_west)
    is_commercial_zone = staticmethod(is_commercial_zone)
    is_hospital_or_church = staticmethod(is_hospital_or_church)
    is_industrial_zone = staticmethod(is_industrial_zone)
    is_residential_clear = staticmethod(is_residential_clear)
    is_residential_zone = staticmethod(is_residential_zone)
    is_residential_zone_any = staticmethod(is_residential_zone_any)
    is_zone_any = staticmethod(is_zone_any)
    is_zone_center = staticmethod(is_zone_center)
    neutralize_road = staticmethod(neutralize_road)
    residential_zone_pop = staticmethod(residential_zone_pop)
    commercial_zone_pop = staticmethod(commercial_zone_pop)
    industrial_zone_pop = staticmethod(industrial_zone_pop)

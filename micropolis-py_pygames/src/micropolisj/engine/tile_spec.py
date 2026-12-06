# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Especificação orientada a dados de cada tipo de tile do mapa, carregada a
partir do arquivo declarativo ``graphics/tiles.rc``.
"""

from __future__ import annotations

import re
from typing import Dict, List, Mapping, Optional

from .city_dimension import CityDimension

_DIGITS_RE = re.compile(r"^\d+$")


class TileSpec:
    """
    Representa a especificação completa de um tipo de tile do mapa, carregada a
    partir do arquivo declarativo ``graphics/tiles.rc``.

    **Arquitetura orientada a dados (``tiles.rc``):**
    Cada linha de ``tiles.rc`` associa um identificador (número de tile ou nome
    simbólico de macro) a uma lista de camadas gráficas e atributos entre
    parênteses. Exemplo típico::

        916  coal@32,0|coal_smoke_frames@32,0  (conducts)(building-part=750,1,-1)(becomes=917)(onshutdown=747)

    - **Camadas de imagem (``images``):** especificações separadas por ``|`` ou ``,``,
      indicando folha de sprites e coordenadas de recorte;
    - **Atributos (``attributes``):** pares ``(chave=valor)`` ou flags booleanas
      ``(chave)`` (equivalentes a ``chave="true"``), com cache em campos diretos
      (``can_bulldoze``, ``can_burn``, ``can_conduct``, ``over_water``, ``zone``);
    - **Herança de atributos:** quando uma chave de atributo também existe como
      entrada em ``tiles.rc``, seus atributos são herdados recursivamente;
    - **Prédios multiparte (``owner``):** tiles periféricos de edificações maiores
      que 1x1 apontam para o tile central via ``owner``, ``owner_offset_x`` e
      ``owner_offset_y``.
    """

    class BuildingInfo:
        """Descreve a geometria (largura, altura e tiles membros) de um edifício multiparte."""

        def __init__(self, width: int = 0, height: int = 0, members: Optional[List[int]] = None) -> None:
            self.width: int = width
            self.height: int = height
            self.members: List[int] = members if members is not None else []

    class Scanner:
        """
        Analisador léxico leve usado por ``TileSpec._load`` para percorrer uma
        linha de especificação em ``tiles.rc``.
        """

        def __init__(self, text: str) -> None:
            self.str: str = text
            self.off: int = 0

        def _skip_whitespace(self) -> None:
            while self.off < len(self.str) and self.str[self.off].isspace():
                self.off += 1

        def peek_char(self) -> str:
            """Espia (sem consumir) o próximo caractere não-espaço, ou ``""`` no fim."""
            self._skip_whitespace()
            if self.off < len(self.str):
                return self.str[self.off]
            return ""

        def eat_char(self, ch: str) -> None:
            """Consome exatamente o caractere esperado ``ch`` (após pular espaços)."""
            self._skip_whitespace()
            assert self.off < len(self.str) and self.str[self.off] == ch, (
                f"Esperado {ch!r}, encontrado {self.str[self.off:self.off+1]!r}"
            )
            self.off += 1

        def read_attribute_key(self) -> Optional[str]:
            """Lê uma chave de atributo composta por letras, dígitos ou hífens."""
            self._skip_whitespace()
            start = self.off
            while self.off < len(self.str) and (
                self.str[self.off] == "-" or self.str[self.off].isalnum()
            ):
                self.off += 1
            if self.off != start:
                return self.str[start : self.off]
            return None

        def read_attribute_value(self) -> str:
            """Lê o valor de um atributo após ``'='``."""
            return self._read_string()

        def read_image_spec(self) -> str:
            """Lê uma especificação de camada de imagem (ex.: ``terrain@0,32``)."""
            return self._read_string()

        def _read_string(self) -> str:
            """Lê um token delimitado por aspas duplas ou por espaço/``)``/``|``."""
            self._skip_whitespace()
            end_quote = ""
            if self.peek_char() == '"':
                self.off += 1
                end_quote = '"'

            start = self.off
            while self.off < len(self.str):
                c = self.str[self.off]
                if end_quote and c == end_quote:
                    end = self.off
                    self.off += 1
                    return self.str[start:end]
                if not end_quote and (c.isspace() or c in (")", "|")):
                    return self.str[start : self.off]
                self.off += 1
            return self.str[start:]

        def has_more(self) -> bool:
            """Indica se ainda há tokens não-espaço a serem lidos."""
            return self.peek_char() != ""

    def __init__(self, tile_number: int, tile_name: str) -> None:
        self.tile_number: int = tile_number
        self.name: str = tile_name
        self.anim_next: Optional[TileSpec] = None
        self.on_power: Optional[TileSpec] = None
        self.on_shutdown: Optional[TileSpec] = None
        self.can_bulldoze: bool = False
        self.can_burn: bool = True
        self.can_conduct: bool = False
        self.over_water: bool = False
        self.zone: bool = False
        self.owner: Optional[TileSpec] = None
        self.owner_offset_x: int = 0
        self.owner_offset_y: int = 0
        self.building_info: Optional[TileSpec.BuildingInfo] = None
        self.attributes: Dict[str, str] = {}
        self.images: List[str] = []

    @classmethod
    def parse(
        cls,
        tile_number: int,
        tile_name: str,
        in_str: str,
        tiles_rc: Mapping[str, str],
    ) -> TileSpec:
        """Método fábrica que cria um ``TileSpec`` e interpreta sua definição em ``tiles.rc``."""
        ts = cls(tile_number, tile_name)
        ts._load(in_str, tiles_rc)
        return ts

    def get_attribute(self, key: str) -> Optional[str]:
        """Retorna o valor textual do atributo ``key`` ou ``None`` se ausente."""
        return self.attributes.get(key)

    def get_boolean_attribute(self, key: str) -> bool:
        """Retorna ``True`` somente se o atributo existir com valor exato ``"true"``."""
        return self.attributes.get(key) == "true"

    def get_building_info(self) -> Optional[TileSpec.BuildingInfo]:
        """Retorna os metadados do edifício multiparte, se este tile for o centro."""
        return self.building_info

    def _resolve_building_info(self, tile_map: Mapping[str, TileSpec]) -> None:
        tmp = self.get_attribute("building")
        if tmp is None:
            return

        p2 = tmp.split("x")
        width = int(p2[0])
        height = int(p2[1])

        members: List[int] = [0] * (width * height)
        start_tile = self.tile_number
        # Em prédios com dimensão >= 3, o tile âncora fica na posição (1, 1)
        if width >= 3:
            start_tile -= 1
        if height >= 3:
            start_tile -= width

        for row in range(height):
            for col in range(width):
                members[row * width + col] = start_tile
                start_tile += 1

        self.building_info = TileSpec.BuildingInfo(width, height, members)

    def get_building_size(self) -> Optional[CityDimension]:
        """Retorna as dimensões ``(largura, altura)`` do edifício ou ``None``."""
        if self.building_info is not None:
            return CityDimension(self.building_info.width, self.building_info.height)
        return None

    def get_description_number(self) -> int:
        """Retorna o código numérico de descrição (``#N``) usado pela ferramenta de consulta."""
        v = self.get_attribute("description")
        if v is not None and v.startswith("#"):
            return int(v[1:])
        if self.owner is not None:
            return self.owner.get_description_number()
        return -1

    def get_images(self) -> List[str]:
        """Retorna a lista ordenada de especificações de camadas gráficas do tile."""
        return list(self.images)

    def get_pollution_value(self) -> int:
        """Retorna o índice de poluição emitido pelo tile (herdando do ``owner`` se aplicável)."""
        v = self.get_attribute("pollution")
        if v is not None:
            return int(v)
        if self.owner is not None:
            return self.owner.get_pollution_value()
        return 0

    def get_population(self) -> int:
        """Retorna o valor do atributo ``population`` ou ``0`` se ausente."""
        v = self.get_attribute("population")
        if v is not None:
            return int(v)
        return 0

    def _load(self, in_str: str, tiles_rc: Mapping[str, str]) -> None:
        """Analisa a especificação textual do tile, aplicando herança de atributos."""
        scanner = TileSpec.Scanner(in_str)

        while scanner.has_more():
            ch = scanner.peek_char()
            if ch == "(":
                scanner.eat_char("(")
                k = scanner.read_attribute_key()
                assert k is not None
                v = "true"
                if scanner.peek_char() == "=":
                    scanner.eat_char("=")
                    v = scanner.read_attribute_value()
                scanner.eat_char(")")

                if k not in self.attributes:
                    self.attributes[k] = v
                    # Herança de atributos a partir de macros declaradas em tiles.rc
                    sup = tiles_rc.get(k)
                    if sup is not None:
                        self._load(sup, tiles_rc)
                else:
                    self.attributes[k] = v
            elif ch in ("|", ","):
                scanner.eat_char(ch)
            else:
                v = scanner.read_image_spec()
                self.images.append(v)

        # Cache booleano para consultas rápidas no laço principal da simulação
        self.can_bulldoze = self.get_boolean_attribute("bulldozable")
        self.can_burn = not self.get_boolean_attribute("noburn")
        self.can_conduct = self.get_boolean_attribute("conducts")
        self.over_water = self.get_boolean_attribute("overwater")
        self.zone = self.get_boolean_attribute("zone")

    def __str__(self) -> str:
        return f"{{tile:{self.name}}}"

    def __repr__(self) -> str:
        return f"TileSpec(tile_number={self.tile_number}, name={self.name!r})"

    def is_numbered_tile(self) -> bool:
        """Verifica se o nome deste tile é puramente numérico."""
        return bool(_DIGITS_RE.match(self.name))

    def resolve_references(self, tile_map: Mapping[str, TileSpec]) -> None:
        """Segunda passada: resolve ``becomes``, ``onpower``, ``onshutdown``, ``building-part`` e ``building``."""
        tmp = self.get_attribute("becomes")
        if tmp is not None:
            self.anim_next = tile_map.get(tmp)

        tmp = self.get_attribute("onpower")
        if tmp is not None:
            self.on_power = tile_map.get(tmp)

        tmp = self.get_attribute("onshutdown")
        if tmp is not None:
            self.on_shutdown = tile_map.get(tmp)

        tmp = self.get_attribute("building-part")
        if tmp is not None:
            self._handle_building_part(tmp, tile_map)

        self._resolve_building_info(tile_map)

    def _handle_building_part(self, text: str, tile_map: Mapping[str, TileSpec]) -> None:
        parts = text.split(",")
        if len(parts) != 3:
            raise ValueError(f"Especificação building-part inválida: {text!r}")

        self.owner = tile_map.get(parts[0])
        self.owner_offset_x = int(parts[1])
        self.owner_offset_y = int(parts[2])

        assert self.owner is not None, f"Owner não encontrado: {parts[0]!r}"
        assert self.owner_offset_x != 0 or self.owner_offset_y != 0

    @staticmethod
    def generate_tile_names(recipe: Mapping[str, str]) -> List[str]:
        """
        Gera uma lista ordenada de todas as chaves de ``tiles.rc``, colocando
        primeiro a sequência contígua ``"0", "1", "2", ...`` nos respectivos
        índices e anexando as demais chaves (macros simbólicas) ao final.
        """
        tile_names: List[str] = []
        i = 0
        while str(i) in recipe:
            tile_names.append(str(i))
            i += 1
        natural_number_tiles = len(tile_names)

        for n in recipe.keys():
            if _DIGITS_RE.match(n):
                x = int(n)
                if 0 <= x < natural_number_tiles:
                    assert tile_names[x] == n
                    continue
            tile_names.append(n)

        assert len(tile_names) == len(recipe)
        return tile_names

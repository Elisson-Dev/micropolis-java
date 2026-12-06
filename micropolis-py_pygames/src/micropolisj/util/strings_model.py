# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Modelo de dados tabular (camada *Model* do padrão MVC) utilizado pela
``TranslationTool`` para carregar, editar e salvar arquivos ``.properties``
de localização nos quatro pacotes de strings do jogo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from micropolisj.engine.properties_io import (
    get_project_root,
    load_properties,
    save_properties,
)


@dataclass
class StringInfo:
    """Identifica uma entrada traduzível combinando o nome do bundle e sua chave."""

    file: str
    id: str


@dataclass
class MyLocaleInfo:
    """Agrupa os dicionários de propriedades e o estado de modificação de um idioma."""

    code: Optional[str]
    props_map: Dict[str, Dict[str, str]] = field(default_factory=dict)
    dirty: bool = False


class StringsModel:
    """
    Modelo tabular de traduções desacoplado da apresentação visual em Pygame
    (``TranslatedStringsTable``).

    - **Linhas:** cada chave presente nos 4 bundles base (``CityMessages``,
      ``CityStrings``, ``GuiStrings``, ``StatusMessages``).
    - **Colunas:** coluna ``0`` = chave (somente leitura); colunas ``1..N`` =
      idiomas carregados (``code is None`` representa o conjunto base ``"C"``,
      também somente leitura; demais colunas são editáveis).
    """

    FILES: tuple[str, ...] = (
        "CityMessages",
        "CityStrings",
        "GuiStrings",
        "StatusMessages",
    )

    def __init__(self, working_directory: Optional[Path] = None) -> None:
        self.working_directory: Path = (
            working_directory
            if working_directory is not None
            else Path.home() / "micropolis-translations"
        )
        self.strings: List[StringInfo] = []
        self.locales: List[MyLocaleInfo] = []
        self._listeners: List[Callable[[], None]] = []

        for bundle in self.FILES:
            self._load_base_keys(bundle, self.strings)

    def add_change_listener(self, callback: Callable[[], None]) -> None:
        self._listeners.append(callback)

    def _fire_structure_changed(self) -> None:
        for cb in self._listeners:
            cb()

    @staticmethod
    def _bundle_source_path(file: str, locale_code: Optional[str]) -> Optional[Path]:
        strings_dir = get_project_root() / "strings"
        suffix = f"_{locale_code}" if locale_code else ""
        for ext in (".properties", ".utf8"):
            p = strings_dir / f"{file}{suffix}{ext}"
            if p.is_file():
                return p
        return None

    @classmethod
    def _load_base_keys(cls, file: str, acc: List[StringInfo]) -> None:
        path = cls._bundle_source_path(file, None)
        if path is None:
            raise FileNotFoundError(f"Arquivo base de strings não encontrado: {file}.properties")
        props = load_properties(path, encoding="utf-8")
        for key in sorted(props.keys()):
            acc.append(StringInfo(file=file, id=key))

    def get_row_count(self) -> int:
        return len(self.strings)

    def get_column_count(self) -> int:
        return 1 + len(self.locales)

    def get_column_name(self, col: int) -> str:
        if col == 0:
            return "String"
        loc = self.locales[col - 1]
        return loc.code if loc.code is not None else "C"

    def is_cell_editable(self, row: int, col: int) -> bool:
        if col == 0:
            return False
        return self.locales[col - 1].code is not None

    def get_value_at(self, row: int, col: int) -> Optional[str]:
        si = self.strings[row]
        if col == 0:
            return si.id
        loc = self.locales[col - 1]
        return loc.props_map.get(si.file, {}).get(si.id)

    def set_value_at(self, value: str, row: int, col: int) -> None:
        if col == 0:
            return
        si = self.strings[row]
        loc = self.locales[col - 1]
        loc.props_map.setdefault(si.file, {})[si.id] = value
        loc.dirty = True

    def get_pfile(self, file: str, locale_code: Optional[str]) -> Path:
        """Resolve o caminho de salvamento em ``<working_directory>/micropolisj/<file>[_<loc>].properties``."""
        suffix = f"_{locale_code}" if locale_code else ""
        return self.working_directory / "micropolisj" / f"{file}{suffix}.properties"

    def add_locale(self, locale_code: Optional[str]) -> None:
        """
        Carrega os 4 bundles do idioma ``locale_code`` em duas camadas:
        primeiro os arquivos de ``strings/`` do projeto e depois sobrepõe
        eventuais edições salvas em ``working_directory``.
        """
        li = MyLocaleInfo(code=locale_code)
        for file in self.FILES:
            props: Dict[str, str] = {}
            src = self._bundle_source_path(file, locale_code)
            if src is not None:
                props.update(load_properties(src, encoding="utf-8"))
            user_file = self.get_pfile(file, locale_code)
            if user_file.is_file():
                props.update(load_properties(user_file, encoding="utf-8"))
            li.props_map[file] = props
        self.locales.append(li)
        self._fire_structure_changed()

    def get_all_locale_codes(self) -> List[Optional[str]]:
        return [loc.code for loc in self.locales]

    def remove_locale(self, locale_code: str) -> None:
        assert locale_code is not None
        before = len(self.locales)
        self.locales = [loc for loc in self.locales if loc.code != locale_code]
        if len(self.locales) != before:
            self._fire_structure_changed()

    def save(self) -> None:
        """Grava em UTF-8 no formato ``.properties`` todos os idiomas modificados."""
        for loc in self.locales:
            if not loc.dirty:
                continue
            for file in self.FILES:
                props = loc.props_map.get(file, {})
                out_path = self.get_pfile(file, loc.code)
                save_properties(
                    out_path,
                    props,
                    header_comment=f"MicropolisPy translation ({loc.code})",
                    encoding="utf-8",
                )
            loc.dirty = False

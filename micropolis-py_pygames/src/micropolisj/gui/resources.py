# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Gerenciamento centralizado de recursos, internacionalização (i18n), preferências
do usuário e formatação localizada para a interface Pygame do Micropolis.

Suporta os 5 idiomas do projeto (``en``, ``pt-BR``, ``de``, ``fr``, ``sv``) com
troca dinâmica em tempo de execução, herança hierárquica de pacotes de strings
(``*_lang_COUNTRY`` -> ``*_lang`` -> base ``en``) e persistência de preferências
em ``~/.config/micropolis-py/prefs.json``.
"""

from __future__ import annotations

import json
import locale
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

from micropolisj.engine.properties_io import get_project_root, load_properties


@dataclass(frozen=True)
class LanguageOption:
    """Descritor de uma opção de idioma exibida no menu *Opções -> Idioma*."""

    code: str
    display_name: str


SUPPORTED_LANGUAGES: Tuple[LanguageOption, ...] = (
    LanguageOption("en", "English"),
    LanguageOption("pt-BR", "Portugu\u00eas (Brasil)"),
    LanguageOption("de", "Deutsch"),
    LanguageOption("fr", "Fran\u00e7ais"),
    LanguageOption("sv", "Svenska"),
)

_MONTHS_BY_LANG: Dict[str, Tuple[str, ...]] = {
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "pt": ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"),
    "de": ("Jan", "Feb", "M\u00e4r", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
    "fr": ("Jan", "F\u00e9v", "Mar", "Avr", "Mai", "Juin", "Juil", "Ao\u00fb", "Sep", "Oct", "Nov", "D\u00e9c"),
    "sv": ("Jan", "Feb", "Mar", "Apr", "Maj", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dec"),
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")


class ResourceBundle:
    """
    Contêiner de traduções carregadas de arquivos ``.properties``/``.utf8``,
    com busca hierárquica e fallback automático para o idioma padrão (inglês).
    """

    def __init__(self, data: Dict[str, str]) -> None:
        self._data: Dict[str, str] = data

    def get(self, key: str, default: Optional[str] = None) -> str:
        if key in self._data:
            return self._data[key]
        if default is not None:
            return default
        return key

    def contains(self, key: str) -> bool:
        return key in self._data

    def keys(self) -> List[str]:
        return list(self._data.keys())


class LocalizationManager:
    """
    Centraliza os quatro pacotes de tradução (``GuiStrings``, ``CityStrings``,
    ``CityMessages`` e ``StatusMessages``), o idioma ativo e o armazenamento
    de preferências do usuário.
    """

    PREFS_DIR: Path = Path.home() / ".config" / "micropolis-py"
    PREFS_FILE: Path = PREFS_DIR / "prefs.json"

    def __init__(self) -> None:
        self.current_language_code: str = ""
        self.effective_lang: str = "en"
        self.gui: ResourceBundle = ResourceBundle({})
        self.city: ResourceBundle = ResourceBundle({})
        self.messages: ResourceBundle = ResourceBundle({})
        self.status: ResourceBundle = ResourceBundle({})
        self.product_name: str = "MicropolisPy"
        self.apply_saved_language()

    @staticmethod
    def _detect_system_lang() -> str:
        env_lang = os.environ.get("MICROPOLIS_LANG")
        if env_lang:
            return env_lang
        try:
            loc, _ = locale.getlocale()
            if loc:
                return loc.replace("_", "-")
        except Exception:
            pass
        return "en"

    @classmethod
    def load_prefs(cls) -> Dict[str, object]:
        if cls.PREFS_FILE.is_file():
            try:
                with cls.PREFS_FILE.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {}

    @classmethod
    def save_prefs(cls, updates: Dict[str, object]) -> None:
        prefs = cls.load_prefs()
        prefs.update(updates)
        try:
            cls.PREFS_DIR.mkdir(parents=True, exist_ok=True)
            with cls.PREFS_FILE.open("w", encoding="utf-8") as fh:
                json.dump(prefs, fh, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def apply_saved_language(self) -> None:
        """Carrega o idioma salvo nas preferências (exceto se ``MICROPOLIS_IGNORE_LANG_PREF=1``)."""
        saved = ""
        if os.environ.get("MICROPOLIS_IGNORE_LANG_PREF") != "1":
            saved = str(self.load_prefs().get("language", ""))
        self.apply_language(saved)

    def apply_language(self, lang_code: str) -> None:
        """
        Recarrega todos os pacotes de strings para ``lang_code`` (ex.: ``"pt-BR"``,
        ``"en"``, ``"de"``, ``"fr"``, ``"sv"`` ou ``""`` para o padrão do sistema).
        """
        normalized = (lang_code or "").strip()
        self.current_language_code = normalized
        target = normalized if normalized else self._detect_system_lang()
        self.effective_lang = target.replace("-", "_")

        self.gui = self._load_bundle("GuiStrings", self.effective_lang)
        self.city = self._load_bundle("CityStrings", self.effective_lang)
        self.messages = self._load_bundle("CityMessages", self.effective_lang)
        self.status = self._load_bundle("StatusMessages", self.effective_lang)
        self.product_name = self.gui.get("PRODUCT", "MicropolisPy")

    @staticmethod
    def _candidate_search_dirs() -> List[Path]:
        """Diretórios de busca de strings (traduções do usuário têm prioridade se configuradas)."""
        dirs: List[Path] = []
        extra = os.environ.get("MICROPOLIS_STRINGS_DIR")
        if extra:
            p = Path(extra)
            if p.is_dir():
                dirs.append(p)
        root = get_project_root()
        dirs.append(root / "strings")
        return dirs

    def _load_bundle(self, base_name: str, locale_code: str) -> ResourceBundle:
        merged: Dict[str, str] = {}
        parts = [p for p in locale_code.replace("-", "_").split("_") if p]
        lang = parts[0].lower() if parts else ""
        country = parts[1].upper() if len(parts) >= 2 else ""

        # Ordem de sobreposição: base -> _lang -> _lang_COUNTRY
        suffixes: List[str] = [""]
        if lang and lang != "en":
            suffixes.append(f"_{lang}")
            if country:
                suffixes.append(f"_{lang}_{country}")

        # Busca primeiro no diretório do projeto e depois sobrescreve com diretório do usuário
        search_dirs = list(reversed(self._candidate_search_dirs()))
        for directory in search_dirs:
            for suf in suffixes:
                for ext in (".properties", ".utf8"):
                    candidate = directory / f"{base_name}{suf}{ext}"
                    if candidate.is_file():
                        merged.update(load_properties(candidate, encoding="utf-8"))
        return ResourceBundle(merged)

    def format_funds(self, funds: int) -> str:
        """Formata um valor monetário inteiro (ex.: ``$20,000`` ou ``$20.000``)."""
        lang = self.effective_lang.split("_")[0].lower()
        sign = "-" if funds < 0 else ""
        num = f"{abs(int(funds)):,}"
        if lang in ("pt", "de"):
            num = num.replace(",", ".")
        elif lang in ("fr", "sv"):
            num = num.replace(",", " ")
        return f"{sign}${num}"

    def format_number(self, value: int) -> str:
        """Formata um inteiro com separador de milhares conforme o idioma."""
        lang = self.effective_lang.split("_")[0].lower()
        num = f"{int(value):,}"
        if lang in ("pt", "de"):
            return num.replace(",", ".")
        if lang in ("fr", "sv"):
            return num.replace(",", " ")
        return num

    def format_game_date(self, city_time: int) -> str:
        """Converte ``city_time`` (48 semanas/ano a partir de Jan 1900) em texto legível."""
        year = 1900 + (city_time // 48)
        month_idx = (city_time % 48) // 4
        lang = self.effective_lang.split("_")[0].lower()
        months = _MONTHS_BY_LANG.get(lang, _MONTHS_BY_LANG["en"])
        return f"{months[month_idx]} {year}"

    @staticmethod
    def strip_html(text: str) -> str:
        """Remove marcações HTML simples usadas em textos de ajuda/notificações."""
        cleaned = text.replace("<br>", "\n").replace("<br/>", "\n").replace("</p>", "\n")
        cleaned = _HTML_TAG_RE.sub("", cleaned)
        lines = [ln.strip() for ln in cleaned.splitlines()]
        return "\n".join(ln for ln in lines if ln)


# Instância global compartilhada pela camada gráfica Pygame
i18n = LocalizationManager()

# Cache de imagens carregadas da pasta resources/
_image_cache: Dict[str, pygame.Surface] = {}


def get_resource_path(relative_name: str) -> Path:
    """Resolve um caminho de recurso em ``resources/`` ou ``build/``."""
    clean = relative_name.lstrip("/")
    root = get_project_root()
    for base in (root / "resources", root / "build", root / "graphics"):
        candidate = base / clean
        if candidate.is_file():
            return candidate
    return root / "resources" / clean


def load_resource_image(relative_name: str, alpha: bool = True) -> Optional[pygame.Surface]:
    """Carrega (e armazena em cache) uma ``pygame.Surface`` a partir de ``resources/``."""
    key = f"{relative_name}:{alpha}"
    if key in _image_cache:
        return _image_cache[key]

    path = get_resource_path(relative_name)
    if not path.is_file():
        return None
    surf = pygame.image.load(str(path))
    if pygame.display.get_surface() is not None:
        surf = surf.convert_alpha() if alpha else surf.convert()
    _image_cache[key] = surf
    return surf


def get_tilesheet_path(size: int) -> Path:
    """Retorna o caminho para ``tiles.png`` na resolução informada (3, 8, 16 ou 32)."""
    folder = "sm" if size == 3 else f"{size}x{size}"
    root = get_project_root()
    for base in (root / "build", root / "resources"):
        p = base / folder / "tiles.png"
        if p.is_file():
            return p
    return root / "build" / folder / "tiles.png"

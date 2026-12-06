# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Utilitário de leitura e gravação de arquivos no formato ``.properties``
(compatível com ``graphics/tiles.rc`` e com os arquivos de internacionalização
``strings/*.properties`` e ``strings/*.utf8``).

Implementa as regras de análise léxica de propriedades:
- Comentários iniciados por ``#`` ou ``!``;
- Continuação de linha terminada por ``\\``;
- Separadores chave/valor via ``=``, ``:`` ou espaços/tabulações;
- Decodificação de escapes ``\\n``, ``\\t``, ``\\r``, ``\\f``, ``\\\\`` e ``\\uXXXX``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Mapping, Union


def get_project_root() -> Path:
    """Retorna o diretório raiz do projeto ``micropolis-py_pygames``."""
    # Este arquivo está em <root>/src/micropolisj/engine/properties_io.py
    return Path(__file__).resolve().parents[3]


def _unescape(text: str) -> str:
    """Decodifica sequências de escape no estilo ``.properties`` (incluindo ``\\uXXXX``)."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "n":
                out.append("\n")
                i += 2
            elif nxt == "r":
                out.append("\r")
                i += 2
            elif nxt == "t":
                out.append("\t")
                i += 2
            elif nxt == "f":
                out.append("\f")
                i += 2
            elif nxt == "u" and i + 5 < n:
                hex_part = text[i + 2 : i + 6]
                try:
                    out.append(chr(int(hex_part, 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
                out.append(nxt)
                i += 2
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _escape_key(key: str) -> str:
    """Escapa caracteres especiais em chaves ao gravar um arquivo ``.properties``."""
    out: list[str] = []
    for ch in key:
        if ch in ("\\", "=", ":", " ", "\t"):
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return "".join(out)


def _escape_value(value: str) -> str:
    """Escapa caracteres especiais em valores ao gravar um arquivo ``.properties``."""
    out: list[str] = []
    for idx, ch in enumerate(value):
        if ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif idx == 0 and ch == " ":
            out.append("\\ ")
        else:
            out.append(ch)
    return "".join(out)


def _has_odd_trailing_backslashes(line: str) -> bool:
    """Verifica se a linha termina com número ímpar de barras invertidas (continuação)."""
    count = 0
    idx = len(line) - 1
    while idx >= 0 and line[idx] == "\\":
        count += 1
        idx -= 1
    return (count % 2) == 1


def parse_properties(text: str) -> Dict[str, str]:
    """
    Interpreta o conteúdo textual de um arquivo ``.properties`` em um dicionário
    ordenado ``{chave: valor}``.
    """
    result: Dict[str, str] = {}
    raw_lines = text.splitlines()

    logical_lines: list[str] = []
    buf = ""
    continuing = False

    for raw in raw_lines:
        if continuing:
            stripped = raw.lstrip(" \t\f")
            buf += stripped
        else:
            stripped = raw.lstrip(" \t\f")
            if not stripped or stripped[0] in ("#", "!"):
                continue
            buf = stripped

        if _has_odd_trailing_backslashes(buf):
            buf = buf[:-1]
            continuing = True
        else:
            logical_lines.append(buf)
            buf = ""
            continuing = False

    if continuing and buf:
        logical_lines.append(buf)

    for line in logical_lines:
        n = len(line)
        i = 0
        key_chars: list[str] = []

        # Lê a chave até encontrar delimitador não escapado (=, :, espaço ou tab)
        while i < n:
            ch = line[i]
            if ch == "\\" and i + 1 < n:
                key_chars.append(ch)
                key_chars.append(line[i + 1])
                i += 2
                continue
            if ch in ("=", ":", " ", "\t", "\f"):
                break
            key_chars.append(ch)
            i += 1

        # Pula espaços e até um separador '=' ou ':'
        while i < n and line[i] in (" ", "\t", "\f"):
            i += 1
        if i < n and line[i] in ("=", ":"):
            i += 1
            while i < n and line[i] in (" ", "\t", "\f"):
                i += 1

        key = _unescape("".join(key_chars))
        val = _unescape(line[i:])
        result[key] = val

    return result


def load_properties(path: Union[str, Path], encoding: str = "utf-8") -> Dict[str, str]:
    """
    Lê um arquivo ``.properties`` (ou ``.utf8`` / ``tiles.rc``) do disco de forma
    segura usando gerenciador de contexto ``with``.
    """
    p = Path(path)
    with p.open("r", encoding=encoding) as fh:
        return parse_properties(fh.read())


def save_properties(
    path: Union[str, Path],
    props: Mapping[str, str],
    header_comment: str | None = None,
    encoding: str = "utf-8",
) -> None:
    """
    Grava um mapeamento de strings no formato ``.properties`` em UTF-8.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding=encoding) as fh:
        if header_comment:
            for line in header_comment.splitlines():
                fh.write(f"# {line}\n")
        for key, value in props.items():
            fh.write(f"{_escape_key(key)} = {_escape_value(value)}\n")

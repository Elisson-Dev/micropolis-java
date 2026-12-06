"""Interpretação de cores usadas nos arquivos de recursos da GUI.

Equivale a ``micropolisj.gui.ColorParser`` do projeto Java.  O AWT/Swing
trabalha com objetos ``java.awt.Color``; no Tkinter a representação natural é
uma string hexadecimal ``#rrggbb``.  Para não perder o canal alfa dos valores
``rgba(...)``, :func:`parseColor` devolve uma :class:`TkColor`, que é uma
``str`` compatível com o Tkinter e expõe também ``r``, ``g``, ``b`` e
``alpha``.
"""

from __future__ import annotations

import math
from typing import Tuple, Union


class TkColor(str):
    """Cor compatível com Tkinter que preserva os componentes RGBA.

    Sendo uma subclasse de ``str``, pode ser passada directamente para
    ``fill=``, ``outline=`` ou qualquer opção de cor do Tkinter.  O valor
    textual é sempre ``#rrggbb`` (o alfa não é aceite pelo Tk).
    """

    def __new__(cls, r: int, g: int, b: int, alpha: int = 255) -> "TkColor":
        r = max(0, min(255, int(r)))
        g = max(0, min(255, int(g)))
        b = max(0, min(255, int(b)))
        alpha = max(0, min(255, int(alpha)))
        obj = super().__new__(cls, f"#{r:02x}{g:02x}{b:02x}")
        obj.r = r
        obj.g = g
        obj.b = b
        obj.alpha = alpha
        return obj

    @property
    def rgba(self) -> Tuple[int, int, int, int]:
        """Retorna ``(r, g, b, a)`` com todos os canais em ``0..255``."""
        return self.r, self.g, self.b, self.alpha

    def getRGB(self) -> int:  # noqa: N802 (nome Java)
        """Retorna o inteiro ARGB no mesmo formato de ``java.awt.Color``."""
        return (self.alpha << 24) | (self.r << 16) | (self.g << 8) | self.b

    def __repr__(self) -> str:
        return f"TkColor({self!s}, a={self.alpha})"


ColorLike = Union[str, TkColor, Tuple[int, int, int], Tuple[int, int, int, int]]


class ColorParser:
    """Utilitário de conversão de strings de cor (classe não instanciável)."""

    def __init__(self) -> None:  # pragma: no cover - impede instanciação
        raise TypeError("ColorParser não pode ser instanciada")

    @staticmethod
    def parseColor(value: str) -> TkColor:  # noqa: N802 (nome Java)
        """Interpreta ``#RRGGBB`` ou ``rgba(r,g,b,a)``.

        Em ``rgba(...)`` o alfa é normalizado entre ``0.0`` e ``1.0`` e
        convertido para o intervalo inteiro ``0..255``, como no Java:
        ``min(255, floor(alpha * 256))``.

        Levanta :class:`ValueError` se o formato não for reconhecido.
        """
        if isinstance(value, TkColor):
            return value

        text = value.strip() if isinstance(value, str) else value

        if isinstance(text, str) and text.startswith("#") and len(text) == 7:
            try:
                rgb = int(text[1:], 16)
            except ValueError as exc:
                raise ValueError(f"invalid color format: {value}") from exc
            return TkColor((rgb >> 16) & 0xFF, (rgb >> 8) & 0xFF, rgb & 0xFF)

        if (
            isinstance(text, str)
            and text.startswith("rgba(")
            and text.endswith(")")
        ):
            try:
                parts = text[5:-1].split(",")
                if len(parts) != 4:
                    raise ValueError
                r = int(parts[0])
                g = int(parts[1])
                b = int(parts[2])
                aa = float(parts[3])
            except (ValueError, TypeError) as exc:
                raise ValueError(f"invalid color format: {value}") from exc

            alpha = min(255, int(math.floor(aa * 256.0)))
            return TkColor(r, g, b, alpha)

        raise ValueError(f"invalid color format: {value}")


def parseColor(value: str) -> TkColor:  # noqa: N802 (nome Java)
    """Atalho de módulo para :meth:`ColorParser.parseColor`."""
    return ColorParser.parseColor(value)


def parse_color(value: str) -> TkColor:
    """Alias em ``snake_case`` para uso interno."""
    return ColorParser.parseColor(value)


def to_tk(color: ColorLike) -> str:
    """Converte uma cor para o formato aceite pelo Tkinter.

    Aceita :class:`TkColor`, strings ``#rrggbb``/nomes do Tk, tuplas RGB ou
    RGBA.  Tuplas com alfa inferior a 255 são reduzidas a RGB (o Tk não
    suporta alfa em nomes de cor).
    """
    if isinstance(color, TkColor):
        return str(color)
    if isinstance(color, str):
        return color
    if isinstance(color, tuple):
        if len(color) == 4:
            return str(TkColor(color[0], color[1], color[2], color[3]))
        if len(color) == 3:
            return str(TkColor(color[0], color[1], color[2]))
    raise ValueError(f"invalid color: {color!r}")


def alpha_of(color: ColorLike) -> int:
    """Retorna o alfa (``0..255``) de uma cor; cores opacas valem 255."""
    if isinstance(color, TkColor):
        return color.alpha
    return 255

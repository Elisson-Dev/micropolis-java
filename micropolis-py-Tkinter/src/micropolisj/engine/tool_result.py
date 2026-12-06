"""Resultados transacionais de uma ferramenta."""

from enum import Enum


class ToolResult(Enum):
    SUCCESS = 1
    NONE = 0
    UH_OH = -1
    INSUFFICIENT_FUNDS = -2

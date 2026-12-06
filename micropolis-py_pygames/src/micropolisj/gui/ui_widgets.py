# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Componentes reutilizáveis de interface gráfica em Pygame (botões, caixas de
seleção, sliders, rótulos com quebra de linha e seletor de arquivos ``.cty``),
oferecendo uma estética clássica de desktop consistente em toda a aplicação.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pygame

# Paleta de interface clássica de desktop
COLOR_BG = (224, 224, 224)
COLOR_PANEL = (236, 236, 236)
COLOR_PANEL_DARK = (196, 196, 196)
COLOR_BORDER_LIGHT = (255, 255, 255)
COLOR_BORDER_DARK = (110, 110, 110)
COLOR_BORDER_BLACK = (32, 32, 32)
COLOR_TEXT = (20, 20, 20)
COLOR_TEXT_MUTED = (95, 95, 95)
COLOR_ACCENT = (46, 98, 170)
COLOR_ACCENT_LIGHT = (210, 226, 248)
COLOR_HIGHLIGHT = (255, 238, 150)

_font_cache: Dict[Tuple[int, bool, bool], pygame.font.Font] = {}


def get_font(size: int = 14, bold: bool = False, italic: bool = False) -> pygame.font.Font:
    """Retorna uma fonte Pygame em cache (evita recriar objetos ``Font`` a cada quadro)."""
    key = (size, bold, italic)
    if key not in _font_cache:
        if not pygame.font.get_init():
            pygame.font.init()
        font = pygame.font.SysFont("dejavusans,arial,helvetica,sans", size, bold=bold, italic=italic)
        _font_cache[key] = font
    return _font_cache[key]


def draw_bevel_rect(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill_color: Tuple[int, int, int] = COLOR_PANEL,
    raised: bool = True,
) -> None:
    """Desenha um retângulo com borda chanfrada 3D (elevada ou rebaixada)."""
    pygame.draw.rect(surface, fill_color, rect)
    top_left = COLOR_BORDER_LIGHT if raised else COLOR_BORDER_DARK
    bottom_right = COLOR_BORDER_DARK if raised else COLOR_BORDER_LIGHT
    pygame.draw.line(surface, top_left, rect.topleft, (rect.right - 1, rect.top), 1)
    pygame.draw.line(surface, top_left, rect.topleft, (rect.left, rect.bottom - 1), 1)
    pygame.draw.line(surface, bottom_right, (rect.left, rect.bottom - 1), (rect.right - 1, rect.bottom - 1), 1)
    pygame.draw.line(surface, bottom_right, (rect.right - 1, rect.top), (rect.right - 1, rect.bottom - 1), 1)


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> List[str]:
    """Quebra ``text`` em múltiplas linhas respeitando ``max_width`` pixels."""
    lines: List[str] = []
    for paragraph in text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        words = paragraph.split(" ")
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def draw_button(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    font: Optional[pygame.font.Font] = None,
    enabled: bool = True,
    selected: bool = False,
    hovered: bool = False,
) -> None:
    """Desenha um botão clássico clicável com estado normal, hover, selecionado ou desabilitado."""
    f = font if font is not None else get_font(13)
    if not enabled:
        fill = COLOR_BG
    elif selected:
        fill = COLOR_ACCENT_LIGHT
    elif hovered:
        fill = (246, 246, 246)
    else:
        fill = COLOR_PANEL

    draw_bevel_rect(surface, rect, fill_color=fill, raised=not selected)
    pygame.draw.rect(surface, COLOR_BORDER_DARK, rect, 1)

    text_color = COLOR_TEXT if enabled else COLOR_TEXT_MUTED
    txt_surf = f.render(label, True, text_color)
    tx = rect.centerx - txt_surf.get_width() // 2
    ty = rect.centery - txt_surf.get_height() // 2
    surface.blit(txt_surf, (tx, ty))


def draw_checkbox(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    checked: bool,
    font: Optional[pygame.font.Font] = None,
) -> None:
    """Desenha uma caixa de seleção (checkbox) com rótulo à direita."""
    f = font if font is not None else get_font(13)
    box = pygame.Rect(rect.x, rect.y + (rect.height - 14) // 2, 14, 14)
    pygame.draw.rect(surface, (255, 255, 255), box)
    pygame.draw.rect(surface, COLOR_BORDER_BLACK, box, 1)
    if checked:
        pygame.draw.line(surface, COLOR_ACCENT, (box.x + 3, box.y + 7), (box.x + 6, box.y + 11), 2)
        pygame.draw.line(surface, COLOR_ACCENT, (box.x + 6, box.y + 11), (box.x + 11, box.y + 3), 2)
    txt = f.render(label, True, COLOR_TEXT)
    surface.blit(txt, (box.right + 6, rect.y + (rect.height - txt.get_height()) // 2))


def draw_radio(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    selected: bool,
    font: Optional[pygame.font.Font] = None,
) -> None:
    """Desenha um botão de rádio circular com rótulo à direita."""
    f = font if font is not None else get_font(13)
    cx = rect.x + 8
    cy = rect.centery
    pygame.draw.circle(surface, (255, 255, 255), (cx, cy), 7)
    pygame.draw.circle(surface, COLOR_BORDER_BLACK, (cx, cy), 7, 1)
    if selected:
        pygame.draw.circle(surface, COLOR_ACCENT, (cx, cy), 4)
    txt = f.render(label, True, COLOR_TEXT)
    surface.blit(txt, (rect.x + 20, rect.y + (rect.height - txt.get_height()) // 2))


def draw_slider(
    surface: pygame.Surface,
    rect: pygame.Rect,
    value: int,
    min_val: int = 0,
    max_val: int = 100,
) -> None:
    """Desenha um controle deslizante horizontal (0..100%)."""
    track = pygame.Rect(rect.x + 6, rect.centery - 3, max(10, rect.width - 12), 6)
    draw_bevel_rect(surface, track, fill_color=(200, 200, 200), raised=False)
    ratio = 0.0 if max_val <= min_val else (value - min_val) / (max_val - min_val)
    ratio = max(0.0, min(1.0, ratio))
    knob_x = int(track.x + ratio * track.width)
    knob = pygame.Rect(knob_x - 5, rect.y + 2, 10, rect.height - 4)
    draw_bevel_rect(surface, knob, fill_color=COLOR_PANEL, raised=True)
    pygame.draw.rect(surface, COLOR_BORDER_BLACK, knob, 1)


def slider_value_from_x(rect: pygame.Rect, mouse_x: int, min_val: int = 0, max_val: int = 100) -> int:
    """Converte a coordenada horizontal do mouse em valor inteiro do slider."""
    left = rect.x + 6
    width = max(1, rect.width - 12)
    ratio = max(0.0, min(1.0, (mouse_x - left) / width))
    return int(round(min_val + ratio * (max_val - min_val)))


@dataclass
class FileDialogResult:
    """Resultado retornado pelo seletor de arquivos embutido em Pygame."""

    accepted: bool
    path: Optional[Path] = None


class PygameFileDialog:
    """
    Diálogo modal leve em Pygame para abrir ou salvar arquivos ``.cty``,
    dispensando dependências externas de outros toolkits gráficos.
    """

    def __init__(
        self,
        title: str,
        mode: str = "open",
        initial_dir: Optional[Path] = None,
        initial_name: str = "city.cty",
        extension: str = ".cty",
        on_done: Optional[Callable[[FileDialogResult], None]] = None,
    ) -> None:
        self.title: str = title
        self.mode: str = mode  # "open" ou "save"
        self.current_dir: Path = (initial_dir or Path.cwd()).resolve()
        self.filename: str = initial_name if mode == "save" else ""
        self.extension: str = extension
        self.on_done = on_done
        self.visible: bool = True
        self.entries: List[Path] = []
        self.selected_idx: int = -1
        self.scroll_offset: int = 0
        self.rect: pygame.Rect = pygame.Rect(0, 0, 540, 390)
        self._btn_ok: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._btn_cancel: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._btn_up: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._list_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._refresh_entries()

    def _refresh_entries(self) -> None:
        dirs: List[Path] = []
        files: List[Path] = []
        try:
            for item in sorted(self.current_dir.iterdir(), key=lambda p: p.name.lower()):
                if item.name.startswith("."):
                    continue
                if item.is_dir():
                    dirs.append(item)
                elif not self.extension or item.suffix.lower() == self.extension.lower():
                    files.append(item)
        except OSError:
            pass
        self.entries = dirs + files
        self.selected_idx = -1
        self.scroll_offset = 0

    def _finish(self, accepted: bool) -> None:
        self.visible = False
        chosen: Optional[Path] = None
        if accepted and self.filename.strip():
            name = self.filename.strip()
            if self.mode == "save" and self.extension and not name.lower().endswith(self.extension.lower()):
                name += self.extension
            chosen = self.current_dir / name
        if self.on_done is not None:
            self.on_done(FileDialogResult(accepted=accepted and chosen is not None, path=chosen))

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._finish(False)
                return True
            if event.key == pygame.K_RETURN:
                self._finish(True)
                return True
            if event.key == pygame.K_BACKSPACE:
                self.filename = self.filename[:-1]
                return True
            if event.unicode and event.unicode.isprintable():
                self.filename += event.unicode
                return True
            return True

        if event.type == pygame.MOUSEWHEEL and self._list_rect.collidepoint(pygame.mouse.get_pos()):
            max_scroll = max(0, len(self.entries) - 10)
            self.scroll_offset = max(0, min(max_scroll, self.scroll_offset - event.y))
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._btn_cancel.collidepoint(pos):
                self._finish(False)
                return True
            if self._btn_ok.collidepoint(pos):
                self._finish(True)
                return True
            if self._btn_up.collidepoint(pos):
                parent = self.current_dir.parent
                if parent != self.current_dir:
                    self.current_dir = parent
                    self._refresh_entries()
                return True
            if self._list_rect.collidepoint(pos):
                row_h = 22
                idx = self.scroll_offset + (pos[1] - self._list_rect.y) // row_h
                if 0 <= idx < len(self.entries):
                    entry = self.entries[idx]
                    if entry.is_dir():
                        self.current_dir = entry
                        self._refresh_entries()
                    else:
                        self.selected_idx = idx
                        self.filename = entry.name
                return True
            return True

        return True

    def draw(self, surface: pygame.Surface) -> None:
        if not self.visible:
            return

        sw, sh = surface.get_size()
        self.rect.center = (sw // 2, sh // 2)

        # Fundo escurecido modal
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        surface.blit(overlay, (0, 0))

        draw_bevel_rect(surface, self.rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_BLACK, self.rect, 1)

        # Barra de título
        title_rect = pygame.Rect(self.rect.x + 2, self.rect.y + 2, self.rect.width - 4, 26)
        pygame.draw.rect(surface, COLOR_ACCENT, title_rect)
        title_font = get_font(14, bold=True)
        t_surf = title_font.render(self.title, True, (255, 255, 255))
        surface.blit(t_surf, (title_rect.x + 8, title_rect.y + 4))

        # Caminho atual + botão subir diretório
        f = get_font(13)
        self._btn_up = pygame.Rect(self.rect.x + 12, title_rect.bottom + 8, 60, 24)
        draw_button(surface, self._btn_up, "..", f)

        dir_str = str(self.current_dir)
        if len(dir_str) > 54:
            dir_str = "..." + dir_str[-51:]
        dir_surf = f.render(dir_str, True, COLOR_TEXT)
        surface.blit(dir_surf, (self._btn_up.right + 8, self._btn_up.y + 4))

        # Lista de diretórios e arquivos .cty
        self._list_rect = pygame.Rect(
            self.rect.x + 12, self._btn_up.bottom + 8, self.rect.width - 24, 224
        )
        draw_bevel_rect(surface, self._list_rect, (255, 255, 255), raised=False)

        row_h = 22
        visible_rows = self._list_rect.height // row_h
        for i in range(visible_rows):
            idx = self.scroll_offset + i
            if idx >= len(self.entries):
                break
            entry = self.entries[idx]
            row_rect = pygame.Rect(
                self._list_rect.x + 2,
                self._list_rect.y + 2 + i * row_h,
                self._list_rect.width - 4,
                row_h,
            )
            if idx == self.selected_idx:
                pygame.draw.rect(surface, COLOR_ACCENT_LIGHT, row_rect)
            label = f"[DIR] {entry.name}" if entry.is_dir() else entry.name
            txt = f.render(label, True, COLOR_ACCENT if entry.is_dir() else COLOR_TEXT)
            surface.blit(txt, (row_rect.x + 6, row_rect.y + 3))

        # Campo de nome de arquivo
        input_y = self._list_rect.bottom + 10
        lbl = f.render("Arquivo:", True, COLOR_TEXT)
        surface.blit(lbl, (self.rect.x + 12, input_y + 4))
        input_rect = pygame.Rect(
            self.rect.x + 76, input_y, self.rect.width - 88, 26
        )
        draw_bevel_rect(surface, input_rect, (255, 255, 255), raised=False)
        fn_txt = f.render(self.filename + "|", True, COLOR_TEXT)
        surface.blit(fn_txt, (input_rect.x + 6, input_rect.y + 4))

        # Botões OK / Cancelar
        btn_y = input_rect.bottom + 12
        self._btn_ok = pygame.Rect(self.rect.right - 196, btn_y, 88, 28)
        self._btn_cancel = pygame.Rect(self.rect.right - 100, btn_y, 88, 28)
        ok_lbl = "Salvar" if self.mode == "save" else "Abrir"
        draw_button(surface, self._btn_ok, ok_lbl, f, enabled=bool(self.filename.strip()))
        draw_button(surface, self._btn_cancel, "Cancelar", f)

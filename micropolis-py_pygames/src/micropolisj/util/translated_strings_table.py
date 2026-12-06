# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Componente tabular interativo em Pygame (camada *View* do padrão MVC) para
exibição e edição em linha das strings traduzidas na ``TranslationTool``.
"""

from __future__ import annotations

from typing import Optional

import pygame

from micropolisj.gui.ui_widgets import (
    COLOR_ACCENT,
    COLOR_ACCENT_LIGHT,
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    draw_bevel_rect,
    get_font,
)

from .strings_model import StringsModel


class TranslatedStringsTable:
    """
    Tabela rolável e editável em linha em Pygame vinculada a um ``StringsModel``.

    Suporta clique para selecionar/editar células de idiomas traduzíveis,
    rolagem com roda do mouse ou setas PageUp/PageDown e confirmação de edição
    com Enter (ou cancelamento com Escape).
    """

    HEADER_H: int = 26
    ROW_H: int = 24

    def __init__(self, model: StringsModel) -> None:
        self.model: StringsModel = model
        self.rect: pygame.Rect = pygame.Rect(0, 0, 800, 500)
        self.scroll_row: int = 0
        self.selected_row: int = 0
        self.selected_col: int = 0
        self.editing: bool = False
        self.edit_buffer: str = ""

    def commit_edit(self) -> None:
        """Confirma o texto digitado no buffer de edição para o ``StringsModel``."""
        if self.editing:
            self.model.set_value_at(self.edit_buffer, self.selected_row, self.selected_col)
            self.editing = False

    def cancel_edit(self) -> None:
        self.editing = False
        self.edit_buffer = ""

    def _visible_row_count(self) -> int:
        return max(1, (self.rect.height - self.HEADER_H - 4) // self.ROW_H)

    def _clamp_scroll(self) -> None:
        max_scroll = max(0, self.model.get_row_count() - self._visible_row_count())
        self.scroll_row = max(0, min(self.scroll_row, max_scroll))

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            self.scroll_row -= event.y * 3
            self._clamp_scroll()
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self.rect.collidepoint(event.pos):
                self.commit_edit()
                return False
            local_x = event.pos[0] - self.rect.x
            local_y = event.pos[1] - self.rect.y
            if local_y < self.HEADER_H:
                return True
            row = self.scroll_row + (local_y - self.HEADER_H) // self.ROW_H
            ncols = max(1, self.model.get_column_count())
            col_w = max(80, self.rect.width // ncols)
            col = min(ncols - 1, local_x // col_w)
            if 0 <= row < self.model.get_row_count():
                self.commit_edit()
                self.selected_row = row
                self.selected_col = col
                if self.model.is_cell_editable(row, col):
                    self.editing = True
                    val = self.model.get_value_at(row, col)
                    self.edit_buffer = val if val is not None else ""
                return True
            return True

        if event.type == pygame.KEYDOWN:
            if self.editing:
                if event.key == pygame.K_RETURN:
                    self.commit_edit()
                    return True
                if event.key == pygame.K_ESCAPE:
                    self.cancel_edit()
                    return True
                if event.key == pygame.K_BACKSPACE:
                    self.edit_buffer = self.edit_buffer[:-1]
                    return True
                if event.unicode and event.unicode.isprintable():
                    self.edit_buffer += event.unicode
                    return True
                return True

            if event.key == pygame.K_DOWN:
                self.selected_row = min(self.model.get_row_count() - 1, self.selected_row + 1)
                if self.selected_row >= self.scroll_row + self._visible_row_count():
                    self.scroll_row = self.selected_row - self._visible_row_count() + 1
                self._clamp_scroll()
                return True
            if event.key == pygame.K_UP:
                self.selected_row = max(0, self.selected_row - 1)
                if self.selected_row < self.scroll_row:
                    self.scroll_row = self.selected_row
                self._clamp_scroll()
                return True
            if event.key == pygame.K_PAGEDOWN:
                self.scroll_row += self._visible_row_count()
                self._clamp_scroll()
                return True
            if event.key == pygame.K_PAGEUP:
                self.scroll_row -= self._visible_row_count()
                self._clamp_scroll()
                return True
            if event.key == pygame.K_RETURN and self.model.is_cell_editable(
                self.selected_row, self.selected_col
            ):
                self.editing = True
                val = self.model.get_value_at(self.selected_row, self.selected_col)
                self.edit_buffer = val if val is not None else ""
                return True

        return False

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        self.rect = rect
        self._clamp_scroll()
        draw_bevel_rect(surface, rect, fill_color=(255, 255, 255), raised=False)

        ncols = max(1, self.model.get_column_count())
        col_w = max(80, rect.width // ncols)
        header_font = get_font(13, bold=True)
        font = get_font(12)

        prev_clip = surface.get_clip()
        surface.set_clip(rect)

        # Cabeçalho das colunas
        for c in range(ncols):
            cx = rect.x + c * col_w
            cw = (rect.right - cx) if c == ncols - 1 else col_w
            hr = pygame.Rect(cx, rect.y, cw, self.HEADER_H)
            draw_bevel_rect(surface, hr, COLOR_PANEL, raised=True)
            lbl = header_font.render(self.model.get_column_name(c), True, COLOR_TEXT)
            surface.blit(lbl, (hr.x + 6, hr.y + 5))

        # Linhas visíveis
        visible = self._visible_row_count()
        total_rows = self.model.get_row_count()
        for i in range(visible):
            row = self.scroll_row + i
            if row >= total_rows:
                break
            ry = rect.y + self.HEADER_H + i * self.ROW_H
            row_bg = (255, 255, 255) if (row % 2 == 0) else (246, 248, 252)
            for c in range(ncols):
                cx = rect.x + c * col_w
                cw = (rect.right - cx) if c == ncols - 1 else col_w
                cell_rect = pygame.Rect(cx, ry, cw, self.ROW_H)
                is_sel = row == self.selected_row and c == self.selected_col
                fill = COLOR_ACCENT_LIGHT if is_sel else row_bg
                pygame.draw.rect(surface, fill, cell_rect)
                pygame.draw.rect(surface, (220, 220, 220), cell_rect, 1)

                if is_sel and self.editing:
                    pygame.draw.rect(surface, COLOR_ACCENT, cell_rect, 2)
                    text = self.edit_buffer + "|"
                    color = COLOR_TEXT
                else:
                    raw = self.model.get_value_at(row, c)
                    text = raw if raw is not None else ""
                    color = COLOR_TEXT_MUTED if c == 0 else COLOR_TEXT

                # Corta texto longo na largura da célula
                cell_clip = cell_rect.inflate(-6, -2).clip(rect)
                surface.set_clip(cell_clip)
                txt_surf = font.render(text, True, color)
                surface.blit(txt_surf, (cell_rect.x + 5, cell_rect.y + 4))
                surface.set_clip(rect)

        surface.set_clip(prev_clip)
        pygame.draw.rect(surface, COLOR_BORDER_DARK, rect, 1)

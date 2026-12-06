# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ferramenta gráfica em Pygame para criação, edição e teste de traduções
(localizações) das mensagens e rótulos do MicropolisPy.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Optional

import pygame

from micropolisj.gui.ui_widgets import (
    COLOR_ACCENT,
    COLOR_BG,
    COLOR_BORDER_BLACK,
    COLOR_PANEL,
    COLOR_TEXT,
    draw_bevel_rect,
    draw_button,
    get_font,
    wrap_text,
)

from .strings_model import StringsModel
from .translated_strings_table import TranslatedStringsTable


class TranslationTool:
    """
    Janela Pygame da ferramenta de tradução (camada *Controller* sobre
    ``StringsModel`` e ``TranslatedStringsTable``).

    Permite adicionar idiomas (``pt_BR``, ``es``, ``de``...), editar células
    em linha, salvar os arquivos ``.properties`` em ``~/micropolis-translations``
    e lançar uma nova instância do jogo testando o idioma escolhido.
    """

    def __init__(self, screen: Optional[pygame.Surface] = None) -> None:
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        self.screen = (
            screen
            if screen is not None
            else pygame.display.set_mode((960, 620), pygame.RESIZABLE)
        )
        pygame.display.set_caption("MicropolisPy Translation Tool")

        self.model: StringsModel = StringsModel()
        self.model.add_locale(None)
        self.table: TranslatedStringsTable = TranslatedStringsTable(self.model)

        self.running: bool = True
        self.status_message: str = ""

        # Estado de mini-diálogo modal para digitar novo código de idioma
        self._adding_locale: bool = False
        self._locale_input: str = "pt_BR"
        self._info_popup: Optional[str] = None

        self._btn_add = pygame.Rect(0, 0, 0, 0)
        self._btn_remove = pygame.Rect(0, 0, 0, 0)
        self._btn_save = pygame.Rect(0, 0, 0, 0)
        self._btn_test = pygame.Rect(0, 0, 0, 0)
        self._btn_submit = pygame.Rect(0, 0, 0, 0)
        self._modal_ok = pygame.Rect(0, 0, 0, 0)
        self._modal_cancel = pygame.Rect(0, 0, 0, 0)

    def _active_custom_locale(self) -> Optional[str]:
        codes = [c for c in self.model.get_all_locale_codes() if c is not None]
        return codes[-1] if codes else None

    def _maybe_save(self) -> None:
        try:
            self.table.commit_edit()
            self.model.save()
            self.status_message = f"Salvo em {self.model.working_directory / 'micropolisj'}"
        except Exception as exc:
            self.status_message = f"Erro ao salvar: {exc}"

    def _on_test_clicked(self) -> None:
        self._maybe_save()
        code = self._active_custom_locale()
        if code is None:
            return
        env = os.environ.copy()
        env["MICROPOLIS_IGNORE_LANG_PREF"] = "1"
        env["MICROPOLIS_LANG"] = code
        env["MICROPOLIS_STRINGS_DIR"] = str(self.model.working_directory / "micropolisj")
        try:
            subprocess.Popen([sys.executable, "-m", "micropolisj"], env=env)
            self.status_message = f"Executando teste do idioma '{code}'..."
        except Exception as exc:
            self.status_message = f"Erro ao iniciar teste: {exc}"

    def _on_submit_clicked(self) -> None:
        self._maybe_save()
        code = self._active_custom_locale()
        if code is None:
            return
        dest = self.model.working_directory / "micropolisj"
        files_list = "\n".join(f" * {f}_{code}.properties" for f in self.model.FILES)
        self._info_popup = (
            f"Traduções salvas em:\n{dest}\n\n"
            f"Arquivos gerados:\n{files_list}\n\n"
            "Envie estes arquivos .properties para contribuir com a tradução."
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self._maybe_save()
            self.running = False
            return

        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(
                (max(700, event.w), max(450, event.h)), pygame.RESIZABLE
            )
            return

        if self._info_popup is not None:
            if (event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN)) or (
                event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self._modal_ok.collidepoint(event.pos)
            ):
                self._info_popup = None
            return

        if self._adding_locale:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self._adding_locale = False
                elif event.key == pygame.K_RETURN:
                    self._confirm_add_locale()
                elif event.key == pygame.K_BACKSPACE:
                    self._locale_input = self._locale_input[:-1]
                elif event.unicode and event.unicode.isprintable():
                    self._locale_input += event.unicode
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._modal_ok.collidepoint(event.pos):
                    self._confirm_add_locale()
                elif self._modal_cancel.collidepoint(event.pos):
                    self._adding_locale = False
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            has_custom = self._active_custom_locale() is not None
            if self._btn_add.collidepoint(pos):
                self._maybe_save()
                self._adding_locale = True
                return
            if self._btn_remove.collidepoint(pos) and has_custom:
                self._maybe_save()
                code = self._active_custom_locale()
                if code is not None:
                    self.model.remove_locale(code)
                return
            if self._btn_save.collidepoint(pos):
                self._maybe_save()
                return
            if self._btn_test.collidepoint(pos) and has_custom:
                self._on_test_clicked()
                return
            if self._btn_submit.collidepoint(pos) and has_custom:
                self._on_submit_clicked()
                return

        self.table.handle_event(event)

    def _confirm_add_locale(self) -> None:
        code = self._locale_input.strip()
        if code:
            try:
                self.model.add_locale(code)
                self.status_message = f"Idioma '{code}' carregado."
            except Exception as exc:
                self.status_message = f"Erro ao adicionar idioma: {exc}"
        self._adding_locale = False

    def render(self) -> None:
        sw, sh = self.screen.get_size()
        self.screen.fill(COLOR_BG)

        table_rect = pygame.Rect(8, 8, sw - 16, sh - 60)
        self.table.draw(self.screen, table_rect)

        font = get_font(13)
        has_custom = self._active_custom_locale() is not None
        by = sh - 40
        self._btn_add = pygame.Rect(10, by, 120, 28)
        self._btn_remove = pygame.Rect(138, by, 125, 28)
        self._btn_save = pygame.Rect(271, by, 84, 28)
        self._btn_test = pygame.Rect(363, by, 84, 28)
        self._btn_submit = pygame.Rect(455, by, 92, 28)

        draw_button(self.screen, self._btn_add, "Add Locale...", font)
        draw_button(self.screen, self._btn_remove, "Remove Locale", font, enabled=has_custom)
        draw_button(self.screen, self._btn_save, "Save", font)
        draw_button(self.screen, self._btn_test, "Test", font, enabled=has_custom)
        draw_button(self.screen, self._btn_submit, "Submit", font, enabled=has_custom)

        if self.status_message:
            st = get_font(12).render(self.status_message, True, COLOR_TEXT)
            self.screen.blit(st, (560, by + 6))

        if self._adding_locale:
            self._draw_add_locale_modal(sw, sh)
        elif self._info_popup is not None:
            self._draw_info_modal(sw, sh, self._info_popup)

    def _draw_add_locale_modal(self, sw: int, sh: int) -> None:
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 110))
        self.screen.blit(overlay, (0, 0))

        rect = pygame.Rect(0, 0, 360, 150)
        rect.center = (sw // 2, sh // 2)
        draw_bevel_rect(self.screen, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(self.screen, COLOR_BORDER_BLACK, rect, 1)

        tr = pygame.Rect(rect.x + 2, rect.y + 2, rect.width - 4, 24)
        pygame.draw.rect(self.screen, COLOR_ACCENT, tr)
        self.screen.blit(get_font(13, bold=True).render("Add Locale", True, (255, 255, 255)), (tr.x + 8, tr.y + 4))

        font = get_font(13)
        self.screen.blit(font.render("Código do Locale (ex.: pt, pt_BR, de, fr):", True, COLOR_TEXT), (rect.x + 14, tr.bottom + 14))
        inp = pygame.Rect(rect.x + 14, tr.bottom + 40, rect.width - 28, 26)
        draw_bevel_rect(self.screen, inp, (255, 255, 255), raised=False)
        self.screen.blit(font.render(self._locale_input + "|", True, COLOR_TEXT), (inp.x + 6, inp.y + 4))

        self._modal_ok = pygame.Rect(rect.right - 178, rect.bottom - 38, 76, 26)
        self._modal_cancel = pygame.Rect(rect.right - 92, rect.bottom - 38, 76, 26)
        draw_button(self.screen, self._modal_ok, "OK", font)
        draw_button(self.screen, self._modal_cancel, "Cancel", font)

    def _draw_info_modal(self, sw: int, sh: int, message: str) -> None:
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 110))
        self.screen.blit(overlay, (0, 0))

        rect = pygame.Rect(0, 0, 480, 260)
        rect.center = (sw // 2, sh // 2)
        draw_bevel_rect(self.screen, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(self.screen, COLOR_BORDER_BLACK, rect, 1)

        tr = pygame.Rect(rect.x + 2, rect.y + 2, rect.width - 4, 24)
        pygame.draw.rect(self.screen, COLOR_ACCENT, tr)
        self.screen.blit(get_font(13, bold=True).render("Submit Locale", True, (255, 255, 255)), (tr.x + 8, tr.y + 4))

        font = get_font(12)
        y = tr.bottom + 12
        for line in wrap_text(message, font, rect.width - 28):
            self.screen.blit(font.render(line, True, COLOR_TEXT), (rect.x + 14, y))
            y += 17

        self._modal_ok = pygame.Rect(rect.centerx - 45, rect.bottom - 36, 90, 26)
        draw_button(self.screen, self._modal_ok, "OK", font)

    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            self.render()
            pygame.display.flip()
            clock.tick(60)
        pygame.quit()


def main() -> int:
    """Ponto de entrada independente da ferramenta de tradução."""
    tool = TranslationTool()
    tool.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Diálogo modal interativo de controle do orçamento anual da cidade em Pygame.
Permite ajustar a alíquota de impostos (0%..20%), o financiamento de estradas,
polícia e bombeiros (0%..100%), consultar o balanço histórico e alternar
orçamento automático ou pausa.
"""

from __future__ import annotations

from typing import Callable, Optional

import pygame

from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.speed import Speed

from .resources import i18n
from .ui_widgets import (
    COLOR_ACCENT,
    COLOR_BORDER_BLACK,
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_TEXT,
    draw_bevel_rect,
    draw_button,
    draw_checkbox,
    draw_slider,
    get_font,
    slider_value_from_x,
)


class BudgetDialog:
    """Caixa de diálogo modal de orçamento renderizada e operada em Pygame."""

    def __init__(
        self,
        engine: Micropolis,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        self.engine: Micropolis = engine
        self.on_close = on_close
        self.visible: bool = True

        # Backup dos valores originais para o botão "Restaurar"
        self.orig_tax_rate: int = engine.city_tax
        self.orig_road_pct: float = engine.road_percent
        self.orig_fire_pct: float = engine.fire_percent
        self.orig_police_pct: float = engine.police_percent

        self.auto_budget: bool = engine.auto_budget
        self.pause_game: bool = engine.sim_speed == Speed.PAUSED

        self.rect: pygame.Rect = pygame.Rect(0, 0, 520, 440)
        self._dragging_slider: Optional[str] = None

        # Áreas clicáveis atualizadas a cada draw()
        self._tax_minus_rect = pygame.Rect(0, 0, 0, 0)
        self._tax_plus_rect = pygame.Rect(0, 0, 0, 0)
        self._road_slider_rect = pygame.Rect(0, 0, 0, 0)
        self._police_slider_rect = pygame.Rect(0, 0, 0, 0)
        self._fire_slider_rect = pygame.Rect(0, 0, 0, 0)
        self._auto_budget_rect = pygame.Rect(0, 0, 0, 0)
        self._pause_rect = pygame.Rect(0, 0, 0, 0)
        self._continue_rect = pygame.Rect(0, 0, 0, 0)
        self._reset_rect = pygame.Rect(0, 0, 0, 0)

    def _close(self) -> None:
        self.visible = False
        if self.on_close is not None:
            self.on_close()

    def _on_continue(self) -> None:
        if self.auto_budget != self.engine.auto_budget:
            self.engine.toggle_auto_budget()
        if self.pause_game and self.engine.sim_speed != Speed.PAUSED:
            self.engine.set_speed(Speed.PAUSED)
        elif not self.pause_game and self.engine.sim_speed == Speed.PAUSED:
            self.engine.set_speed(Speed.NORMAL)
        self._close()

    def _on_reset(self) -> None:
        self.engine.city_tax = self.orig_tax_rate
        self.engine.road_percent = self.orig_road_pct
        self.engine.fire_percent = self.orig_fire_pct
        self.engine.police_percent = self.orig_police_pct

    def _update_slider(self, which: str, mouse_x: int) -> None:
        if which == "road":
            val = slider_value_from_x(self._road_slider_rect, mouse_x, 0, 100)
            self.engine.road_percent = val / 100.0
        elif which == "police":
            val = slider_value_from_x(self._police_slider_rect, mouse_x, 0, 100)
            self.engine.police_percent = val / 100.0
        elif which == "fire":
            val = slider_value_from_x(self._fire_slider_rect, mouse_x, 0, 100)
            self.engine.fire_percent = val / 100.0

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._close()
                return True
            if event.key == pygame.K_RETURN:
                self._on_continue()
                return True
            return True

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging_slider = None
            return True

        if event.type == pygame.MOUSEMOTION and self._dragging_slider is not None:
            self._update_slider(self._dragging_slider, event.pos[0])
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self._tax_minus_rect.collidepoint(pos):
                self.engine.city_tax = max(0, self.engine.city_tax - 1)
                return True
            if self._tax_plus_rect.collidepoint(pos):
                self.engine.city_tax = min(20, self.engine.city_tax + 1)
                return True
            if self._road_slider_rect.collidepoint(pos):
                self._dragging_slider = "road"
                self._update_slider("road", pos[0])
                return True
            if self._police_slider_rect.collidepoint(pos):
                self._dragging_slider = "police"
                self._update_slider("police", pos[0])
                return True
            if self._fire_slider_rect.collidepoint(pos):
                self._dragging_slider = "fire"
                self._update_slider("fire", pos[0])
                return True
            if self._auto_budget_rect.collidepoint(pos):
                self.auto_budget = not self.auto_budget
                return True
            if self._pause_rect.collidepoint(pos):
                self.pause_game = not self.pause_game
                return True
            if self._continue_rect.collidepoint(pos):
                self._on_continue()
                return True
            if self._reset_rect.collidepoint(pos):
                self._on_reset()
                return True
            return True

        return True

    def draw(self, surface: pygame.Surface) -> None:
        if not self.visible:
            return

        sw, sh = surface.get_size()
        self.rect.center = (sw // 2, sh // 2)

        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 115))
        surface.blit(overlay, (0, 0))

        draw_bevel_rect(surface, self.rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_BLACK, self.rect, 1)

        g = i18n.gui
        b = self.engine.generate_budget()
        title_font = get_font(14, bold=True)
        font = get_font(13)
        italic_font = get_font(13, italic=True)
        bold_font = get_font(13, bold=True)

        # Barra de título
        title_rect = pygame.Rect(self.rect.x + 2, self.rect.y + 2, self.rect.width - 4, 26)
        pygame.draw.rect(surface, COLOR_ACCENT, title_rect)
        t_surf = title_font.render(g.get("budgetdlg.title"), True, (255, 255, 255))
        surface.blit(t_surf, (title_rect.x + 10, title_rect.y + 4))

        x0 = self.rect.x + 16
        x_right = self.rect.right - 16
        y = title_rect.bottom + 12

        # ---- Seção 1: Arrecadação de impostos ----
        hdr_rate = font.render(g.get("budgetdlg.tax_rate_hdr"), True, COLOR_TEXT)
        hdr_rec = font.render(g.get("budgetdlg.annual_receipts_hdr"), True, COLOR_TEXT)
        surface.blit(hdr_rate, (x0 + 185, y))
        surface.blit(hdr_rec, (x_right - hdr_rec.get_width(), y))
        y += 20

        surface.blit(font.render(g.get("budgetdlg.tax_revenue"), True, COLOR_TEXT), (x0, y + 2))
        self._tax_minus_rect = pygame.Rect(x0 + 185, y, 24, 22)
        self._tax_plus_rect = pygame.Rect(x0 + 257, y, 24, 22)
        draw_button(surface, self._tax_minus_rect, "-", bold_font)
        rate_txt = bold_font.render(f"{self.engine.city_tax}%", True, COLOR_TEXT)
        surface.blit(rate_txt, (x0 + 233 - rate_txt.get_width() // 2, y + 3))
        draw_button(surface, self._tax_plus_rect, "+", bold_font)

        rev_txt = bold_font.render(i18n.format_funds(b.tax_income), True, COLOR_TEXT)
        surface.blit(rev_txt, (x_right - rev_txt.get_width(), y + 2))
        y += 32
        pygame.draw.line(surface, COLOR_BORDER_DARK, (x0, y), (x_right, y), 1)
        y += 10

        # ---- Seção 2: Financiamento de serviços ----
        col_slider = x0 + 150
        col_req = x0 + 375
        col_alloc = x_right

        surface.blit(font.render(g.get("budgetdlg.funding_level_hdr"), True, COLOR_TEXT), (col_slider, y))
        req_hdr = font.render(g.get("budgetdlg.requested_hdr"), True, COLOR_TEXT)
        alloc_hdr = font.render(g.get("budgetdlg.allocation_hdr"), True, COLOR_TEXT)
        surface.blit(req_hdr, (col_req - req_hdr.get_width(), y))
        surface.blit(alloc_hdr, (col_alloc - alloc_hdr.get_width(), y))
        y += 22

        rows = [
            (g.get("budgetdlg.road_fund"), "road", int(round(self.engine.road_percent * 100)), b.road_request, b.road_funded),
            (g.get("budgetdlg.police_fund"), "police", int(round(self.engine.police_percent * 100)), b.police_request, b.police_funded),
            (g.get("budgetdlg.fire_fund"), "fire", int(round(self.engine.fire_percent * 100)), b.fire_request, b.fire_funded),
        ]
        for label, key, pct, req, funded in rows:
            surface.blit(font.render(label, True, COLOR_TEXT), (x0, y + 2))
            srect = pygame.Rect(col_slider, y, 100, 20)
            if key == "road":
                self._road_slider_rect = srect
            elif key == "police":
                self._police_slider_rect = srect
            else:
                self._fire_slider_rect = srect
            draw_slider(surface, srect, pct, 0, 100)
            pct_s = font.render(f"{pct}%", True, COLOR_TEXT)
            surface.blit(pct_s, (srect.right + 6, y + 2))

            req_s = font.render(i18n.format_funds(req), True, COLOR_TEXT)
            fun_s = bold_font.render(i18n.format_funds(funded), True, COLOR_TEXT)
            surface.blit(req_s, (col_req - req_s.get_width(), y + 2))
            surface.blit(fun_s, (col_alloc - fun_s.get_width(), y + 2))
            y += 26

        y += 4
        pygame.draw.line(surface, COLOR_BORDER_DARK, (x0, y), (x_right, y), 1)
        y += 10

        # ---- Seção 3: Balanço financeiro ----
        bal_labels = [
            (g.get("budgetdlg.period_ending"), italic_font, (150, 0, 150)),
            (g.get("budgetdlg.cash_begin"), font, COLOR_TEXT),
            (g.get("budgetdlg.taxes_collected"), font, COLOR_TEXT),
            (g.get("budgetdlg.capital_expenses"), font, COLOR_TEXT),
            (g.get("budgetdlg.operating_expenses"), font, COLOR_TEXT),
            (g.get("budgetdlg.cash_end"), bold_font, COLOR_TEXT),
        ]
        bal_y = y
        for lbl, fnt, col in bal_labels:
            surface.blit(fnt.render(lbl, True, col), (x0 + 8, bal_y))
            bal_y += 20

        hist = self.engine.financial_history
        for col_idx in range(2):
            if col_idx + 1 >= len(hist):
                break
            f_cur = hist[col_idx]
            f_prior = hist[col_idx + 1]
            cash_flow = f_cur.total_funds - f_prior.total_funds
            cap_exp = -(cash_flow - f_cur.tax_income + f_cur.operating_expenses)
            col_x = x_right - (1 - col_idx) * 110 if len(hist) >= 3 else x_right
            vals = [
                (i18n.format_game_date(max(0, f_cur.city_time - 1)), italic_font, (150, 0, 150)),
                (i18n.format_funds(f_prior.total_funds), font, COLOR_TEXT),
                (i18n.format_funds(f_cur.tax_income), font, COLOR_TEXT),
                (i18n.format_funds(cap_exp), font, COLOR_TEXT),
                (i18n.format_funds(f_cur.operating_expenses), font, COLOR_TEXT),
                (i18n.format_funds(f_cur.total_funds), bold_font, COLOR_TEXT),
            ]
            vy = y
            for text, fnt, col in vals:
                surf = fnt.render(text, True, col)
                surface.blit(surf, (col_x - surf.get_width(), vy))
                vy += 20

        y = bal_y + 6
        pygame.draw.line(surface, COLOR_BORDER_DARK, (x0, y), (x_right, y), 1)
        y += 10

        # ---- Seção 4: Opções ----
        self._auto_budget_rect = pygame.Rect(x0, y, 220, 22)
        self._pause_rect = pygame.Rect(x0 + 240, y, 220, 22)
        draw_checkbox(surface, self._auto_budget_rect, g.get("budgetdlg.auto_budget"), self.auto_budget, font)
        draw_checkbox(surface, self._pause_rect, g.get("budgetdlg.pause_game"), self.pause_game, font)

        # ---- Botões inferiores ----
        btn_y = self.rect.bottom - 38
        self._continue_rect = pygame.Rect(x0 + 20, btn_y, 225, 28)
        self._reset_rect = pygame.Rect(x_right - 225, btn_y, 205, 28)
        draw_button(surface, self._continue_rect, g.get("budgetdlg.continue"), font)
        draw_button(surface, self._reset_rect, g.get("budgetdlg.reset"), font)

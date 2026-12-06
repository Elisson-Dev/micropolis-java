# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Painel de avaliação anual da cidade em Pygame (opinião pública, piores
problemas, estatísticas demográficas/patrimoniais e pontuação global).
"""

from __future__ import annotations

from typing import Optional

import pygame

from micropolisj.engine.city_location import CityLocation
from micropolisj.engine.micropolis import Micropolis
from micropolisj.engine.micropolis_message import MicropolisMessage
from micropolisj.engine.sound import Sound

from .resources import i18n
from .ui_widgets import (
    COLOR_BORDER_DARK,
    COLOR_PANEL,
    COLOR_TEXT,
    draw_bevel_rect,
    draw_button,
    get_font,
)


class EvaluationPane(Micropolis.Listener):
    """
    Painel retrátil em Pygame que implementa ``Micropolis.Listener`` e apresenta
    em duas colunas lado a lado:
    - **Opinião Pública:** taxa de aprovação (Sim/Não) e até os 4 piores problemas;
    - **Estatísticas e Pontuação:** população, migração líquida, valor avaliado,
      categoria de porte, nível de dificuldade, pontuação atual e variação anual.
    """

    def __init__(self, engine: Micropolis) -> None:
        self.engine: Optional[Micropolis] = None
        self.visible: bool = False
        self.rect: pygame.Rect = pygame.Rect(0, 0, 560, 250)
        self._dismiss_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.set_engine(engine)

    def set_engine(self, new_engine: Optional[Micropolis]) -> None:
        if self.engine is not None:
            self.engine.remove_listener(self)
        self.engine = new_engine
        if self.engine is not None:
            self.engine.add_listener(self)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.visible:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._dismiss_rect.collidepoint(event.pos):
                self.visible = False
                return True
            if self.rect.collidepoint(event.pos):
                return True
        return False

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if not self.visible or self.engine is None:
            return
        self.rect = rect
        draw_bevel_rect(surface, rect, COLOR_PANEL, raised=True)
        pygame.draw.rect(surface, COLOR_BORDER_DARK, rect, 1)

        g = i18n.gui
        c = i18n.city
        ev = self.engine.evaluation

        head_font = get_font(15, bold=True)
        font = get_font(13)
        bold_font = get_font(13, bold=True)

        # Botão inferior de dispensar
        self._dismiss_rect = pygame.Rect(rect.x + 8, rect.bottom - 30, rect.width - 16, 24)
        draw_button(surface, self._dismiss_rect, g.get("dismiss-evaluation"), font)

        mid_x = rect.centerx
        pygame.draw.line(
            surface, COLOR_BORDER_DARK, (mid_x, rect.y + 8), (mid_x, self._dismiss_rect.top - 8), 1
        )

        # ---- Coluna esquerda: Opinião Pública ----
        left_cx = rect.x + (mid_x - rect.x) // 2
        y = rect.y + 10
        h1 = head_font.render(g.get("public-opinion"), True, COLOR_TEXT)
        surface.blit(h1, (left_cx - h1.get_width() // 2, y))
        y += 22

        q1 = font.render(g.get("public-opinion-1"), True, COLOR_TEXT)
        surface.blit(q1, (left_cx - q1.get_width() // 2, y))
        y += 20

        self._draw_kv(surface, left_cx, y, g.get("public-opinion-yes"), f"{ev.city_yes}%", font, bold_font)
        y += 18
        self._draw_kv(surface, left_cx, y, g.get("public-opinion-no"), f"{ev.city_no}%", font, bold_font)
        y += 24

        q2 = font.render(g.get("public-opinion-2"), True, COLOR_TEXT)
        surface.blit(q2, (left_cx - q2.get_width() // 2, y))
        y += 20

        for i in range(4):
            if i < len(ev.problem_order):
                prob = ev.problem_order[i]
                votes = ev.problem_votes.get(prob, 0)
                if votes != 0:
                    pname = c.get(f"problem.{prob.name}", prob.name)
                    self._draw_kv(surface, left_cx, y, pname, f"{votes}%", font, bold_font)
                    y += 18

        # ---- Coluna direita: Estatísticas e Pontuação ----
        right_cx = mid_x + (rect.right - mid_x) // 2
        y = rect.y + 10
        h2 = head_font.render(g.get("statistics-head"), True, COLOR_TEXT)
        surface.blit(h2, (right_cx - h2.get_width() // 2, y))
        y += 24

        self._draw_kv(surface, right_cx, y, g.get("stats-population"), i18n.format_number(ev.city_pop), font, bold_font)
        y += 18
        self._draw_kv(surface, right_cx, y, g.get("stats-net-migration"), i18n.format_number(ev.delta_city_pop), font, bold_font)
        y += 18
        self._draw_kv(surface, right_cx, y, g.get("stats-assessed-value"), i18n.format_funds(ev.city_ass_value), font, bold_font)
        y += 18
        self._draw_kv(surface, right_cx, y, g.get("stats-category"), c.get(f"class.{ev.city_class}"), font, bold_font)
        y += 18
        self._draw_kv(surface, right_cx, y, g.get("stats-game-level"), c.get(f"level.{self.engine.game_level}"), font, bold_font)
        y += 24

        h3 = bold_font.render(g.get("city-score-head"), True, COLOR_TEXT)
        surface.blit(h3, (right_cx - h3.get_width() // 2, y))
        y += 20
        self._draw_kv(surface, right_cx, y, g.get("city-score-current"), i18n.format_number(ev.city_score), font, bold_font)
        y += 18
        self._draw_kv(surface, right_cx, y, g.get("city-score-change"), i18n.format_number(ev.delta_city_score), font, bold_font)

    @staticmethod
    def _draw_kv(
        surface: pygame.Surface,
        split_x: int,
        y: int,
        key: str,
        val: str,
        key_font: pygame.font.Font,
        val_font: pygame.font.Font,
    ) -> None:
        ks = key_font.render(key, True, COLOR_TEXT)
        vs = val_font.render(val, True, COLOR_TEXT)
        surface.blit(ks, (split_x - ks.get_width() - 6, y))
        surface.blit(vs, (split_x + 6, y))

    # Implementação de Micropolis.Listener
    def evaluation_changed(self) -> None:
        pass

    def city_message(self, message: MicropolisMessage, loc: Optional[CityLocation]) -> None:
        pass

    def city_sound(self, sound: Sound, loc: CityLocation) -> None:
        pass

    def census_changed(self) -> None:
        pass

    def demand_changed(self) -> None:
        pass

    def funds_changed(self) -> None:
        pass

    def options_changed(self) -> None:
        pass

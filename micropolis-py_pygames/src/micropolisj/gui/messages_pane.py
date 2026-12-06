# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Painel de histórico somente leitura das mensagens da cidade em Pygame."""

from __future__ import annotations

from typing import List

import pygame

from micropolisj.engine.micropolis_message import MicropolisMessage

from .resources import i18n
from .ui_widgets import COLOR_TEXT, draw_bevel_rect, get_font, wrap_text


class MessagesPane:
    """
    Exibe cronologicamente as mensagens localizadas emitidas pelo motor
    (``MicropolisMessage``), com suporte a rolagem pela roda do mouse.
    """

    MAX_MESSAGES: int = 200

    def __init__(self) -> None:
        self.messages: List[str] = []
        self.scroll_from_bottom: int = 0
        self.rect: pygame.Rect = pygame.Rect(0, 0, 200, 120)

    def append_city_message(self, message: MicropolisMessage) -> None:
        """Resolve o texto localizado de ``message`` em ``CityMessages`` e anexa ao log."""
        text = i18n.messages.get(message.name, message.name)
        self.append_message_text(text)

    def append_message_text(self, message_text: str) -> None:
        """Acrescenta uma linha de texto já localizada ao final do histórico."""
        self.messages.append(message_text)
        if len(self.messages) > self.MAX_MESSAGES:
            self.messages = self.messages[-self.MAX_MESSAGES :]
        self.scroll_from_bottom = 0

    def clear(self) -> None:
        self.messages.clear()
        self.scroll_from_bottom = 0

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            self.scroll_from_bottom = max(0, self.scroll_from_bottom + event.y)
            return True
        return False

    def draw(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Desenha o painel com as mensagens mais recentes visíveis dentro de ``rect``."""
        self.rect = rect
        draw_bevel_rect(surface, rect, fill_color=(255, 255, 255), raised=False)

        font = get_font(12)
        inner_w = max(40, rect.width - 12)
        rendered_lines: List[str] = []
        for msg in self.messages:
            rendered_lines.extend(wrap_text(msg, font, inner_w))

        line_h = font.get_height() + 2
        max_lines = max(1, (rect.height - 8) // line_h)

        max_scroll = max(0, len(rendered_lines) - max_lines)
        self.scroll_from_bottom = min(self.scroll_from_bottom, max_scroll)

        end_idx = len(rendered_lines) - self.scroll_from_bottom
        start_idx = max(0, end_idx - max_lines)
        visible = rendered_lines[start_idx:end_idx]

        prev_clip = surface.get_clip()
        surface.set_clip(rect.inflate(-4, -4))
        y = rect.y + 4
        for line in visible:
            txt = font.render(line, True, COLOR_TEXT)
            surface.blit(txt, (rect.x + 6, y))
            y += line_h
        surface.set_clip(prev_clip)

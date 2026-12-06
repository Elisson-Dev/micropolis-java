# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""Implementação do sprite do navio cargueiro (``ShipSprite``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sound import Sound
from .sprite import Sprite
from .sprite_kind import SpriteKind
from .tile_constants import BRWH, BRWV, CHANNEL, POWERBASE, RAILBASE, RIVER

if TYPE_CHECKING:
    from .micropolis import Micropolis


class ShipSprite(Sprite):
    """
    Implementa o sprite do navio cargueiro.

    O navio surge quando a cidade possui um porto marítimo ativo e navega pelo
    canal do rio (``CHANNEL``) gerado originalmente no terreno, passando sob
    pontes e cruzamentos fluviais e dando meia-volta quando necessário.

    **Sistema de coordenadas e ciclo de vida:**
        A posição (``x``, ``y``) usa unidades de 1/16 de tile; a cada 9 ticks
        (``count``), após avançar 8 passos de 2 unidades (= 16 subunidades, isto
        é, exatamente 1 tile), o navio reavalia o rumo consultando os tiles
        vizinhos. Seguindo o padrão Template Method (``Sprite.move()`` ->
        ``move_impl()``), o navio é removido (``frame = 0``) ao sair dos limites
        do mapa ou ao naufragar em obstáculos não navegáveis.

    **Tabelas de direção e navegação:**
        Os índices ``1..8`` seguem a rosa dos ventos (1=N, 2=NE, 3=L, 4=SE, 5=S,
        6=SO, 7=O, 8=NO). ``BDx``/``BDy`` especificam deslocamentos em *tiles*
        (±1) para inspecionar células adjacentes; ``BPx``/``BPy`` definem a
        velocidade em *1/16 de tile* (±2) por tick; e ``BT_CLR_TAB`` lista os
        tiles seguros para navegação. Caso o tile inspecionado não esteja em
        ``BT_CLR_TAB`` e os desastres estejam habilitados, o navio explode
        (``explode_sprite()``) e destrói o tile (``destroy_tile()``).
    """

    # Deslocamento em TILES (±1) para inspecionar os 8 vizinhos (índice 0 não usado; 1=N..8=NO)
    BDx: tuple[int, ...] = (0, 0, 1, 1, 1, 0, -1, -1, -1)
    BDy: tuple[int, ...] = (0, -1, -1, 0, 1, 1, 1, 0, -1)
    # Velocidade em 1/16 de tile por tick (±2) para cada direção (8 passos = 1 tile completo)
    BPx: tuple[int, ...] = (0, 0, 2, 2, 2, 0, -2, -2, -2)
    BPy: tuple[int, ...] = (0, -2, -2, 0, 2, 2, 2, 0, -2)
    # Tabela de tiles navegáveis/seguros que não causam naufrágio (rio, canal, fiação/trilhos sobre água e pontes)
    BT_CLR_TAB: tuple[int, ...] = (
        RIVER,
        CHANNEL,
        POWERBASE,
        POWERBASE + 1,
        RAILBASE,
        RAILBASE + 1,
        BRWH,
        BRWV,
    )

    # Rumos iniciais conforme a borda do mapa pela qual o navio entra
    NORTH_EDGE: int = 5  # entra pela borda norte -> navega para o Sul
    EAST_EDGE: int = 7   # entra pela borda leste -> navega para o Oeste
    SOUTH_EDGE: int = 1  # entra pela borda sul -> navega para o Norte
    WEST_EDGE: int = 3   # entra pela borda oeste -> navega para o Leste

    def __init__(self, engine: Micropolis, xpos: int, ypos: int, edge: int) -> None:
        """
        Cria um navio cargueiro posicionado no centro do tile indicado e
        orientado segundo a borda de entrada fornecida.

        Args:
            engine: instância do motor da cidade.
            xpos: coordenada horizontal do tile inicial.
            ypos: coordenada vertical do tile inicial.
            edge: direção inicial de navegação (ex.: ``NORTH_EDGE``, ``WEST_EDGE``).
        """
        super().__init__(engine, SpriteKind.SHI)
        # Posiciona no centro do tile em coordenadas de 1/16 de tile
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24
        self.frame = edge
        self.new_dir: int = edge
        # dir armazena a direção proibida de retorno imediato; 10 significa sem restrição inicial
        self.dir = 10
        self.count: int = 1
        self.sound_count: int = 0

    def move_impl(self) -> None:
        """
        Executa a buzina periódica, a escolha de rota pelo canal fluvial, o
        avanço do navio e a detecção de saída do mapa ou naufrágio (gancho
        chamado por ``Sprite.move()``).
        """
        t = RIVER

        # Periodicamente (a cada 200 ticks), há 25% de chance de soar a buzina do navio
        self.sound_count -= 1
        if self.sound_count <= 0:
            if self.city.prng.randrange(4) == 0:
                self.city.make_sound(self.x // 16, self.y // 16, Sound.HONKHONK_LOW)
            self.sound_count = 200

        # A cada 9 ticks, gira em direção a new_dir ou escolhe o próximo tile navegável
        self.count -= 1
        if self.count <= 0:
            self.count = 9
            if self.new_dir != self.frame:
                # Ainda não terminou de virar: gira um passo de 45 graus e aguarda
                self.frame = self.turn_to(self.frame, self.new_dir)
                return

            # Varre as 8 direções a partir de um índice inicial aleatório para evitar viés
            tem = self.city.prng.randrange(8)
            for pem in range(tem, tem + 8):
                z = (pem % 8) + 1
                # Evita voltar imediatamente pela direção de onde acabou de vir
                if z == self.dir:
                    continue

                xpos = self.x // 16 + self.BDx[z]
                ypos = self.y // 16 + self.BDy[z]

                if self.city.test_bounds(xpos, ypos):
                    t = self.city.get_tile(xpos, ypos)
                    # Aceita canal fluvial, pontes rodoviárias ou travessias retas sob trilhos/energia
                    if t in (CHANNEL, BRWH, BRWV) or self.try_other(t, self.dir, z):
                        self.new_dir = z
                        self.frame = self.turn_to(self.frame, self.new_dir)
                        # Registra a direção oposta (+4 na rosa dos ventos) para não dar meia-volta logo em seguida
                        self.dir = z + 4
                        if self.dir > 8:
                            self.dir -= 8
                        break
            else:
                # Nenhum vizinho navegável encontrado: libera a restrição de retorno e sorteia novo rumo
                self.dir = 10
                self.new_dir = self.city.prng.randrange(8) + 1
        else:
            # Entre decisões de rota, avança somente quando o casco já está alinhado com new_dir
            z = self.frame
            if z == self.new_dir:
                self.x += self.BPx[z]
                self.y += self.BPy[z]

        # Se o navio saiu dos limites do mapa, remove-o da simulação
        if not self.sprite_in_bounds():
            self.frame = 0
            return

        # Verifica se o último tile avaliado está na tabela de tiles seguros para navegação
        if t not in self.BT_CLR_TAB:
            # Obstáculo não navegável: se desastres estiverem ativos, naufraga e destrói o tile
            if not self.city.no_disasters:
                self.explode_sprite()
                self.destroy_tile(self.x // 16, self.y // 16)

    @staticmethod
    def try_other(tile: int, old_dir: int, new_dir: int) -> bool:
        """
        Verifica se o navio pode atravessar um tile de linha de energia ou
        ferrovia sobre a água. A travessia só é permitida mantendo-se em linha
        reta (isto é, ``new_dir`` sendo exatamente a direção oposta à direção de
        origem ``old_dir``).

        Args:
            tile: código puro do tile candidato.
            old_dir: direção de retorno proibida (oposta ao rumo atual).
            new_dir: direção candidata (1 a 8).

        Returns:
            ``True`` se o tile puder ser atravessado em linha reta.
        """
        # Calcula o rumo reto (oposto a old_dir na rosa dos ventos de 8 pontos)
        z = old_dir + 4
        if z > 8:
            z -= 8
        if new_dir != z:
            return False

        return tile in (POWERBASE, POWERBASE + 1, RAILBASE, RAILBASE + 1)

    def sprite_in_bounds(self) -> bool:
        """
        Verifica se a posição atual do navio (convertida de 1/16 de tile para
        coordenadas de tile) ainda está dentro dos limites do mapa.
        """
        xpos = self.x // 16
        ypos = self.y // 16
        return self.city.test_bounds(xpos, ypos)

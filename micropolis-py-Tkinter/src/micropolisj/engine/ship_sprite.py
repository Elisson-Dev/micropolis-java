"""Sprite do navio cargueiro."""

from __future__ import annotations

from typing import TYPE_CHECKING

from micropolisj.engine.sound import Sound
from micropolisj.engine.sprite import Sprite
from micropolisj.engine.sprite_kind import SpriteKind
from micropolisj.engine.tile_constants import (
    BRWH,
    BRWV,
    CHANNEL,
    POWERBASE,
    RAILBASE,
    RIVER,
)

if TYPE_CHECKING:
    from micropolisj.engine.micropolis import Micropolis


class ShipSprite(Sprite):
    """Navio que percorre o canal do rio e navega sob pontes."""

    #: Deslocamento em tiles (±1) para inspecionar os 8 vizinhos.
    BDx = [0, 0, 1, 1, 1, 0, -1, -1, -1]
    BDy = [0, -1, -1, 0, 1, 1, 1, 0, -1]
    #: Velocidade em 1/16 de tile por tick para cada direção.
    BPx = [0, 0, 2, 2, 2, 0, -2, -2, -2]
    BPy = [0, -2, -2, 0, 2, 2, 2, 0, -2]
    #: Tiles navegáveis/seguros que não causam naufrágio.
    BtClrTab = [
        RIVER,
        CHANNEL,
        POWERBASE,
        POWERBASE + 1,
        RAILBASE,
        RAILBASE + 1,
        BRWH,
        BRWV,
    ]

    #: Rumo inicial ao surgir pela borda norte (navega para o Sul).
    NORTH_EDGE = 5
    #: Rumo inicial ao surgir pela borda leste (navega para o Oeste).
    EAST_EDGE = 7
    #: Rumo inicial ao surgir pela borda sul (navega para o Norte).
    SOUTH_EDGE = 1
    #: Rumo inicial ao surgir pela borda oeste (navega para o Leste).
    WEST_EDGE = 3

    def __init__(
        self, engine: "Micropolis", xpos: int, ypos: int, edge: int
    ) -> None:
        super().__init__(engine, SpriteKind.SHI)
        self.x = xpos * 16 + 8
        self.y = ypos * 16 + 8
        self.width = 48
        self.height = 48
        self.offx = -24
        self.offy = -24
        self.frame = edge
        self.newDir = edge
        # dir armazena a direção proibida de retorno; 10 = sem restrição.
        self.dir = 10
        self.count = 1
        self.soundCount = 0

    def moveImpl(self) -> None:  # noqa: N802 (nome Java)
        t = RIVER

        # A cada 200 ticks há 25% de chance de soar a buzina.
        self.soundCount -= 1
        if self.soundCount <= 0:
            if self.city.PRNG.nextInt(4) == 0:
                self.city.makeSound(
                    int(self.x / 16), int(self.y / 16), Sound.HONKHONK_LOW
                )
            self.soundCount = 200

        # A cada 9 ticks, gira para newDir ou escolhe o próximo tile navegável.
        self.count -= 1
        if self.count <= 0:
            self.count = 9
            if self.newDir != self.frame:
                # Ainda não terminou de virar: gira 45 graus e aguarda.
                self.frame = self.turnTo(self.frame, self.newDir)
                return

            # Varre as 8 direções a partir de um índice aleatório.
            tem = self.city.PRNG.nextInt(8)
            for pem in range(tem, tem + 8):
                z = (pem % 8) + 1
                # Evita voltar pela direção de onde acabou de vir.
                if z == self.dir:
                    continue

                xpos = int(self.x / 16) + self.BDx[z]
                ypos = int(self.y / 16) + self.BDy[z]

                if self.city.testBounds(xpos, ypos):
                    t = self.city.getTile(xpos, ypos)
                    # Aceita canal, pontes ou travessias retas sob trilhos/energia.
                    if (
                        t == CHANNEL
                        or t == BRWH
                        or t == BRWV
                        or self.tryOther(t, self.dir, z)
                    ):
                        self.newDir = z
                        self.frame = self.turnTo(self.frame, self.newDir)
                        # Registra a direção oposta (+4) para não dar meia-volta.
                        self.dir = z + 4
                        if self.dir > 8:
                            self.dir -= 8
                        break
            else:
                # Nenhum vizinho navegável: libera a restrição e sorteia novo rumo.
                self.dir = 10
                self.newDir = self.city.PRNG.nextInt(8) + 1
        else:
            # Entre decisões de rota, avança apenas se o casco está alinhado.
            z = self.frame
            if z == self.newDir:
                self.x += self.BPx[z]
                self.y += self.BPy[z]

        # Remove o navio se ele saiu dos limites do mapa.
        if not self.spriteInBounds():
            self.frame = 0
            return

        # Verifica se o último tile avaliado é seguro para navegação.
        found = False
        for z in self.BtClrTab:
            if t == z:
                found = True
        if not found:
            # Obstáculo não navegável: naufraga se desastres estiverem ativos.
            if not self.city.noDisasters:
                self.explodeSprite()
                self.destroyTile(int(self.x / 16), int(self.y / 16))

    def tryOther(self, tile: int, oldDir: int, newDir: int) -> bool:  # noqa: N802
        """Permite atravessar linha de energia/ferrovia apenas em linha reta."""
        z = oldDir + 4
        if z > 8:
            z -= 8
        if newDir != z:
            return False

        return tile in (POWERBASE, POWERBASE + 1, RAILBASE, RAILBASE + 1)

    def spriteInBounds(self) -> bool:  # noqa: N802 (nome Java)
        """Verifica se a posição atual do navio está dentro do mapa."""
        xpos = int(self.x / 16)
        ypos = int(self.y / 16)
        return self.city.testBounds(xpos, ypos)

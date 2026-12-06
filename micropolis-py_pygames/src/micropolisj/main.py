# This file is part of MicropolisJ (Python/Pygame port).
# Copyright (C) 2013 Jason Long
# Portions Copyright (C) 1989-2007 Electronic Arts Inc.
#
# MicropolisJ is free software; you can redistribute it and/or modify
# it under the terms of the GNU GPLv3, with additional terms.
# See the README file, included in this distribution, for details.

"""
Ponto de entrada principal da aplicação MicropolisPy (port em Python/Pygame do
MicropolisJ).

Inicializa a interface gráfica Pygame na thread principal — respeitando o modelo
single-threaded do loop de eventos do SDL/Pygame —, instancia ``MainWindow`` e
inicia o assistente de criação de nova cidade.
"""

from __future__ import annotations

import sys
from typing import Optional

from micropolisj.gui.main_window import MainWindow


def create_and_show_gui() -> None:
    """Instancia ``MainWindow`` e executa o loop principal do Pygame."""
    win = MainWindow()
    win.run(show_welcome=True)


def main(argv: Optional[list[str]] = None) -> int:
    """Função principal invocada ao iniciar o MicropolisPy."""
    _ = argv
    create_and_show_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Ponto de entrada principal da aplicação MicropolisJ.

Equivalente a ``micropolisj.Main``.  Em Tkinter não existe a Event Dispatch
Thread do Swing; a janela principal e o laço de eventos são criados na thread
principal do processo.
"""

from __future__ import annotations

from typing import Any


def createAndShowGUI() -> Any:  # noqa: N802
    """Cria, exibe e devolve a janela principal do jogo.

    O assistente de nova cidade é agendado com ``after`` para abrir logo após o
    laço de eventos começar, reproduzindo o comportamento do ``invokeLater``
    original.
    """
    from micropolisj.gui.main_window import MainWindow

    win = MainWindow()
    win.setVisible(True)
    win.after(0, lambda: win.doNewCity(True))
    return win


def main() -> None:
    """Inicia o MicropolisJ."""
    win = createAndShowGUI()
    win.mainloop()


if __name__ == "__main__":
    main()

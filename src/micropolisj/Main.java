// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj;

import javax.swing.*;

import micropolisj.gui.MainWindow;

/**
 * Ponto de entrada principal da aplicação MicropolisJ.
 * <p>
 * Esta classe inicializa a interface gráfica Swing do simulador de cidades
 * respeitando a regra fundamental de concorrência do Swing: todos os
 * componentes visuais devem ser criados, exibidos e manipulados exclusivamente
 * na <em>Event Dispatch Thread</em> (EDT — thread de despacho de eventos).
 * </p>
 */
public class Main
{
	/**
	 * Instancia e exibe a janela principal do jogo e inicia o fluxo de criação
	 * de uma nova cidade.
	 * <p>
	 * Este método deve ser invocado exclusivamente na Event Dispatch Thread
	 * (EDT), pois constrói componentes Swing ({@link MainWindow}), altera a
	 * visibilidade da janela e dispara diálogos/ações iniciais da interface.
	 * </p>
	 */
	static void createAndShowGUI()
	{
		MainWindow win = new MainWindow();
		win.setVisible(true);
		// Inicia o assistente de nova cidade indicando que se trata da abertura inicial do aplicativo.
		win.doNewCity(true);
	}

	/**
	 * Método principal invocado pela JVM ao iniciar o MicropolisJ.
	 * <p>
	 * Como a biblioteca Swing não é <em>thread-safe</em> (não suporta acesso
	 * concorrente seguro a componentes gráficos a partir de múltiplas threads),
	 * o método {@code main} — que executa na thread inicial ({@code main}) — não
	 * deve instanciar janelas diretamente. Em vez disso, utiliza-se
	 * obrigatoriamente {@link SwingUtilities#invokeLater(Runnable)} para
	 * enfileirar a execução de {@link #createAndShowGUI()} na Event Dispatch
	 * Thread (EDT), evitando condições de corrida, travamentos de pintura e
	 * estados inconsistentes da interface gráfica.
	 * </p>
	 *
	 * @param args argumentos de linha de comando (atualmente não utilizados).
	 */
	public static void main(String [] args)
	{
		// Agenda a criação da GUI para executar de forma assíncrona na EDT.
		SwingUtilities.invokeLater(new Runnable() {
		public void run() {
			createAndShowGUI();
		}});
	}
}

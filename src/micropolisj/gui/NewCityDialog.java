// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.*;
import java.awt.event.*;
import java.io.*;
import java.util.*;
import javax.swing.*;
import javax.swing.filechooser.FileNameExtensionFilter;

import micropolisj.engine.*;
import static micropolisj.gui.MainWindow.EXTENSION;

/**
 * Caixa de diálogo modal ({@link JDialog}) exibida na inicialização do jogo ou ao escolher
 * "Nova Cidade", permitindo gerar terrenos aleatórios, escolher o nível de dificuldade ou
 * carregar um arquivo de cidade salvo ({@code .cty}).
 *
 * <p>Combina diversos componentes Swing:
 * <ul>
 *   <li>Um minimapa {@link OverlayMapView} embutido para pré-visualização imediata do terreno
 *       gerado por {@link MapGenerator};</li>
 *   <li>Duas pilhas ({@link #previousMaps} e {@link #nextMaps}) que implementam navegação
 *       de histórico "Mapa Anterior / Próximo Mapa" sem perder terrenos já sorteados;</li>
 *   <li>Botões de rádio ({@link JRadioButton}) para seleção exclusiva do nível de dificuldade
 *       ({@link GameLevel});</li>
 *   <li>Um {@link JFileChooser} com filtro de extensão para abrir cidades salvas em disco;</li>
 *   <li>Atalho de teclado {@code ESC} registrado no {@code RootPane} para fechar o diálogo.</li>
 * </ul>
 */
public class NewCityDialog extends JDialog
{
	/** Instância do motor {@link Micropolis} correspondente ao mapa atualmente em pré-visualização. */
	Micropolis engine;
	/** Botão "Mapa Anterior", habilitado somente quando há mapas na pilha {@link #previousMaps}. */
	JButton previousMapBtn;
	/** Pilha de histórico dos mapas já visualizados para permitir voltar atrás. */
	Stack<Micropolis> previousMaps = new Stack<Micropolis>();
	/** Pilha de mapas futuros (preenchida quando o usuário navega de volta para um mapa anterior). */
	Stack<Micropolis> nextMaps = new Stack<Micropolis>();
	/** Componente de minimapa que renderiza a prévia do terreno gerado. */
	OverlayMapView mapPane;
	/** Mapeia cada código de dificuldade ({@link GameLevel}) ao seu respectivo {@link JRadioButton}. */
	HashMap<Integer,JRadioButton> levelBtns = new HashMap<Integer,JRadioButton>();

	/** Pacote de textos localizados da interface gráfica (campo de instância para acompanhar trocas de idioma em {@link MainWindow}). */
	final ResourceBundle strings = MainWindow.strings;

	/**
	 * Constrói e posiciona a janela modal de criação/seleção de cidade.
	 *
	 * @param owner janela principal ({@link MainWindow}) proprietária deste diálogo
	 * @param showCancelOption {@code true} para exibir o botão "Cancelar" (quando já existe
	 *        uma cidade aberta); {@code false} para exibir "Sair" (na abertura inicial do jogo)
	 */
	public NewCityDialog(MainWindow owner, boolean showCancelOption)
	{
		super(owner);
		setTitle(strings.getString("welcome.caption"));
		setModal(true);

		assert owner != null;

		JPanel p1 = new JPanel(new BorderLayout());
		p1.setBorder(BorderFactory.createEmptyBorder(10,20,10,20));
		getContentPane().add(p1, BorderLayout.CENTER);

		// Gera imediatamente um primeiro terreno aleatório para pré-visualização
		engine = new Micropolis();
		new MapGenerator(engine).generateNewCity();

		mapPane = new OverlayMapView(engine);
		mapPane.setBorder(BorderFactory.createLoweredBevelBorder());
		p1.add(mapPane, BorderLayout.WEST);

		JPanel p2 = new JPanel(new BorderLayout());
		p1.add(p2, BorderLayout.CENTER);

		// Coluna vertical centralizada com os níveis de dificuldade disponíveis
		Box levelBox = new Box(BoxLayout.Y_AXIS);
		levelBox.setBorder(BorderFactory.createEmptyBorder(0,10,0,10));
		p2.add(levelBox, BorderLayout.CENTER);

		levelBox.add(Box.createVerticalGlue());
		JRadioButton radioBtn;
		for (int lev = GameLevel.MIN_LEVEL; lev <= GameLevel.MAX_LEVEL; lev++)
		{
			final int x = lev;
			radioBtn = new JRadioButton(strings.getString("menu.difficulty."+lev));
			radioBtn.addActionListener(new ActionListener() {
				public void actionPerformed(ActionEvent evt) {
					setGameLevel(x);
				}});
			levelBox.add(radioBtn);
			levelBtns.put(lev, radioBtn);
		}
		levelBox.add(Box.createVerticalGlue());
		setGameLevel(GameLevel.MIN_LEVEL);

		// Barra inferior de ações: navegação entre mapas, jogar, carregar e cancelar/sair
		JPanel buttonPane = new JPanel();
		getContentPane().add(buttonPane, BorderLayout.SOUTH);

		JButton btn;
		btn = new JButton(strings.getString("welcome.previous_map"));
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onPreviousMapClicked();
			}});
		btn.setEnabled(false);
		buttonPane.add(btn);
		previousMapBtn = btn;

		btn = new JButton(strings.getString("welcome.play_this_map"));
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onPlayClicked();
			}});
		buttonPane.add(btn);
		getRootPane().setDefaultButton(btn);

		btn = new JButton(strings.getString("welcome.next_map"));
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onNextMapClicked();
			}});
		buttonPane.add(btn);

		btn = new JButton(strings.getString("welcome.load_city"));
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onLoadCityClicked();
			}});
		buttonPane.add(btn);

		if (showCancelOption) {
			btn = new JButton(strings.getString("welcome.cancel"));
			btn.addActionListener(new ActionListener() {
				public void actionPerformed(ActionEvent evt) {
					onCancelClicked();
				}});
			buttonPane.add(btn);
		}
		else {
			btn = new JButton(strings.getString("welcome.quit"));
			btn.addActionListener(new ActionListener() {
				public void actionPerformed(ActionEvent evt) {
					onQuitClicked();
				}});
			buttonPane.add(btn);
		}

		pack();
		setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
		setLocationRelativeTo(owner);
		// Permite fechar a caixa de diálogo rapidamente pressionando a tecla ESC
		getRootPane().registerKeyboardAction(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				dispose();
			}},
			KeyStroke.getKeyStroke(KeyEvent.VK_ESCAPE, 0),
			JComponent.WHEN_IN_FOCUSED_WINDOW);
	}

	/**
	 * Restaura o mapa anteriormente visualizado a partir de {@link #previousMaps},
	 * empilhando o mapa atual em {@link #nextMaps} para que possa ser revisitado.
	 */
	private void onPreviousMapClicked()
	{
		if (previousMaps.isEmpty())
			return;

		nextMaps.push(engine);
		engine = previousMaps.pop();
		mapPane.setEngine(engine);

		previousMapBtn.setEnabled(!previousMaps.isEmpty());
	}

	/**
	 * Avança para o próximo mapa da pilha {@link #nextMaps} ou gera um novo terreno aleatório
	 * via {@link MapGenerator} caso não haja mapas avançados em espera.
	 */
	private void onNextMapClicked()
	{
		if (nextMaps.isEmpty())
		{
			Micropolis m = new Micropolis();
			new MapGenerator(m).generateNewCity();
			nextMaps.add(m);
		}

		previousMaps.push(engine);
		engine = nextMaps.pop();
		mapPane.setEngine(engine);

		previousMapBtn.setEnabled(true);
	}

	/**
	 * Abre um seletor de arquivos ({@link JFileChooser}) filtrado para arquivos {@code .cty},
	 * carrega a cidade escolhida em uma nova instância de {@link Micropolis} e inicia o jogo.
	 */
	private void onLoadCityClicked()
	{
		try
		{
			JFileChooser fc = new JFileChooser();
			FileNameExtensionFilter filter1 = new FileNameExtensionFilter(strings.getString("cty_file"), EXTENSION);
			fc.setFileFilter(filter1);

			int rv = fc.showOpenDialog(this);
			if (rv == JFileChooser.APPROVE_OPTION) {
				File file = fc.getSelectedFile();
				Micropolis newEngine = new Micropolis();
				newEngine.load(file);
				startPlaying(newEngine, file);
			}
		}
		catch (Exception e)
		{
			e.printStackTrace(System.err);
			JOptionPane.showMessageDialog(this, e, strings.getString("main.error_caption"),
				JOptionPane.ERROR_MESSAGE);
		}
	}

	/**
	 * Entrega o motor configurado à {@link MainWindow} proprietária, atualiza a referência
	 * do arquivo atual, marca o estado como limpo (sem alterações pendentes) e fecha o diálogo.
	 *
	 * @param newEngine motor pronto para simulação
	 * @param file arquivo de origem da cidade, ou {@code null} para uma cidade recém-gerada
	 */
	void startPlaying(Micropolis newEngine, File file)
	{
		MainWindow win = (MainWindow) getOwner();
		win.setEngine(newEngine);
		win.currentFile = file;
		win.makeClean();
		dispose();
	}

	/**
	 * Aplica o nível de dificuldade selecionado e o orçamento inicial correspondente ao mapa
	 * em pré-visualização, iniciando a partida.
	 */
	private void onPlayClicked()
	{
		engine.setGameLevel(getSelectedGameLevel());
		engine.setFunds(GameLevel.getStartingFunds(engine.gameLevel));
		startPlaying(engine, null);
	}

	/** Fecha o diálogo sem alterar a cidade atualmente em execução. */
	private void onCancelClicked()
	{
		dispose();
	}

	/** Encerra imediatamente a aplicação quando o usuário opta por sair na tela inicial. */
	private void onQuitClicked()
	{
		System.exit(0);
	}

	/**
	 * Retorna o código do nível de dificuldade atualmente marcado nos botões de rádio.
	 *
	 * @return nível de dificuldade selecionado (padrão: {@link GameLevel#MIN_LEVEL})
	 */
	private int getSelectedGameLevel()
	{
		for (int lev : levelBtns.keySet())
		{
			if (levelBtns.get(lev).isSelected()) {
				return lev;
			}
		}
		return GameLevel.MIN_LEVEL;
	}

	/**
	 * Garante seleção mutuamente exclusiva entre os {@link JRadioButton} de dificuldade.
	 *
	 * @param level nível de dificuldade a marcar como selecionado
	 */
	private void setGameLevel(int level)
	{
		for (int lev : levelBtns.keySet())
		{
			levelBtns.get(lev).setSelected(lev == level);
		}
	}
}

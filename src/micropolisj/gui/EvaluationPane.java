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
import java.text.*;
import java.util.*;
import javax.swing.*;

import micropolisj.engine.*;
import static micropolisj.gui.MainWindow.formatFunds;

/**
 * Painel de avaliação anual da cidade, construído sobre {@link JPanel} e inscrito como
 * observador ({@link Micropolis.Listener}) do motor de simulação.
 *
 * <p>Apresenta duas colunas lado a lado (separadas por um {@link JSeparator} vertical em um
 * {@link Box} com {@link BoxLayout#X_AXIS}), cada uma organizada com {@link GridBagLayout}:
 * <ul>
 *   <li><b>Opinião Pública</b> ({@link #makePublicOpinionPane}): taxa de aprovação/reprovação
 *       do prefeito ("Sim" / "Não") e os até 4 maiores problemas votados pelos cidadãos;</li>
 *   <li><b>Estatísticas e Pontuação</b> ({@link #makeStatisticsPane}): população total,
 *       saldo migratório anual, valor avaliado da cidade, categoria (vila, cidade, metrópole...),
 *       nível de dificuldade, pontuação atual e variação anual da pontuação.</li>
 * </ul>
 *
 * <p>Seguindo o padrão <b>Observer</b>, sempre que o motor conclui uma nova avaliação e
 * notifica {@link #evaluationChanged()}, todos os rótulos são recarregados automaticamente
 * por {@link #loadEvaluation()}.
 */
public class EvaluationPane extends JPanel
	implements Micropolis.Listener
{
	/** Referência ao motor de simulação atualmente monitorado. */
	Micropolis engine;

	/** Percentual de cidadãos que aprovam a gestão do prefeito. */
	JLabel yesLbl;
	/** Percentual de cidadãos que reprovam a gestão do prefeito. */
	JLabel noLbl;
	/** Nomes dos até 4 principais problemas apontados pelos eleitores. */
	JLabel [] voterProblemLbl;
	/** Percentuais de votos recebidos por cada um dos principais problemas. */
	JLabel [] voterCountLbl;
	/** População total da cidade. */
	JLabel popLbl;
	/** Variação populacional (saldo migratório) em relação ao ano anterior. */
	JLabel deltaLbl;
	/** Valor imobiliário/patrimonial avaliado da cidade. */
	JLabel assessLbl;
	/** Classificação do porte da cidade (ex.: Village, Town, City, Capital, Metropolis). */
	JLabel cityClassLbl;
	/** Nível de dificuldade da partida. */
	JLabel gameLevelLbl;
	/** Pontuação geral atual da cidade (0 a 1000). */
	JLabel scoreLbl;
	/** Mudança líquida na pontuação desde a última avaliação. */
	JLabel scoreDeltaLbl;

	/** Textos localizados dos rótulos e cabeçalhos da interface gráfica (campo de instância para refletir trocas de idioma em tempo de execução; textos de problemas/classes/níveis vêm de {@link MainWindow#cityStrings}). */
	final ResourceBundle gstrings = MainWindow.strings;

	/**
	 * Constrói o painel de avaliação com botão inferior de fechamento e as duas seções
	 * principais (opinião pública e estatísticas), registrando-o no motor fornecido.
	 *
	 * @param _engine instância não nula do motor {@link Micropolis}
	 */
	public EvaluationPane(Micropolis _engine)
	{
		super(new BorderLayout());

		JButton dismissBtn = new JButton(gstrings.getString("dismiss-evaluation"));
		dismissBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onDismissClicked();
			}});
		add(dismissBtn, BorderLayout.SOUTH);

		Box b1 = new Box(BoxLayout.X_AXIS);
		add(b1, BorderLayout.CENTER);

		b1.add(makePublicOpinionPane());
		b1.add(new JSeparator(SwingConstants.VERTICAL));
		b1.add(makeStatisticsPane());

		assert _engine != null;
		setEngine(_engine);
	}

	/**
	 * Troca o motor observado por este painel, atualizando o registro de
	 * {@link Micropolis.Listener} e recarregando imediatamente os números da avaliação.
	 *
	 * @param newEngine nova instância do motor (pode ser {@code null})
	 */
	public void setEngine(Micropolis newEngine)
	{
		if (engine != null) { // Remove este listener do motor anterior
			engine.removeListener(this);
		}
		engine = newEngine;
		if (engine != null) { // Registra este listener no novo motor e popula os rótulos
			engine.addListener(this);
			loadEvaluation();
		}
	}

	/** Oculta o painel quando o botão de fechar avaliação é acionado. */
	private void onDismissClicked()
	{
		setVisible(false);
	}

	/**
	 * Monta a seção esquerda do painel ("Opinião Pública") utilizando {@link GridBagLayout}.
	 *
	 * <p>Alinha cabeçalhos em largura total ({@code c1}), rótulos à direita na coluna 0
	 * ({@code c2}) e valores percentuais à esquerda na coluna 1 ({@code c3}).
	 *
	 * @return painel Swing contendo os indicadores de aprovação e problemas prioritários
	 */
	private JComponent makePublicOpinionPane()
	{
		JPanel me = new JPanel(new GridBagLayout());
		GridBagConstraints c1 = new GridBagConstraints();
		GridBagConstraints c2 = new GridBagConstraints();
		GridBagConstraints c3 = new GridBagConstraints();

		// c1 é usado para os cabeçalhos que ocupam as duas colunas (gridwidth = 2)
		c1.gridx = c1.gridy = 0;
		c1.gridwidth = 2;
		c1.gridheight = 1;
		c1.weightx = 1.0;
		c1.fill = GridBagConstraints.NONE;
		c1.anchor = GridBagConstraints.NORTH;

		JLabel headerLbl = new JLabel(gstrings.getString("public-opinion"));
		Font curFont = headerLbl.getFont();
		headerLbl.setFont(
			curFont.deriveFont(curFont.getStyle() | Font.BOLD, (float)(curFont.getSize() * 1.2))
			);
		me.add(headerLbl, c1);

		c1.gridy = 1;
		c1.insets = new Insets(3, 0, 3, 0);
		me.add(new JLabel(gstrings.getString("public-opinion-1")), c1);

		c1.gridy = 4;
		me.add(new JLabel(gstrings.getString("public-opinion-2")), c1);

		// Coluna 0: rótulos ("Sim", "Não" e nomes dos problemas) alinhados à direita
		c2.gridx = 0;
		c2.gridy = 2;
		c2.gridwidth = c2.gridheight = 1;
		c2.weightx = 1.0;
		c2.anchor = GridBagConstraints.EAST;
		c2.insets = new Insets(0, 0, 0, 4);

		me.add(new JLabel(gstrings.getString("public-opinion-yes")), c2);

		c2.gridy = 3;
		me.add(new JLabel(gstrings.getString("public-opinion-no")), c2);

		// Coluna 1: valores percentuais alinhados à esquerda
		c3.gridx = 1;
		c3.gridwidth = c3.gridheight = 1;
		c3.weightx = 1.0;
		c3.anchor = GridBagConstraints.WEST;
		c3.insets = new Insets(0, 4, 0, 0);

		c3.gridy = 2;
		yesLbl = new JLabel();
		me.add(yesLbl, c3);

		c3.gridy = 3;
		noLbl = new JLabel();
		me.add(noLbl, c3);

		c2.gridy = c3.gridy = 5;

		// Pré-aloca 4 pares de rótulos para exibir até os 4 problemas mais votados
		final int NUM_PROBS = 4;
		voterProblemLbl = new JLabel[NUM_PROBS];
		voterCountLbl = new JLabel[NUM_PROBS];
		for (int i = 0; i < NUM_PROBS; i++) {
			voterProblemLbl[i] = new JLabel();
			me.add(voterProblemLbl[i], c2);

			voterCountLbl[i] = new JLabel();
			me.add(voterCountLbl[i], c3);

			c2.gridy = ++c3.gridy;
		}

		// Adiciona um componente espaçador com weighty = 1.0 para empurrar todo o conteúdo ao topo
		c1.gridy = 999;
		c1.weighty = 1.0;
		me.add(new JLabel(), c1);

		return me;
	}

	/**
	 * Monta a seção direita do painel ("Estatísticas" e "Pontuação da Cidade") em {@link GridBagLayout}.
	 *
	 * @return painel Swing com dados demográficos, financeiros e de pontuação
	 */
	private JComponent makeStatisticsPane()
	{
		JPanel me = new JPanel(new GridBagLayout());
		GridBagConstraints c1 = new GridBagConstraints();
		GridBagConstraints c2 = new GridBagConstraints();
		GridBagConstraints c3 = new GridBagConstraints();

		// Cabeçalho principal da seção de estatísticas
		c1.gridx = c1.gridy = 0;
		c1.gridwidth = 2;
		c1.gridheight = 1;
		c1.weightx = 1.0;
		c1.fill = GridBagConstraints.NONE;
		c1.anchor = GridBagConstraints.NORTH;
		c1.insets = new Insets(0,0,3,0);

		JLabel headerLbl = new JLabel(gstrings.getString("statistics-head"));
		Font curFont = headerLbl.getFont();
		headerLbl.setFont(
			curFont.deriveFont(curFont.getStyle() | Font.BOLD, (float)(curFont.getSize() * 1.2))
			);
		me.add(headerLbl, c1);

		// Subcabeçalho da pontuação geral, posicionado abaixo dos dados estatísticos (linha 20)
		c1.gridy = 20;
		c1.insets = new Insets(9, 0, 3, 0);
		c1.fill = GridBagConstraints.VERTICAL;
		JLabel header2Lbl = new JLabel(gstrings.getString("city-score-head"));
		me.add(header2Lbl, c1);

		c2.gridx = 0;
		c2.gridwidth = c2.gridheight = 1;
		c2.weightx = 0.5;
		c2.anchor = GridBagConstraints.EAST;
		c2.insets = new Insets(0, 0, 0, 4);

		c3.gridx = 1;
		c3.gridwidth = c3.gridheight = 1;
		c3.weightx = 0.5;
		c3.anchor = GridBagConstraints.WEST;
		c3.insets = new Insets(0, 4, 0, 0);

		c2.gridy = c3.gridy = 1;
		me.add(new JLabel(gstrings.getString("stats-population")), c2);
		popLbl = new JLabel();
		me.add(popLbl, c3);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("stats-net-migration")), c2);
		deltaLbl = new JLabel();
		me.add(deltaLbl, c3);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("stats-last-year")), c2);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("stats-assessed-value")), c2);
		assessLbl = new JLabel();
		me.add(assessLbl, c3);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("stats-category")), c2);
		cityClassLbl = new JLabel();
		me.add(cityClassLbl, c3);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("stats-game-level")), c2);
		gameLevelLbl = new JLabel();
		me.add(gameLevelLbl, c3);

		c2.gridy = c3.gridy = 21;
		me.add(new JLabel(gstrings.getString("city-score-current")), c2);
		scoreLbl = new JLabel();
		me.add(scoreLbl, c3);

		c2.gridy = ++c3.gridy;
		me.add(new JLabel(gstrings.getString("city-score-change")), c2);
		scoreDeltaLbl = new JLabel();
		me.add(scoreDeltaLbl, c3);

		// Adiciona um componente espaçador com weighty = 1.0 para manter os campos alinhados ao topo
		c1.gridy = 999;
		c1.weighty = 1.0;
		c1.insets = new Insets(0,0,0,0);
		me.add(new JLabel(), c1);

		return me;
	}

	// Eventos de Micropolis.Listener que não afetam o painel de avaliação
	public void cityMessage(MicropolisMessage message, CityLocation loc) {}
	public void citySound(Sound sound, CityLocation loc) {}
	public void censusChanged() {}
	public void demandChanged() {}
	public void fundsChanged() {}
	public void optionsChanged() {}

	// Implementação de Micropolis.Listener: atualiza todos os campos quando há nova avaliação anual
	public void evaluationChanged()
	{
		loadEvaluation();
	}

	/**
	 * Lê os dados consolidados de {@link Micropolis#evaluation}, formata porcentagens,
	 * números inteiros e valores monetários segundo o locale atual e atualiza os rótulos Swing.
	 * Problemas com zero votos são ocultados dinamicamente.
	 */
	private void loadEvaluation()
	{
		NumberFormat pctFmt = NumberFormat.getPercentInstance();
		yesLbl.setText(pctFmt.format(0.01 * engine.evaluation.cityYes));
		noLbl.setText(pctFmt.format(0.01 * engine.evaluation.cityNo));

		// Preenche os problemas mais votados em ordem decrescente, ocultando linhas vazias
		for (int i = 0; i < voterProblemLbl.length; i++) {
			CityProblem p = i < engine.evaluation.problemOrder.length ? engine.evaluation.problemOrder[i] : null;
			int numVotes = p != null ? engine.evaluation.problemVotes.get(p) : 0;

			if (numVotes != 0) {
				voterProblemLbl[i].setText(MainWindow.cityStrings.getString("problem."+p.name()));
				voterCountLbl[i].setText(pctFmt.format(0.01 * numVotes));
				voterProblemLbl[i].setVisible(true);
				voterCountLbl[i].setVisible(true);
			} else {
				voterProblemLbl[i].setVisible(false);
				voterCountLbl[i].setVisible(false);
			}
		}

		NumberFormat nf = NumberFormat.getInstance();
		popLbl.setText(nf.format(engine.evaluation.cityPop));
		deltaLbl.setText(nf.format(engine.evaluation.deltaCityPop));
		assessLbl.setText(formatFunds(engine.evaluation.cityAssValue));
		cityClassLbl.setText(getCityClassName(engine.evaluation.cityClass));
		gameLevelLbl.setText(getGameLevelName(engine.gameLevel));
		scoreLbl.setText(nf.format(engine.evaluation.cityScore));
		scoreDeltaLbl.setText(nf.format(engine.evaluation.deltaCityScore));
	}

	/**
	 * Converte o índice numérico de classificação da cidade em seu nome localizado.
	 *
	 * @param cityClass código da classe da cidade
	 * @return nome localizado (ex.: Vila, Cidade, Metrópole)
	 */
	static String getCityClassName(int cityClass)
	{
		return MainWindow.cityStrings.getString("class."+cityClass);
	}

	/**
	 * Converte o código de nível de dificuldade em seu nome localizado.
	 *
	 * @param gameLevel nível de dificuldade do motor
	 * @return descrição localizada do nível
	 */
	static String getGameLevelName(int gameLevel)
	{
		return MainWindow.cityStrings.getString("level."+gameLevel);
	}
}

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
import java.awt.geom.Path2D;
import java.text.*;
import java.util.*;
import javax.swing.*;

import micropolisj.engine.*;
import static micropolisj.gui.ColorParser.parseColor;

/**
 * Painel de gráficos históricos da cidade ({@link JPanel}), inscrito como observador
 * ({@link Micropolis.Listener}) do motor de simulação.
 *
 * <p>Permite acompanhar a evolução temporal de até seis séries históricas simultaneamente
 * (população residencial, comercial e industrial, caixa/dinheiro, criminalidade e poluição)
 * em duas janelas de tempo distintas:
 * <ul>
 *   <li><b>10 anos</b> (índices {@code 0..119} de {@code engine.history}): 120 amostras mensais
 *       (1 amostra por {@code CENSUSRATE}), com marcações verticais a cada ano;</li>
 *   <li><b>120 anos</b> (índices {@code 120..239} de {@code engine.history}): 120 amostras anuais
 *       (1 amostra a cada 12 meses), com marcações verticais a cada década.</li>
 * </ul>
 *
 * <p>Pelo padrão <b>Observer</b>, sempre que o censo é atualizado ({@link #censusChanged()}),
 * a área de desenho ({@link GraphArea}) é repintada usando {@link Graphics2D} com antialiasing,
 * curvas vetoriais {@link Path2D.Double} e ordenação vertical de legendas para evitar sobreposição.
 */
public class GraphsPane extends JPanel
	implements Micropolis.Listener
{
	/** Motor de simulação que fornece os vetores de histórico em {@code engine.history}. */
	Micropolis engine;

	/** Botão de alternância para exibir a janela histórica de 10 anos (resolução mensal). */
	JToggleButton tenYearsBtn;
	/** Botão de alternância para exibir a janela histórica de 120 anos (resolução anual). */
	JToggleButton onetwentyYearsBtn;
	/** Subcomponente {@link JComponent} responsável pela renderização vetorial dos gráficos. */
	GraphArea graphArea;

	/**
	 * Períodos históricos suportados pelo painel de gráficos.
	 */
	static enum TimePeriod
	{
		/** Últimos 10 anos de simulação (120 pontos mensais). */
		TEN_YEARS,
		/** Últimos 120 anos de simulação (120 pontos anuais). */
		ONETWENTY_YEARS;
	}

	/**
	 * Séries estatísticas disponíveis para exibição simultânea no gráfico.
	 */
	static enum GraphData
	{
		/** População de zonas residenciais. */
		RESPOP,
		/** População de zonas comerciais. */
		COMPOP,
		/** População de zonas industriais. */
		INDPOP,
		/** Evolução do fluxo de caixa / fundos da cidade. */
		MONEY,
		/** Índice histórico de criminalidade. */
		CRIME,
		/** Índice histórico de poluição. */
		POLLUTION;
	}
	/** Mapa que associa cada série {@link GraphData} ao seu botão de liga/desliga na barra lateral. */
	EnumMap<GraphData,JToggleButton> dataBtns = new EnumMap<GraphData,JToggleButton>(GraphData.class);

	/** Recursos internacionalizados com rótulos, ícones e cores das séries (campo de instância para refletir trocas de idioma em tempo de execução). */
	final ResourceBundle strings = MainWindow.strings;
	/** Margem interna esquerda da área do gráfico, em pixels. */
	static final int LEFT_MARGIN = 4;
	/** Margem interna direita da área do gráfico, em pixels. */
	static final int RIGHT_MARGIN = 4;
	/** Margem interna superior da área do gráfico, em pixels. */
	static final int TOP_MARGIN = 2;
	/** Margem interna inferior da área do gráfico, em pixels. */
	static final int BOTTOM_MARGIN = 2;
	/** Espaçamento horizontal entre a borda direita do gráfico e a coluna de legendas. */
	static final int LEGEND_PADDING = 6;

	/**
	 * Constrói o painel de gráficos com barra de botões de período e séries à esquerda,
	 * área de plotagem ({@link GraphArea}) ao centro e botão de fechar na parte inferior.
	 *
	 * @param engine instância não nula do motor {@link Micropolis}
	 */
	public GraphsPane(Micropolis engine)
	{
		super(new BorderLayout());

		assert engine != null;
		this.engine = engine;
		engine.addListener(this);

		JButton dismissBtn = new JButton(strings.getString("dismiss_graph"));
		dismissBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onDismissClicked();
			}});
		add(dismissBtn, BorderLayout.SOUTH);

		JPanel b1 = new JPanel(new BorderLayout());
		add(b1, BorderLayout.CENTER);

		// Barra lateral esquerda com os seletores de período (10/120 anos) e as 6 séries
		JPanel toolsPane = new JPanel(new GridBagLayout());
		b1.add(toolsPane, BorderLayout.WEST);

		GridBagConstraints c = new GridBagConstraints();
		c.gridx = c.gridy = 0;
		c.gridwidth = 2;
		c.fill = GridBagConstraints.BOTH;
		c.insets = new Insets(1,1,1,1);
		tenYearsBtn = new JToggleButton(strings.getString("ten_years"));
		tenYearsBtn.setMargin(new Insets(0,0,0,0));
		tenYearsBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				setTimePeriod(TimePeriod.TEN_YEARS);
			}});
		toolsPane.add(tenYearsBtn, c);

		c.gridy++;
		onetwentyYearsBtn = new JToggleButton(strings.getString("onetwenty_years"));
		onetwentyYearsBtn.setMargin(new Insets(0,0,0,0));
		onetwentyYearsBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				setTimePeriod(TimePeriod.ONETWENTY_YEARS);
			}});
		toolsPane.add(onetwentyYearsBtn, c);

		// Grade 2x3 de botões gráficos para ativar/desativar cada série
		c.gridx = 0;
		c.gridy = 2;
		c.gridwidth = 1;
		c.anchor = GridBagConstraints.NORTH;
		c.weightx = 0.5;
		toolsPane.add(makeDataBtn(GraphData.RESPOP), c);

		c.gridy = 3;
		toolsPane.add(makeDataBtn(GraphData.COMPOP), c);

		c.gridy = 4;
		toolsPane.add(makeDataBtn(GraphData.INDPOP), c);

		c.gridx = 1;
		c.gridy = 2;
		toolsPane.add(makeDataBtn(GraphData.MONEY), c);

		c.gridy = 3;
		toolsPane.add(makeDataBtn(GraphData.CRIME), c);

		c.gridy = 4;
		toolsPane.add(makeDataBtn(GraphData.POLLUTION), c);

		graphArea = new GraphArea();
		b1.add(graphArea, BorderLayout.CENTER);

		// Configuração inicial padrão: janela de 10 anos com Dinheiro e Poluição selecionados
		setTimePeriod(TimePeriod.TEN_YEARS);
		dataBtns.get(GraphData.MONEY).setSelected(true);
		dataBtns.get(GraphData.POLLUTION).setSelected(true);
	}

	/**
	 * Substitui o motor observado por este painel, atualizando o registro de
	 * {@link Micropolis.Listener} e redesenhando a área de gráficos.
	 *
	 * @param newEngine nova instância do motor (pode ser {@code null})
	 */
	public void setEngine(Micropolis newEngine)
	{
		if (engine != null) {  // Desregistra do motor anterior
			engine.removeListener(this);
		}
		engine = newEngine;
		if (engine != null) {  // Registra no novo motor e solicita repintura dos dados históricos
			engine.addListener(this);
			graphArea.repaint();
		}
	}

	/** Oculta o painel de gráficos ao clicar no botão de dispensar. */
	private void onDismissClicked()
	{
		setVisible(false);
	}

	// Eventos de Micropolis.Listener irrelevantes para os gráficos históricos
	public void cityMessage(MicropolisMessage message, CityLocation loc) {}
	public void citySound(Sound sound, CityLocation loc) {}
	public void demandChanged() {}
	public void evaluationChanged() {}
	public void fundsChanged() {}
	public void optionsChanged() {}

	// Implementação de Micropolis.Listener: redesenha o gráfico a cada novo censo gravado
	public void censusChanged()
	{
		graphArea.repaint();
	}

	/**
	 * Cria um {@link JToggleButton} sem borda com ícones personalizados para os estados
	 * normal e selecionado de uma série estatística.
	 *
	 * @param graph série associada ao botão
	 * @return botão configurado e registrado em {@link #dataBtns}
	 */
	private JToggleButton makeDataBtn(GraphData graph)
	{
		String icon1name = strings.getString("graph_button."+graph.name());
		String icon2name = strings.getString("graph_button."+graph.name()+".selected");

		ImageIcon icon1 = new ImageIcon(getClass().getResource("/"+icon1name));
		ImageIcon icon2 = new ImageIcon(getClass().getResource("/"+icon2name));

		JToggleButton btn = new JToggleButton();
		btn.setIcon(icon1);
		btn.setSelectedIcon(icon2);
		btn.setBorder(null);
		btn.setBorderPainted(false);
		btn.setFocusPainted(false);
		btn.setContentAreaFilled(false);
		btn.setMargin(new Insets(0,0,0,0));

		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				graphArea.repaint();
			}});

		dataBtns.put(graph, btn);
		return btn;
	}

	/**
	 * Percorre todas as 240 amostras de todas as séries para descobrir o valor máximo global,
	 * usado na normalização vertical (eixo Y) do gráfico.
	 *
	 * @return maior valor encontrado no histórico completo
	 */
	int getHistoryMax()
	{
		int max = 0;
		for (GraphData g : GraphData.values()) {
			for (int pos = 0; pos < 240; pos++) {
				max = Math.max(max, getHistoryValue(g, pos));
			}
		}
		return max;
	}

	/**
	 * Lê o valor de uma série específica na posição {@code pos} do histórico.
	 * As posições {@code 0..119} guardam o histórico de 10 anos (0 = mais recente) e
	 * {@code 120..239} guardam o histórico de 120 anos (120 = mais recente).
	 *
	 * @param graph série desejada
	 * @param pos índice entre 0 e 239 no vetor de histórico do motor
	 * @return valor registrado naquela amostra
	 */
	int getHistoryValue(GraphData graph, int pos)
	{
		assert pos >= 0 && pos < 240;
		switch(graph) {
		case RESPOP: return engine.history.res[pos];
		case COMPOP: return engine.history.com[pos];
		case INDPOP: return engine.history.ind[pos];
		case MONEY: return engine.history.money[pos];
		case CRIME: return engine.history.crime[pos];
		case POLLUTION: return engine.history.pollution[pos];
		default: throw new Error("unexpected");
		}
	}

	/**
	 * Alterna entre a visualização de 10 anos e a de 120 anos, garantindo seleção exclusiva
	 * dos dois botões e disparando a repintura da área de gráfico.
	 *
	 * @param period período histórico selecionado
	 */
	void setTimePeriod(TimePeriod period)
	{
		tenYearsBtn.setSelected(period == TimePeriod.TEN_YEARS);
		onetwentyYearsBtn.setSelected(period == TimePeriod.ONETWENTY_YEARS);
		graphArea.repaint();
	}

	/**
	 * Componente Swing customizado ({@link JComponent}) que desenha a grade temporal,
	 * as curvas históricas via {@link Graphics2D} / {@link Path2D.Double} e as legendas
	 * coloridas alinhadas à direita do gráfico.
	 */
	class GraphArea extends JComponent
	{
		/** Cria a área de plotagem com borda chanfrada rebaixada. */
		GraphArea()
		{
			setBorder(BorderFactory.createLoweredBevelBorder());
		}

		/**
		 * Renderiza o gráfico histórico completo:
		 * <ol>
		 *   <li>Ativa antialiasing em {@link Graphics2D} e limpa o fundo na região de recorte;</li>
		 *   <li>Calcula os limites úteis reservando espaço superior para os anos (em duas linhas
		 *       alternadas para evitar colisão) e espaço à direita para a maior legenda;</li>
		 *   <li>Desenha linhas verticais de referência a cada ano (modo 10 anos) ou a cada década
		 *       (modo 120 anos), convertendo {@code cityTime} em ano calendário a partir de 1900;</li>
		 *   <li>Constrói um {@link Path2D.Double} da esquerda (amostra mais antiga, índice {@code H})
		 *       para a direita (amostra mais recente, índice {@code H-119}) escalado por
		 *       {@code max(256.0, getHistoryMax())};</li>
		 *   <li>Ordena as séries selecionadas pelo ponto Y final (de baixo para cima) e posiciona
		 *       os rótulos com deslocamento mínimo para impedir sobreposição de texto.</li>
		 * </ol>
		 *
		 * @param gr1 contexto gráfico fornecido pelo Swing
		 */
		@Override
		public void paintComponent(Graphics gr1)
		{
			Graphics2D gr = (Graphics2D)gr1;
			FontMetrics fm = gr.getFontMetrics();

			gr.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
			gr.setColor(Color.WHITE);
			gr.fill(gr.getClipBounds());

			// Determina a largura em pixels da maior legenda para reservar a margem direita
			int maxLabelWidth = 0;
			for (GraphData gd : GraphData.values())
			{
				String labelStr = strings.getString("graph_label."+gd.name());
				int adv = fm.stringWidth(labelStr);
				if (adv > maxLabelWidth) {
					maxLabelWidth = adv;
				}
			}

		int leftEdge = getInsets().left + LEFT_MARGIN;
		int topEdge = getInsets().top + TOP_MARGIN + fm.getHeight()*2;
		int bottomEdge = getHeight() - getInsets().bottom - getInsets().top - BOTTOM_MARGIN;
		int rightEdge = getWidth() - getInsets().right - getInsets().left - RIGHT_MARGIN - maxLabelWidth - LEGEND_PADDING;

			// Desenha as bordas horizontais superior e inferior da área de plotagem
			gr.setColor(Color.BLACK);
			gr.drawLine(leftEdge,topEdge,rightEdge,topEdge);
			gr.drawLine(leftEdge,bottomEdge,rightEdge,bottomEdge);

			// Desenha as linhas verticais de grade e os rótulos de ano (alternados em 2 linhas)
			boolean isOneTwenty = onetwentyYearsBtn.isSelected();
			int unitPeriod = isOneTwenty ? 12*Micropolis.CENSUSRATE : Micropolis.CENSUSRATE;
			int hashPeriod = isOneTwenty ? 10*unitPeriod : 12*unitPeriod;
			int startTime = ((engine.history.cityTime / unitPeriod) - 119) * unitPeriod;

			double x_interval = (rightEdge - leftEdge) / 120.0;
			for (int i = 0; i < 120; i++) {
				int t = startTime + i * unitPeriod;  // t pode ser negativo antes do ano inicial (1900)
				if (t % hashPeriod == 0) {
					// Converte o tempo interno de simulação em ano calendário (base 1900)
					int year = 1900+(t/(12*Micropolis.CENSUSRATE));
					int numHashes = t/hashPeriod;
					int x = (int)Math.round(leftEdge+i*x_interval);
					int y = getInsets().top + TOP_MARGIN +
						(numHashes % 2 == 0 ? fm.getHeight() : 0) +
						fm.getAscent();
					gr.drawString(Integer.toString(year), x, y);
					gr.drawLine(x,topEdge,x,bottomEdge);
				}
			}

			// Constrói as polilinhas (Path2D) das séries ativas: H = 239 (120 anos) ou 119 (10 anos)
			int H = isOneTwenty ? 239 : 119;
			final HashMap<GraphData, Path2D.Double> paths = new HashMap<GraphData,Path2D.Double>();
			double scale = Math.max(256.0, getHistoryMax());
			for (GraphData gd : GraphData.values())
			{
				if (dataBtns.get(gd).isSelected()) {

					Path2D.Double path = new Path2D.Double();
					for (int i = 0; i < 120; i++) {
						double xp = leftEdge + i * x_interval;
						double yp = bottomEdge - getHistoryValue(gd,H-i) * (bottomEdge-topEdge) / scale;
						if (i == 0) {
							path.moveTo(xp, yp);
						} else {
							path.lineTo(xp, yp);
						}
					}
					paths.put(gd, path);
				}
			}

			// Ordena as curvas pela coordenada Y final (de baixo para cima) para empilhar legendas sem sobreposição
			GraphData [] myGraphs = paths.keySet().toArray(new GraphData[0]);
			Arrays.sort(myGraphs, new Comparator<GraphData>() {
				public int compare(GraphData a, GraphData b) {
					double y0 = paths.get(a).getCurrentPoint().getY();
					double y1 = paths.get(b).getCurrentPoint().getY();
					return -Double.compare(y0,y1);
				}});

			// Traça cada curva com espessura de 2px e desenha sua legenda com contorno colorido + texto preto
			int lbottom = bottomEdge;
			for (GraphData gd : myGraphs)
			{
				String labelStr = strings.getString("graph_label."+gd.name());
				String colStr = strings.getString("graph_color."+gd.name());
				Color col = parseColor(colStr);
				Path2D.Double path = paths.get(gd);

				gr.setColor(col);
				gr.setStroke(new BasicStroke(2));
				gr.draw(path);

				int x = rightEdge + LEGEND_PADDING;
				int y = (int)Math.round(path.getCurrentPoint().getY()+fm.getAscent()/2);
				y = Math.min(lbottom, y);
				lbottom = y - fm.getAscent();

				// Efeito sutil de sombra colorida atrás do texto preto para associar a legenda à cor da linha
				gr.setColor(col);
				gr.drawString(labelStr, x-1, y);
				gr.drawString(labelStr, x, y-1);

				gr.setColor(Color.BLACK);
				gr.drawString(labelStr, x, y);
			}
		}
	}
}

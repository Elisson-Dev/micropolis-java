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
import java.util.*;
import javax.swing.*;

import micropolisj.engine.*;
import static micropolisj.gui.ColorParser.parseColor;

/**
 * Painel retrátil de notificações e inspeção de zonas, baseado em {@link JPanel} com {@link BorderLayout}.
 *
 * <p>É exibido na parte inferior da janela principal em duas situações:
 * <ul>
 *   <li><b>Mensagens importantes da cidade</b> ({@link #showMessage}): alertas críticos ou marcos
 *       com título colorido, descrição detalhada em HTML e um recorte ao vivo do local do evento.</li>
 *   <li><b>Ferramenta de consulta / inspeção</b> ({@link #showZoneStatus}): exibe uma tabela
 *       em {@link GridBagLayout} com tipo de zona, densidade populacional, valor do terreno,
 *       criminalidade, poluição e taxa de crescimento do tile clicado.</li>
 * </ul>
 *
 * <p>Para mostrar a miniatura interativa do local sem duplicar lógica de desenho, incorpora um
 * {@link MicropolisDrawingArea} dentro de um {@link JViewport} de tamanho fixo (160x160 pixels),
 * centralizando a câmera do viewport nas coordenadas do evento via {@link #setPicture}.
 */
public class NotificationPane extends JPanel
{
	/** Barra de cabeçalho colorida com o título da notificação ou consulta. */
	JLabel headerLbl;
	/** Janela de recorte Swing que exibe apenas uma região de 160x160 pixels do mapa. */
	JViewport mapViewport;
	/** Instância de {@link MicropolisDrawingArea} usada como visualização ao vivo dentro do viewport. */
	MicropolisDrawingArea mapView;
	/** Contêiner central que combina a miniatura do mapa (à esquerda) e os detalhes (ao centro). */
	JPanel mainPane;
	/** Componente dinâmico de conteúdo textual ou tabular, trocado a cada nova notificação. */
	JComponent infoPane;

	/** Dimensão fixa da miniatura do mapa exibida ao lado da mensagem. */
	static final Dimension VIEWPORT_SIZE = new Dimension(160,160);
	/** Cor laranja de destaque usada no cabeçalho quando o painel mostra uma consulta de zona. */
	static final Color QUERY_COLOR = new Color(255,165,0);
	/** Strings gerais da interface gráfica (obtidas de {@link MainWindow#strings} por instância para refletir trocas de idioma). */
	final ResourceBundle strings = MainWindow.strings;
	/** Strings de título, cor e texto detalhado das mensagens da cidade (obtidas de {@link MainWindow#cityMessageStrings}). */
	final ResourceBundle mstrings = MainWindow.cityMessageStrings;
	/** Strings descritivas de zonas e faixas de status (densidade, valor, crime etc., obtidas de {@link MainWindow#statusStrings}). */
	final ResourceBundle s_strings = MainWindow.statusStrings;

	/**
	 * Constrói o painel de notificações inicialmente oculto, configurando cabeçalho,
	 * botão de fechar, área de conteúdo e o {@link JViewport} com a visualização do mapa.
	 *
	 * @param engine instância inicial do motor de simulação
	 */
	public NotificationPane(Micropolis engine)
	{
		super(new BorderLayout());
		setVisible(false);

		headerLbl = new JLabel();
		headerLbl.setOpaque(true);
		headerLbl.setHorizontalAlignment(SwingConstants.CENTER);
		headerLbl.setBorder(BorderFactory.createRaisedBevelBorder());
		add(headerLbl, BorderLayout.NORTH);

		JButton dismissBtn = new JButton(strings.getString("notification.dismiss"));
		dismissBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onDismissClicked();
			}});
		add(dismissBtn, BorderLayout.SOUTH);

		mainPane = new JPanel(new BorderLayout());
		add(mainPane, BorderLayout.CENTER);

		// Envolve o JViewport em uma borda composta (margem externa + linha preta)
		JPanel viewportContainer = new JPanel(new BorderLayout());
		viewportContainer.setBorder(
			BorderFactory.createCompoundBorder(
				BorderFactory.createEmptyBorder(8,4,8,4),
				BorderFactory.createLineBorder(Color.BLACK)
				));
		mainPane.add(viewportContainer, BorderLayout.WEST);

		mapViewport = new JViewport();
		mapViewport.setPreferredSize(VIEWPORT_SIZE);
		mapViewport.setMaximumSize(VIEWPORT_SIZE);
		mapViewport.setMinimumSize(VIEWPORT_SIZE);
		viewportContainer.add(mapViewport, BorderLayout.CENTER);

		// Reutiliza MicropolisDrawingArea para mostrar o mapa atualizado em tempo real
		mapView = new MicropolisDrawingArea(engine);
		mapViewport.setView(mapView);
	}

	/** Oculta o painel quando o jogador clica no botão de dispensar. */
	private void onDismissClicked()
	{
		setVisible(false);
	}

	/**
	 * Atualiza o motor associado à miniatura do mapa e centraliza o {@link JViewport}
	 * exatamente sobre o tile ({@code xpos}, {@code ypos}) informado.
	 *
	 * @param engine motor de simulação atual
	 * @param xpos coordenada X do tile de interesse no mapa
	 * @param ypos coordenada Y do tile de interesse no mapa
	 */
	void setPicture(Micropolis engine, int xpos, int ypos)
	{
		Dimension sz = VIEWPORT_SIZE;

		mapView.setEngine(engine);
		Rectangle r = mapView.getTileBounds(xpos,ypos);

		// Calcula o canto superior esquerdo do viewport para que o centro do tile fique no centro do quadro
		mapViewport.setViewPosition(new Point(
			r.x + r.width/2 - sz.width/2,
			r.y + r.height/2 - sz.height/2
			));
	}

	/**
	 * Exibe uma notificação narrativa da cidade acompanhada da imagem da região afetada.
	 *
	 * @param engine motor de simulação
	 * @param msg mensagem a exibir (define título, cor do cabeçalho e texto detalhado)
	 * @param xpos coordenada X do evento no mapa
	 * @param ypos coordenada Y do evento no mapa
	 */
	public void showMessage(Micropolis engine, MicropolisMessage msg, int xpos, int ypos)
	{
		setPicture(engine, xpos, ypos);

		// Remove o conteúdo anterior antes de inserir o novo rótulo de descrição
		if (infoPane != null) {
			mainPane.remove(infoPane);
			infoPane = null;
		}

		headerLbl.setText(mstrings.getString(msg.name()+".title"));
		headerLbl.setBackground(parseColor(mstrings.getString(msg.name()+".color")));

		// O uso de HTML em JLabel habilita quebra automática de linha; preferredSize (1,1) evita expandir o painel
		JLabel myLabel = new JLabel("<html><p>"+
			mstrings.getString(msg.name()+".detail") + "</p></html>");
		myLabel.setPreferredSize(new Dimension(1,1));

		infoPane = myLabel;
		mainPane.add(myLabel, BorderLayout.CENTER);

		setVisible(true);
	}

	/**
	 * Exibe o relatório detalhado de inspeção (ferramenta de consulta) de um tile específico,
	 * montando uma grade de pares atributo/valor com {@link GridBagLayout}.
	 *
	 * @param engine motor de simulação
	 * @param xpos coordenada X do tile inspecionado
	 * @param ypos coordenada Y do tile inspecionado
	 * @param zone estrutura {@link ZoneStatus} retornada pelo motor com os indicadores locais
	 */
	public void showZoneStatus(Micropolis engine, int xpos, int ypos, ZoneStatus zone)
	{
		headerLbl.setText(strings.getString("notification.query_hdr"));
		headerLbl.setBackground(QUERY_COLOR);

		// Traduz os códigos numéricos de ZoneStatus em descrições legíveis pelo jogador
		String buildingStr = zone.building != -1 ? s_strings.getString("zone."+zone.building) : "";
		String popDensityStr = s_strings.getString("status."+zone.popDensity);
		String landValueStr = s_strings.getString("status."+zone.landValue);
		String crimeLevelStr = s_strings.getString("status."+zone.crimeLevel);
		String pollutionStr = s_strings.getString("status."+zone.pollution);
		String growthRateStr = s_strings.getString("status."+zone.growthRate);

		setPicture(engine, xpos, ypos);

		// Substitui qualquer conteúdo prévio (mensagem ou consulta anterior)
		if (infoPane != null) {
			mainPane.remove(infoPane);
			infoPane = null;
		}

		JPanel p = new JPanel(new GridBagLayout());
		mainPane.add(p, BorderLayout.CENTER);
		infoPane = p;

		GridBagConstraints c1 = new GridBagConstraints();
		GridBagConstraints c2 = new GridBagConstraints();

		// Coluna 0: rótulos dos campos; Coluna 1: valores correspondentes
		c1.gridx = 0;
		c2.gridx = 1;
		c1.gridy = c2.gridy = 0;
		c1.anchor = GridBagConstraints.WEST;
		c2.anchor = GridBagConstraints.WEST;
		c1.insets = new Insets(0,0,0,8);
		c2.weightx = 1.0;

		p.add(new JLabel(strings.getString("notification.zone_lbl")), c1);
		p.add(new JLabel(buildingStr), c2);

		c1.gridy = ++c2.gridy;
		p.add(new JLabel(strings.getString("notification.density_lbl")), c1);
		p.add(new JLabel(popDensityStr), c2);

		c1.gridy = ++c2.gridy;
		p.add(new JLabel(strings.getString("notification.value_lbl")), c1);
		p.add(new JLabel(landValueStr), c2);

		c1.gridy = ++c2.gridy;
		p.add(new JLabel(strings.getString("notification.crime_lbl")), c1);
		p.add(new JLabel(crimeLevelStr), c2);

		c1.gridy = ++c2.gridy;
		p.add(new JLabel(strings.getString("notification.pollution_lbl")), c1);
		p.add(new JLabel(pollutionStr), c2);

		c1.gridy = ++c2.gridy;
		p.add(new JLabel(strings.getString("notification.growth_lbl")), c1);
		p.add(new JLabel(growthRateStr), c2);

		// Componente expansível ("cola" vertical) para empurrar todas as linhas para o topo
		c1.gridy++;
		c1.gridwidth = 2;
		c1.weighty = 1.0;
		p.add(new JLabel(), c1);

		setVisible(true);
	}
}

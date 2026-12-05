// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.*;
import java.awt.image.*;
import java.net.URL;
import javax.swing.*;

import micropolisj.engine.*;

/**
 * Componente Swing customizado ({@link JComponent}) que exibe o clássico indicador RCI
 * (demanda Residencial, Comercial e Industrial) da cidade.
 *
 * <p>Implementa o padrão <b>Observer</b> por meio da interface {@link Micropolis.Listener}:
 * sempre que o motor de simulação recalcula as válvulas de demanda e dispara
 * {@link #demandChanged()}, este componente solicita uma repintura ({@code repaint()}).
 *
 * <p>Em {@link #paintComponent(Graphics)}, desenha a moldura de fundo ({@code /demandg.png})
 * e sobrepõe três barras verticais coloridas com {@link Graphics2D}:
 * <ul>
 *   <li>Verde: demanda residencial (R)</li>
 *   <li>Azul: demanda comercial (C)</li>
 *   <li>Amarela: demanda industrial (I)</li>
 * </ul>
 * Barras que crescem para cima indicam demanda positiva (crescimento); barras para baixo
 * indicam excesso de oferta / demanda negativa.
 */
public class DemandIndicator extends JComponent
	implements Micropolis.Listener
{
	/** Referência ao motor de simulação atualmente observado. */
	Micropolis engine;

	/** Construtor padrão; o motor é vinculado posteriormente via {@link #setEngine(Micropolis)}. */
	public DemandIndicator()
	{
	}

	/**
	 * Associa este indicador a um novo motor {@link Micropolis}, atualizando sua inscrição
	 * como observador ({@link Micropolis.Listener}) e agendando uma repintura.
	 *
	 * @param newEngine nova instância do motor (pode ser {@code null} para desvincular)
	 */
	public void setEngine(Micropolis newEngine)
	{
		if (engine != null) { // Remove a inscrição do motor anterior para evitar vazamento de listener
			engine.removeListener(this);
		}

		engine = newEngine;

		if (engine != null) { // Registra-se no novo motor para receber notificações de mudança de demanda
			engine.addListener(this);
		}
		repaint();
	}

	/** Imagem de fundo estática do medidor RCI compartilhada por todas as instâncias. */
	static final BufferedImage backgroundImage = loadImage("/demandg.png");

	/**
	 * Carrega um recurso gráfico do classpath e o copia para uma {@link BufferedImage}
	 * de tipo {@code TYPE_INT_RGB}, garantindo disponibilidade imediata para pintura.
	 *
	 * @param resourceName caminho do recurso de imagem
	 * @return imagem carregada em buffer
	 */
	static BufferedImage loadImage(String resourceName)
	{
		URL iconUrl = MicropolisDrawingArea.class.getResource(resourceName);
		Image refImage = new ImageIcon(iconUrl).getImage();

		BufferedImage bi = new BufferedImage(refImage.getWidth(null), refImage.getHeight(null),
					BufferedImage.TYPE_INT_RGB);
		Graphics2D gr = bi.createGraphics();
		gr.drawImage(refImage, 0, 0, null);

		return bi;
	}

	/** Dimensão fixa do componente, idêntica às dimensões da imagem de fundo. */
	static final Dimension MY_SIZE = new Dimension(
				backgroundImage.getWidth(),
				backgroundImage.getHeight()
				);

	@Override
	public Dimension getMinimumSize()
	{
		return MY_SIZE;
	}

	@Override
	public Dimension getPreferredSize()
	{
		return MY_SIZE;
	}

	@Override
	public Dimension getMaximumSize()
	{
		return MY_SIZE;
	}

	/** Coordenada Y da linha de base superior (ponto de partida das barras de demanda positiva). */
	static final int UPPER_EDGE = 19;
	/** Coordenada Y da linha de base inferior (ponto de partida das barras de demanda negativa). */
	static final int LOWER_EDGE = 28;
	/** Comprimento máximo em pixels que a barra residencial pode atingir em cada direção. */
	static final int MAX_LENGTH = 16;
	/** Coordenada X inicial da barra residencial (R). */
	static final int RES_LEFT = 8;
	/** Coordenada X inicial da barra comercial (C). */
	static final int COM_LEFT = 17;
	/** Coordenada X inicial da barra industrial (I). */
	static final int IND_LEFT = 26;
	/** Largura fixa em pixels de cada uma das três barras RCI. */
	static final int BAR_WIDTH = 6;

	/**
	 * Renderiza o medidor RCI usando {@link Graphics2D}.
	 *
	 * <p>Converte os valores das válvulas do motor ({@code resValve}, {@code comValve} e
	 * {@code indValve}) em alturas de retângulos proporcionais (dividindo por 100).
	 * No sistema de coordenadas do Swing, o eixo Y cresce para baixo; por isso, valores
	 * positivos de demanda subtraem de {@link #UPPER_EDGE} (desenhando para cima) e valores
	 * negativos somam a {@link #LOWER_EDGE} (desenhando para baixo).
	 *
	 * @param gr1 contexto gráfico fornecido pelo Swing
	 */
	public void paintComponent(Graphics gr1)
	{
		Graphics2D gr = (Graphics2D) gr1;
		gr.drawImage(backgroundImage, 0, 0, null);

		if (engine == null)
			return;

		// Calcula os extremos verticais da barra residencial (com saturação em MAX_LENGTH)
		int resValve = engine.getResValve();
		int ry0 = resValve <= 0 ? LOWER_EDGE : UPPER_EDGE;
		int ry1 = ry0 - resValve/100;

		if (ry1 - ry0 > MAX_LENGTH) { ry1 = ry0 + MAX_LENGTH; }
		if (ry1 - ry0 < -MAX_LENGTH) { ry1 = ry0 - MAX_LENGTH; }

		// Calcula os extremos verticais da barra comercial
		int comValve = engine.getComValve();
		int cy0 = comValve <= 0 ? LOWER_EDGE : UPPER_EDGE;
		int cy1 = cy0 - comValve/100;

		// Calcula os extremos verticais da barra industrial
		int indValve = engine.getIndValve();
		int iy0 = indValve <= 0 ? LOWER_EDGE : UPPER_EDGE;
		int iy1 = iy0 - indValve/100;

		// Desenha barra Residencial (verde com contorno preto)
		if (ry0 != ry1)
		{
			Rectangle resRect = new Rectangle(RES_LEFT, Math.min(ry0,ry1), BAR_WIDTH, Math.abs(ry1-ry0));
			gr.setColor(Color.GREEN);
			gr.fill(resRect);
			gr.setColor(Color.BLACK);
			gr.draw(resRect);
		}

		// Desenha barra Comercial (azul com contorno preto)
		if (cy0 != cy1)
		{
			Rectangle comRect = new Rectangle(COM_LEFT, Math.min(cy0,cy1), BAR_WIDTH, Math.abs(cy1-cy0));
			gr.setColor(Color.BLUE);
			gr.fill(comRect);
			gr.setColor(Color.BLACK);
			gr.draw(comRect);
		}

		// Desenha barra Industrial (amarela com contorno preto)
		if (iy0 != iy1)
		{
			Rectangle indRect = new Rectangle(IND_LEFT, Math.min(iy0,iy1), BAR_WIDTH, Math.abs(iy1-iy0));
			gr.setColor(Color.YELLOW);
			gr.fill(indRect);
			gr.setColor(Color.BLACK);
			gr.draw(indRect);
		}
	}

	// Implementação de Micropolis.Listener: repinta o indicador quando as válvulas RCI mudam
	public void demandChanged()
	{
		repaint();
	}

	// Demais eventos de Micropolis.Listener ignorados por este componente
	public void cityMessage(MicropolisMessage m, CityLocation p) { }
	public void citySound(Sound sound, CityLocation p) { }
	public void censusChanged() { }
	public void evaluationChanged() { }
	public void fundsChanged() { }
	public void optionsChanged() { }
}

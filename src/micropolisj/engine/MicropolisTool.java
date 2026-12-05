// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import static micropolisj.engine.TileConstants.*;

/**
 * Enumera as ferramentas de construção, demolição e consulta que o jogador
 * pode aplicar ao mapa da cidade.
 *
 * <p>Esta enumeração atua como ponto de entrada do subsistema transacional de
 * ferramentas e implementa o padrão <b>Factory Method</b> em
 * {@link #beginStroke(Micropolis, int, int)}: a partir da constante da
 * ferramenta selecionada, fabrica a instância concreta de {@link ToolStroke}
 * adequada (como {@link Bulldozer}, {@link RoadLikeTool}, {@link BuildingTool}
 * ou o {@link ToolStroke} padrão para zonas e parques).</p>
 *
 * <p>Para aplicações pontuais (clique simples), basta invocar
 * {@link #apply(Micropolis, int, int)}. Para operações interativas com arrasto
 * e pré-visualização na interface gráfica, deve-se iniciar um traço com
 * {@link #beginStroke(Micropolis, int, int)}, atualizar o destino com
 * {@link ToolStroke#dragTo(int, int)}, consultar {@link ToolStroke#getPreview()}
 * e confirmar com {@link ToolStroke#apply()}.</p>
 */
public enum MicropolisTool
{
	BULLDOZER(1, 1),
	WIRE(1, 5),   // custo = 25 para fiação subaquática (sobre água)
	ROADS(1, 10), // custo = 50 para ponte (sobre água)
	RAIL(1, 20),  // custo = 100 para túnel/trilho sobre água
	RESIDENTIAL(3, 100),
	COMMERCIAL(3, 100),
	INDUSTRIAL(3, 100),
	FIRE(3, 500),
	POLICE(3, 500),
	STADIUM(4, 5000),
	PARK(1, 10),
	SEAPORT(4, 3000),
	POWERPLANT(4, 3000),
	NUCLEAR(4, 5000),
	AIRPORT(6, 10000),
	QUERY(1, 0);

	/** Dimensão quadrada (em tiles) da pegada básica da ferramenta. */
	int size;

	/** Custo base exibido ao jogador (pode aumentar com auto-demolição ou travessia de água). */
	int cost;

	private MicropolisTool(int size, int cost)
	{
		this.size = size;
		this.cost = cost;
	}

	/**
	 * Retorna a largura da ferramenta em tiles.
	 */
	public int getWidth()
	{
		return size;
	}

	/**
	 * Retorna a altura da ferramenta em tiles (todas as ferramentas são quadradas).
	 */
	public int getHeight()
	{
		return getWidth();
	}

	/**
	 * Factory Method que inicia um traço interativo ({@link ToolStroke}) para
	 * esta ferramenta na coordenada inicial informada.
	 *
	 * <p>Seleciona a subclasse especializada responsável pelas regras de arrasto,
	 * validação e aplicação da ferramenta:</p>
	 * <ul>
	 *   <li>{@link Bulldozer} para demolição de terreno, estruturas e zonas multi-tile;</li>
	 *   <li>{@link RoadLikeTool} para redes lineares (fios, estradas e ferrovias);</li>
	 *   <li>{@link BuildingTool} para edifícios únicos que não se repetem ao arrastar;</li>
	 *   <li>{@link ToolStroke} padrão para zonas (R/C/I) em grade e parques.</li>
	 * </ul>
	 *
	 * @param engine instância do motor da cidade onde a ferramenta será aplicada
	 * @param xpos coordenada X inicial no mapa
	 * @param ypos coordenada Y inicial no mapa
	 * @return objeto {@link ToolStroke} pronto para pré-visualização, arrasto ou confirmação
	 */
	public ToolStroke beginStroke(Micropolis engine, int xpos, int ypos)
	{
		switch (this) {
		case BULLDOZER:
			return new Bulldozer(engine, xpos, ypos);

		case WIRE:
		case ROADS:
		case RAIL:
			return new RoadLikeTool(engine, this, xpos, ypos);

		case FIRE:
		case POLICE:
		case STADIUM:
		case SEAPORT:
		case POWERPLANT:
		case NUCLEAR:
		case AIRPORT:
			return new BuildingTool(engine, this, xpos, ypos);

		default:
			return new ToolStroke(engine, this, xpos, ypos);
		}
	}

	/**
	 * Atalho de conveniência para aplicar a ferramenta diretamente em um único
	 * ponto do mapa, sem etapa intermediária de arrasto ou pré-visualização.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos coordenada X no mapa
	 * @param ypos coordenada Y no mapa
	 * @return resultado transacional da aplicação da ferramenta
	 */
	public ToolResult apply(Micropolis engine, int xpos, int ypos)
	{
		return beginStroke(engine, xpos, ypos).apply();
	}

	/**
	 * Retorna o custo base exibido na interface gráfica quando a ferramenta é
	 * selecionada.
	 *
	 * <p>Este valor não reflete necessariamente o custo final cobrado ao aplicar
	 * a ferramenta, pois taxas adicionais podem ser somadas para limpeza
	 * automática de terreno (auto-demolição) ou construção sobre/sob a água.</p>
	 */
	public int getToolCost()
	{
		return cost;
	}
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import static micropolisj.engine.TileConstants.CLEAR;

/**
 * Implementação transacional de {@link ToolEffectIfc} que isola as alterações
 * de uma ferramenta em um {@link ToolPreview} antes de confirmá-las no mapa
 * real de {@link Micropolis}.
 *
 * <p>Arquitetura Command/Transaction:</p>
 * <ul>
 *   <li><b>Escritas em buffer:</b> {@link #setTile}, {@link #spend},
 *       {@link #makeSound} e {@link #toolResult} são delegados ao
 *       {@link #preview}, sem modificar o estado da cidade durante o cálculo.</li>
 *   <li><b>Leitura consistente (read-your-own-writes):</b> {@link #getTile}
 *       consulta primeiro o {@link #preview}; caso o tile ainda não tenha sido
 *       alterado nesta transação ({@code CLEAR}), consulta o mapa real da cidade.
 *       Isso permite que etapas subsequentes do mesmo traço (como
 *       {@link ToolStroke#fixZone} ou a construção de pontes em
 *       {@link RoadLikeTool}) enxerguem os tiles recém-posicionados.</li>
 *   <li><b>Commit atômico:</b> {@link #apply()} valida os limites do mapa e o
 *       orçamento disponível antes de gravar qualquer tile, emitir sons ou
 *       debitar fundos da cidade. Se a validação falhar, a cidade permanece
 *       completamente intacta.</li>
 * </ul>
 */
class ToolEffect implements ToolEffectIfc
{
	/** Instância da cidade sobre a qual a transação lê e pode confirmar alterações. */
	final Micropolis city;

	/** Buffer que acumula tiles modificados, custo total, sons e resultado. */
	final ToolPreview preview;

	/** Coordenada X de origem no mapa da cidade para esta transação. */
	final int originX;

	/** Coordenada Y de origem no mapa da cidade para esta transação. */
	final int originY;

	/**
	 * Cria um efeito transacional ancorado na origem {@code (0, 0)} do mapa.
	 */
	ToolEffect(Micropolis city)
	{
		this(city, 0, 0);
	}

	/**
	 * Cria um efeito transacional ancorado na coordenada {@code (xpos, ypos)}
	 * do mapa da cidade.
	 */
	ToolEffect(Micropolis city, int xpos, int ypos)
	{
		this.city = city;
		this.preview = new ToolPreview();
		this.originX = xpos;
		this.originY = ypos;
	}

	/**
	 * Retorna o tile visível na posição relativa {@code (dx, dy)}.
	 *
	 * <p>Prioriza o valor já gravado no {@link #preview} durante esta transação;
	 * se não houver modificação pendente ({@code CLEAR}), lê do mapa real da
	 * cidade. Coordenadas fora dos limites do mapa são tratadas como terra vazia
	 * (tile 0 / {@code DIRT}).</p>
	 */
	// implementa ToolEffectIfc
	public int getTile(int dx, int dy)
	{
		int c = preview.getTile(dx, dy);
		if (c != CLEAR) {
			return c;
		}

		if (city.testBounds(originX + dx, originY + dy)) {
			return city.getTile(originX + dx, originY + dy);
		}
		else {
			// Tiles fora dos limites da cidade são assumidos como
			// tile #0 (terra limpa / DIRT).
			return 0;
		}
	}

	// implementa ToolEffectIfc
	public void makeSound(int dx, int dy, Sound sound)
	{
		preview.makeSound(dx, dy, sound);
	}

	// implementa ToolEffectIfc
	public void setTile(int dx, int dy, int tileValue)
	{
		preview.setTile(dx, dy, tileValue);
	}

	// implementa ToolEffectIfc
	public void spend(int amount)
	{
		preview.spend(amount);
	}

	// implementa ToolEffectIfc
	public void toolResult(ToolResult tr)
	{
		preview.toolResult(tr);
	}

	/**
	 * Confirma (faz commit) das alterações acumuladas em {@link #preview} no
	 * mapa real da cidade, após validar os limites geográficos e o saldo
	 * financeiro.
	 *
	 * @return {@link ToolResult#UH_OH} se a área ultrapassar os limites do mapa;
	 *         {@link ToolResult#INSUFFICIENT_FUNDS} se não houver verba suficiente;
	 *         {@link ToolResult#SUCCESS} se houve alteração com custo; ou o
	 *         {@link ToolPreview#toolResult} acumulado nos demais casos.
	 */
	ToolResult apply()
	{
		// Verifica se o retângulo afetado pelo preview está inteiramente dentro do mapa
		if (originX - preview.offsetX < 0 ||
			originX - preview.offsetX + preview.getWidth() > city.getWidth() ||
			originY - preview.offsetY < 0 ||
			originY - preview.offsetY + preview.getHeight() > city.getHeight())
		{
			return ToolResult.UH_OH;
		}

		// Garante que a cidade possui recursos suficientes antes de alterar o mapa
		if (city.budget.totalFunds < preview.cost) {
			return ToolResult.INSUFFICIENT_FUNDS;
		}

		// Aplica efetivamente todos os tiles modificados (ignorando posições CLEAR)
		boolean anyFound = false;
		for (int y = 0; y < preview.tiles.length; y++) {
			for (int x = 0; x < preview.tiles[y].length; x++) {
				int c = preview.tiles[y][x];
				if (c != CLEAR) {
					city.setTile(originX + x - preview.offsetX, originY + y - preview.offsetY, (char) c);
					anyFound = true;
				}
			}
		}

		// Reproduz os efeitos sonoros agendados durante a operação
		for (ToolPreview.SoundInfo si : preview.sounds)
		{
			city.makeSound(si.x, si.y, si.sound);
		}

		// Só debita o orçamento e sinaliza sucesso se algum tile foi de fato gravado
		if (anyFound && preview.cost != 0) {
			city.spend(preview.cost);
			return ToolResult.SUCCESS;
		}
		else {
			return preview.toolResult;
		}
	}
}

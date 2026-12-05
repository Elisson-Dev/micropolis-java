// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.*;
import static micropolisj.engine.TileConstants.*;

/**
 * Buffer dinâmico que armazena todas as alterações propostas por uma ferramenta
 * antes de serem confirmadas no mapa da cidade.
 *
 * <p>No padrão transacional (Command/Transaction) do MicropolisJ, esta classe
 * cumpre dois papéis simultâneos usando exatamente a mesma lógica de ferramenta:</p>
 * <ol>
 *   <li><b>Pré-visualização na interface gráfica:</b> devolvida por
 *       {@link ToolStroke#getPreview()}, permite desenhar os tiles previstos e
 *       exibir o custo estimado enquanto o jogador arrasta o mouse, sem alterar
 *       o estado real do jogo.</li>
 *   <li><b>Registro de commit:</b> utilizada internamente por {@link ToolEffect}
 *       para acumular tiles, custo, sons e resultado até o momento de validar e
 *       gravar tudo atomicamente em {@link ToolEffect#apply()}.</li>
 * </ol>
 *
 * <p>A matriz {@link #tiles} cresce sob demanda em qualquer direção (inclusive
 * coordenadas negativas) por meio de {@link #expandTo(int, int)}, mantendo o
 * mapeamento entre coordenadas lógicas {@code (dx, dy)} e índices da matriz via
 * {@code [offsetY + dy][offsetX + dx]}. Posições não alteradas permanecem com o
 * sentinela {@code CLEAR}.</p>
 */
public class ToolPreview implements ToolEffectIfc
{
	/** Deslocamento interno do eixo X que converte {@code dx} em índice de coluna. */
	public int offsetX;

	/** Deslocamento interno do eixo Y que converte {@code dy} em índice de linha. */
	public int offsetY;

	/** Matriz retangular com os tiles alterados ({@code CLEAR} indica célula intocada). */
	public short [][] tiles;

	/** Custo monetário total acumulado pela operação. */
	public int cost;

	/** Resultado registrado pela ferramenta (padrão: {@link ToolResult#NONE}). */
	public ToolResult toolResult;

	/** Lista de efeitos sonoros agendados para o momento da confirmação. */
	public List<SoundInfo> sounds;

	/**
	 * Registro imutável em espírito que associa um efeito sonoro à sua posição
	 * relativa no mapa.
	 */
	public static class SoundInfo
	{
		public int x;
		public int y;
		public Sound sound;

		SoundInfo(int x, int y, Sound sound)
		{
			this.x = x;
			this.y = y;
			this.sound = sound;
		}
	}

	/**
	 * Inicializa um buffer de pré-visualização vazio, sem custo e com resultado
	 * inicial {@link ToolResult#NONE}.
	 */
	ToolPreview()
	{
		this.tiles = new short[0][0];
		this.sounds = new ArrayList<SoundInfo>();
		this.toolResult = ToolResult.NONE;
	}

	/**
	 * Retorna o tile gravado na posição relativa {@code (dx, dy)}, ou
	 * {@code CLEAR} caso essa posição ainda não tenha sido modificada no buffer.
	 */
	// implementa ToolEffectIfc
	public int getTile(int dx, int dy)
	{
		if (inRange(dx, dy)) {
			return tiles[offsetY+dy][offsetX+dx];
		}
		else {
			return CLEAR;
		}
	}

	/**
	 * Retorna o retângulo envolvente (em coordenadas relativas à origem da
	 * transação) de todos os tiles registrados neste buffer.
	 */
	public CityRect getBounds()
	{
		return new CityRect(
			-offsetX,
			-offsetY,
			getWidth(),
			getHeight()
			);
	}

	/** Retorna a largura atual da matriz {@link #tiles}. */
	int getWidth()
	{
		return tiles.length != 0 ? tiles[0].length : 0;
	}

	/** Retorna a altura atual da matriz {@link #tiles}. */
	int getHeight()
	{
		return tiles.length;
	}

	/** Verifica se a coordenada relativa {@code (dx, dy)} já está coberta pela matriz atual. */
	boolean inRange(int dx, int dy)
	{
		return offsetY+dy >= 0 &&
			offsetY+dy < getHeight() &&
			offsetX+dx >= 0 &&
			offsetX+dx < getWidth();
	}

	/**
	 * Garante que a matriz {@link #tiles} comporte a coordenada relativa
	 * {@code (dx, dy)}, expandindo-a à esquerda, direita, acima ou abaixo
	 * conforme necessário e preenchendo as células novas com {@code CLEAR}.
	 *
	 * <p>Quando há expansão à esquerda ou acima (índices negativos),
	 * {@link #offsetX} e/ou {@link #offsetY} são ajustados para manter todas as
	 * entradas anteriores alinhadas às suas coordenadas lógicas originais.</p>
	 */
	void expandTo(int dx, int dy)
	{
		// Primeiro tile gravado: cria matriz 1x1 centrada em (dx, dy)
		if (tiles == null || tiles.length == 0) {
			tiles = new short[1][1];
			tiles[0][0] = CLEAR;
			offsetX = -dx;
			offsetY = -dy;
			return;
		}

		// Expande horizontalmente cada linha já existente conforme necessário
		for (int i = 0; i < tiles.length; i++) {
			short[] A = tiles[i];
			if (offsetX+dx >= A.length) {
				// Expansão à direita
				int newLen = offsetX+dx+1;
				short[] AA = new short[newLen];
				System.arraycopy(A, 0, AA, 0, A.length);
				Arrays.fill(AA, A.length, newLen, CLEAR);
				tiles[i] = AA;
			}
			else if (offsetX+dx < 0) {
				// Expansão à esquerda: desloca conteúdo existente para a direita
				int addl = -(offsetX+dx);
				int newLen = A.length + addl;
				short[] AA = new short[newLen];
				System.arraycopy(A, 0, AA, addl, A.length);
				Arrays.fill(AA, 0, addl, CLEAR);
				tiles[i] = AA;
			}
		}

		// Atualiza offsetX apenas uma vez após expandir todas as linhas à esquerda
		if (offsetX+dx < 0) {
			int addl = -(offsetX+dx);
			offsetX += addl;
		}

		// Expande verticalmente (abaixo ou acima) mantendo a largura atualizada
		int width = tiles[0].length;
		if (offsetY+dy >= tiles.length) {
			// Expansão para baixo
			int newLen = offsetY+dy+1;
			short[][] newTiles = new short[newLen][width];
			System.arraycopy(tiles, 0, newTiles, 0, tiles.length);
			for (int i = tiles.length; i < newLen; i++) {
				Arrays.fill(newTiles[i], CLEAR);
			}
			tiles = newTiles;
		}
		else if (offsetY+dy < 0) {
			// Expansão para cima: desloca linhas existentes para baixo e ajusta offsetY
			int addl = -(offsetY+dy);
			int newLen = tiles.length + addl;
			short[][] newTiles = new short[newLen][width];
			System.arraycopy(tiles, 0, newTiles, addl, tiles.length);
			for (int i = 0; i < addl; i++) {
				Arrays.fill(newTiles[i], CLEAR);
			}
			tiles = newTiles;

			offsetY += addl;
		}
	}

	// implementa ToolEffectIfc
	public void makeSound(int dx, int dy, Sound sound)
	{
		sounds.add(new SoundInfo(dx, dy, sound));
	}

	// implementa ToolEffectIfc
	public void setTile(int dx, int dy, int tileValue)
	{
		expandTo(dx, dy);
		tiles[offsetY+dy][offsetX+dx] = (short)tileValue;
	}

	// implementa ToolEffectIfc
	public void spend(int amount)
	{
		cost += amount;
	}

	// implementa ToolEffectIfc
	public void toolResult(ToolResult tr)
	{
		this.toolResult = tr;
	}
}

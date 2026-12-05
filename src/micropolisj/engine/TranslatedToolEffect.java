// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Implementação do padrão <b>Decorator / Adapter de coordenadas</b> sobre
 * {@link ToolEffectIfc}.
 *
 * <p>Envolve um {@link ToolEffectIfc} base e traduz todas as operações espaciais
 * ({@link #getTile}, {@link #setTile} e {@link #makeSound}) somando um
 * deslocamento fixo {@code (dx, dy)}, enquanto repassa diretamente operações não
 * espaciais ({@link #spend} e {@link #toolResult}).</p>
 *
 * <p>Esse recurso simplifica drasticamente o código das ferramentas: cada
 * algoritmo local (como {@link ToolStroke#applyZone}, {@link ToolStroke#fixSingle},
 * {@link Bulldozer#dozeZone} ou {@link RoadLikeTool#layRoad}) pode assumir que
 * está operando sempre em torno de {@code (0, 0)}, além de permitir composições
 * em cascata — por exemplo, deslocar do centro de uma zona para seu canto
 * superior esquerdo via {@code new TranslatedToolEffect(eff, -1, -1)}.</p>
 */
class TranslatedToolEffect implements ToolEffectIfc
{
	/** Efeito transacional subjacente para o qual as chamadas são delegadas. */
	final ToolEffectIfc base;

	/** Deslocamento horizontal somado a todas as coordenadas X. */
	final int dx;

	/** Deslocamento vertical somado a todas as coordenadas Y. */
	final int dy;

	/**
	 * Cria uma visão transladada de {@code base} cuja origem local {@code (0, 0)}
	 * corresponde à posição {@code (dx, dy)} em {@code base}.
	 */
	TranslatedToolEffect(ToolEffectIfc base, int dx, int dy)
	{
		this.base = base;
		this.dx = dx;
		this.dy = dy;
	}

	// implementa ToolEffectIfc
	public int getTile(int x, int y)
	{
		return base.getTile(x+dx, y+dy);
	}

	// implementa ToolEffectIfc
	public void makeSound(int x, int y, Sound sound)
	{
		base.makeSound(x+dx, y+dy, sound);
	}

	// implementa ToolEffectIfc
	public void setTile(int x, int y, int tileValue)
	{
		base.setTile(x+dx, y+dy, tileValue);
	}

	// implementa ToolEffectIfc
	public void spend(int amount)
	{
		base.spend(amount);
	}

	// implementa ToolEffectIfc
	public void toolResult(ToolResult tr)
	{
		base.toolResult(tr);
	}
}

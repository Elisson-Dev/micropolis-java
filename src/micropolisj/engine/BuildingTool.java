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
 * Subclasse de {@link ToolStroke} dedicada à construção de edifícios públicos e
 * grandes estruturas únicas (corpo de bombeiros, delegacia, usinas de energia,
 * estádio, porto marítimo e aeroporto), instanciada pelo Factory Method
 * {@link MicropolisTool#beginStroke}.
 *
 * <p>Diferentemente das zonas residenciais, comerciais e industriais (que
 * permitem "pintar" vários blocos em grade ao arrastar o mouse), um edifício
 * especial é posicionado individualmente: por isso {@link #dragTo(int, int)}
 * move a origem junto com o cursor, fazendo com que o arrasto apenas reposicione
 * a pré-visualização da estrutura antes da confirmação.</p>
 */
class BuildingTool extends ToolStroke
{
	public BuildingTool(Micropolis engine, MicropolisTool tool, int xpos, int ypos)
	{
		super(engine, tool, xpos, ypos);
	}

	/**
	 * Reposiciona tanto a origem quanto o destino do traço para {@code (xdest, ydest)},
	 * garantindo que apenas uma única unidade do edifício seja pré-visualizada e
	 * construída por operação.
	 */
	@Override
	public void dragTo(int xdest, int ydest)
	{
		this.xpos = xdest;
		this.ypos = ydest;
		this.xdest = xdest;
		this.ydest = ydest;
	}

	/**
	 * Mapeia a ferramenta selecionada para a constante do tile central do
	 * edifício correspondente e delega a validação e construção para
	 * {@link ToolStroke#applyZone(ToolEffectIfc, int)}.
	 */
	@Override
	boolean apply1(ToolEffectIfc eff)
	{
		switch (tool)
		{
		case FIRE:
			return applyZone(eff, FIRESTATION);

		case POLICE:
			return applyZone(eff, POLICESTATION);

		case POWERPLANT:
			return applyZone(eff, POWERPLANT);

		case STADIUM:
			return applyZone(eff, STADIUM);

		case SEAPORT:
			return applyZone(eff, PORT);

		case NUCLEAR:
			return applyZone(eff, NUCLEAR);

		case AIRPORT:
			return applyZone(eff, AIRPORT);

		default:
			// não esperado: apenas ferramentas de edifícios chegam aqui
			throw new Error("unexpected tool: "+tool);
		}
	}
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração dos problemas urbanos sobre os quais os cidadãos podem reclamar
 * durante a avaliação periódica da cidade ({@link CityEval}).
 * <p>
 * Cada problema recebe uma pontuação de gravidade calculada a partir das
 * métricas da simulação e participa de uma votação simulada que determina os
 * até 4 piores problemas exibidos no painel de avaliação.
 */
public enum CityProblem
{
	/** Índice elevado de criminalidade na cidade. */
	CRIME,
	/** Nível excessivo de poluição ambiental. */
	POLLUTION,
	/** Alto custo de moradia (derivado da média do valor do terreno). */
	HOUSING,
	/** Carga tributária percebida como alta pelos habitantes. */
	TAXES,
	/** Congestionamento e densidade de tráfego nas vias. */
	TRAFFIC,
	/** Desemprego (excesso de população residencial em relação a empregos comerciais e industriais). */
	UNEMPLOYMENT,
	/** Incêndios ativos na cidade. */
	FIRE;
}

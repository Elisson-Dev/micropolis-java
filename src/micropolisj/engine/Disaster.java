// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração dos desastres que podem ser acionados manualmente pelo usuário
 * (ou disparados pelo motor de simulação) sobre a cidade.
 */
public enum Disaster
{
	/** Ataque de um monstro gigante que percorre e destrói partes da cidade. */
	MONSTER,
	/** Incêndio urbano que pode se alastrar por tiles combustíveis adjacentes. */
	FIRE,
	/** Enchente que avança a partir das margens de rios e alaga áreas próximas. */
	FLOOD,
	/** Derretimento nuclear de uma usina, gerando radiação duradoura na região. */
	MELTDOWN,
	/** Tornado que atravessa o mapa deixando um rastro de destruição. */
	TORNADO,
	/** Terremoto que abala o mapa e danifica edificações vulneráveis. */
	EARTHQUAKE;
}

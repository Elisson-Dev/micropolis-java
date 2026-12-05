// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração das opções de visualização e camadas de sobreposição (overlays)
 * disponíveis para o mapa e o minimapa da cidade.
 * <p>
 * Os primeiros cinco modos filtram quais categorias de construções são exibidas,
 * enquanto os modos com sufixo {@code _OVERLAY} sobrepõem mapas de calor
 * (estatísticas espaciais calculadas pelo motor) sobre a cidade.
 * Os comentários ao lado de cada constante preservam o mnemônico original do
 * código-fonte clássico em C do Micropolis/SimCity.
 */
public enum MapState
{
	/** Visão completa de todos os elementos da cidade (ALMAP). */
	ALL,
	/** Destaca apenas zonas residenciais e infraestrutura básica (REMAP). */
	RESIDENTIAL,
	/** Destaca apenas zonas comerciais (COMAP). */
	COMMERCIAL,
	/** Destaca apenas zonas industriais (INMAP). */
	INDUSTRIAL,
	/** Destaca apenas malha de transportes: estradas, ferrovias, portos e aeroportos (RDMAP). */
	TRANSPORT,
	/** Sobreposição de densidade populacional por região (PDMAP). */
	POPDEN_OVERLAY,
	/** Sobreposição de taxa de crescimento ou declínio populacional (RGMAP). */
	GROWTHRATE_OVERLAY,
	/** Sobreposição do valor imobiliário do terreno (LVMAP). */
	LANDVALUE_OVERLAY,
	/** Sobreposição do índice de criminalidade (CRMAP). */
	CRIME_OVERLAY,
	/** Sobreposição do nível de poluição ambiental (PLMAP). */
	POLLUTE_OVERLAY,
	/** Sobreposição da densidade de tráfego viário (TDMAP). */
	TRAFFIC_OVERLAY,
	/** Sobreposição da rede elétrica, diferenciando áreas energizadas e sem energia (PRMAP). */
	POWER_OVERLAY,
	/** Sobreposição do raio de cobertura dos corpos de bombeiros (FIMAP). */
	FIRE_OVERLAY,
	/** Sobreposição do raio de cobertura das delegacias de polícia (POMAP). */
	POLICE_OVERLAY;
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Interface de ouvinte (padrão Observer) para receber notificações de terremotos
 * ocorridos na simulação.
 * <p>
 * Componentes da interface gráfica implementam esta interface para reagir ao
 * início de um terremoto (por exemplo, aplicando o efeito visual de tremor na
 * tela do mapa) sem acoplar o motor de simulação à camada de apresentação.
 */
public interface EarthquakeListener
{
	/**
	 * Invocado pelo motor de simulação no momento em que um terremoto começa.
	 */
	void earthquakeStarted();
}

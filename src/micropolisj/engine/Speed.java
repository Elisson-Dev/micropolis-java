// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração das velocidades de simulação disponíveis para o jogador.
 * <p>
 * Cada constante define dois parâmetros que controlam o ritmo do jogo:
 * o intervalo de disparo do temporizador de animação ({@link #animationDelay})
 * e quantos passos de animação/simulação são executados por ciclo de atualização
 * ({@link #simStepsPerUpdate}).
 * <p>
 * <b>Nota de funcionamento:</b> na arquitetura do motor, a cada 2 passos de
 * animação é disparado 1 passo completo da simulação urbana; portanto, o tempo
 * efetivo entre passos de simulação depende diretamente da combinação desses
 * dois valores.
 */
public enum Speed
{
	/** Simulação pausada: nenhum passo de simulação é executado. */
	PAUSED    ( 999,  0),
	/** Velocidade lenta: 1 passo de simulação a cada 1250 ms. */
	SLOW      ( 625,  1),
	/** Velocidade normal: 1 passo de simulação a cada 250 ms. */
	NORMAL    ( 125,  1),
	/** Velocidade rápida: 1 passo de simulação a cada 50 ms. */
	FAST      (  25,  1),
	/** Velocidade super-rápida: 5 passos por ciclo, equivalente a 1 passo de simulação a cada 10 ms. */
	SUPER_FAST(  25,  5);

	/**
	 * Intervalo entre disparos do temporizador de animação, expresso em
	 * milissegundos.
	 */
	public final int animationDelay;

	/**
	 * Quantidade de passos de simulação executados a cada atualização da tela
	 * (permite acelerar a simulação além do limite de quadros por segundo da UI).
	 */
	public final int simStepsPerUpdate;

	/**
	 * Construtor interno de cada nível de velocidade.
	 *
	 * @param delay    intervalo do temporizador de animação em milissegundos.
	 * @param simSteps número de passos de simulação por atualização visual.
	 */
	private Speed(int delay, int simSteps)
	{
		this.animationDelay = delay;
		this.simStepsPerUpdate = simSteps;
	}
}

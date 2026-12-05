// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração dos tipos de sprites (entidades móveis ou animadas) que podem
 * aparecer sobre o mapa da cidade.
 *
 * <p>Cada constante define o identificador numérico ({@link #objectId}) usado
 * para associar o sprite aos seus recursos gráficos e a quantidade de quadros
 * de animação válidos ({@link #numFrames}). No ciclo de vida dos sprites
 * (gerenciado por {@link Sprite} e {@link Micropolis#moveObjects()}), os
 * quadros ativos variam de {@code 1} a {@code numFrames}, enquanto o valor
 * {@code frame == 0} indica que o sprite está inativo e deve ser removido da
 * simulação.</p>
 *
 * <p>As instâncias de {@link Sprite} correspondentes a estes tipos operam em
 * um sistema de coordenadas com precisão de 1/16 de tile (16 subunidades por
 * célula do mapa) e implementam seu comportamento por meio do padrão Template
 * Method ({@link Sprite#move()} -&gt; {@link Sprite#moveImpl()}).</p>
 */
public enum SpriteKind
{
	/** Trem urbano que percorre a malha ferroviária (5 quadros: retas, curvas e travessia sobre água). */
	TRA(1,5),
	/** Helicóptero que monitora tráfego e persegue desastres (8 quadros direcionais). */
	COP(2,8),
	/** Avião que decola do aeroporto e sobrevoa a cidade (8 quadros direcionais + 3 de decolagem). */
	AIR(3,11),
	/** Navio cargueiro que navega pelos canais fluviais a partir de portos (8 quadros direcionais). */
	SHI(4,8),
	/** Monstro gigante / Godzilla, desastre que esmaga tiles e veículos (16 quadros de caminhada e giro). */
	GOD(5,16),
	/** Tornado, desastre que se desloca erraticamente destruindo tiles e veículos (3 quadros cíclicos). */
	TOR(6,3),
	/** Explosão animada gerada por colisões ou destruição de zonas (6 quadros sequenciais). */
	EXP(7,6),
	/** Ônibus urbano (tipo herdado do Micropolis original, com 4 quadros; tratado como acidente de trem ao explodir). */
	BUS(8,4);

	/** Identificador numérico único deste tipo de sprite, usado para localizar seus gráficos. */
	public final int objectId;
	/** Quantidade total de quadros de animação válidos ({@code 1..numFrames}); {@code 0} significa removido. */
	public final int numFrames;

	/**
	 * Constrói uma definição de tipo de sprite.
	 *
	 * @param objectId  identificador numérico do tipo de sprite
	 * @param numFrames quantidade de quadros de animação disponíveis
	 */
	private SpriteKind(int objectId, int numFrames)
	{
		this.objectId = objectId;
		this.numFrames = numFrames;
	}
}

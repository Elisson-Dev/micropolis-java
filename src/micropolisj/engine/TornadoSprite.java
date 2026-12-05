// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Implementa o sprite do tornado, um dos desastres naturais do Micropolis.
 * O tornado se desloca de forma errática pelo mapa, destruindo construções sob
 * sua base e explodindo quaisquer veículos alcançados pelo funil.
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> a posição
 * ({@link #x}, {@link #y}) usa unidades de 1/16 de tile e representa a ponta
 * inferior do funil (por isso {@link #offy} é {@code -40}, deslocando o desenho
 * para cima do ponto de impacto). Seguindo o padrão Template Method
 * ({@link Sprite#move()} -&gt; {@link #moveImpl()}), o tornado é removido
 * ({@code frame = 0}) ao sair dos limites do mapa ou ao se dissipar
 * aleatoriamente depois de esgotada sua duração mínima ({@link #count}).</p>
 *
 * <p><strong>Tabela de deslocamento, colisões e destruição:</strong> a cada
 * tick, sorteia um dos 6 vetores de {@link #CDx}/{@link #CDy}, explode aviões,
 * helicópteros, navios e trens detectados por {@link #checkSpriteCollision} e
 * destrói o tile atual via {@link #destroyTile(int, int)}.</p>
 */
public class TornadoSprite extends Sprite
{
	// Tabela de 6 vetores de deslocamento aleatório por tick (em 1/16 de tile):
	//   0=(+2,-2) NE, 1=(+3,0) L, 2=(+2,+2) SE, 3=(0,+3) S, 4=(-2,+2) SO, 5=(-3,0) O.
	//   A ausência de vetores para Norte/Noroeste cria um leve deslocamento médio rumo ao Sul/Sudeste.
	static int [] CDx = {  2,  3,  2,  0, -2, -3 };
	static int [] CDy = { -2,  0,  2,  3,  2,  0 };

	/** Controla o sentido da animação pendular entre os quadros 1, 2 e 3 (1 -> 2 -> 3 -> 2 -> 1). */
	boolean flag;
	/** Duração mínima garantida em ticks (200) antes de permitir dissipação aleatória. */
	int count;

	/**
	 * Cria um tornado centrado no tile informado, com duração mínima de 200 ticks.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile inicial
	 * @param ypos   coordenada vertical do tile inicial
	 */
	public TornadoSprite(Micropolis engine, int xpos, int ypos)
	{
		super(engine, SpriteKind.TOR);
		// Posiciona no centro do tile em coordenadas de 1/16 de tile
		this.x = xpos * 16 + 8;
		this.y = ypos * 16 + 8;
		this.width = 48;
		this.height = 48;
		// offy = -40 alinha a ponta inferior do funil ao ponto (x, y) onde ocorre a destruição
		this.offx = -24;
		this.offy = -40;

		this.frame = 1;
		this.count = 200;
	}

	/**
	 * Atualiza a animação giratória do tornado, explode veículos em colisão,
	 * desloca o funil aleatoriamente, verifica encerramento e destrói o tile
	 * atual (gancho do padrão Template Method chamado por {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		int z = this.frame;

		if (z == 2) {
			// Alterna ciclicamente os quadros da animação: 1 -> 2 -> 3 -> 2 -> 1

			if (this.flag)
				z = 3;
			else
				z = 1;
		}
		else {
			// Guarda se veio do quadro 1 (avançando para 3) ou do quadro 3 (voltando para 1)
			this.flag = (z == 1);
			z = 2;
		}

		if (this.count > 0) {
			this.count--;
		}

		this.frame = z;

		// Explode qualquer avião, helicóptero, navio ou trem atingido pelo tornado
		for (Sprite s : city.allSprites()) {
			if (checkSpriteCollision(s) &&
				(s.kind == SpriteKind.AIR ||
				 s.kind == SpriteKind.COP ||
				 s.kind == SpriteKind.SHI ||
				 s.kind == SpriteKind.TRA)
				) {
				s.explodeSprite();
			}
		}

		// Sorteia um dos 6 vetores de movimento para gerar trajetória errática
		int zz = city.PRNG.nextInt(CDx.length);
		x += CDx[zz];
		y += CDy[zz];

		if (!city.testBounds(x/16, y/16)) {
			// Saiu dos limites do mapa: encerra e remove o sprite
			this.frame = 0;
			return;
		}

		if (this.count == 0 && city.PRNG.nextInt(501) == 0) {
			// Dissipação antecipada após cumprir o tempo mínimo de vida
			this.frame = 0;
			return;
		}

		// Destrói o tile sob a base do funil
		destroyTile(x/16, y/16);
	}
}

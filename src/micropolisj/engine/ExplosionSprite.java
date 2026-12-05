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
 * Implementa o sprite de explosão animada.
 * Uma explosão ocorre quando determinados sprites colidem (por exemplo, aviões,
 * helicópteros, navios ou trens atingidos por desastres) ou quando uma zona da
 * cidade é demolida por incêndio ou destruição.
 *
 * <p><strong>Sistema de coordenadas:</strong> diferentemente de outros sprites
 * cujos construtores recebem coordenadas de tile, {@code ExplosionSprite}
 * recebe ({@link #x}, {@link #y}) diretamente em unidades de 1/16 de tile,
 * convertendo para índices de tile via {@code x / 16} e {@code y / 16} ao
 * emitir sons, mensagens e focos de incêndio.</p>
 *
 * <p><strong>Ciclo de vida e Template Method:</strong> a cada chamada de
 * {@link Sprite#move()}, o gancho {@link #moveImpl()} avança a animação
 * estacionária pelos quadros {@code 1..6}. Ao ultrapassar o quadro {@code 6},
 * define {@code frame = 0} (removendo o sprite) e espalha fogo no tile central
 * e nas quatro diagonais adjacentes por meio de {@link #startFire(int, int)}.</p>
 */
public class ExplosionSprite extends Sprite
{
	/**
	 * Cria um sprite de explosão centralizado na coordenada especificada.
	 *
	 * @param engine instância do motor da cidade
	 * @param x      coordenada horizontal em unidades de 1/16 de tile
	 * @param y      coordenada vertical em unidades de 1/16 de tile
	 */
	public ExplosionSprite(Micropolis engine, int x, int y)
	{
		super(engine, SpriteKind.EXP);
		this.x = x;
		this.y = y;
		this.width = 48;
		this.height = 48;
		this.offx = -24;
		this.offy = -24;
		this.frame = 1;
	}

	/**
	 * Avança a animação da explosão sem deslocar o sprite (gancho do padrão
	 * Template Method chamado por {@link Sprite#move()}). No primeiro quadro
	 * dispara som e relatório; ao concluir os 6 quadros, encerra o sprite
	 * ({@code frame = 0}) e inicia focos de incêndio ao redor.
	 */
	@Override
	public void moveImpl()
	{
		// Avança um quadro a cada 2 ciclos de animação para controlar a duração visual
		if (city.acycle % 2 == 0) {
			if (this.frame == 1) {
				city.makeSound(x/16, y/16, Sound.EXPLOSION_HIGH);
				city.sendMessageAt(MicropolisMessage.EXPLOSION_REPORT, x/16, y/16);
			}
			this.frame++;
		}

		// Após exibir os 6 quadros, remove o sprite e espalha fogo em padrão de "X"
		if (this.frame > 6) {
			this.frame = 0;

			startFire(x/16, y/16);
			startFire(x/16-1, y/16-1);
			startFire(x/16+1, y/16-1);
			startFire(x/16-1, y/16+1);
			startFire(x/16+1, y/16+1);
			return;
		}
	}

	/**
	 * Tenta iniciar um foco de incêndio no tile de mapa indicado.
	 * Só incendeia tiles dentro dos limites que sejam combustíveis ou terra
	 * limpa ({@code DIRT}), preservando centros de zona para não corromper sua
	 * estrutura de dados.
	 *
	 * @param xpos coordenada horizontal do tile no mapa
	 * @param ypos coordenada vertical do tile no mapa
	 */
	void startFire(int xpos, int ypos)
	{
		if (!city.testBounds(xpos, ypos))
			return;

		int t = city.getTile(xpos, ypos);
		if (!isCombustible(t) && t != DIRT)
			return;
		if (isZoneCenter(t))
			return;
		// Escolhe aleatoriamente um dos 4 quadros iniciais de animação do fogo
		city.setTile(xpos, ypos, (char)(FIRE + city.PRNG.nextInt(4)));
	}
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Implementa o sprite do avião comercial.
 * O avião surge quando a cidade possui um aeroporto ativo: primeiro realiza
 * a animação de decolagem, depois sobrevoa pontos aleatórios do mapa e pode
 * colidir no ar com outros aviões ou helicópteros (quando desastres estão
 * habilitados).
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> a posição
 * ({@link #x}, {@link #y}) e o destino ({@link #destX}, {@link #destY}) usam
 * unidades de 1/16 de tile. O avião segue o padrão Template Method definido em
 * {@link Sprite#move()}, implementando seu deslocamento em {@link #moveImpl()}.
 * Em caso de colisão aérea, {@link #explodeSprite()} define {@code frame = 0},
 * removendo o avião da simulação e criando uma explosão no local.</p>
 *
 * <p><strong>Quadros e tabela de velocidades:</strong> os quadros {@code 1..8}
 * representam as 8 direções da rosa dos ventos (N, NE, L, SE, S, SO, O, NO) e
 * os quadros {@code 9..11} representam a sequência de decolagem rumo ao Leste.
 * As tabelas {@link #CDx} e {@link #CDy} definem o passo por tick em 1/16 de
 * tile para cada quadro.</p>
 */
public class AirplaneSprite extends Sprite
{
	/** Coordenada X do ponto de destino atual (em 1/16 de tile). */
	int destX;
	/** Coordenada Y do ponto de destino atual (em 1/16 de tile). */
	int destY;

	// Tabela de velocidade por quadro (em 1/16 de tile por tick):
	//   Índice 0: não utilizado
	//   Índices 1..8: voo normal nas 8 direções (1=N, 2=NE, 3=L, 4=SE, 5=S, 6=SO, 7=O, 8=NO)
	//                 (8 unidades nos eixos cardeais e 6x6 nas diagonais para manter velocidade uniforme)
	//   Índices 9..11: animação de decolagem avançando para Leste (+8 em X, 0 em Y)
	static int [] CDx = { 0,  0,  6,  8,  6,  0, -6, -8, -6,  8,  8,  8 };
	static int [] CDy = { 0, -8, -6,  0,  6,  8,  6,  0, -6,  0,  0,  0 };

	/**
	 * Cria um novo avião posicionado no centro do tile informado (geralmente um
	 * aeroporto) e define sua direção inicial de decolagem.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile de origem
	 * @param ypos   coordenada vertical do tile de origem
	 */
	public AirplaneSprite(Micropolis engine, int xpos, int ypos)
	{
		super(engine, SpriteKind.AIR);
		// Posiciona no centro do tile (16 subunidades por tile + 8 de deslocamento central)
		this.x = xpos * 16 + 8;
		this.y = ypos * 16 + 8;
		this.width = 48;
		this.height = 48;
		this.offx = -24;
		this.offy = -24;

		this.destY = this.y;
		if (xpos > engine.getWidth()-20) {
			// Não há espaço suficiente a leste do aeroporto para decolar; inicia voando para oeste
			this.destX = x - 200;
			this.frame = 7;
		}
		else {
			// Espaço livre a leste: inicia a sequência de decolagem nos quadros 11 -> 10 -> 9 -> 3
			this.destX = x + 200;
			this.frame = 11;
		}
	}

	/**
	 * Atualiza a orientação, o destino, as colisões aéreas e a posição do avião
	 * a cada tick da simulação (gancho do padrão Template Method chamado por
	 * {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		int z = this.frame;

		// A cada 5 ciclos de animação, avança a decolagem ou corrige suavemente o rumo
		if (city.acycle % 5 == 0) {
			if (z > 8) { // o avião ainda está decolando (quadros 11, 10, 9)
				z--;
				if (z < 9) { z = 3; } // concluiu a decolagem: assume voo nivelado para Leste
				this.frame = z;
			}
			else { // segue gradualmente em direção ao destino atual
				int d = getDir(x, y, destX, destY);
				z = turnTo(z, d);
				this.frame = z;
			}
		}

		// Ao chegar próximo ao destino (distância de Manhattan < 50), sorteia novo ponto no mapa
		if (getDis(x, y, destX, destY) < 50) {		// chegou ao destino
			// A corrigir: o código original do Micropolis permitia destinos fora dos limites do mapa
			destX = city.PRNG.nextInt(city.getWidth()) * 16 + 8;
			destY = city.PRNG.nextInt(city.getHeight()) * 16 + 8;
		}

		// Se desastres estiverem ativados, verifica colisão com outros aviões ou helicópteros
		if (!city.noDisasters) {
			boolean explode = false;

			for (Sprite s : city.allSprites()) {
				if (s != this &&
					(s.kind == SpriteKind.AIR || s.kind == SpriteKind.COP) &&
					checkSpriteCollision(s))
				{
					s.explodeSprite();
					explode = true;
				}
			}
			if (explode) {
				explodeSprite();
			}
		}

		// Aplica o deslocamento correspondente ao quadro/direção atual
		this.x += CDx[z];
		this.y += CDy[z];
	}
}

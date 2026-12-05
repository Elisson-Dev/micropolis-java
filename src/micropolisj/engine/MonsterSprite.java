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
 * Implementa o sprite do monstro gigante (Godzilla), um dos desastres clássicos
 * do Micropolis. O monstro surge na cidade, marcha em direção ao ponto de maior
 * poluição, retorna depois ao ponto de origem e destrói tanto tiles quanto
 * veículos encontrados pelo caminho.
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> a posição
 * ({@link #x}, {@link #y}), o destino ({@link #destX}, {@link #destY}) e a
 * origem ({@link #origX}, {@link #origY}) usam unidades de 1/16 de tile.
 * Seguindo o padrão Template Method ({@link Sprite#move()} -&gt;
 * {@link #moveImpl()}), o monstro se encerra definindo {@code frame = 0} ao
 * retornar à origem ou ao sair dos limites do mapa.</p>
 *
 * <p><strong>Quadros e tabelas de direção/transição:</strong> o monstro utiliza
 * 16 quadros: os 12 primeiros agrupam 4 diagonais (NE, SE, SO, NO) com 3 passos
 * de caminhada cada (oscilando em vai-e-vem via {@link #step}), enquanto os
 * quadros {@code 13..16} são poses cardeais (N, L, S, O) de transição durante
 * as curvas. As tabelas {@link #Gx}/{@link #Gy} definem o deslocamento por
 * direção, {@link #ND1}/{@link #ND2} mapeiam a entrada nas poses de giro e
 * {@link #nn1}/{@link #nn2} escolhem a nova diagonal ao retomar a marcha.</p>
 *
 * <p><strong>Colisões e destruição:</strong> a cada passo, explode qualquer
 * avião ({@code AIR}), helicóptero ({@code COP}), navio ({@code SHI}) ou trem
 * ({@code TRA}) em alcance de colisão ({@link #checkSpriteCollision}) e esmaga
 * o tile atual com {@link #destroyTile(int, int)}.</p>
 */
public class MonsterSprite extends Sprite
{
	/** Contador regressivo de ticks desde o surgimento do monstro. */
	int count;
	/** Temporizador de espera (cooldown) entre rugidos consecutivos do monstro. */
	int soundCount;
	/** Coordenada X do destino atual (poluição máxima ou origem), em 1/16 de tile. */
	int destX;
	/** Coordenada Y do destino atual (poluição máxima ou origem), em 1/16 de tile. */
	int destY;
	/** Coordenada X inicial onde o monstro surgiu, usada na viagem de retorno. */
	int origX;
	/** Coordenada Y inicial onde o monstro surgiu, usada na viagem de retorno. */
	int origY;
	/** Sentido da animação pendular dos passos ({@code +1} ou {@code -1}) dentro de uma diagonal. */
	int step;
	/** Verdadeiro quando o monstro já atingiu o foco de poluição e está retornando para casa. */
	boolean flag; // verdadeiro se o monstro já estiver voltando para a origem

	// QUADROS DO MONSTRO (GODZILLA):
	//   1...3 : nordeste (d = 0, passos z = 0, 1, 2)
	//   4...6 : sudeste  (d = 1, passos z = 0, 1, 2)
	//   7...9 : sudoeste (d = 2, passos z = 0, 1, 2)
	//  10..12 : noroeste (d = 3, passos z = 0, 1, 2)
	//      13 : norte    (d = 4, z = 0 - quadro cardeal de transição/giro)
	//      14 : leste    (d = 4, z = 1 - quadro cardeal de transição/giro)
	//      15 : sul      (d = 4, z = 2 - quadro cardeal de transição/giro)
	//      16 : oeste    (d = 4, z = 3 - quadro cardeal de transição/giro)

	// Deslocamentos por tick (em 1/16 de tile) indexados por direção básica d:
	//   d=0 (NE: +2,-2), d=1 (SE: +2,+2), d=2 (SO: -2,+2), d=3 (NO: -2,-2), d=4 (girando: parado)
	static int [] Gx = { 2, 2, -2, -2, 0 };
	static int [] Gy = { -2, 2, 2, -2, 0 };

	// Tabelas de transição diagonal -> cardeal (para d = 0..3):
	//   ND1[d] e ND2[d] fornecem os dois índices cardeais z (0=N, 1=L, 2=S, 3=O) adjacentes à diagonal d
	static int [] ND1 = {  0, 1, 2, 3 };
	static int [] ND2 = {  1, 2, 3, 0 };
	// Tabelas de transição cardeal -> diagonal (para z2 = 0..3 -> N, L, S, O):
	//   nn1[z2] e nn2[z2] escolhem o quadro central (2=NE, 5=SE, 8=SO, 11=NO) de uma das duas diagonais vizinhas
	static int [] nn1 = {  2, 5, 8, 11 };
	static int [] nn2 = { 11, 2, 5,  8 };

	/**
	 * Cria o monstro no centro do tile indicado, orienta-o para o interior do
	 * mapa e define como primeiro destino o local de maior poluição da cidade.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile de origem
	 * @param ypos   coordenada vertical do tile de origem
	 */
	public MonsterSprite(Micropolis engine, int xpos, int ypos)
	{
		super(engine, SpriteKind.GOD);
		// Converte coordenada de tile para o centro da célula em 1/16 de tile
		this.x = xpos * 16 + 8;
		this.y = ypos * 16 + 8;
		this.width = 48;
		this.height = 48;
		this.offx = -24;
		this.offy = -24;

		this.origX = x;
		this.origY = y;

		// Escolhe a direção diagonal inicial apontando para o centro do mapa conforme o quadrante de origem
		this.frame = xpos > city.getWidth() / 2 ?
			(ypos > city.getHeight() / 2 ? 10 : 7) :
			(ypos > city.getHeight() / 2 ? 1 : 4);

		this.count = 1000;
		CityLocation p = city.getLocationOfMaxPollution();
		this.destX = p.x * 16 + 8;
		this.destY = p.y * 16 + 8;
		this.flag = false;
		this.step = 1;
	}

	/**
	 * Executa um passo da marcha, animação, mudança de direção, colisões e
	 * destruição de tiles do monstro (gancho do padrão Template Method chamado
	 * por {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		if (this.frame == 0) {
			return;
		}

		if (soundCount > 0) {
			soundCount--;
		}

		int d = (this.frame - 1) / 3;   // direção básica (0..3 = diagonais; 4 = giro cardeal)
		int z = (this.frame - 1) % 3;   // índice do passo na caminhada (válido apenas quando d < 4)

		if (d < 4) { // caminhando em uma das 4 diagonais (pode iniciar giro para N, S, L ou O)
			assert step == -1 || step == 1;
			// Alterna os quadros da passada em vai-e-vem (0 -> 1 -> 2 -> 1 -> 0)
			if (z == 2) step = -1;
			if (z == 0) step = 1;
			z += step;

			if (getDis(x, y, destX, destY) < 60) {

				// Chegou ao destino atual

				if (!flag) {
					// O destino era o centro de poluição;
					// agora inicia a marcha de retorno para a origem
					flag = true;
					destX = origX;
					destY = origY;
				}
				else {
					// O destino era a origem (origX, origY);
					// oculta e remove o sprite da simulação
					this.frame = 0;
					return;
				}
			}

			int c = getDir(x, y, destX, destY);
			c = (c - 1) / 2;   // converte a rosa dos ventos (1..8) em um dos 4 quadrantes (0..3)
			assert c >= 0 && c < 4;

			// Se o destino estiver em outro quadrante, sorteia a entrada em um quadro cardeal de giro
			if ((c != d) && city.PRNG.nextInt(11) == 0) {
				// Escolhe aleatoriamente para qual direção cardeal adjacente girar
				if (city.PRNG.nextInt(2) == 0) {
					z = ND1[d];
				}
				else {
					z = ND2[d];
				}
				d = 4;  // estado de transição/giro (quadros 13..16)

				if (soundCount == 0) {
					city.makeSound(x/16, y/16, Sound.MONSTER);
					soundCount = 50 + city.PRNG.nextInt(101);
				}
			}
		}
		else {
			// Em estado de transição cardeal (quadros 13..16): aguarda chance de retomar marcha diagonal
			assert this.frame >= 13 && this.frame <= 16;

			int z2 = (this.frame - 13) % 4;

			if (city.PRNG.nextInt(4) == 0) {
				int newFrame;
				if (city.PRNG.nextInt(2) == 0) {
					newFrame = nn1[z2];
				} else {
					newFrame = nn2[z2];
				}
				d = (newFrame-1) / 3;
				z = (newFrame-1) % 3;

				assert d < 4;
			}
			else {
				d = 4;
			}
		}

		// Reconstrói o número do quadro (1..16) a partir de d e z
		this.frame = ((d * 3) + z) + 1;

		assert this.frame >= 1 && this.frame <= 16;

		// Aplica o deslocamento correspondente à direção atual (parado quando d == 4)
		this.x += Gx[d];
		this.y += Gy[d];

		if (this.count > 0) {
			this.count--;
		}

		// Remove o monstro caso saia dos limites do mapa (condição legada sobre rio mantida desativada)
		int c = getChar(x, y);
		if (c == -1 ||
			(c == RIVER && this.count != 0 && false)
			) {
			this.frame = 0; // encerra o monstro
		}

		// Destrói qualquer veículo (avião, helicóptero, navio ou trem) atingido pelo monstro
		for (Sprite s : city.allSprites())
		{
			if (checkSpriteCollision(s) &&
				(s.kind == SpriteKind.AIR ||
				 s.kind == SpriteKind.COP ||
				 s.kind == SpriteKind.SHI ||
				 s.kind == SpriteKind.TRA)
				) {
				s.explodeSprite();
			}
		}

		// Esmaga o tile do mapa sob a posição atual do monstro
		destroyTile(x / 16, y / 16);
	}
}

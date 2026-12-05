// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Implementa o sprite do helicóptero de monitoramento.
 * O helicóptero surge quando a cidade possui um aeroporto ativo. Ele sobrevoa
 * a cidade reportando áreas com tráfego pesado e, ao esgotar seu tempo de
 * patrulha ({@link #count}), persegue monstros ou tornados ativos (ficando
 * sujeito a colisões com eles ou com aviões) ou retorna ao aeroporto de origem
 * para pousar.
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> todas as
 * posições ({@link #x}, {@link #y}, {@link #destX}, {@link #destY},
 * {@link #origX}, {@link #origY}) estão em unidades de 1/16 de tile. Seguindo o
 * padrão Template Method ({@link Sprite#move()} -&gt; {@link #moveImpl()}), o
 * helicóptero encerra seu ciclo definindo {@code frame = 0} ao pousar de volta
 * no aeroporto (ou quando explodido por colisão com outro sprite).</p>
 *
 * <p><strong>Tabela de velocidades:</strong> {@link #CDx} e {@link #CDy}
 * mapeiam as 8 direções (quadros {@code 1..8}) para deslocamentos de 5 unidades
 * nos eixos cardeais e 3x3 nas diagonais, tornando o helicóptero mais lento e
 * manobrável do que o avião.</p>
 */
public class HelicopterSprite extends Sprite
{
	/** Contador regressivo de ticks de patrulha antes de iniciar retorno ou perseguir desastres. */
	int count;
	/** Coordenada X do destino atual (em 1/16 de tile). */
	int destX;
	/** Coordenada Y do destino atual (em 1/16 de tile). */
	int destY;
	/** Coordenada X de origem (aeroporto) para retorno e pouso (em 1/16 de tile). */
	int origX;
	/** Coordenada Y de origem (aeroporto) para retorno e pouso (em 1/16 de tile). */
	int origY;

	// Tabela de velocidade por direção (em 1/16 de tile por tick):
	//   Índice 0: não utilizado
	//   Índices 1..8: 1=N, 2=NE, 3=L, 4=SE, 5=S, 6=SO, 7=O, 8=NO
	static int [] CDx = { 0,  0,  3,  5,  3,  0, -3, -5, -3 };
	static int [] CDy = { 0, -5, -3,  0,  3,  5,  3,  0, -3 };
	/** Intervalo em ticks de {@code acycle} para verificação de congestionamento sob o helicóptero. */
	static final int SOUND_FREQ = 200;

	/**
	 * Cria um helicóptero no centro do tile de origem (aeroporto), sorteia um
	 * destino inicial e inicia a patrulha voltado para o Sul ({@code frame = 5}).
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile de origem
	 * @param ypos   coordenada vertical do tile de origem
	 */
	public HelicopterSprite(Micropolis engine, int xpos, int ypos)
	{
		super(engine, SpriteKind.COP);
		// Converte coordenada de tile para o centro da célula em 1/16 de tile
		this.x = xpos * 16 + 8;
		this.y = ypos * 16 + 8;
		this.width = 32;
		this.height = 32;
		this.offx = -16;
		this.offy = -16;

		this.destX = city.PRNG.nextInt(city.getWidth()) * 16 + 8;
		this.destY = city.PRNG.nextInt(city.getHeight()) * 16 + 8;

		this.origX = x;
		this.origY = y;
		this.count = 1500;
		this.frame = 5;
	}

	/**
	 * Atualiza o estado da patrulha, reporta tráfego intenso e move o
	 * helicóptero em direção ao seu alvo (gancho do padrão Template Method
	 * chamado por {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		if (this.count > 0) {
			this.count--;
		}

		if (this.count == 0) {

			// Atrai o helicóptero para monstros e tornados ativos para aumentar a chance de explosão dramática
			if (city.hasSprite(SpriteKind.GOD)) {

				MonsterSprite monster = (MonsterSprite) city.getSprite(SpriteKind.GOD);
				this.destX = monster.x;
				this.destY = monster.y;

			}
			else if (city.hasSprite(SpriteKind.TOR)) {

				TornadoSprite tornado = (TornadoSprite) city.getSprite(SpriteKind.TOR);
				this.destX = tornado.x;
				this.destY = tornado.y;

			}
			else {
				// Sem desastres ativos: retorna ao aeroporto de origem
				this.destX = origX;
				this.destY = origY;
			}

			if (getDis(x, y, origX, origY) < 30) {
				// Chegou de volta ao aeroporto: pousa e remove o sprite da simulação
				this.frame = 0;
				return;
			}
		}

		if (city.acycle % SOUND_FREQ == 0) {
			// Envia relatório e efeito sonoro se estiver sobrevoando uma área com tráfego pesado
			int xpos = this.x / 16;
			int ypos = this.y / 16;

			if (city.getTrafficDensity(xpos, ypos) > 170 &&
				city.PRNG.nextInt(8) == 0)
			{
				city.sendMessageAt(MicropolisMessage.HEAVY_TRAFFIC_REPORT,
					xpos, ypos);
				city.makeSound(xpos, ypos, Sound.HEAVYTRAFFIC);
			}
		}

		// A cada 3 ciclos, gira gradualmente em 45 graus na direção do destino
		int z = this.frame;
		if (city.acycle % 3 == 0) {
			int d = getDir(x, y, destX, destY);
			z = turnTo(z, d);
			this.frame = z;
		}
		// Desloca o helicóptero conforme o quadro/rumo atual
		x += CDx[z];
		y += CDy[z];
	}
}

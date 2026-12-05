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
 * Implementa o sprite do navio cargueiro.
 * O navio surge quando a cidade possui um porto marítimo ativo e navega pelo
 * "canal" do rio ({@code CHANNEL}) gerado originalmente no terreno, passando
 * sob pontes e cruzamentos fluviais e dando meia-volta quando necessário.
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> a posição
 * ({@link #x}, {@link #y}) usa unidades de 1/16 de tile; a cada 9 ticks
 * ({@link #count}), após avançar 8 passos de 2 unidades (= 16 subunidades, isto
 * é, exatamente 1 tile), o navio reavalia o rumo consultando os tiles vizinhos.
 * Seguindo o padrão Template Method ({@link Sprite#move()} -&gt;
 * {@link #moveImpl()}), o navio é removido ({@code frame = 0}) ao sair dos
 * limites do mapa ou ao naufragar em obstáculos não navegáveis.</p>
 *
 * <p><strong>Tabelas de direção e navegação:</strong> os índices {@code 1..8}
 * seguem a rosa dos ventos (1=N, 2=NE, 3=L, 4=SE, 5=S, 6=SO, 7=O, 8=NO).
 * {@link #BDx}/{@link #BDy} especificam deslocamentos em <em>tiles</em> (±1)
 * para inspecionar células adjacentes; {@link #BPx}/{@link #BPy} definem a
 * velocidade em <em>1/16 de tile</em> (±2) por tick; e {@link #BtClrTab} lista
 * os tiles seguros para navegação. Caso o tile inspecionado não esteja em
 * {@code BtClrTab} e os desastres estejam habilitados, o navio explode
 * ({@link #explodeSprite()}) e destrói o tile ({@link #destroyTile(int, int)}).</p>
 */
public class ShipSprite extends Sprite
{
	// Deslocamento em TILES (±1) para inspecionar os 8 vizinhos (índice 0 não usado; 1=N..8=NO)
	static int [] BDx = {  0,  0,  1,  1,  1,  0, -1, -1, -1 };
	static int [] BDy = {  0, -1, -1,  0,  1,  1,  1,  0, -1 };
	// Velocidade em 1/16 de tile por tick (±2) para cada direção (8 passos = 1 tile completo)
	static int [] BPx = {  0,  0,  2,  2,  2,  0, -2, -2, -2 };
	static int [] BPy = {  0, -2, -2,  0,  2,  2,  2,  0, -2 };
	// Tabela de tiles navegáveis/seguros que não causam naufrágio (rio, canal, fiação/trilhos sobre água e pontes)
	static int [] BtClrTab = { RIVER, CHANNEL, POWERBASE, POWERBASE+1,
			RAILBASE, RAILBASE+1, BRWH, BRWV };

	/** Rumo desejado (1..8) para o qual o navio está girando ou navegando. */
	int newDir;
	/** Contador de ticks até a próxima decisão de navegação (recarregado em 9). */
	int count;
	/** Contador regressivo entre eventuais toques de buzina do navio. */
	int soundCount;

	/** Rumo inicial ao surgir pela borda norte do mapa (navega para o Sul = 5). */
	public static final int NORTH_EDGE = 5;
	/** Rumo inicial ao surgir pela borda leste do mapa (navega para o Oeste = 7). */
	public static final int EAST_EDGE = 7;
	/** Rumo inicial ao surgir pela borda sul do mapa (navega para o Norte = 1). */
	public static final int SOUTH_EDGE = 1;
	/** Rumo inicial ao surgir pela borda oeste do mapa (navega para o Leste = 3). */
	public static final int WEST_EDGE = 3;

	/**
	 * Cria um navio cargueiro posicionado no centro do tile indicado e
	 * orientado segundo a borda de entrada fornecida.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile inicial
	 * @param ypos   coordenada vertical do tile inicial
	 * @param edge   direção inicial de navegação (ex.: {@link #NORTH_EDGE}, {@link #WEST_EDGE})
	 */
	public ShipSprite(Micropolis engine, int xpos, int ypos, int edge)
	{
		super(engine, SpriteKind.SHI);
		// Posiciona no centro do tile em coordenadas de 1/16 de tile
		this.x = xpos * 16 + 8;
		this.y = ypos * 16 + 8;
		this.width = 48;
		this.height = 48;
		this.offx = -24;
		this.offy = -24;
		this.frame = edge;
		this.newDir = edge;
		// dir armazena a direção proibida de retorno imediato; 10 significa sem restrição inicial
		this.dir = 10;
		this.count = 1;
	}

	/**
	 * Executa a buzina periódica, a escolha de rota pelo canal fluvial, o
	 * avanço do navio e a detecção de saída do mapa ou naufrágio (gancho do
	 * padrão Template Method chamado por {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		int t = RIVER;

		// Periodicamente (a cada 200 ticks), há 25% de chance de soar a buzina do navio
		this.soundCount--;
		if (this.soundCount <= 0) {
			if (city.PRNG.nextInt(4) == 0) {
				city.makeSound(x/16,y/16,Sound.HONKHONK_LOW);
			}
			this.soundCount = 200;
		}

		// A cada 9 ticks, gira em direção a newDir ou escolhe o próximo tile navegável
		this.count--;
		if (this.count <= 0) {
			this.count = 9;
			if (this.newDir != this.frame) {
				// Ainda não terminou de virar: gira um passo de 45 graus e aguarda
				this.frame = turnTo(this.frame, this.newDir);
				return;
			}
			// Varre as 8 direções a partir de um índice inicial aleatório para evitar viés
			int tem = city.PRNG.nextInt(8);
			int pem;
			for (pem = tem; pem < (tem + 8); pem++) {
				int z = (pem % 8) + 1;
				// Evita voltar imediatamente pela direção de onde acabou de vir
				if (z == this.dir)
					continue;
	
				int xpos = this.x / 16 + BDx[z];
				int ypos = this.y / 16 + BDy[z];
	
				if (city.testBounds(xpos, ypos)) {
					t = city.getTile(xpos, ypos);
					// Aceita canal fluvial, pontes rodoviárias ou travessias retas sob trilhos/energia
					if ((t == CHANNEL) || (t == BRWH) || (t == BRWV) ||
						tryOther(t, this.dir, z))
					{
						this.newDir = z;
						this.frame = turnTo(this.frame, this.newDir);
						// Registra a direção oposta (+4 na rosa dos ventos) para não dar meia-volta logo em seguida
						this.dir = z + 4;
						if (this.dir > 8) { this.dir -= 8; }
						break;
					}
				}
			}
	
			// Se nenhum vizinho navegável foi encontrado, libera a restrição de retorno e sorteia novo rumo
			if (pem == (tem + 8)) {
				this.dir = 10;
				this.newDir = city.PRNG.nextInt(8)+1;
			}
		}
		else {
			// Entre decisões de rota, avança somente quando o casco já está alinhado com newDir
			int z = this.frame;
			if (z == this.newDir) {
				this.x += BPx[z];
				this.y += BPy[z];
			}
		}

		// Se o navio saiu dos limites do mapa, remove-o da simulação
		if (!spriteInBounds()) {
			this.frame = 0;
			return;
		}

		// Verifica se o último tile avaliado está na tabela de tiles seguros para navegação
		boolean found = false;
		for (int z : BtClrTab) {
			if (t == z) {
				found = true;
			}
		}
		if (!found) {
			// Obstáculo não navegável: se desastres estiverem ativos, naufraga e destrói o tile
			if (!city.noDisasters) {
			explodeSprite();
			destroyTile(x/16, y/16);
			}
		}
	}

	/**
	 * Verifica se o navio pode atravessar um tile de linha de energia ou ferrovia
	 * sobre a água. A travessia só é permitida mantendo-se em linha reta (isto é,
	 * {@code newDir} sendo exatamente a direção oposta à direção de origem
	 * {@code oldDir}).
	 *
	 * @param tile   código do tile candidato
	 * @param oldDir direção de retorno proibida (oposta ao rumo atual)
	 * @param newDir direção candidata (1 a 8)
	 * @return {@code true} se o tile puder ser atravessado em linha reta
	 */
	boolean tryOther(int tile, int oldDir, int newDir)
	{
		// Calcula o rumo reto (oposto a oldDir na rosa dos ventos de 8 pontos)
		int z = oldDir + 4;
		if (z > 8) z -= 8;
		if (newDir != z) return false;

		return (tile == POWERBASE || tile == POWERBASE+1 ||
			tile == RAILBASE || tile == RAILBASE+1);
	}

	/**
	 * Verifica se a posição atual do navio (convertida de 1/16 de tile para
	 * coordenadas de tile) ainda está dentro dos limites do mapa.
	 *
	 * @return {@code true} se o navio estiver dentro do mapa
	 */
	boolean spriteInBounds()
	{
		int xpos = x / 16;
		int ypos = y / 16;
		return city.testBounds(xpos, ypos);
	}
}

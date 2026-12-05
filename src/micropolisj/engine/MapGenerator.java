// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.*;

import static micropolisj.engine.TileConstants.*;

/**
 * Gerador procedural de terrenos aleatórios para novas cidades do MicropolisJ.
 *
 * <p>O pipeline de geração combina diferentes técnicas clássicas de geração procedural:
 * <ol>
 *   <li><b>Base continental ou ilha</b>: começa com um mapa plano de terra ({@code DIRT})
 *       ou com uma ilha cercada por água ({@link #makeNakedIsland()}), cuja costa é
 *       esculpida com carimbos circulares de água e distribuição aleatória enviesada
 *       ({@link #erand(int)}).</li>
 *   <li><b>Sistema fluvial</b>: a partir de um ponto interior aleatório
 *       ({@link #getRandStart()}), traça dois ramos opostos de rio largo (com canal
 *       navegável {@code CHANNEL} no eixo central, necessário para navios e pontes
 *       levadiças) e um afluente mais estreito usando caminhada direcionada com curvas
 *       ({@link #doRivers()}).</li>
 *   <li><b>Lagos</b>: espalha agrupamentos de poças/lagos combinando carimbos pequenos
 *       e grandes de água ({@link #makeLakes()}).</li>
 *   <li><b>Suavização de margens (<em>autotiling</em>)</b>: converte os tiles provisórios
 *       de margem ({@code REDGE}) em peças de margem orientadas conforme a máscara de 4 bits
 *       dos vizinhos ({@link #smoothRiver()}).</li>
 *   <li><b>Florestas</b>: lança múltiplos passeios aleatórios em 8 direções plantando
 *       árvores sobre terra limpa ({@link #treeSplash(int, int)}) e executa duas passadas
 *       de suavização de bordas ({@link #smoothTrees()}).</li>
 * </ol>
 */
public class MapGenerator
{
	/** Referência ao motor da cidade onde o terreno será gerado. */
	Micropolis engine;
	/** Referência direta à matriz bidimensional de tiles {@code map[y][x]} da cidade. */
	char [][] map;
	/** Gerador pseudoaleatório semeado em {@link #generateMap(long)} para reprodutibilidade. */
	Random PRNG;

	/**
	 * Três políticas que controlam se o novo mapa será gerado como uma ilha
	 * cercada por água.
	 */
	static enum CreateIsland
	{
		/** Nunca gera o mapa como ilha (sempre terreno continental com rios/lagos). */
		NEVER,
		/** Sempre inicia o terreno a partir de uma ilha cercada por água. */
		ALWAYS,
		/** Raramente gera uma ilha pura (10% de chance; nos demais 90%, gera continente). */
		SELDOM;   // SELDOM == 10% das vezes
	}
	/** Política atual de criação de ilhas (padrão: {@link CreateIsland#SELDOM}). */
	CreateIsland createIsland = CreateIsland.SELDOM;

	/**
	 * Inicializa o gerador de mapas associado à instância do motor {@link Micropolis}.
	 *
	 * @param engine motor cuja matriz {@code map} será preenchida.
	 */
	public MapGenerator(Micropolis engine)
	{
		assert engine != null;
		this.engine = engine;
		this.map = engine.map;
	}

	/** Retorna a largura do mapa em tiles. */
	private int getWidth()
	{
		return map[0].length;
	}

	/** Retorna a altura do mapa em tiles. */
	private int getHeight()
	{
		return map.length;
	}

	/**
	 * Gera um novo terreno aleatório sorteando uma semente a partir de
	 * {@link Micropolis#DEFAULT_PRNG}.
	 */
	public void generateNewCity()
	{
		long r = Micropolis.DEFAULT_PRNG.nextLong();
		generateSomeCity(r);
	}

	/**
	 * Gera um terreno determinístico a partir da semente {@code r} e notifica
	 * os observadores da interface que o mapa inteiro foi alterado.
	 *
	 * @param r semente do gerador pseudoaleatório.
	 */
	public void generateSomeCity(long r)
	{
		generateMap(r);
		engine.fireWholeMapChanged();
	}

	/**
	 * Nível de geração de árvores/florestas.
	 * Se positivo, determina (aproximadamente) a quantidade de focos de floresta.
	 * Se negativo, a quantidade é escolhida aleatoriamente.
	 * Se zero, nenhuma árvore é gerada.
	 */
	int treeLevel = -1; // nível para criação de árvores

	/**
	 * Nível de sinuosidade dos rios: {@code -1} = automático, {@code 0} = sem rios,
	 * {@code > 0} = controla a intensidade das curvas.
	 */
	int curveLevel = -1; // nível de curvatura dos rios; -1==auto, 0==nenhum, >0==nível

	/**
	 * Nível de criação de lagos: {@code -1} = automático, {@code 0} = sem lagos,
	 * {@code > 0} = proporcional à quantidade de lagos gerados.
	 */
	int lakeLevel = -1; // nível de criação de lagos; -1==auto, 0==nenhum, >0==nível

	/**
	 * Executa o pipeline completo de geração procedural do mapa a partir da semente {@code r}.
	 *
	 * <p>No modo {@link CreateIsland#SELDOM}, há 10% de chance de gerar uma ilha simples
	 * (sem rios internos nem lagos extras) via {@link #makeIsland()}. Nos demais casos,
	 * limpa o mapa (ou constrói uma ilha nua em {@link CreateIsland#ALWAYS}) e aplica em
	 * sequência rios, lagos, suavização de margens e florestas conforme os níveis configurados.
	 *
	 * @param r semente para inicializar {@link #PRNG}.
	 */
	void generateMap(long r)
	{
		PRNG = new Random(r);

		if (createIsland == CreateIsland.SELDOM)
		{
			if (PRNG.nextInt(100) < 10) // 10% de chance de gerar uma ilha pura
			{
				makeIsland();
				return;
			}
		}

		if (createIsland == CreateIsland.ALWAYS)
		{
			makeNakedIsland();
		}
		else
		{
			clearMap();
		}

		getRandStart();

		if (curveLevel != 0)
		{
			doRivers();
		}

		if (lakeLevel != 0)
		{
			makeLakes();
		}

		smoothRiver();

		if (treeLevel != 0)
		{
			doTrees();
		}
	}

	/**
	 * Gera uma ilha completa: cria o contorno costeiro bruto, suaviza todas as
	 * margens de água e espalha florestas sobre o interior de terra.
	 */
	private void makeIsland()
	{
		makeNakedIsland();
		smoothRiver();
		doTrees();
	}

	/**
	 * Sorteia um inteiro no intervalo {@code [0, limit - 1]} com distribuição
	 * triangular enviesada para valores menores, tomando o mínimo de dois sorteios
	 * uniformes independentes.
	 *
	 * <p>Esse viés concentra os recortes costeiros perto das bordas do mapa,
	 * gerando enseadas mais naturais sem invadir excessivamente o centro da ilha.
	 *
	 * @param limit limite superior exclusivo do sorteio.
	 * @return valor aleatório enviesado próximo de zero.
	 */
	private int erand(int limit)
	{
		return Math.min(
			PRNG.nextInt(limit),
			PRNG.nextInt(limit)
			);
	}

	/**
	 * Constrói o formato bruto de uma ilha (sem suavização nem vegetação).
	 *
	 * <p>Primeiro preenche todo o mapa com água ({@code RIVER}) e cria um retângulo
	 * interior de terra ({@code DIRT}) com margem de 5 tiles em cada borda. Em seguida,
	 * percorre as 4 bordas aplicando carimbos grandes ({@link #BRivPlop()}) em profundidades
	 * variáveis via {@link #erand(int)} e carimbos pequenos ({@link #SRivPlop()}) na periferia,
	 * esculpindo um litoral irregular.
	 */
	private void makeNakedIsland()
	{
		final int ISLAND_RADIUS = 18;
		final int WORLD_X = getWidth();
		final int WORLD_Y = getHeight();

		// Preenche todo o mapa inicialmente com água
		for (int y = 0; y < WORLD_Y; y++)
		{
			for (int x = 0; x < WORLD_X; x++)
			{
				map[y][x] = RIVER;
			}
		}

		// Define o núcleo retangular de terra afastado 5 tiles das bordas
		for (int y = 5; y < WORLD_Y - 5; y++)
		{
			for (int x = 5; x < WORLD_X - 5; x++)
			{
				map[y][x] = DIRT;
			}
		}

		// Esculpe recortes orgânicos nas costas Norte e Sul
		for (int x = 0; x < WORLD_X - 5; x += 2)
		{
			mapX = x;
			mapY = erand(ISLAND_RADIUS+1);
			BRivPlop();
			mapY = (WORLD_Y - 10) - erand(ISLAND_RADIUS+1);
			BRivPlop();
			mapY = 0;
			SRivPlop();
			mapY = WORLD_Y - 6;
			SRivPlop();
		}

		// Esculpe recortes orgânicos nas costas Oeste e Leste
		for (int y = 0; y < WORLD_Y - 5; y += 2)
		{
			mapY = y;
			mapX = erand(ISLAND_RADIUS+1);
			BRivPlop();
			mapX = (WORLD_X - 10) - erand(ISLAND_RADIUS+1);
			BRivPlop();
			mapX = 0;
			SRivPlop();
			mapX = (WORLD_X - 6);
			SRivPlop();
		}
	}

	/**
	 * Preenche toda a matriz do mapa com terra limpa ({@code DIRT}).
	 */
	private void clearMap()
	{
		for (int y = 0; y < map.length; y++)
		{
			for (int x = 0; x < map[y].length; x++)
			{
				map[y][x] = DIRT;
			}
		}
	}

	/** Coordenada X do ponto central inicial onde os rios se ramificam. */
	int xStart;
	/** Coordenada Y do ponto central inicial onde os rios se ramificam. */
	int yStart;
	/** Coordenada X atual do cursor de desenho procedural. */
	int mapX;
	/** Coordenada Y atual do cursor de desenho procedural. */
	int mapY;
	/** Direção atual de avanço do rio (índice de 0 a 7 em {@link #DIRECTION_TABX}/{@link #DIRECTION_TABY}). */
	int dir;
	/** Direção predominante (eixo principal) para a qual o rio tende a retornar após curvas. */
	int lastDir;

	/**
	 * Sorteia o ponto inicial {@code (xStart, yStart)} do sistema fluvial na região
	 * interior do mapa, mantendo folga em relação às bordas para que os rios atravessem
	 * boa parte do território.
	 */
	private void getRandStart()
	{
		xStart = 40 + PRNG.nextInt(getWidth() - 79);
		yStart = 33 + PRNG.nextInt(getHeight() - 66);

		mapX = xStart;
		mapY = yStart;
	}

	/**
	 * Gera agrupamentos de lagos em posições aleatórias afastadas das bordas do mapa.
	 *
	 * <p>Cada lago é composto por 2 a 14 carimbos sobrepostos em torno de um centro
	 * sorteado, usando 80% de carimbos pequenos ({@link #SRivPlop()}) e 20% de carimbos
	 * grandes ({@link #BRivPlop()}) para produzir contornos irregulares.
	 */
	private void makeLakes()
	{
		int lim1;
		if (lakeLevel < 0)
			lim1 = PRNG.nextInt(11);
		else
			lim1 = lakeLevel / 2;

		for (int t = 0; t < lim1; t++)
		{
			int x = PRNG.nextInt(getWidth() - 20) + 10;
			int y = PRNG.nextInt(getHeight() - 19) + 10;
			int lim2 = PRNG.nextInt(13) + 2;

			for (int z = 0; z < lim2; z++)
			{
				mapX = x - 6 + PRNG.nextInt(13);
				mapY = y - 6 + PRNG.nextInt(13);

				if (PRNG.nextInt(5) != 0)
					SRivPlop();
				else
					BRivPlop();
			}
		}
	}

	/**
	 * Traça o sistema fluvial completo a partir de {@code (xStart, yStart)}:
	 * <ol>
	 *   <li>um ramo de rio largo ({@link #doBRiv()}) em uma direção inicial {@code 0..3};</li>
	 *   <li>um segundo ramo de rio largo na direção exatamente oposta ({@code lastDir ^ 4}
	 *       inverte o ângulo em 180 graus na rosa de 8 direções), formando um rio contínuo
	 *       de ponta a ponta do mapa;</li>
	 *   <li>um afluente estreito ({@link #doSRiv()}) partindo da mesma junção em uma nova
	 *       direção aleatória.</li>
	 * </ol>
	 */
	private void doRivers()
	{
		dir = lastDir = PRNG.nextInt(4);
		doBRiv();

		mapX = xStart;
		mapY = yStart;
		dir = lastDir = lastDir ^ 4;
		doBRiv();

		mapX = xStart;
		mapY = yStart;
		lastDir = PRNG.nextInt(4);
		doSRiv();
	}

	/**
	 * Traça um trecho de rio largo até alcançar a borda do mapa, aplicando o carimbo
	 * 9x9 ({@link #BRivPlop()}) a cada passo.
	 *
	 * <p>A sinuosidade é controlada pelos limiares {@code r1} e {@code r2} derivados
	 * de {@link #curveLevel}: ocasionalmente a direção é realinhada ao eixo principal
	 * {@link #lastDir}, e nos demais passos pode girar +45 ou -45 graus ({@code dir++} /
	 * {@code dir--}), produzindo meandros suaves sem dar voltas fechadas.
	 */
	private void doBRiv()
	{
		int r1, r2;
		if (curveLevel < 0)
		{
			r1 = 100;
			r2 = 200;
		}
		else
		{
			r1 = curveLevel + 10;
			r2 = curveLevel + 100;
		}

		while (engine.testBounds(mapX + 4, mapY + 4))
		{
			BRivPlop();
			if (PRNG.nextInt(r1+1) < 10)
			{
				dir = lastDir;
			}
			else
			{
				if (PRNG.nextInt(r2+1) > 90)
				{
					dir++;
				}
				if (PRNG.nextInt(r2+1) > 90)
				{
					dir--;
				}
			}
			moveMap(dir);
		}
	}

	/**
	 * Traça um trecho de rio estreito (afluente) até alcançar a borda do mapa,
	 * aplicando o carimbo 6x6 ({@link #SRivPlop()}) com o mesmo controle de curvas
	 * de {@link #doBRiv()}.
	 */
	private void doSRiv()
	{
		int r1, r2;
		if (curveLevel < 0)
		{
			r1 = 100;
			r2 = 200;
		}
		else
		{
			r1 = curveLevel + 10;
			r2 = curveLevel + 100;
		}

		while (engine.testBounds(mapX + 3, mapY + 3))
		{
			SRivPlop();
			if (PRNG.nextInt(r1+1) < 10)
			{
				dir = lastDir;
			}
			else
			{
				if (PRNG.nextInt(r2+1) > 90)
				{
					dir++;
				}
				if (PRNG.nextInt(r2+1) > 90)
				{
					dir--;
				}
			}
			moveMap(dir);
		}
	}

	/**
	 * Matriz de carimbo 9x9 para rios largos e recortes costeiros profundos.
	 * Legenda dos valores de tile: {@code 0} = transparente (não altera),
	 * {@code 2} = {@code RIVER} (água), {@code 3} = {@code REDGE} (margem provisória),
	 * {@code 4} = {@code CHANNEL} (eixo central navegável para navios e pontes levadiças).
	 */
	static final char [][] BRMatrix = new char[][] {
			{ 0, 0, 0, 3, 3, 3, 0, 0, 0 },
			{ 0, 0, 3, 2, 2, 2, 3, 0, 0 },
			{ 0, 3, 2, 2, 2, 2, 2, 3, 0 },
			{ 3, 2, 2, 2, 2, 2, 2, 2, 3 },
			{ 3, 2, 2, 2, 4, 2, 2, 2, 3 },
			{ 3, 2, 2, 2, 2, 2, 2, 2, 3 },
			{ 0, 3, 2, 2, 2, 2, 2, 3, 0 },
			{ 0, 0, 3, 2, 2, 2, 3, 0, 0 },
			{ 0, 0, 0, 3, 3, 3, 0, 0, 0 }
			};

	/**
	 * Aplica o carimbo de rio largo ({@link #BRMatrix}) na posição atual {@code (mapX, mapY)}.
	 */
	private void BRivPlop()
	{
		for (int x = 0; x < 9; x++)
		{
			for (int y = 0; y < 9; y++)
			{
				putOnMap(BRMatrix[y][x], x, y);
			}
		}
	}

	/**
	 * Matriz de carimbo 6x6 para rios estreitos, lagos e detalhes costeiros
	 * (contém apenas {@code RIVER = 2} e {@code REDGE = 3}, sem canal navegável).
	 */
	static final char [][] SRMatrix = new char[][] {
			{ 0, 0, 3, 3, 0, 0 },
			{ 0, 3, 2, 2, 3, 0 },
			{ 3, 2, 2, 2, 2, 3 },
			{ 3, 2, 2, 2, 2, 3 },
			{ 0, 3, 2, 2, 3, 0 },
			{ 0, 0, 3, 3, 0, 0 }
			};

	/**
	 * Aplica o carimbo de rio estreito ({@link #SRMatrix}) na posição atual {@code (mapX, mapY)}.
	 */
	private void SRivPlop()
	{
		for (int x = 0; x < 6; x++)
		{
			for (int y = 0; y < 6; y++)
			{
				putOnMap(SRMatrix[y][x], x, y);
			}
		}
	}

	/**
	 * Grava um tile de água/margem em {@code (mapX + xoff, mapY + yoff)} respeitando
	 * a hierarquia de sobreposição dos carimbos fluviais:
	 * {@code CHANNEL} nunca é sobrescrito, e {@code RIVER} só pode ser promovido para
	 * {@code CHANNEL} (evitando que margens {@code REDGE} de carimbos vizinhos cortem
	 * o leito do rio).
	 *
	 * @param mapChar valor do tile na matriz do carimbo ({@code 0} é ignorado).
	 * @param xoff deslocamento X dentro do carimbo.
	 * @param yoff deslocamento Y dentro do carimbo.
	 */
	private void putOnMap(char mapChar, int xoff, int yoff)
	{
		if (mapChar == 0)
			return;

		int xloc = mapX + xoff;
		int yloc = mapY + yoff;

		if (!engine.testBounds(xloc, yloc))
			return;

		char tmp = map[yloc][xloc];
		if (tmp != DIRT)
		{
			tmp &= LOMASK;
			if (tmp == RIVER && mapChar != CHANNEL)
				return;
			if (tmp == CHANNEL)
				return;
		}
		map[yloc][xloc] = mapChar;
	}

	/**
	 * Tabela de consulta (<em>lookup table</em>) para suavização de margens de rios
	 * ({@link #smoothRiver()}). Indexada por uma máscara de 4 bits indicando quais dos
	 * 4 vizinhos ortogonais ({@code DX/DY}: Oeste, Sul, Leste, Norte) são água.
	 */
	static final char [] REdTab = new char[] {
		RIVEDGE + 8, RIVEDGE + 8, RIVEDGE + 12, RIVEDGE + 10,
		RIVEDGE + 0, RIVER,       RIVEDGE + 14, RIVEDGE + 12,
		RIVEDGE + 4, RIVEDGE + 6, RIVER,        RIVEDGE + 8,
		RIVEDGE + 2, RIVEDGE + 4, RIVEDGE + 0,  RIVER
		};

	/**
	 * Executa o algoritmo de <em>autotiling</em> das margens de água: percorre todo o
	 * mapa e substitui cada tile provisório {@code REDGE} pela peça de margem adequada
	 * em {@link #REdTab}, de acordo com os 4 vizinhos ortogonais que não são terra nem
	 * floresta. Quando o resultado continua sendo margem (não {@code RIVER}), aplica
	 * aleatoriamente ({@code 50%}) o incremento {@code temp++} para variar a textura.
	 */
	private void smoothRiver()
	{
		for (int mapY = 0; mapY < map.length; mapY++)
		{
			for (int mapX = 0; mapX < map[mapY].length; mapX++)
			{
				if (map[mapY][mapX] == REDGE)
				{
					int bitindex = 0;

					// Monta a máscara de 4 bits verificando vizinhos aquáticos em Oeste, Sul, Leste, Norte
					for (int z = 0; z < 4; z++)
					{
						bitindex <<= 1;
						int xtem = mapX + DX[z];
						int ytem = mapY + DY[z];
						if (engine.testBounds(xtem, ytem) &&
							((map[ytem][xtem] & LOMASK) != DIRT) &&
							(((map[ytem][xtem] & LOMASK) < WOODS_LOW) ||
							((map[ytem][xtem] & LOMASK) > WOODS_HIGH)))
						{
							bitindex |= 1;
						}
					}

					char temp = REdTab[bitindex & 15];
					if ((temp != RIVER) && PRNG.nextInt(2) != 0)
						temp++;
					map[mapY][mapX] = temp;
				}
			}
		}
	}

	/**
	 * Gera as florestas do mapa lançando diversos focos de dispersão aleatória
	 * ({@link #treeSplash(int, int)}) e executando duas passadas consecutivas de
	 * {@link #smoothTrees()} para remover árvores isoladas e arredondar as bordas.
	 */
	private void doTrees()
	{
		int amount;

		if (treeLevel < 0)
		{
			amount = PRNG.nextInt(101) + 50;
		}
		else
		{
			amount = treeLevel + 3;
		}

		for (int x = 0; x < amount; x++)
		{
			int xloc = PRNG.nextInt(getWidth());
			int yloc = PRNG.nextInt(getHeight());
			treeSplash(xloc, yloc);
		}

		smoothTrees();
		smoothTrees();
	}

	/**
	 * Cria uma mancha orgânica de floresta por meio de um passeio aleatório
	 * (<em>random walk</em>) em 8 direções a partir de {@code (xloc, yloc)}.
	 *
	 * <p>A cada passo, planta um tile {@code WOODS} apenas se a célula atual for
	 * terra limpa ({@code DIRT}), preservando rios, margens e áreas já preenchidas.
	 * O passeio termina ao completar {@code dis} passos ou ao sair dos limites do mapa.
	 *
	 * @param xloc coordenada X inicial da mancha de floresta.
	 * @param yloc coordenada Y inicial da mancha de floresta.
	 */
	private void treeSplash(int xloc, int yloc)
	{
		int dis;
		if (treeLevel < 0)
		{
			dis = PRNG.nextInt(151) + 50;
		}
		else
		{
			dis = PRNG.nextInt(101 + (treeLevel*2)) + 50;
		}

		mapX = xloc;
		mapY = yloc;

		for (int z = 0; z < dis; z++)
		{
			int dir = PRNG.nextInt(8);
			moveMap(dir);

			if (!engine.testBounds(mapX, mapY))
				return;

			if ((map[mapY][mapX] & LOMASK) == DIRT)
			{
				map[mapY][mapX] = WOODS;
			}
		}
	}

	/** Deslocamentos X da rosa de 8 direções (N, NE, L, SE, S, SO, O, NO). */
	static final int [] DIRECTION_TABX = new int[] {  0,  1,  1,  1,  0, -1, -1, -1 };
	/** Deslocamentos Y da rosa de 8 direções (N, NE, L, SE, S, SO, O, NO). */
	static final int [] DIRECTION_TABY = new int[] { -1, -1,  0,  1,  1,  1,  0, -1 };

	/**
	 * Move o cursor {@code (mapX, mapY)} em 1 célula na direção {@code dir}
	 * (normalizada módulo 8 via máscara {@code & 7}).
	 *
	 * @param dir índice de direção na rosa dos ventos de 8 direções.
	 */
	private void moveMap(int dir)
	{
		dir = dir & 7;
		mapX += DIRECTION_TABX[dir];
		mapY += DIRECTION_TABY[dir];
	}

	/** Deslocamentos X dos 4 vizinhos ortogonais usados no autotiling (Oeste, Sul, Leste, Norte). */
	static final int [] DX = new int[] { -1, 0, 1, 0 };
	/** Deslocamentos Y dos 4 vizinhos ortogonais usados no autotiling (Oeste, Sul, Leste, Norte). */
	static final int [] DY = new int[] { 0, 1, 0, -1 };
	/**
	 * Tabela de consulta para suavização de bordas de floresta ({@link #smoothTrees()}).
	 * Combinações esparsas resultam em {@code 0} ({@code DIRT}), removendo árvores isoladas;
	 * combinações contíguas selecionam a peça de borda ou {@code WOODS} (37) no miolo.
	 */
	static final char [] TEdTab = new char[] {
			0, 0, 0, 34,
			0, 0, 36, 35,
			0, 32, 0, 33,
			30, 31, 29, 37
		};

	/**
	 * Suaviza as bordas das florestas por <em>autotiling</em>: para cada tile de árvore,
	 * calcula a máscara de 4 bits dos vizinhos arborizados e consulta {@link #TEdTab}.
	 * Árvores isoladas ou pontas finas viram {@code DIRT} ({@code 0}); bordas válidas
	 * alternam entre dois conjuntos gráficos em padrão xadrez ({@code temp -= 8} quando
	 * {@code mapX + mapY} é ímpar) para reduzir repetição visual.
	 */
	private void smoothTrees()
	{
		for (int mapY = 0; mapY < map.length; mapY++)
		{
			for (int mapX = 0; mapX < map[mapY].length; mapX++)
			{
				if (isTree(map[mapY][mapX]))
				{
					int bitindex = 0;
					for (int z = 0; z < 4; z++)
					{
						bitindex <<= 1;
						int xtem = mapX + DX[z];
						int ytem = mapY + DY[z];
						if (engine.testBounds(xtem, ytem) &&
							isTree(map[ytem][xtem]))
						{
							bitindex |= 1;
						}
					}
					char temp = TEdTab[bitindex & 15];
					if (temp != 0)
					{
						if (temp != WOODS)
						{
							// Alterna variante visual da borda da mata em padrão xadrez
							if (((mapX + mapY) & 1) != 0)
							{
								temp -= 8;
							}
						}
						map[mapY][mapX] = temp;
					}
					else
					{
						// Remove árvore isolada/sem suporte convertendo-a em DIRT (0)
						map[mapY][mapX] = temp;
					}
				}
			}
		}
	}

}

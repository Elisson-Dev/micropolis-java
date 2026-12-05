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
 * Estratégia concreta de {@link TileBehavior} responsável por simular tiles de
 * terreno dinâmico, infraestrutura de transporte e efeitos de desastres.
 *
 * <p>Enquanto {@link MapScanner} concentra a simulação das zonas urbanas e grandes
 * edificações, {@code TerrainBehavior} trata células individuais que evoluem de
 * forma autônoma durante a varredura do mapa:
 * <ul>
 *   <li>propagação e extinção de incêndios ({@link B#FIRE});</li>
 *   <li>avanço e recuo de enchentes ({@link B#FLOOD});</li>
 *   <li>decaimento lento de áreas radioativas ({@link B#RADIOACTIVE});</li>
 *   <li>deterioração de estradas/ferrovias, atualização visual de tráfego e
 *       operação de pontes levadiças ({@link B#ROAD} e {@link B#RAIL});</li>
 *   <li>conversão de explosões animadas em entulho ({@link B#EXPLOSION}).</li>
 * </ul>
 *
 * @see TileBehavior
 * @see MapScanner
 */
class TerrainBehavior extends TileBehavior
{
	/** Estratégia específica de terreno associada a esta instância. */
	final B behavior;

	/**
	 * Constrói um comportamento de terreno vinculado à cidade e ao tipo de regra.
	 *
	 * @param city instância do motor de simulação da cidade.
	 * @param behavior variante de comportamento definida em {@link B}.
	 */
	TerrainBehavior(Micropolis city, B behavior)
	{
		super(city);
		this.behavior = behavior;
	}

	/**
	 * Enumeração das estratégias de simulação de terreno, vias e desastres
	 * suportadas por {@link TerrainBehavior}.
	 */
	static enum B
	{
		/** Incêndio ativo: pode se alastrar para vizinhos combustíveis ou virar entulho. */
		FIRE,
		/** Enchente: espalha água durante o desastre e seca gradualmente ao seu término. */
		FLOOD,
		/** Solo radioativo: decai muito lentamente de volta para terra limpa ({@code DIRT}). */
		RADIOACTIVE,
		/** Estrada ou ponte rodoviária: sofre deterioração, abre/fecha ponte levadiça e exibe tráfego. */
		ROAD,
		/** Ferrovia: gera trens e deteriora-se quando o financiamento de transporte está baixo. */
		RAIL,
		/** Explosão / entulho animado: assenta-se rapidamente em um tile estático de entulho. */
		EXPLOSION;
	}

	/**
	 * Despacha a simulação do tile atual para o método correspondente à
	 * estratégia {@link #behavior}.
	 */
	@Override
	public void apply()
	{
		switch (behavior) {
		case FIRE:
			doFire();
			return;
		case FLOOD:
			doFlood();
			return;
		case RADIOACTIVE:
			doRadioactiveTile();
			return;
		case ROAD:
			doRoad();
			return;
		case RAIL:
			doRail();
			return;
		case EXPLOSION:
			doExplosion();
			return;
		default:
			assert false;
		}
	}

	/**
	 * Simula um tile em chamas ({@link B#FIRE}).
	 *
	 * <p>Contabiliza o foco em {@code city.firePop} e, em 1 a cada 4 ativações:
	 * <ol>
	 *   <li>tenta propagar o fogo para cada um dos 4 vizinhos ortogonais combustíveis
	 *       (chance de 1/8 por direção). Se atingir o centro de uma zona, destrói a zona
	 *       ({@code killZone}) e dispara uma explosão adicional caso seja estrutura de
	 *       maior porte/industrial ({@code c > IZB});</li>
	 *   <li>avalia a extinção do próprio foco em entulho ({@code RUBBLE}), com probabilidade
	 *       tanto maior quanto maior for a cobertura de corpo de bombeiros no local
	 *       ({@code rate} varia de {@code 1} com alta cobertura até {@code 10} sem cobertura).</li>
	 * </ol>
	 */
	void doFire()
	{
		city.firePop++;

		// atua em apenas 1 de cada 4 ciclos de ativação do tile
		if (PRNG.nextInt(4) != 0) {
			return;
		}

		final int [] DX = { 0, 1, 0, -1 };
		final int [] DY = { -1, 0, 1, 0 };

		// Tenta propagar o incêndio nas 4 direções cardeais
		for (int dir = 0; dir < 4; dir++)
		{
			if (PRNG.nextInt(8) == 0)
			{
				int xtem = xpos + DX[dir];
				int ytem = ypos + DY[dir];
				if (!city.testBounds(xtem, ytem))
					continue;

				int c = city.getTile(xtem, ytem);
				if (isCombustible(c)) {
					if (isZoneCenter(c)) {
						city.killZone(xtem, ytem, c);
						if (c > IZB) { // zonas industriais/estruturas pesadas explodem ao queimar
							city.makeExplosion(xtem, ytem);
						}
					}
					city.setTile(xtem, ytem, (char)(FIRE + PRNG.nextInt(4)));
				}
			}
		}

		// Calcula a velocidade de extinção conforme a cobertura local de bombeiros
		int cov = city.getFireStationCoverage(xpos, ypos);
		int rate = cov > 100 ? 1 :
			cov > 20 ? 2 :
			cov != 0 ? 3 : 10;

		if (PRNG.nextInt(rate+1) == 0) {
			city.setTile(xpos, ypos, (char)(RUBBLE + PRNG.nextInt(4)));
		}
	}

	/**
	 * Simula um tile alagado por enchente ({@link B#FLOOD}).
	 *
	 * <p>Enquanto o desastre de inundação estiver ativo ({@code city.floodCnt != 0}),
	 * a água tenta avançar sobre os 4 vizinhos ortogonais (1/8 de chance por direção)
	 * que sejam combustíveis, terra limpa ({@code DIRT}) ou vegetação/margem
	 * ({@code WOODS5} até {@code FLOOD - 1}), destruindo zonas atingidas no processo.
	 * Quando {@code floodCnt == 0}, o alagamento recua gradualmente, revertendo cada
	 * tile para {@code DIRT} com chance de 1/16 por ativação.
	 */
	void doFlood()
	{
		final int [] DX = { 0, 1, 0, -1 };
		final int [] DY = { -1, 0, 1, 0 };

		if (city.floodCnt != 0)
		{
			for (int z = 0; z < 4; z++)
			{
				if (PRNG.nextInt(8) == 0) {
					int xx = xpos + DX[z];
					int yy = ypos + DY[z];
					if (city.testBounds(xx, yy)) {
						int t = city.getTile(xx, yy);
						if (isCombustible(t)
							|| t == DIRT
							|| (t >= WOODS5 && t < FLOOD))
						{
							if (isZoneCenter(t)) {
								city.killZone(xx, yy, t);
							}
							city.setTile(xx, yy, (char)(FLOOD + PRNG.nextInt(3)));
						}
					}
				}
			}
		}
		else {
			// Enchente encerrada: seca gradualmente voltando a terreno limpo
			if (PRNG.nextInt(16) == 0) {
				city.setTile(xpos, ypos, DIRT);
			}
		}
	}

	/**
	 * Simula um tile contaminado por radiação ({@link B#RADIOACTIVE}).
	 *
	 * <p>A radiação persiste por um longo período e decai estocasticamente para
	 * {@code DIRT} com probabilidade de {@code 1/4096} a cada ciclo de ativação.
	 */
	void doRadioactiveTile()
	{
		if (PRNG.nextInt(4096) == 0)
		{
			// decaimento radioativo natural
			city.setTile(xpos, ypos, DIRT);
		}
	}

	/**
	 * Tabela base de tiles rodoviários indexada pelo nível visual de tráfego:
	 * {@code 0} = livre ({@code ROADBASE}), {@code 1} = tráfego leve ({@code LTRFBASE}),
	 * {@code 2} = tráfego pesado ({@code HTRFBASE}).
	 */
	static int [] TRAFFIC_DENSITY_TAB = { ROADBASE, LTRFBASE, HTRFBASE };

	/**
	 * Simula um tile de estrada ou ponte rodoviária ({@link B#ROAD}).
	 *
	 * <p>Executa três responsabilidades principais:
	 * <ol>
	 *   <li><b>Manutenção e deterioração</b>: incrementa {@code city.roadTotal} e, se o
	 *       financiamento viário ({@code city.roadEffect}) estiver abaixo de 30, pode
	 *       degradar estradas não condutivas (viram {@code RIVER} sobre água ou
	 *       {@code RUBBLE} em terra).</li>
	 *   <li><b>Pontes levadiças</b>: pontes não são combustíveis; além de somarem peso
	 *       extra de manutenção ({@code +4} em {@code roadTotal}), invocam {@link #doBridge()}
	 *       para abrir/fechar passagem a navios.</li>
	 *   <li><b>Visualização de tráfego</b>: compara o nível visual atual ({@code tden}) com
	 *       a densidade real de tráfego ({@code <64}, {@code <192}, {@code >=192}) e troca
	 *       a faixa do tile preservando os 4 bits de conectividade ({@code & 15}).</li>
	 * </ol>
	 */
	void doRoad()
	{
		city.roadTotal++;

		if (city.roadEffect < 30)
		{
			// estradas deteriorando-se por falta de verba de transporte
			if (PRNG.nextInt(512) == 0)
			{
				if (!isConductive(tile))
				{
					if (city.roadEffect < PRNG.nextInt(32))
					{
						if (isOverWater(tile))
							city.setTile(xpos, ypos, RIVER);
						else
							city.setTile(xpos, ypos, (char)(RUBBLE + PRNG.nextInt(4)));
						return;
					}
				}
			}
		}

		if (!isCombustible(tile)) // ponte rodoviária sobre água
		{
			city.roadTotal += 4;
			if (doBridge())
				return;
		}

		// Identifica a faixa atual de animação de tráfego exibida pelo tile
		int tden;
		if (tile < LTRFBASE)
			tden = 0;
		else if (tile < HTRFBASE)
			tden = 1;
		else {
			city.roadTotal++;
			tden = 2;
		}

		// Mapeia a densidade numérica do mapa de tráfego para um dos 3 níveis visuais
		int trafficDensity = city.getTrafficDensity(xpos, ypos);
		int newLevel = trafficDensity < 64 ? 0 :
			trafficDensity < 192 ? 1 : 2;
		
		assert newLevel >= 0 && newLevel < TRAFFIC_DENSITY_TAB.length;

		if (tden != newLevel)
		{
			// Preserva a geometria/conexões da estrada (4 bits inferiores) ao mudar o nível de tráfego
			int z = ((tile - ROADBASE) & 15) + TRAFFIC_DENSITY_TAB[newLevel];
			city.setTile(xpos, ypos, (char) z);
		}
	}

	/**
	 * Simula um tile de ferrovia ({@link B#RAIL}).
	 *
	 * <p>Contabiliza a extensão ferroviária em {@code city.railTotal}, tenta gerar o
	 * sprite do trem sobre este trilho ({@code city.generateTrain}) e aplica o mesmo
	 * mecanismo de deterioração das estradas quando {@code city.roadEffect < 30}
	 * (descartando tiles que também conduzem energia elétrica).
	 */
	void doRail()
	{
		city.railTotal++;
		city.generateTrain(xpos, ypos);

		if (city.roadEffect < 30) { // ferrovia deteriorando-se por baixo financiamento
			if (PRNG.nextInt(512) == 0) {
				if (!isConductive(tile)) {
					if (city.roadEffect < PRNG.nextInt(32)) {
						if (isOverWater(tile)) {
							city.setTile(xpos,ypos,RIVER);
						} else {
							city.setTile(xpos,ypos,(char)(RUBBLE + PRNG.nextInt(4)));
						}
					}
				}
			}
		}
	}

	/**
	 * Controla a abertura e o fechamento de pontes levadiças rodoviárias sobre rios.
	 *
	 * <p>Para que uma ponte se abra, todas as condições abaixo precisam ocorrer:
	 * <ol>
	 *   <li>existir um navio ({@link SpriteKind#SHI}) visível próximo à ponte
	 *       (distância de Manhattan menor que {@code 300/16} tiles);</li>
	 *   <li>passar no sorteio aleatório ({@code 1/8});</li>
	 *   <li>haver um tile {@code CHANNEL} imediatamente adjacente (à direita para
	 *       pontes verticais ou acima para pontes horizontais) — esses tiles são
	 *       posicionados pelo {@link MapGenerator} exatamente no eixo navegável do rio.</li>
	 * </ol>
	 *
	 * <p>Quando já está aberta ({@code BRWV} ou {@code BRWH}), a ponte volta a fechar
	 * assim que o navio se afasta além de {@code 340/16} tiles (com chance de {@code 1/4}).
	 *
	 * @return {@code true} se a ponte levadiça estiver aberta (ou acabar de abrir);
	 *         {@code false} caso contrário.
	 */
	boolean doBridge()
	{
		// Coordenadas relativas e tabelas de tiles (aberta vs. fechada) para ponte horizontal
		final int HDx[] = { -2,  2, -2, -1,  0,  1,  2 };
		final int HDy[] = { -1, -1,  0,  0,  0,  0,  0 };
		final char HBRTAB[] = {
			HBRDG1,       HBRDG3,
			HBRDG0,       RIVER,
			BRWH,         RIVER,
			HBRDG2 };
		final char HBRTAB2[] = {
			RIVER,        RIVER,
			HBRIDGE,      HBRIDGE,
			HBRIDGE,      HBRIDGE,
			HBRIDGE };

		// Coordenadas relativas e tabelas de tiles (aberta vs. fechada) para ponte vertical
		final int VDx[] = {  0,  1,  0,  0,  0,  0,  1 };
		final int VDy[] = { -2, -2, -1,  0,  1,  2,  2 };
		final char VBRTAB[] = {
			VBRDG0,       VBRDG1,
			RIVER,        BRWV,
			RIVER,        VBRDG2,
			VBRDG3 };
		final char VBRTAB2[] = {
			VBRIDGE,      RIVER,
			VBRIDGE,      VBRIDGE,
			VBRIDGE,      VBRIDGE,
			RIVER };

		if (tile == BRWV) {
			// ponte vertical aberta
			if (PRNG.nextInt(4) == 0 && getBoatDis() > 340/16) {
				// navio se afastou: fecha a ponte vertical
				applyBridgeChange(VDx, VDy, VBRTAB, VBRTAB2);
			}
			return true;
		}
		else if (tile == BRWH) {
			// ponte horizontal aberta
			if (PRNG.nextInt(4) == 0 && getBoatDis() > 340/16) {
				// navio se afastou: fecha a ponte horizontal
				applyBridgeChange(HDx, HDy, HBRTAB, HBRTAB2);
			}
			return true;
		}

		// Ponte fechada: verifica se há um navio se aproximando para abrir a passagem
		if (getBoatDis() < 300/16 && PRNG.nextInt(8) == 0) {
			if ((tile & 1) != 0) {
				// ponte vertical
				if (xpos < city.getWidth()-1) {
					// procura um tile CHANNEL à direita da ponte; tiles CHANNEL existem
					// apenas no centro navegável de rios largos
					if (city.getTile(xpos+1,ypos) == CHANNEL) {
						// abre a ponte levadiça vertical
						applyBridgeChange(VDx, VDy, VBRTAB2, VBRTAB);
						return true;
					}
				}
				return false;
			}
			else {
				// ponte horizontal
				if (ypos > 0) {
					// procura um tile CHANNEL logo acima da ponte; tiles CHANNEL existem
					// apenas no centro navegável de rios largos
					if (city.getTile(xpos, ypos-1) == CHANNEL) {
						// abre a ponte levadiça horizontal
						applyBridgeChange(HDx, HDy, HBRTAB2, HBRTAB);
						return true;
					}
				}
				return false;
			}
		}

		return false;
	}

	/**
	 * Método auxiliar de {@link #doBridge()} que alterna os 7 tiles que compõem
	 * a estrutura visual da ponte levadiça entre os estados aberto e fechado.
	 *
	 * @param Dx deslocamentos horizontais relativos ao tile pivô da ponte.
	 * @param Dy deslocamentos verticais relativos ao tile pivô da ponte.
	 * @param fromTab valores esperados antes da transição.
	 * @param toTab valores substitutos após a transição.
	 */
	private void applyBridgeChange(int [] Dx, int [] Dy, char [] fromTab, char [] toTab)
	{
	//FIXME- uma ponte fechada com tráfego sobre ela não é tratada corretamente
	// por esta sub-rotina, pois os tiles que representam tráfego na ponte não
	// coincidem com os valores esperados em fromTab

		for (int z = 0; z < 7; z++) {
			int x = xpos + Dx[z];
			int y = ypos + Dy[z];
			if (city.testBounds(x,y)) {
				if ((city.getTile(x,y) == fromTab[z]) ||
					(city.getTile(x,y) == CHANNEL)
					) {
					city.setTile(x, y, toTab[z]);
				}
			}
		}
	}

	/**
	 * Calcula a menor distância de Manhattan (em tiles) entre a célula atual e
	 * qualquer navio ({@link SpriteKind#SHI}) visível no mapa.
	 *
	 * <p>As coordenadas do sprite estão em pixels (16 pixels por tile), por isso
	 * são divididas por {@code 16} antes do cálculo.
	 *
	 * @return menor distância em tiles até um navio ativo, ou {@code 99999} se não houver navio.
	 */
	int getBoatDis()
	{
		int dist = 99999;
		for (Sprite s : city.sprites)
		{
			if (s.isVisible() && s.kind == SpriteKind.SHI)
			{
				int x = s.x / 16;
				int y = s.y / 16;
				int d = Math.abs(xpos-x) + Math.abs(ypos-y);
				dist = Math.min(d, dist);
			}
		}
		return dist;
	}

	/**
	 * Simula um tile de explosão / entulho animado ({@link B#EXPLOSION}),
	 * convertendo-o em uma variante aleatória de entulho estático ({@code RUBBLE}).
	 */
	void doExplosion()
	{
		// limpa o entulho animado (AniRubble) substituindo por entulho estático
		city.setTile(xpos, ypos, (char)(RUBBLE + PRNG.nextInt(4)));
	}
}

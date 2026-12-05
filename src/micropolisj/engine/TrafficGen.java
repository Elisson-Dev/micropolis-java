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
 * Simulador de busca de rotas e geração de tráfego urbano do MicropolisJ.
 *
 * <p>A partir do centro de uma zona (residencial, comercial ou industrial), esta
 * classe verifica se existe acesso viário no perímetro da zona e, em caso positivo,
 * executa uma caminhada aleatória direcionada (<em>random walk</em>) com retrocesso
 * simples via pilha ({@link #positions}) por estradas e ferrovias até encontrar uma
 * zona de destino compatível ou atingir a distância máxima ({@link #MAX_TRAFFIC_DISTANCE}).
 *
 * <p>Quando uma rota válida é concluída, a densidade de tráfego é incrementada nos
 * trechos de estrada amostrados ao longo do percurso, alimentando tanto a visualização
 * de congestionamento quanto os cálculos de poluição e crescimento das zonas.
 * O método {@link #findPerimeterRoad()} também é reutilizado por delegacias e corpos
 * de bombeiros em {@link MapScanner} para verificar acesso a vias.
 */
class TrafficGen
{
	/** Instância da cidade sobre a qual a busca viária é executada. */
	final Micropolis city;
	/** Coordenada X atual do cursor de busca (inicialmente o centro da zona de origem). */
	int mapX;
	/** Coordenada Y atual do cursor de busca (inicialmente o centro da zona de origem). */
	int mapY;
	/** Tipo da zona de origem, que determina quais destinos são aceitos em {@link #driveDone()}. */
	ZoneType sourceZone;

	/**
	 * Direção proibida no próximo passo (corresponde ao sentido oposto ao último
	 * deslocamento realizado, evitando que o veículo faça meia-volta imediata).
	 */
	int lastdir;
	/**
	 * Pilha de posições amostradas ao longo da rota atual.
	 * Serve tanto para permitir pequenos recuos em becos sem saída quanto para
	 * registrar a densidade de tráfego em {@link #setTrafficMem()} se a viagem tiver sucesso.
	 */
	Stack<CityLocation> positions = new Stack<CityLocation>();

	/** Número máximo de passos permitidos em uma única tentativa de deslocamento. */
	static final int MAX_TRAFFIC_DISTANCE = 30;

	/**
	 * Cria um gerador de tráfego associado à cidade informada.
	 *
	 * @param city motor da cidade onde as vias e zonas serão consultadas.
	 */
	public TrafficGen(Micropolis city)
	{
		this.city = city;
	}

	/**
	 * Executa uma simulação completa de viagem a partir de {@code (mapX, mapY)}
	 * considerando {@link #sourceZone}.
	 *
	 * @return {@code 1} se encontrou estrada no perímetro e chegou a um destino válido
	 *         (tráfego registrado); {@code 0} se encontrou estrada, mas não alcançou
	 *         destino dentro do limite de distância; {@code -1} se não há nenhuma via
	 *         no perímetro da zona.
	 */
	int makeTraffic()
	{
		if (findPerimeterRoad()) // procura estrada ou ferrovia no perímetro desta zona
		{
			if (tryDrive())  // tenta percorrer a malha viária até um destino válido
			{
				// sucesso: incrementa a densidade de tráfego ao longo da rota percorrida
				setTrafficMem();
				return 1;
			}

			return 0;
		}
		else
		{
			// nenhuma estrada ou ferrovia encontrada ao redor da zona
			return -1;
		}
	}

	/**
	 * Percorre a pilha {@link #positions} gravada durante uma viagem bem-sucedida
	 * e adiciona {@code 50} unidades de tráfego em cada tile de estrada visitado.
	 *
	 * <p>Note que ferrovias permitem a passagem da simulação de rota, mas apenas
	 * tiles na faixa de estradas ({@code ROADBASE <= tile < POWERBASE}) acumulam
	 * congestionamento rodoviário no mapa de tráfego.
	 */
	void setTrafficMem()
	{
		while (!positions.isEmpty())
		{
			CityLocation pos = positions.pop();
			mapX = pos.x;
			mapY = pos.y;
			assert city.testBounds(mapX, mapY);

			// verifica se o tile amostrado é uma estrada (exclui fios elétricos e ferrovias)
			int tile = city.getTile(mapX, mapY);
			if (tile >= ROADBASE && tile < POWERBASE)
			{
				city.addTraffic(mapX, mapY, 50);
			}
		}
	}

	/** Deslocamentos X das 12 células que formam o perímetro externo de uma zona 3x3. */
	static final int [] PerimX = { -1, 0, 1,  2, 2, 2,  1, 0,-1, -2,-2,-2 };
	/** Deslocamentos Y das 12 células que formam o perímetro externo de uma zona 3x3. */
	static final int [] PerimY = { -2,-2,-2, -1, 0, 1,  2, 2, 2,  1, 0,-1 };

	/**
	 * Procura uma via transitável (estrada ou ferrovia) nas 12 células adjacentes
	 * às bordas de uma zona 3x3 centrada em {@code (mapX, mapY)}.
	 *
	 * <p>Caso encontre, move o cursor {@code (mapX, mapY)} para essa via inicial
	 * e retorna {@code true}.
	 *
	 * @return {@code true} se houver pelo menos uma via no perímetro; {@code false} caso contrário.
	 */
	boolean findPerimeterRoad()
	{
		for (int z = 0; z < 12; z++)
		{
			int tx = mapX + PerimX[z];
			int ty = mapY + PerimY[z];

			if (roadTest(tx, ty))
			{
				mapX = tx;
				mapY = ty;
				return true;
			}
		}
		return false;
	}

	/**
	 * Verifica se a coordenada {@code (tx, ty)} está dentro dos limites do mapa
	 * e contém um tile transitável por tráfego (estrada, ponte ou ferrovia).
	 *
	 * <p>Tiles na faixa de linhas de energia puras ({@code POWERBASE} até
	 * {@code LASTPOWER - 1}) são explicitamente rejeitados, pois não permitem tráfego.
	 *
	 * @param tx coordenada X a testar.
	 * @param ty coordenada Y a testar.
	 * @return {@code true} se o tile puder ser atravessado na simulação de rota.
	 */
	boolean roadTest(int tx, int ty)
	{
		if (!city.testBounds(tx, ty)) {
			return false;
		}

		char c = city.getTile(tx, ty);

		if (c < ROADBASE)
			return false;
		else if (c > LASTRAIL)
			return false;
		else if (c >= POWERBASE && c < LASTPOWER)
			return false;
		else
			return true;
	}

	/**
	 * Tenta conduzir o veículo a partir da via inicial encontrada no perímetro até
	 * alcançar uma zona de destino compatível dentro de {@link #MAX_TRAFFIC_DISTANCE} passos.
	 *
	 * <p>A cada iteração, chama {@link #tryGo(int)} para avançar uma célula. Se atingir
	 * um beco sem saída, descarta o último marco da pilha {@link #positions} e aplica
	 * uma penalidade de {@code +3} passos no contador {@code z}; se a pilha estiver vazia,
	 * encerra a tentativa sem sucesso.
	 *
	 * @return {@code true} se o destino foi alcançado; {@code false} se esgotou a
	 *         distância máxima ou ficou sem opções de deslocamento.
	 */
	boolean tryDrive()
	{
		// Valor sentinela (fora de 0..3) para não restringir a primeira escolha de direção
		lastdir = 5;
		positions.clear();

		for (int z = 0; z < MAX_TRAFFIC_DISTANCE; z++) // distância máxima de tentativa
		{
			if (tryGo(z))
			{
				// conseguiu avançar para um tile de via adjacente
				if (driveDone())
				{
					// destino compatível encontrado ao lado da via atual
					return true;
				}
			}
			else
			{
				// beco sem saída: tenta recuar descartando a última posição salva
				if (!positions.isEmpty())
				{
					positions.pop();
					z += 3;
				}
				else
				{
					return false;
				}
			}
		}

		// atingiu a distância máxima sem encontrar um destino válido
		return false;
	}

	/** Vetores de deslocamento X para as 4 direções cardeais: Norte, Leste, Sul, Oeste. */
	static final int [] DX = { 0, 1, 0, -1 };
	/** Vetores de deslocamento Y para as 4 direções cardeais: Norte, Leste, Sul, Oeste. */
	static final int [] DY = { -1, 0, 1, 0 };

	/**
	 * Tenta dar um passo para uma das 4 direções cardeais a partir de {@code (mapX, mapY)}.
	 *
	 * <p>A busca começa por uma direção sorteada aleatoriamente ({@code rdir}) e testa
	 * as demais em ordem circular, ignorando {@link #lastdir} para evitar retrocesso
	 * imediato. Quando encontra uma via válida, atualiza {@code (mapX, mapY)}, marca a
	 * direção oposta {@code (realdir + 2) % 4} como {@link #lastdir} e salva a posição
	 * na pilha em passos ímpares (amostragem de 1 a cada 2 células, compatível com a
	 * resolução 2x2 do mapa de densidade de tráfego).
	 *
	 * @param z índice do passo atual dentro de {@link #tryDrive()}.
	 * @return {@code true} se conseguiu avançar; {@code false} em caso de beco sem saída.
	 */
	boolean tryGo(int z)
	{
		// sorteia uma direção inicial aleatória (0=N, 1=L, 2=S, 3=O)
		int rdir = city.PRNG.nextInt(4);

		for (int d = rdir; d < rdir + 4; d++)
		{
			int realdir = d % 4;
			if (realdir == lastdir)
				continue;

			if (roadTest(mapX + DX[realdir], mapY + DY[realdir]))
			{
				mapX += DX[realdir];
				mapY += DY[realdir];
				lastdir = (realdir + 2) % 4;

				if (z % 2 == 1)
				{
					// salva a posição a cada dois movimentos (subamostragem da rota)
					positions.push(new CityLocation(mapX, mapY));
				}

				return true;
			}
		}

		return false;
	}

	/**
	 * Verifica se algum dos 4 tiles ortogonalmente adjacentes à posição atual
	 * {@code (mapX, mapY)} pertence a uma zona de destino compatível com {@link #sourceZone}.
	 *
	 * <p>Regras de compatibilidade por faixa de IDs de tiles:
	 * <ul>
	 *   <li>{@link ZoneType#RESIDENTIAL}: busca comércio, indústria, portos, aeroportos
	 *       ou usinas ({@code COMBASE} até {@code NUCLEAR}).</li>
	 *   <li>{@link ZoneType#COMMERCIAL}: busca residências, comércio, indústria ou
	 *       infraestrutura de transporte/serviços até {@code PORT} ({@code LHTHR} até {@code PORT}).</li>
	 *   <li>{@link ZoneType#INDUSTRIAL}: busca residências ou zonas comerciais
	 *       ({@code LHTHR} até {@code COMBASE}).</li>
	 * </ul>
	 *
	 * @return {@code true} se um destino aceito estiver imediatamente ao lado da posição atual.
	 */
	boolean driveDone()
	{
		int low, high;
		switch (sourceZone)
		{
		case RESIDENTIAL:
			low = COMBASE;
			high = NUCLEAR;
			break;
		case COMMERCIAL:
			low = LHTHR;
			high = PORT;
			break;
		case INDUSTRIAL:
			low = LHTHR;
			high = COMBASE;
			break;
		default:
			throw new Error("unreachable");
		}

		// Testa vizinho ao Norte
		if (mapY > 0)
		{
			int tile = city.getTile(mapX, mapY-1);
			if (tile >= low && tile <= high)
				return true;
		}
		// Testa vizinho ao Leste
		if (mapX + 1 < city.getWidth())
		{
			int tile = city.getTile(mapX + 1, mapY);
			if (tile >= low && tile <= high)
				return true;
		}
		// Testa vizinho ao Sul
		if (mapY + 1 < city.getHeight())
		{
			int tile = city.getTile(mapX, mapY + 1);
			if (tile >= low && tile <= high)
				return true;
		}
		// Testa vizinho ao Oeste
		if (mapX > 0)
		{
			int tile = city.getTile(mapX - 1, mapY);
			if (tile >= low && tile <= high)
				return true;
		}
		return false;
	}

	/**
	 * Os três tipos principais de zonas urbanas (RCI) do Micropolis,
	 * utilizados para definir origem e destinos válidos na simulação de tráfego.
	 */
	static enum ZoneType
	{
		/** Zona residencial (origem de moradores em busca de comércio/emprego). */
		RESIDENTIAL,
		/** Zona comercial (recebe clientes e interage com áreas residenciais e industriais). */
		COMMERCIAL,
		/** Zona industrial (conecta-se a residências de trabalhadores e áreas comerciais). */
		INDUSTRIAL;
	}
}

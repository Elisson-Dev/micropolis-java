// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.Random;
import static micropolisj.engine.TileConstants.*;

/**
 * Classe base abstrata que define o comportamento de simulação de um único
 * <em>tile</em> (célula do mapa) a cada ciclo do motor {@link Micropolis}.
 *
 * <p>Arquiteturalmente, esta classe combina dois padrões de projeto clássicos:
 * <ul>
 *   <li><b>Template Method</b>: o método {@code final} {@link #processTile(int, int)}
 *       define o esqueleto fixo de execução — armazena as coordenadas atuais, lê o
 *       valor bruto do tile no mapa e então invoca o passo variável {@link #apply()}.</li>
 *   <li><b>Strategy</b>: cada subclasse (como {@link MapScanner} e
 *       {@link TerrainBehavior}) encapsula uma estratégia de simulação específica para
 *       determinada família de tiles (zonas, usinas, fogo, estradas, etc.), permitindo
 *       que o motor associe diferentes comportamentos a cada tipo de célula sem
 *       condicionais monolíticas.</li>
 * </ul>
 */
public abstract class TileBehavior
{
	/** Referência à instância principal da cidade em simulação. */
	protected final Micropolis city;
	/** Gerador de números pseudoaleatórios compartilhado com a cidade. */
	protected final Random PRNG;
	/** Coordenada horizontal (coluna) do tile atualmente em processamento. */
	int xpos;
	/** Coordenada vertical (linha) do tile atualmente em processamento. */
	int ypos;
	/** Valor numérico (identificador) do tile lido em {@code (xpos, ypos)}. */
	int tile;

	/**
	 * Inicializa o comportamento vinculando-o à cidade e ao seu gerador aleatório.
	 *
	 * @param city instância do motor de simulação da cidade.
	 */
	protected TileBehavior(Micropolis city)
	{
		this.city = city;
		this.PRNG = city.PRNG;
	}

	/**
	 * Método modelo (<em>Template Method</em>) invocado pelo motor para simular
	 * o tile localizado em {@code (xpos, ypos)}.
	 *
	 * <p>Prepara o contexto da célula ({@link #xpos}, {@link #ypos} e {@link #tile})
	 * e delega a regra específica de negócio para {@link #apply()}.
	 *
	 * @param xpos coordenada X (coluna) do tile no mapa.
	 * @param ypos coordenada Y (linha) do tile no mapa.
	 */
	public final void processTile(int xpos, int ypos)
	{
		this.xpos = xpos;
		this.ypos = ypos;
		this.tile = city.getTile(xpos, ypos);
		apply();
	}

	/**
	 * Executa a lógica de ativação do tile identificado pelos atributos
	 * {@link #xpos}, {@link #ypos} e {@link #tile}.
	 *
	 * <p>Cada estratégia concreta sobrescreve este método para aplicar suas
	 * regras de simulação sobre o mapa e os contadores da cidade.
	 */
	public abstract void apply();
}

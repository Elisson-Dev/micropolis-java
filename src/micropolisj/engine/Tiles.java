// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.io.*;
import java.nio.charset.Charset;
import java.util.*;

/**
 * Repositório global responsável por carregar, indexar e vincular todas as
 * especificações de tiles ({@link TileSpec}) a partir do arquivo de configuração
 * {@code /tiles.rc}.
 * <p>
 * <b>Arquitetura orientada a dados:</b><br>
 * Em vez de codificar todas as propriedades dos ~960 tiles diretamente em
 * tabelas rígidas no código Java, o MicropolisJ descreve cada tile no recurso
 * {@code /tiles.rc} (formato de propriedades), definindo seus recortes de
 * imagem, atributos comportamentais, cadeias de animação e dimensões de
 * edifícios.
 * <p>
 * O carregamento acontece uma única vez no bloco {@code static} da classe em
 * duas passadas (padrão <i>two-pass loading</i>):
 * <ol>
 *   <li><b>Primeira passada (parsing):</b> lê cada entrada de {@code /tiles.rc},
 *       interpreta atributos, herança de definições e camadas de imagem via
 *       {@link TileSpec#parse(int, String, String, Properties)}, populando o
 *       array indexado por ID ({@link #tiles}) e o mapa por nome ({@link #tilesByName}).</li>
 *   <li><b>Segunda passada (resolução e vinculação de prédios):</b> resolve
 *       referências cruzadas entre tiles ({@code becomes}, {@code onpower},
 *       {@code onshutdown}, {@code building-part} e {@code building}) e vincula
 *       automaticamente todos os tiles periféricos de cada edifício multiparte
 *       ao seu tile central ({@link TileSpec#owner}), registrando os
 *       deslocamentos relativos {@code ownerOffsetX} e {@code ownerOffsetY}.</li>
 * </ol>
 *
 * @see TileSpec
 * @see TileConstants
 */
public class Tiles
{
	/** Codificação de caracteres UTF-8 utilizada na leitura do arquivo {@code /tiles.rc}. */
	static final Charset UTF8 = Charset.forName("UTF-8");

	/**
	 * Tabela principal de especificações de tiles indexada pelo número do tile
	 * (os 10 bits inferiores de uma célula do mapa, de {@code 0} até
	 * {@code tiles.length - 1}).
	 */
	static TileSpec [] tiles;

	/**
	 * Mapa auxiliar que indexa cada {@link TileSpec} pelo seu nome simbólico ou
	 * numérico no arquivo {@code /tiles.rc}, usado para busca por nome e
	 * resolução de referências cruzadas.
	 */
	static Map<String,TileSpec> tilesByName = new HashMap<String,TileSpec>();

	// Inicializador estático: carrega e valida todas as especificações de tiles
	// assim que a classe Tiles é referenciada pela primeira vez.
	static {
		try {
			readTiles();
			checkTiles();
		}
		catch (IOException e) {
			throw new RuntimeException(e);
		}
	}

	/**
	 * Executa a carga completa do arquivo {@code /tiles.rc} em duas passadas:
	 * primeiro cria todos os objetos {@link TileSpec} e depois resolve
	 * referências entre tiles e a vinculação de membros de edifícios
	 * ({@code owner}, {@code ownerOffsetX} e {@code ownerOffsetY}).
	 *
	 * @throws IOException se ocorrer erro ao abrir ou ler o recurso {@code /tiles.rc}.
	 */
	static void readTiles()
		throws IOException
	{
		ArrayList<TileSpec> tilesList = new ArrayList<TileSpec>();

		// Carrega o arquivo /tiles.rc do classpath usando Properties em UTF-8
		Properties tilesRc = new Properties();
		tilesRc.load(
			new InputStreamReader(
				Tiles.class.getResourceAsStream("/tiles.rc"),
				UTF8
				)
			);

		// Ordena as chaves colocando primeiro os tiles numerados sequencialmente
		// (0, 1, 2, ...) de modo que o índice no array coincida com o ID do tile
		String [] tileNames = TileSpec.generateTileNames(tilesRc);
		tiles = new TileSpec[tileNames.length];

		// 1ª passada: analisa (faz parse) de cada entrada e registra no array e no mapa
		for (int i = 0; i < tileNames.length; i++) {
			String tileName = tileNames[i];
			String rawSpec = tilesRc.getProperty(tileName);
			if (rawSpec == null) {
				break;
			}

			TileSpec ts = TileSpec.parse(i, tileName, rawSpec, tilesRc);
			tilesByName.put(tileName, ts);
			tiles[i] = ts;
		}

		// 2ª passada: resolve referências para outros tiles (animações, estados de
		// energia e partes de prédios) e propaga o vínculo de "owner" aos membros
		for (int i = 0; i < tiles.length; i++) {
			tiles[i].resolveReferences(tilesByName);

			TileSpec.BuildingInfo bi = tiles[i].getBuildingInfo();
			if (bi != null) {
				// Para cada tile que compõe a grade (width x height) deste prédio,
				// calcula o deslocamento (offx, offy) em relação ao tile central
				// (âncora da zona). Edifícios com largura/altura >= 3 têm o centro
				// deslocado em (1, 1) a partir do canto superior esquerdo; por isso
				// o canto superior esquerdo recebe offset -1.
				for (int j = 0; j < bi.members.length; j++) {
					int tid = bi.members[j];
					int offx = (bi.width >= 3 ? -1 : 0) + j % bi.width;
					int offy = (bi.height >= 3 ? -1 : 0) + j / bi.width;

					// Vincula apenas tiles periféricos (offx != 0 || offy != 0) que
					// ainda não possuam um owner explícito (via building-part)
					if (tiles[tid].owner == null &&
						(offx != 0 || offy != 0)
						)
					{
						tiles[tid].owner = tiles[i];
						tiles[tid].ownerOffsetX = offx;
						tiles[tid].ownerOffsetY = offy;
					}
				}
			}
		}
	}

	/**
	 * Obtém uma especificação de tile a partir do seu nome (chave) conforme
	 * definido em {@code /tiles.rc}.
	 *
	 * @param tileName nome da entrada em {@code /tiles.rc} (numérico ou simbólico).
	 * @return o {@link TileSpec} correspondente, ou {@code null} se não existir.
	 */
	public static TileSpec load(String tileName)
	{
		return tilesByName.get(tileName);
	}

	/**
	 * Acessa a especificação de um tile pelo seu número de índice (ID de tile,
	 * já mascarado com {@link TileConstants#LOMASK}).
	 *
	 * @param tileNumber índice numérico do tile (0 até {@code tiles.length - 1}).
	 * @return a especificação {@link TileSpec} correspondente, ou {@code null}
	 *         caso não exista tile com o número informado.
	 */
	public static TileSpec get(int tileNumber)
	{
		if (tileNumber >= 0 && tileNumber < tiles.length) {
			return tiles[tileNumber];
		}
		else {
			return null;
		}
	}

	/**
	 * Ponto de extensão reservado para verificações de integridade após o
	 * carregamento de todas as especificações de tiles.
	 */
	static void checkTiles()
	{
		for (int i = 0; i < tiles.length; i++) {
			// Espaço reservado para eventuais validações futuras dos tiles carregados
		}
	}
}

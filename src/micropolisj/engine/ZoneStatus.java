// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Objeto de transferência de dados (DTO) que encapsula as informações geradas
 * pela ferramenta de consulta/inspeção de terreno (Query Tool) para um tile
 * selecionado no mapa.
 * <p>
 * Os campos armazenam códigos numéricos discretos (índices de categorias) que
 * têm uso bastante específico: eles são interpretados diretamente pelo método
 * {@code showZoneStatus()} da classe {@code NotificationPane} (na camada de
 * interface gráfica) para exibir os rótulos localizados ao jogador.
 */
public class ZoneStatus
{
	/**
	 * Código numérico de 0 a 27 que identifica o tipo de edificação ou terreno
	 * presente no tile consultado (mapeado a partir do atributo {@code description}
	 * em {@code tiles.rc}).
	 */
	public int building;

	/**
	 * Índice de densidade populacional na região, variando de 1 a 4
	 * (1 = Baixa, 2 = Média, 3 = Alta, 4 = Muito Alta).
	 */
	public int popDensity;

	/**
	 * Índice do valor imobiliário do terreno, variando de 5 a 8
	 * (5 = Área degradada/favela, 6 = Classe baixa, 7 = Classe média, 8 = Classe alta).
	 */
	public int landValue;

	/**
	 * Índice de criminalidade local, variando de 9 a 12
	 * (9 = Seguro, 10 = Leve, 11 = Moderado, 12 = Perigoso).
	 */
	public int crimeLevel;

	/**
	 * Índice de poluição ambiental local, variando de 13 a 16
	 * (13 = Nenhuma, 14 = Moderada, 15 = Pesada, 16 = Muito pesada).
	 */
	public int pollution;

	/**
	 * Índice da taxa de crescimento populacional na área, variando de 17 a 20
	 * (17 = Em declínio, 18 = Estável, 19 = Crescimento lento, 20 = Crescimento rápido).
	 */
	public int growthRate;
}

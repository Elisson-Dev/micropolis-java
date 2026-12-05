// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.*;

/**
 * Executa a avaliação periódica da cidade e mantém os indicadores exibidos na
 * janela de avaliação do prefeito (Evaluation Window).
 * <p>
 * Em cada ciclo de avaliação ({@link #cityEvaluation()}), esta classe calcula:
 * <ol>
 *   <li><b>Valor avaliado da cidade ({@link #cityAssValue}):</b> patrimônio
 *       estimado a partir da infraestrutura construída (estradas, ferrovias,
 *       delegacias, bombeiros, hospitais, estádios, portos, aeroportos e usinas).</li>
 *   <li><b>População e classificação de porte ({@link #cityPop}, {@link #cityClass}):</b>
 *       atualiza o total de habitantes, sua variação e classifica a cidade em
 *       6 categorias (de Vila a Megalópole).</li>
 *   <li><b>Identificação e votação de problemas ({@link #problemTable},
 *       {@link #problemVotes}, {@link #problemOrder}):</b> pontua os 7 problemas
 *       urbanos de {@link CityProblem} e realiza uma amostragem aleatória de até
 *       100 votos para ranquear os até 4 piores problemas reclamados pela população.</li>
 *   <li><b>Pontuação geral ({@link #cityScore}) e aprovação do prefeito
 *       ({@link #cityYes}/{@link #cityNo}):</b> combina a gravidade dos problemas,
 *       limites de demanda, financiamento de serviços, crescimento populacional,
 *       impostos e cobertura elétrica em uma nota suavizada de 0 a 1000, usada
 *       em seguida para simular uma pesquisa de opinião com 100 eleitores.</li>
 * </ol>
 */
public class CityEval
{
	/** Referência ao motor principal da simulação de onde as métricas são lidas. */
	private final Micropolis engine;

	/** Gerador pseudoaleatório compartilhado com o motor, usado nas votações simuladas. */
	private final Random PRNG;

	/**
	 * Constrói o avaliador associado a uma instância de cidade.
	 *
	 * @param engine instância de {@link Micropolis} que será avaliada.
	 */
	public CityEval(Micropolis engine)
	{
		this.engine = engine;
		this.PRNG = engine.PRNG;

		assert PRNG != null;
	}

	/** Percentual da população (0 a 100) que aprova a gestão do prefeito; derivado de {@link #cityScore}. */
	public int cityYes;

	/** Percentual da população (0 a 100) que desaprova a gestão do prefeito; complementar a {@link #cityYes}. */
	public int cityNo;

	/** Valor patrimonial avaliado da cidade (em dólares simulados). */
	public int cityAssValue;

	/** Pontuação geral da administração do jogador, na faixa de 0 a 1000. */
	public int cityScore;

	/** Variação de {@link #cityScore} em relação à avaliação anterior. */
	public int deltaCityScore;

	/** População total da cidade na avaliação atual. */
	public int cityPop;

	/** Variação de {@link #cityPop} desde a avaliação anterior. */
	public int deltaCityPop;

	/**
	 * Classificação de porte da cidade (0 a 5):
	 * 0 = Vila (Village), 1 = Cidade pequena (Town), 2 = Cidade (City),
	 * 3 = Capital, 4 = Metrópole (Metropolis), 5 = Megalópole (Megalopolis).
	 */
	public int cityClass; // 0..5

	/** Até os 4 problemas mais votados pelos cidadãos, em ordem decrescente de gravidade. */
	public CityProblem [] problemOrder = new CityProblem[0];

	/** Quantidade de votos (de um total máximo de 100) atribuídos a cada problema na pesquisa simulada. */
	public EnumMap<CityProblem,Integer> problemVotes = new EnumMap<CityProblem,Integer>(CityProblem.class);

	/** Pontuação bruta de severidade calculada para cada tipo de {@link CityProblem}. */
	public EnumMap<CityProblem,Integer> problemTable = new EnumMap<CityProblem,Integer>(CityProblem.class);

	/**
	 * Executa um ciclo completo de avaliação da cidade e notifica os ouvintes
	 * registrados no motor ao término.
	 * <p>
	 * Se a cidade ainda não tiver população ({@code engine.totalPop == 0}),
	 * redefine os indicadores para o estado neutro inicial via {@link #evalInit()}.
	 */
	void cityEvaluation()
	{
		if (engine.totalPop != 0) {
			calculateAssValue();
			doPopNum();
			doProblems();
			calculateScore();
			doVotes();
		} else {
			evalInit();
		}
		engine.fireEvaluationChanged();
	}

	/**
	 * Inicializa os resultados da avaliação para uma cidade vazia (sem habitantes),
	 * definindo pontuação neutra inicial em {@code 500} e zerando problemas e votos.
	 */
	void evalInit()
	{
		cityYes = 0;
		cityNo = 0;
		cityAssValue = 0;
		cityClass = 0;
		cityScore = 500;
		deltaCityScore = 0;
		problemVotes.clear();
		problemOrder = new CityProblem[0];
	}

	/**
	 * Calcula o valor avaliado da cidade ({@link #cityAssValue}) somando o valor
	 * ponderado de toda a infraestrutura pública e estratégica construída e
	 * multiplicando o total acumulado por {@code 1000}:
	 * <ul>
	 *   <li>Estradas: 5 por tile</li>
	 *   <li>Ferrovias: 10 por tile</li>
	 *   <li>Delegacias e bombeiros: 1.000 cada</li>
	 *   <li>Hospitais: 400 cada</li>
	 *   <li>Estádios e usinas a carvão: 3.000 cada</li>
	 *   <li>Portos: 5.000 cada</li>
	 *   <li>Usinas nucleares: 6.000 cada</li>
	 *   <li>Aeroportos: 10.000 cada</li>
	 * </ul>
	 */
	void calculateAssValue()
	{
		int z = 0;
		z += engine.roadTotal * 5;
		z += engine.railTotal * 10;
		z += engine.policeCount * 1000;
		z += engine.fireStationCount * 1000;
		z += engine.hospitalCount * 400;
		z += engine.stadiumCount * 3000;
		z += engine.seaportCount * 5000;
		z += engine.airportCount * 10000;
		z += engine.coalCount * 3000;
		z += engine.nuclearCount * 6000;
		cityAssValue = z * 1000;
	}

	/**
	 * Atualiza a população atual ({@link #cityPop}), calcula seu crescimento ou
	 * queda ({@link #deltaCityPop}) e determina a categoria de porte da cidade
	 * ({@link #cityClass}) conforme faixas populacionais fixas.
	 */
	void doPopNum()
	{
		int oldCityPop = cityPop;
		cityPop = engine.getCityPopulation();
		deltaCityPop = cityPop - oldCityPop;

		cityClass =
			cityPop > 500000 ? 5 :    // megalópole (megalopolis)
			cityPop > 100000 ? 4 :    // metrópole (metropolis)
			cityPop > 50000 ? 3 :     // capital
			cityPop > 10000 ? 2 :     // cidade (city)
			cityPop > 2000 ? 1 :      // vila/cidade pequena (town)
			0;                  // povoado/vila (village)
	}

	/**
	 * Avalia a gravidade de cada um dos 7 problemas urbanos ({@link CityProblem}),
	 * executa a votação simulada ({@link #voteProblems(Map)}) e seleciona os
	 * até 4 problemas mais votados (com ao menos 1 voto) em {@link #problemOrder}.
	 */
	void doProblems()
	{
		// Preenche a tabela de severidade de cada problema a partir das médias do motor
		problemTable.clear();
		problemTable.put(CityProblem.CRIME, engine.crimeAverage);
		problemTable.put(CityProblem.POLLUTION, engine.pollutionAverage);
		problemTable.put(CityProblem.HOUSING, (int)Math.round(engine.landValueAverage * 0.7));
		problemTable.put(CityProblem.TAXES, engine.cityTax * 10);
		problemTable.put(CityProblem.TRAFFIC, averageTrf());
		problemTable.put(CityProblem.UNEMPLOYMENT, getUnemployment());
		problemTable.put(CityProblem.FIRE, getFire());

		// Converte severidades em votos percentuais via amostragem estocástica
		problemVotes = voteProblems(problemTable);

		// Ordena os problemas do mais votado para o menos votado
		CityProblem [] probOrder = CityProblem.values();
		Arrays.sort(probOrder, new Comparator<CityProblem>() {
			public int compare(CityProblem a, CityProblem b) {
				return -(problemVotes.get(a).compareTo(problemVotes.get(b)));
			}});

		// Seleciona no máximo os 4 primeiros problemas que tenham recebido votos
		int c = 0;
		while (c < probOrder.length &&
				problemVotes.get(probOrder[c]).intValue() != 0 &&
				c < 4)
			c++;

		problemOrder = new CityProblem[c];
		for (int i = 0; i < c; i++) {
			problemOrder[i] = probOrder[i];
		}
	}

	/**
	 * Simula uma pesquisa de opinião entre os cidadãos sobre os piores problemas
	 * da cidade.
	 * <p>
	 * Percorre os problemas de forma cíclica em até 600 tentativas: em cada
	 * tentativa, sorteia um número de 0 a 300 e contabiliza um voto para o
	 * problema atual se o valor sorteado for menor que sua severidade em
	 * {@code probTab}. A votação encerra assim que 100 votos são coletados
	 * (ou após as 600 iterações).
	 *
	 * @param probTab mapa de severidade bruta para cada {@link CityProblem}.
	 * @return mapa com a quantidade de votos obtida por cada problema.
	 */
	EnumMap<CityProblem,Integer> voteProblems(Map<CityProblem,Integer> probTab)
	{
		CityProblem [] pp = CityProblem.values();
		int [] votes = new int[pp.length];

		int countVotes = 0;
		for (int i = 0; i < 600; i++) {
			if (PRNG.nextInt(301) < probTab.get(pp[i%pp.length])) {
				votes[i%pp.length]++;
				countVotes++;
				if (countVotes >= 100)
					break;
			}
		}

		EnumMap<CityProblem,Integer> rv = new EnumMap<CityProblem,Integer>(CityProblem.class);
		for (int i = 0; i < pp.length; i++) {
			rv.put(pp[i], votes[i]);
		}
		return rv;
	}

	/**
	 * Calcula a densidade média de tráfego nas áreas desenvolvidas da cidade
	 * (considerando apenas tiles com valor do terreno diferente de zero),
	 * aplicando o fator de escala {@code 2.4} e armazenando o resultado em
	 * {@code engine.trafficAverage}.
	 *
	 * @return índice médio de tráfego calculado para a avaliação.
	 */
	int averageTrf()
	{
		int count = 1; // começa em 1 para evitar divisão por zero
		int total = 0;

		for (int y = 0; y < engine.getHeight(); y++) {
			for (int x = 0; x < engine.getWidth(); x++) {
				// Considera apenas tiles que possuem valor de terreno diferente de zero
				if (engine.getLandValue(x, y) != 0) {
					total += engine.getTrafficDensity(x, y);
					count++;
				}
			}
		}

		engine.trafficAverage = (int)Math.round(((double)total / (double)count) * 2.4);
		return engine.trafficAverage;
	}

	/**
	 * Calcula o índice de desemprego comparando a população residencial
	 * ({@code resPop}) com a oferta de empregos em zonas comerciais e industriais
	 * ({@code (comPop + indPop) * 8}).
	 * <p>
	 * Quando a razão {@code r = resPop / empregos} ultrapassa {@code 1.0}, o
	 * excesso é escalado para a faixa {@code [0, 255]}; se houver mais vagas
	 * que trabalhadores, o valor pode ser negativo ou zero.
	 *
	 * @return pontuação de severidade do desemprego (limitada superiormente a 255).
	 */
	int getUnemployment()
	{
		int b = (engine.comPop + engine.indPop) * 8;
		if (b == 0)
			return 0;

		double r = (double)engine.resPop / (double)b;
		b = (int)Math.floor((r-1.0)*255);
		if (b > 255) {
			b = 255;
		}
		return b;
	}

	/**
	 * Calcula o índice de severidade de incêndios ativos proporcional à
	 * quantidade de tiles em chamas ({@code engine.firePop * 5}), limitado ao
	 * teto de {@code 255}.
	 *
	 * @return severidade de incêndios na faixa de 0 a 255.
	 */
	int getFire()
	{
		int z = engine.firePop * 5;
		return Math.min(255, z);
	}

	/**
	 * Restringe (limita) um valor real {@code x} ao intervalo fechado
	 * {@code [min, max]}.
	 *
	 * @param x   valor de entrada.
	 * @param min limite inferior permitido.
	 * @param max limite superior permitido.
	 * @return {@code min} se {@code x < min}, {@code max} se {@code x > max},
	 *         ou o próprio {@code x} caso contrário.
	 */
	static double clamp(double x, double min, double max)
	{
		return Math.max(min, Math.min(max, x));
	}

	/**
	 * Calcula a nova pontuação global da cidade ({@link #cityScore}, entre 0 e
	 * 1000) e sua variação ({@link #deltaCityScore}).
	 * <p>
	 * O algoritmo parte de uma nota base inversamente proporcional à soma das
	 * severidades de {@link #problemTable} e aplica em sequência diversos
	 * modificadores de gestão urbana:
	 * <ol>
	 *   <li><b>Penalidades por teto de crescimento (caps):</b> redução de 15%
	 *       para cada setor (residencial, comercial ou industrial) travado por
	 *       falta de estádio, porto ou aeroporto.</li>
	 *   <li><b>Subfinanciamento de serviços:</b> penaliza notas se a eficiência
	 *       de estradas ({@code roadEffect < 32}), polícia ou bombeiros
	 *       ({@code < 1000}) estiver abaixo do ideal.</li>
	 *   <li><b>Demanda muito negativa:</b> redução de 15% para cada válvula R/C/I
	 *       abaixo de {@code -1000}.</li>
	 *   <li><b>Tendência populacional ({@code SM}):</b> bônus proporcional em caso
	 *       de crescimento demográfico e penalidade em caso de retração.</li>
	 *   <li><b>Incêndios e impostos:</b> subtração direta da severidade de fogo e
	 *       da alíquota tributária ({@code cityTax}).</li>
	 *   <li><b>Cobertura de energia elétrica:</b> multiplica a nota pela fração
	 *       de zonas energizadas sobre o total de zonas.</li>
	 *   <li><b>Suavização exponencial:</b> o {@link #cityScore} final é a média
	 *       entre a pontuação anterior e a nova pontuação calculada {@code z},
	 *       evitando oscilações bruscas de um ciclo para outro.</li>
	 * </ol>
	 */
	void calculateScore()
	{
		int oldCityScore = cityScore;

		// Soma as severidades de todos os problemas urbanos
		int x = 0;
		for (Integer z : problemTable.values()) {
			x += z.intValue();
		}

		// Converte a soma em uma pontuação base de 0 a 1000 (quanto menos problemas, maior a nota)
		x /= 3;
		x = Math.min(256, x);

		double z = clamp((256 - x) * 4, 0, 1000);

		// Penalidades por limites de crescimento (falta de estádio/porto/aeroporto)
		if (engine.resCap) { z = 0.85 * z; }
		if (engine.comCap) { z = 0.85 * z; }
		if (engine.indCap) { z = 0.85 * z; }
		// Penalidades por financiamento insuficiente de estradas, polícia e bombeiros
		if (engine.roadEffect < 32) { z -= (32 - engine.roadEffect); }
		if (engine.policeEffect < 1000) { z *= (0.9 + (engine.policeEffect / 10000.1)); }
		if (engine.fireEffect < 1000) { z *= (0.9 + (engine.fireEffect / 10000.1)); }
		// Penalidades por demanda severamente negativa nos setores R/C/I
		if (engine.resValve < -1000) { z *= 0.85; }
		if (engine.comValve < -1000) { z *= 0.85; }
		if (engine.indValve < -1000) { z *= 0.85; }

		// Multiplicador de crescimento/declínio populacional (SM)
		double SM = 1.0;
		if (cityPop == 0 && deltaCityPop == 0) {
			SM = 1.0;
		}
		else if (deltaCityPop == cityPop) {
			SM = 1.0;
		}
		else if (deltaCityPop > 0) {
			SM = (double)deltaCityPop / (double)cityPop + 1.0;
		}
		else if (deltaCityPop < 0) {
			SM = 0.95 + ((double)deltaCityPop / (double)(cityPop-deltaCityPop));
		}
		z *= SM;
		z -= getFire();
		z -= engine.cityTax;

		// Pondera pela proporção de zonas que estão efetivamente energizadas
		int TM = engine.unpoweredZoneCount + engine.poweredZoneCount;
		SM = TM != 0 ? ((double)engine.poweredZoneCount / (double)TM) : 1.0;
		z *= SM;

		z = clamp(z, 0, 1000);

		// Suaviza a pontuação fazendo a média com o valor da avaliação anterior
		cityScore = (int)Math.round((cityScore + z) / 2.0);
		deltaCityScore = cityScore - oldCityScore;
	}

	/**
	 * Simula uma pesquisa de aprovação do prefeito com 100 cidadãos entrevistados.
	 * <p>
	 * Cada cidadão aprova ({@link #cityYes}) com probabilidade aproximadamente
	 * igual a {@code cityScore / 1001}, ou desaprova ({@link #cityNo}) caso
	 * contrário. Assim, cidades com a mesma pontuação ainda apresentam pequenas
	 * variações realistas no índice de aprovação.
	 */
	void doVotes()
	{
		cityYes = cityNo = 0;
		for (int i = 0; i < 100; i++) {
			if (PRNG.nextInt(1001) < cityScore) {
				cityYes++;
			} else {
				cityNo++;
			}
		}
	}

}

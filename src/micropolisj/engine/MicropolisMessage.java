// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumeração de todas as mensagens que o motor de simulação pode enviar ao
 * usuário durante o jogo (avisos de demanda, alertas de infraestrutura,
 * relatórios de desastres, marcos populacionais e erros de operação).
 * <p>
 * Os comentários numéricos preservam o número original da mensagem no código
 * clássico em C do Micropolis e o ponto de geração típico no motor.
 * O campo {@link #useNotificationPane} indica se a mensagem merece destaque no
 * painel de notificações (com ou sem foco em uma coordenada do mapa) ou se deve
 * aparecer apenas na barra de mensagens simples.
 */
public enum MicropolisMessage
{
	// Legenda original:       num_orig         gerado em                    verificação
	/** Cidadãos pedem mais zonas residenciais (orig. 1, gerado em doMessages). */
	NEED_RES,
	/** Cidadãos pedem mais zonas comerciais (orig. 2, gerado em doMessages). */
	NEED_COM,
	/** Cidadãos pedem mais zonas industriais (orig. 3, gerado em doMessages). */
	NEED_IND,
	/** Infraestrutura viária insuficiente; é preciso construir mais estradas (orig. 4, gerado em doMessages). */
	NEED_ROADS,
	/** Sistema ferroviário insuficiente para a demanda (orig. 5, gerado em doMessages). */
	NEED_RAILS,
	/** Capacidade energética insuficiente; construa outra usina (orig. 6, gerado em doMessages). */
	NEED_POWER,
	/** A população demanda a construção de um estádio (orig. 7, gerado em doMessages). */
	NEED_STADIUM,
	/** A indústria demanda a construção de um porto marítimo (orig. 8, gerado em doMessages). */
	NEED_SEAPORT,
	/** O comércio demanda a construção de um aeroporto (orig. 9, gerado em doMessages). */
	NEED_AIRPORT,
	/** Nível de poluição elevado na cidade (orig. 10, gerado em doMessages). */
	HIGH_POLLUTION,
	/** Nível de criminalidade elevado na cidade (orig. 11, gerado em doMessages). */
	HIGH_CRIME,
	/** Congestionamentos frequentes relatados nas vias (orig. 12, gerado em doMessages). */
	HIGH_TRAFFIC,
	/** Cobertura do corpo de bombeiros insuficiente (orig. 13, gerado em doMessages). */
	NEED_FIRESTATION,
	/** Cobertura policial insuficiente (orig. 14, gerado em doMessages). */
	NEED_POLICE,
	/** Apagões ocorrendo devido à sobrecarga na rede elétrica (orig. 15, gerado em doMessages). */
	BLACKOUTS,
	/** Cidadãos reclamam de impostos excessivos (orig. 16, gerado em doMessages). */
	HIGH_TAXES,
	/** Estradas se deteriorando por falta de verba de manutenção (orig. 17, gerado em doMessages). */
	ROADS_NEED_FUNDING,
	/** Corpo de bombeiros exige maior financiamento (orig. 18, gerado em doMessages). */
	FIRE_NEED_FUNDING,
	/** Departamento de polícia exige maior financiamento (orig. 19, gerado em doMessages). */
	POLICE_NEED_FUNDING,
	/** Relatório de incêndio ativo em uma localização da cidade (orig. 20). */
	FIRE_REPORT,
	/** Relatório de avistamento/ataque de monstro na cidade. */
	MONSTER_REPORT,
	/** Relatório de tornado avistado na cidade. */
	TORNADO_REPORT,
	/** Relatório de terremoto atingindo a cidade (orig. 23, gerado em makeEarthquake). */
	EARTHQUAKE_REPORT,
	/** Relatório de queda de avião. */
	PLANECRASH_REPORT,
	/** Relatório de naufrágio/colisão de navio. */
	SHIPWRECK_REPORT,
	/** Relatório de acidente ferroviário. */
	TRAIN_CRASH_REPORT,
	/** Relatório de queda de helicóptero. */
	COPTER_CRASH_REPORT,
	/** Alerta de alta taxa de desemprego. */
	HIGH_UNEMPLOYMENT,
	/** Alerta informando que a cidade ficou sem recursos financeiros. */
	OUT_OF_FUNDS_REPORT,
	/** Relatório de bombardeio incendiário (orig. 30, legado de cenários). */
	FIREBOMBING_REPORT,
	/** Cidadãos solicitam mais parques e áreas verdes. */
	NEED_PARKS,
	/** Relatório de explosão na cidade. */
	EXPLOSION_REPORT,
	/** Erro de ferramenta: fundos insuficientes para a construção solicitada (orig. 33, MainWindow.applyCurrentTool). */
	INSUFFICIENT_FUNDS,
	/** Erro de ferramenta: área precisa ser demolida/limpa antes de construir (orig. 34, MainWindow.applyCurrentTool). */
	BULLDOZE_FIRST,
	/** Marco de crescimento: população atingiu 2.000 habitantes — Vila/Town (orig. 35, checkGrowth). */
	POP_2K_REACHED,
	/** Marco de crescimento: população atingiu 10.000 habitantes — Cidade/City (orig. 36, checkGrowth). */
	POP_10K_REACHED,
	/** Marco de crescimento: população atingiu 50.000 habitantes — Capital (orig. 37, checkGrowth). */
	POP_50K_REACHED,
	/** Marco de crescimento: população atingiu 100.000 habitantes — Metrópole (orig. 38, checkGrowth). */
	POP_100K_REACHED,
	/** Marco de crescimento: população atingiu 500.000 habitantes — Megalópole (orig. 39, checkGrowth). */
	POP_500K_REACHED,
	/** Relatório de quedas parciais de energia/brownouts (orig. 40). */
	BROWNOUTS_REPORT,
	/** Relatório de trânsito intenso detectado pelo helicóptero (orig. 41, HelicopterSprite). */
	HEAVY_TRAFFIC_REPORT,
	/** Relatório de enchente ao longo da costa/rio. */
	FLOOD_REPORT,
	/** Relatório de derretimento nuclear em uma usina (orig. 43, doMeltdown). */
	MELTDOWN_REPORT,
	/** Relatório de tumultos/distúrbios civis. */
	RIOTING_REPORT,

	/** Mensagem adicionada no MicropolisJ: tentativa de acionar colapso nuclear sem haver usinas nucleares. */
	NO_NUCLEAR_PLANTS;

	/**
	 * Indica se esta mensagem deve ser exibida com destaque no painel de
	 * notificações da interface (em vez de aparecer apenas na barra de status).
	 */
	public boolean useNotificationPane = false;

	static
	{
	// Mensagens gerais (não associadas a uma coordenada específica do mapa)
	POP_2K_REACHED.useNotificationPane = true;
	POP_10K_REACHED.useNotificationPane = true;
	POP_50K_REACHED.useNotificationPane = true;
	POP_100K_REACHED.useNotificationPane = true;
	POP_500K_REACHED.useNotificationPane = true;
	HIGH_CRIME.useNotificationPane = true;
	HIGH_POLLUTION.useNotificationPane = true;

	// Mensagens de eventos localizados (geralmente permitem centralizar a câmera no ponto do ocorrido)
	FLOOD_REPORT.useNotificationPane = true;
	FIRE_REPORT.useNotificationPane = true;
	MONSTER_REPORT.useNotificationPane = true;
	TORNADO_REPORT.useNotificationPane = true;
	MELTDOWN_REPORT.useNotificationPane = true;
	EARTHQUAKE_REPORT.useNotificationPane = true;
	TRAIN_CRASH_REPORT.useNotificationPane = true;
	SHIPWRECK_REPORT.useNotificationPane = true;
	COPTER_CRASH_REPORT.useNotificationPane = true;
	PLANECRASH_REPORT.useNotificationPane = true;
	}
}

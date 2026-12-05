// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Estrutura de dados (DTO) que agrupa o resumo financeiro anual gerado pela
 * função de orçamento da cidade.
 * <p>
 * É preenchida pelo motor em {@link Micropolis#generateBudget()} e utilizada
 * pela janela de orçamento da interface gráfica para exibir receitas, despesas,
 * saldos e níveis de financiamento de estradas, bombeiros e polícia.
 *
 * @see micropolisj.engine.Micropolis#generateBudget
 */
public class BudgetNumbers
{
	/** Alíquota de imposto vigente (percentual inteiro, tipicamente de 0 a 20). */
	public int taxRate;

	/** Receita total estimada ou arrecadada com impostos no período anual. */
	public int taxIncome;

	/** Soma das despesas operacionais financiadas (estradas + bombeiros + polícia). */
	public int operatingExpenses;

	/** Saldo em caixa da cidade antes do fechamento do orçamento anual. */
	public int previousBalance;

	/** Saldo projetado ou resultante após somar impostos e deduzir despesas operacionais. */
	public int newBalance;

	/** Verba total solicitada para manutenção integral das estradas e ferrovias. */
	public int roadRequest;

	/** Valor efetivamente alocado para manutenção de estradas no orçamento. */
	public int roadFunded;

	/** Percentual de atendimento do orçamento de estradas (entre {@code 0.0} e {@code 1.0}). */
	public double roadPercent;

	/** Verba total solicitada para custeio integral dos corpos de bombeiros. */
	public int fireRequest;

	/** Valor efetivamente alocado para os corpos de bombeiros no orçamento. */
	public int fireFunded;

	/** Percentual de atendimento do orçamento de bombeiros (entre {@code 0.0} e {@code 1.0}). */
	public double firePercent;

	/** Verba total solicitada para custeio integral das delegacias de polícia. */
	public int policeRequest;

	/** Valor efetivamente alocado para a polícia no orçamento. */
	public int policeFunded;

	/** Percentual de atendimento do orçamento policial (entre {@code 0.0} e {@code 1.0}). */
	public double policePercent;
}

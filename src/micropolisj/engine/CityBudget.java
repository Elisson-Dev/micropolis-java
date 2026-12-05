// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Mantém o estado financeiro interno da cidade ao longo do exercício fiscal.
 * <p>
 * Além do caixa disponível ({@link #totalFunds}), esta classe acumula em
 * contas temporárias ("escrow") os tributos arrecadados e os valores
 * pré-provisionados de manutenção de estradas, bombeiros e polícia durante as
 * frações do ano fiscal (cada ano é dividido em {@code TAXFREQ} ciclos de
 * coleta dentro de {@link Micropolis}).
 */
public class CityBudget
{
	/** Referência à instância da cidade ({@link Micropolis}) proprietária deste orçamento. */
	private final Micropolis city;

	/**
	 * Quantia total de dinheiro disponível em caixa para o prefeito gastar.
	 */
	public int totalFunds;

	/**
	 * Montante de impostos arrecadados até o momento no período fiscal atual,
	 * acumulado em frações de {@code 1/TAXFREQ} do ano.
	 */
	int taxFund;

	/**
	 * Valor pré-alocado (em reserva/"escrow") para manutenção das estradas no
	 * período fiscal atual, em frações de {@code 1/TAXFREQ}.
	 */
	int roadFundEscrow;

	/**
	 * Valor pré-alocado (em reserva/"escrow") para manutenção dos corpos de
	 * bombeiros no período fiscal atual, em frações de {@code 1/TAXFREQ}.
	 */
	int fireFundEscrow;

	/**
	 * Valor pré-alocado (em reserva/"escrow") para manutenção das delegacias
	 * de polícia no período fiscal atual, em frações de {@code 1/TAXFREQ}.
	 */
	int policeFundEscrow;

	/**
	 * Cria o registro financeiro associado a uma instância de cidade.
	 *
	 * @param city motor da cidade ao qual este orçamento pertence.
	 */
	CityBudget(Micropolis city)
	{
		this.city = city;
	}
}

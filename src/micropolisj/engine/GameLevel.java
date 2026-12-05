// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Classe utilitária que define e valida os níveis de dificuldade do jogo
 * (0 = Fácil, 1 = Médio, 2 = Difícil) e determina a verba inicial da cidade
 * para cada nível.
 * <p>
 * Além do saldo inicial, o nível de dificuldade também influencia aspectos da
 * simulação como arrecadação tributária e frequência de desastres em
 * {@link Micropolis}.
 */
public class GameLevel
{
	/** Menor nível de dificuldade válido (0 = Fácil). */
	public static final int MIN_LEVEL = 0;

	/** Maior nível de dificuldade válido (2 = Difícil). */
	public static final int MAX_LEVEL = 2;

	/**
	 * Verifica se um código inteiro corresponde a um nível de dificuldade válido.
	 *
	 * @param lev código numérico do nível de dificuldade a verificar.
	 * @return {@code true} se {@code lev} estiver entre {@link #MIN_LEVEL} e
	 *         {@link #MAX_LEVEL} (inclusive); caso contrário, {@code false}.
	 */
	public static boolean isValid(int lev)
	{
		return lev >= MIN_LEVEL && lev <= MAX_LEVEL;
	}

	/**
	 * Retorna o valor inicial em caixa (em dólares simulados) concedido ao
	 * jogador ao iniciar uma nova cidade no nível de dificuldade informado.
	 * <ul>
	 *   <li>Nível 0 (Fácil): $20.000</li>
	 *   <li>Nível 1 (Médio): $10.000</li>
	 *   <li>Nível 2 (Difícil): $5.000</li>
	 * </ul>
	 *
	 * @param lev código do nível de dificuldade ({@code 0}, {@code 1} ou {@code 2}).
	 * @return montante inicial de recursos financeiros da cidade.
	 * @throws Error se {@code lev} não corresponder a nenhum nível conhecido.
	 */
	public static int getStartingFunds(int lev)
	{
		switch (lev) {
		case 0: return 20000;
		case 1: return 10000;
		case 2: return 5000;
		default:
			throw new Error("unexpected game level: "+lev);
		}
	}

	/** Construtor privado para impedir a instanciação desta classe utilitária. */
	private GameLevel() {}
}

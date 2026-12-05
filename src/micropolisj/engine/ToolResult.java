// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Enumera os possíveis resultados retornados ao tentar aplicar uma ferramenta
 * ao mapa na arquitetura transacional ({@link ToolEffect#apply()}).
 *
 * <p>Os comentários numéricos preservam a correspondência histórica com os
 * códigos de retorno inteiros da implementação original em C do Micropolis.</p>
 */
public enum ToolResult
{
	/** A ferramenta foi aplicada com sucesso, alterando o mapa e debitando o custo. */
	SUCCESS, // 1
	/** Nenhuma alteração foi necessária ou realizada (ex.: terreno já no estado desejado). */
	NONE,    // 0
	/** Posição inválida, fora dos limites do mapa ou bloqueada por obstáculo não removível. */
	UH_OH,   // -1; posição inválida
	/** O caixa da cidade não possui fundos suficientes para cobrir o custo acumulado da transação. */
	INSUFFICIENT_FUNDS;   // -2
}

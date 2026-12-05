// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Contrato central da arquitetura transacional (Command/Transaction) do
 * subsistema de ferramentas.
 *
 * <p>Em vez de manipular diretamente a matriz do mapa em {@link Micropolis},
 * toda a lógica de construção, demolição e conexão automática interage apenas
 * com esta interface. As operações de escrita ({@link #setTile}, {@link #spend},
 * {@link #makeSound} e {@link #toolResult}) são registradas em um buffer
 * intermediário ({@link ToolPreview}), permitindo reutilizar exatamente o mesmo
 * código tanto para gerar uma pré-visualização segura quanto para confirmar
 * atomicamente as alterações no mapa real via {@link ToolEffect#apply()}.</p>
 *
 * <p>Além disso, como todas as coordenadas são relativas a uma origem implícita,
 * implementações decoradoras como {@link TranslatedToolEffect} podem deslocar o
 * sistema de coordenadas de forma transparente.</p>
 */
public interface ToolEffectIfc
{
	/**
	 * Obtém o identificador do tile em uma posição relativa à origem atual.
	 *
	 * @param dx deslocamento horizontal relativo
	 * @param dy deslocamento vertical relativo
	 * @return identificador de tile não negativo (valor pendente no buffer ou
	 *         valor atual do mapa da cidade)
	 */
	int getTile(int dx, int dy);

	/**
	 * Agenda um efeito sonoro associado a uma posição relativa, a ser reproduzido
	 * apenas se a transação for efetivamente confirmada no mapa.
	 *
	 * @param dx deslocamento horizontal relativo
	 * @param dy deslocamento vertical relativo
	 * @param sound efeito sonoro a emitir
	 */
	void makeSound(int dx, int dy, Sound sound);

	/**
	 * Registra um novo valor de tile em uma posição relativa no buffer da transação.
	 *
	 * @param dx deslocamento horizontal relativo
	 * @param dy deslocamento vertical relativo
	 * @param tileValue código do tile a gravar
	 */
	void setTile(int dx, int dy, int tileValue);

	/**
	 * Acumula um valor monetário a ser debitado dos fundos da cidade quando a
	 * transação for confirmada.
	 *
	 * @param amount custo a acrescentar ao total da operação
	 */
	void spend(int amount);

	/**
	 * Registra um código de resultado explícito para a operação (por exemplo,
	 * {@link ToolResult#UH_OH} quando uma regra de posicionamento falha).
	 *
	 * @param tr resultado da aplicação da ferramenta
	 */
	void toolResult(ToolResult tr);
}

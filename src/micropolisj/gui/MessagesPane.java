// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.util.*;
import javax.swing.*;
import javax.swing.text.*;

import micropolisj.engine.*;

/**
 * Painel de histórico de mensagens da cidade, baseado no componente Swing {@link JTextPane}.
 *
 * <p>Opera em modo somente leitura e exibe cronologicamente os avisos emitidos pelo motor
 * de simulação ({@link MicropolisMessage}), como falta de energia, desastres, crescimento
 * populacional e alertas de orçamento. As mensagens são localizadas a partir do
 * {@link ResourceBundle} {@code micropolisj.CityMessages} e anexadas diretamente ao
 * {@link StyledDocument} subjacente do componente.
 */
public class MessagesPane extends JTextPane
{
	/** Pacote de strings internacionalizadas com o texto curto de cada mensagem da cidade (obtido de {@link MainWindow#cityMessageStrings} por instância para acompanhar trocas de idioma). */
	final ResourceBundle cityMessageStrings = MainWindow.cityMessageStrings;

	/**
	 * Constrói o painel de mensagens configurando o {@link JTextPane} como não editável,
	 * impedindo que o jogador altere manualmente o registro de eventos.
	 */
	public MessagesPane()
	{
		setEditable(false);
	}

	/**
	 * Resolve o texto localizado de uma {@link MicropolisMessage} e o acrescenta ao final do painel.
	 *
	 * @param message enumeração da mensagem disparada pelo motor de simulação
	 */
	public void appendCityMessage(MicropolisMessage message)
	{
		appendMessageText(cityMessageStrings.getString(message.name()));
	}

	/**
	 * Insere uma nova linha de texto no final do {@link StyledDocument} mantido pelo {@link JTextPane}.
	 *
	 * <p>Se o documento já contiver mensagens anteriores, uma quebra de linha é inserida antes
	 * do novo texto para manter cada evento em sua própria linha.
	 *
	 * @param messageText texto já localizado a ser exibido
	 */
	void appendMessageText(String messageText)
	{
		try {
			StyledDocument doc = getStyledDocument();
			if (doc.getLength() != 0) {
				doc.insertString(doc.getLength(), "\n", null);
			}
			doc.insertString(doc.getLength(), messageText, null);
		}
		catch (BadLocationException e) {
			throw new Error("unexpected", e);
		}
	}
}

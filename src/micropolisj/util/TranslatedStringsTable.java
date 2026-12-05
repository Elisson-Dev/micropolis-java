// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.util;

import java.awt.*;
import javax.swing.*;
import javax.swing.table.*;

/**
 * Componente de tabela Swing (camada <strong>View</strong> do padrão MVC do
 * {@link JTable}) especializado na exibição e edição das strings traduzidas na
 * {@link TranslationTool}.
 * <p>
 * Esta classe delega toda a gestão de dados, chaves de {@code .properties},
 * colunas por {@code Locale} e regras de editabilidade ao {@link TableModel}
 * fornecido (normalmente uma instância de {@link StringsModel}). Como
 * {@link StringsModel#getColumnClass(int)} declara todas as colunas como
 * {@link String}, registrar um {@link DefaultCellEditor} baseado em
 * {@link JTextField} para {@code String.class} permite editar cada tradução
 * diretamente na célula; ao confirmar a edição, o {@code JTable} repassa o
 * texto Unicode digitado para {@link TableModel#setValueAt(Object, int, int)},
 * que depois será gravado com o devido escape/codificação do formato
 * {@code .properties}.
 * </p>
 */
public class TranslatedStringsTable extends JTable
{
	/**
	 * Cria a tabela de traduções vinculada ao modelo de dados informado e
	 * configura um editor de células baseado em {@link JTextField} para todas as
	 * colunas do tipo {@link String}.
	 *
	 * @param tm modelo tabular ({@link TableModel}, tipicamente {@link StringsModel})
	 *           que fornece linhas, colunas, valores e notificações de mudança.
	 */
	public TranslatedStringsTable(TableModel tm)
	{
		super(tm);
		// Configura o editor padrão em linha (campo de texto simples) para edição das células de tradução.
		setDefaultEditor(String.class, new DefaultCellEditor(new JTextField()));
	}
}

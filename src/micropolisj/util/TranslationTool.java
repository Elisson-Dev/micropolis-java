// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.util;

import java.awt.*;
import java.awt.event.*;
import java.io.*;
import java.util.*;
import javax.swing.*;
import javax.swing.table.*;

/**
 * Ferramenta gráfica (Swing) para criação, edição e teste de traduções
 * (localizações) das mensagens e textos do MicropolisJ.
 * <p>
 * Esta janela atua como camada de <strong>Visão e Controle</strong> sobre a
 * arquitetura MVC do componente {@link JTable}:
 * </p>
 * <ul>
 *   <li><strong>Modelo ({@link StringsModel}):</strong> estende
 *       {@link javax.swing.table.AbstractTableModel} e gerencia as chaves de
 *       texto, os idiomas carregados ({@link Locale}) e a persistência dos
 *       arquivos {@code .properties} usados pelo {@link java.util.ResourceBundle};</li>
 *   <li><strong>Visão ({@link TranslatedStringsTable}):</strong> subclasse de
 *       {@link JTable} que exibe e permite editar em linha as células de tradução;</li>
 *   <li><strong>Controle ({@code TranslationTool}):</strong> trata os botões de
 *       adicionar/remover {@code Locale}, salvar alterações, executar o jogo em
 *       um processo isolado com o {@code Locale} escolhido e orientar o envio
 *       dos arquivos traduzidos.</li>
 * </ul>
 * <p>
 * Os arquivos traduzidos são salvos no formato padrão Java {@code .properties}
 * (codificação ISO-8859-1 com sequências de escape Unicode automáticas geradas
 * por {@link Properties#store(OutputStream, String)}), mantendo total
 * compatibilidade com o carregamento via {@link java.util.ResourceBundle} em
 * tempo de execução.
 * </p>
 */
public class TranslationTool extends JFrame
{
	/** Tabela Swing que exibe as chaves de texto e suas traduções por idioma. */
	JTable stringsTable;

	/** Modelo MVC de tabela que armazena os conjuntos de propriedades por {@code Locale}. */
	StringsModel stringsModel;

	/** Botão para remover um idioma da sessão de edição atual. */
	JButton removeBtn;

	/** Botão para abrir o MicropolisJ em um novo processo testando um idioma traduzido. */
	JButton testBtn;

	/** Botão que salva e mostra instruções de envio dos arquivos {@code .properties} gerados. */
	JButton submitBtn;

	/**
	 * Constrói a janela principal da ferramenta de tradução, inicializa o
	 * {@link StringsModel} com o {@code Locale} padrão (base em inglês, {@code null}),
	 * vincula a {@link TranslatedStringsTable} e configura os botões de ação e o
	 * salvamento automático ao fechar a janela.
	 */
	public TranslationTool()
	{
		setTitle("MicropolisJ Translation Tool");

		try {
		// Inicializa o modelo carregando o conjunto base (code == null, exibido como coluna "C").
		stringsModel = new StringsModel();
		stringsModel.addLocale(null);

		}
		catch (IOException e) {
			JOptionPane.showMessageDialog(this,
				e, "Error", JOptionPane.ERROR_MESSAGE);
			System.exit(1);
		}

		// Conecta a visão (JTable) ao modelo (AbstractTableModel) dentro de um painel com barra de rolagem.
		stringsTable = new TranslatedStringsTable(stringsModel);
		JScrollPane scrollPane = new JScrollPane(stringsTable);
		stringsTable.setFillsViewportHeight(true);
		getContentPane().add(scrollPane, BorderLayout.CENTER);

		JPanel buttonPane = new JPanel();
		getContentPane().add(buttonPane, BorderLayout.SOUTH);

		JButton btn;
		btn = new JButton("Add Locale...");
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onAddLocaleClicked();
			}});
		buttonPane.add(btn);

		removeBtn = new JButton("Remove Locale");
		removeBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onRemoveLocaleClicked();
			}});
		buttonPane.add(removeBtn);

		testBtn = new JButton("Test");
		testBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onTestClicked();
			}});
		buttonPane.add(testBtn);

		submitBtn = new JButton("Submit");
		submitBtn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				onSubmitClicked();
			}});
		buttonPane.add(submitBtn);

		updateButtonsEnabled();

		pack();
		setDefaultCloseOperation(WindowConstants.DO_NOTHING_ON_CLOSE);
		setLocationRelativeTo(null);

		// Intercepta o fechamento da janela para garantir que alterações pendentes sejam salvas.
		addWindowListener(new WindowAdapter() {
			public void windowClosing(WindowEvent evt) {
				closeWindow();
			}});
	}

	/**
	 * Salva eventuais traduções modificadas e libera os recursos da janela.
	 */
	private void closeWindow()
	{
		maybeSave();
		dispose();
	}

	/**
	 * Localiza o arquivo JAR (ou diretório de classes) a partir do qual o motor
	 * do MicropolisJ está sendo executado, para montar o classpath de teste.
	 *
	 * @return referência {@link File} para o JAR ou diretório de código-fonte compilado.
	 */
	private File getMicropolisJarFile()
	{
		try{

		Class mclass = micropolisj.engine.Micropolis.class;
		return new File(
			mclass.getProtectionDomain()
				.getCodeSource().getLocation().toURI().getPath()
			);

		} catch (java.net.URISyntaxException e) {
			throw new Error("unexpected: "+e, e);
		}
	}

	/**
	 * Manipula o clique no botão "Test", salvando as traduções e iniciando uma
	 * nova instância da JVM executando {@code micropolisj.Main} configurada para
	 * o {@code Locale} selecionado.
	 * <p>
	 * O diretório de trabalho do usuário ({@code stringsModel.workingDirectory})
	 * é colocado <em>antes</em> do JAR do jogo no {@code classpath}. Assim, quando
	 * o {@link java.util.ResourceBundle} procura arquivos {@code .properties}
	 * para os parâmetros {@code -Duser.language}, {@code -Duser.country} e
	 * {@code -Duser.variant}, as traduções recém-editadas têm prioridade sobre
	 * as empacotadas no JAR. Também é passada a propriedade
	 * {@code -Dmicropolisj.ignore_language_pref=true} para que uma preferência
	 * de idioma salva anteriormente em {@link micropolisj.gui.MainWindow} não
	 * sobrescreva o {@code Locale} selecionado para teste.
	 * </p>
	 */
	private void onTestClicked()
	{
		maybeSave();

		String code = pickLocale(
				"Which locale do you want to test?",
				"Test Locale"
				);
		if (code == null) {
			return;
		}

		// Decompõe o código no formato idioma[_país[_variante]] para passar como propriedades da JVM.
		String [] localeParts = code.split("_");
		String selLanguage = localeParts.length >= 1 ? localeParts[0] : "";
		String selCountry = localeParts.length >= 2 ? localeParts[1] : "";
		String selVariant = localeParts.length >= 3 ? localeParts[2] : "";

		File javaExe = new File(System.getProperty("java.home"));
		javaExe = new File(javaExe, "bin");
		javaExe = new File(javaExe, "java");

		try
		{
			String javaPath = javaExe.toString();
			// Coloca o diretório das traduções locais à frente do JAR para sobrepor os ResourceBundles padrão.
			String classPath = stringsModel.workingDirectory.toString()
				+ System.getProperty("path.separator")
				+ getMicropolisJarFile().toString();

			// Ignora a preferência de idioma salva para respeitar o Locale explicitamente testado.
			ProcessBuilder processBuilder =
			new ProcessBuilder(javaPath,
				"-Dmicropolisj.ignore_language_pref=true",
				"-Duser.language="+selLanguage,
				"-Duser.country="+selCountry,
				"-Duser.variant="+selVariant,
				"-cp",
				classPath,
				"micropolisj.Main"
				);
			processBuilder.start();
		}
		catch (Exception e)
		{
			JOptionPane.showMessageDialog(this,
				e.getMessage(),
				"Error",
				JOptionPane.ERROR_MESSAGE);
		}
	}

	/**
	 * Tenta persistir no disco todas as traduções marcadas como modificadas no
	 * {@link #stringsModel}, exibindo uma caixa de erro ao usuário caso ocorra
	 * alguma falha de entrada/saída.
	 */
	private void maybeSave()
	{
		try
		{
			stringsModel.save();
		}
		catch (Exception e)
		{
			JOptionPane.showMessageDialog(this,
				e.getMessage(),
				"Error",
				JOptionPane.ERROR_MESSAGE);
		}
	}

	/**
	 * Manipula o clique no botão "Add Locale...", solicitando ao usuário os
	 * componentes do {@link Locale} (idioma obrigatório, país opcional e variante
	 * opcional — pré-preenchidos com o {@link Locale#getDefault()} do sistema) e
	 * adicionando a nova coluna editável ao {@link #stringsModel}.
	 */
	private void onAddLocaleClicked()
	{
		maybeSave();

		Locale L = Locale.getDefault();

		JTextField langEntry = new JTextField(L.getLanguage());
		JTextField countryEntry = new JTextField(L.getCountry());
		JTextField variantEntry = new JTextField(L.getVariant());

		JComponent [] inputs = new JComponent[] {
			new JLabel("Language"),
			langEntry,
			new JLabel("Country"),
			countryEntry,
			new JLabel("Variant (optional)"),
			variantEntry
			};
		int rv = JOptionPane.showOptionDialog(this,
			inputs,
			"Add Locale",
			JOptionPane.OK_CANCEL_OPTION,
			JOptionPane.PLAIN_MESSAGE,
			null, null, null);
		if (rv != JOptionPane.OK_OPTION)
			return;

		try
		{
			String lastLanguage = langEntry.getText();
			String lastCountry = countryEntry.getText();
			String lastVariant = variantEntry.getText();

			if (lastLanguage.length() == 0) {
				throw new Exception("Language is required");
			}

			// Monta o sufixo padrão de ResourceBundle: idioma, idioma_PAIS ou idioma_PAIS_variante.
			String code = lastLanguage;
			if (lastCountry.length() != 0) {
				code += "_" + lastCountry;
				if (lastVariant.length() != 0) {
					code += "_" + lastVariant;
				}
			}
			else if (lastVariant.length() != 0) {
				throw new Exception("Cannot specify variant without a country code.");
			}

			stringsModel.addLocale(code);
			updateButtonsEnabled();
		}
		catch (Exception e)
		{
			JOptionPane.showMessageDialog(this,
				e.getMessage(),
				"Error",
				JOptionPane.ERROR_MESSAGE);
		}
	}

	/**
	 * Habilita ou desabilita os botões de remoção, teste e envio conforme existam
	 * ou não idiomas adicionais além do conjunto padrão ({@code code == null}).
	 */
	private void updateButtonsEnabled()
	{
		int count = stringsModel.getAllLocaleCodes().length;
		removeBtn.setEnabled(count > 1);
		testBtn.setEnabled(count > 1);
		submitBtn.setEnabled(count > 1);
	}

	/**
	 * Permite que o usuário escolha um dos códigos de {@code Locale} carregados
	 * (excluindo o conjunto padrão {@code null}).
	 * <p>
	 * Caso exista apenas um idioma traduzível aberto, retorna-o diretamente sem
	 * exibir o diálogo de seleção; se não houver nenhum, retorna {@code null}.
	 * </p>
	 *
	 * @param message  mensagem explicativa exibida acima da lista suspensa.
	 * @param dlgTitle título da caixa de diálogo.
	 * @return o código de {@code Locale} escolhido (ex.: {@code "pt_BR"}), ou
	 *         {@code null} se o usuário cancelar ou não houver idiomas disponíveis.
	 */
	String pickLocale(String message, String dlgTitle)
	{
		String[] locales = stringsModel.getAllLocaleCodes();
		JComboBox<String> localeCb = new JComboBox<String>();
		for (int i = 0; i < locales.length; i++) {
			if (locales[i] != null) {
				localeCb.addItem(locales[i]);
			}
		}

		if (localeCb.getItemCount() == 1) {
			return (String) localeCb.getItemAt(0);
		}
		else if (localeCb.getItemCount() == 0) {
			return null;
		}

		localeCb.setSelectedIndex(localeCb.getItemCount()-1);

		JComponent [] inputs = new JComponent[] {
			new JLabel(message),
			localeCb
			};
		int rv = JOptionPane.showOptionDialog(this,
			inputs,
			dlgTitle,
			JOptionPane.OK_CANCEL_OPTION,
			JOptionPane.PLAIN_MESSAGE,
			null, null, null);
		if (rv != JOptionPane.OK_OPTION)
			return null;

		return (String) localeCb.getSelectedItem();
	}

	/**
	 * Manipula o clique no botão "Remove Locale", salvando alterações pendentes e
	 * removendo da tabela a coluna correspondente ao idioma selecionado pelo usuário.
	 */
	private void onRemoveLocaleClicked()
	{
		maybeSave();
		String code = pickLocale(
				"Which locale do you want to remove?",
				"Remove Locale"
				);
		if (code != null) {
			stringsModel.removeLocale(code);
			updateButtonsEnabled();
		}
	}

	/**
	 * Manipula o clique no botão "Submit", salvando os arquivos {@code .properties}
	 * do idioma escolhido e exibindo uma caixa informativa com o diretório local e
	 * a lista dos arquivos gerados para envio ao projeto.
	 */
	private void onSubmitClicked()
	{
		maybeSave();
		String code = pickLocale(
				"Which locale do you want to submit?",
				"Submit Locale"
				);
		if (code == null) return;

		String msg = "";
		msg = msg + "Your translated strings have been saved to\n";
		msg = msg + new File(stringsModel.workingDirectory, "micropolisj").toString() + "\n";
		msg = msg + "as:\n";
		for (int i = 0; i < stringsModel.FILES.length; i++) {
			msg = msg + " * "
				+ stringsModel.FILES[i]+"_"+code+".properties"
				+ "\n";
		}
		msg = msg + "\n";
		msg = msg + "Submit these files to the Micropolis website\n";
		msg = msg + "https://code.google.com/p/micropolis\n";
		msg = msg + "(Open a new \"Issue\" and attach the files to the issue.)";

		JOptionPane.showMessageDialog(this,
			msg, "Submit Locale",
			JOptionPane.INFORMATION_MESSAGE);
	}

	/**
	 * Ponto de entrada independente da ferramenta de tradução do MicropolisJ.
	 *
	 * @param args argumentos de linha de comando (não utilizados).
	 * @throws Exception se ocorrer erro inesperado durante a inicialização.
	 */
	public static void main(String [] args)
		throws Exception
	{
		new TranslationTool().setVisible(true);
	}

}

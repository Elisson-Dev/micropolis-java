// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.util;

import java.io.*;
import java.util.*;
import javax.swing.table.*;

/**
 * Modelo de dados tabular (camada <strong>Model</strong> do padrão MVC do
 * {@link javax.swing.JTable}) utilizado pela {@link TranslationTool}.
 * <p>
 * Ao estender {@link AbstractTableModel}, esta classe desacopla o armazenamento
 * e a persistência das traduções da sua apresentação visual em
 * {@link TranslatedStringsTable}:
 * </p>
 * <ul>
 *   <li><strong>Linhas:</strong> cada linha representa uma chave de texto
 *       ({@link StringInfo}) pertencente a um dos quatro conjuntos de
 *       {@link java.util.ResourceBundle} listados em {@link #FILES};</li>
 *   <li><strong>Colunas:</strong> a coluna {@code 0} exibe o identificador da
 *       chave (somente leitura); as colunas seguintes ({@code 1..N}) correspondem
 *       aos {@code Locale}s carregados em {@link #locales}, sendo a coluna do
 *       idioma base ({@code code == null}, rotulada {@code "C"}) também somente
 *       leitura e as demais editáveis pelo tradutor.</li>
 * </ul>
 * <p>
 * <strong>Carregamento, salvamento e codificação ({@code .properties}):</strong>
 * os arquivos de tradução seguem a convenção do {@link java.util.ResourceBundle}
 * ({@code <bundle>_<locale>.properties}). Tanto {@link Properties#load(InputStream)}
 * quanto {@link Properties#store(OutputStream, String)} operam sobre fluxos de
 * bytes em codificação <strong>ISO-8859-1</strong> (Latin-1): ao salvar,
 * caracteres fora do intervalo ISO-8859-1 (como acentos estendidos, alfabetos
 * não latinos ou símbolos) e caracteres especiais do formato ({@code =},
 * {@code :}, barra invertida e quebras de linha) recebem escape automático em
 * sequências hexadecimais Unicode, exatamente no mesmo formato produzido pelo
 * {@code native2ascii} durante o build do projeto e esperado pelo
 * {@link java.util.ResourceBundle} em tempo de execução.
 * </p>
 */
class StringsModel extends AbstractTableModel
{
	/** Lista ordenada de todas as chaves de texto carregadas dos arquivos base. */
	StringInfo [] strings;

	/** Lista de idiomas ({@code Locale}) atualmente abertos como colunas na tabela. */
	ArrayList<MyLocaleInfo> locales = new ArrayList<MyLocaleInfo>();

	/**
	 * Agrupa os mapas de propriedades ({@link Properties}) e o estado de
	 * modificação de um único {@code Locale} carregado no modelo.
	 */
	static class MyLocaleInfo
	{
		/**
		 * Código do {@code Locale} no formato {@code idioma[_PAIS[_variante]]}
		 * (ex.: {@code "pt_BR"}), ou {@code null} para o idioma base padrão.
		 */
		String code;

		/** Mapa que associa cada nome de bundle ({@link #FILES}) ao seu objeto {@link Properties}. */
		HashMap<String,Properties> propsMap = new HashMap<String,Properties>();

		/** Indica se houve alterações ainda não salvas em disco para este {@code Locale}. */
		boolean dirty;

		/**
		 * Cria um descritor de {@code Locale} para o código informado.
		 *
		 * @param code código do {@code Locale} ou {@code null} para o conjunto base.
		 */
		MyLocaleInfo(String code) {
			this.code = code;
		}
	}

	/**
	 * Identifica de forma única uma entrada traduzível, combinando o nome do
	 * bundle {@code .properties} de origem e a chave ({@code id}) dentro dele.
	 */
	static class StringInfo
	{
		/** Nome base do arquivo {@code .properties} (um dos elementos de {@link #FILES}). */
		String file;

		/** Chave da string dentro do arquivo {@code .properties}. */
		String id;

		/**
		 * Constrói uma referência para uma chave de texto específica.
		 *
		 * @param file nome base do bundle {@code .properties}.
		 * @param id   identificador da propriedade.
		 */
		StringInfo(String file, String id)
		{
			this.file = file;
			this.id = id;
		}
	}

	/**
	 * Nomes base dos quatro {@link java.util.ResourceBundle}s do pacote
	 * {@code micropolisj} que contêm todas as mensagens e rótulos traduzíveis do jogo.
	 */
	static final String [] FILES = {
		"CityMessages",
		"CityStrings",
		"GuiStrings",
		"StatusMessages"
		};

	/** Diretório local do usuário ({@code ~/micropolis-translations}) onde as traduções são salvas. */
	File workingDirectory;

	/**
	 * Inicializa o modelo definindo o diretório de trabalho do usuário e
	 * carregando todas as chaves existentes nos arquivos base listados em
	 * {@link #FILES} para compor as linhas da tabela.
	 *
	 * @throws IOException se ocorrer erro ao ler qualquer arquivo base {@code .properties}.
	 */
	StringsModel() throws IOException
	{
		workingDirectory = new File(
			new File(System.getProperty("user.home")),
			"micropolis-translations"
			);

		ArrayList<StringInfo> ss = new ArrayList<StringInfo>();
		for (String f : FILES) {
			loadStrings(f, ss);
		}
		strings = ss.toArray(new StringInfo[0]);
	}

	/**
	 * Lê as chaves de um arquivo {@code .properties} base empacotado no classpath
	 * ({@code /micropolisj/<file>.properties}), ordena-as alfabeticamente e
	 * adiciona cada entrada à lista de linhas da tabela.
	 *
	 * @param file nome base do bundle (ex.: {@code "GuiStrings"}).
	 * @param ss   lista acumuladora que receberá os objetos {@link StringInfo}.
	 * @throws IOException se o recurso não puder ser lido.
	 */
	static void loadStrings(String file, ArrayList<StringInfo> ss)
		throws IOException
	{
		Properties p = new Properties();
		p.load(StringsModel.class.getResourceAsStream("/micropolisj/"+file+".properties"));
		String [] propNames = p.keySet().toArray(new String[0]);
		Arrays.sort(propNames);

		for (String propName : propNames)
		{
			StringInfo si = new StringInfo(file, propName);
			ss.add(si);
		}
	}

	/**
	 * Retorna o valor exibido pelo {@link javax.swing.JTable} na célula {@code (row, col)}.
	 * <p>
	 * Na coluna {@code 0}, retorna o identificador da chave; nas demais colunas,
	 * consulta o objeto {@link Properties} do {@code Locale} correspondente.
	 * </p>
	 *
	 * @param row índice da linha (correspondente a {@link #strings}).
	 * @param col índice da coluna ({@code 0} para chave, {@code >= 1} para idiomas).
	 * @return texto da chave ou tradução correspondente (pode ser {@code null} se ainda não traduzida).
	 */
	public Object getValueAt(int row, int col)
	{
		StringInfo si = strings[row];
		if (col == 0) {
			return si.id;
		}

		MyLocaleInfo l = locales.get(col-1);
		Properties p = l.propsMap.get(si.file);
		return p.getProperty(si.id);
	}

	/**
	 * Retorna o número total de linhas da tabela (quantidade de chaves traduzíveis).
	 *
	 * @return total de chaves carregadas em {@link #strings}.
	 */
	@Override
	public int getRowCount()
	{
		return strings.length;
	}

	/**
	 * Retorna o número total de colunas da tabela: 1 coluna fixa para as chaves
	 * mais 1 coluna para cada {@code Locale} em {@link #locales}.
	 *
	 * @return quantidade total de colunas.
	 */
	@Override
	public int getColumnCount()
	{
		return 1 + locales.size();
	}

	/**
	 * Informa ao {@link javax.swing.JTable} que todas as colunas contêm valores
	 * do tipo {@link String}, permitindo o uso do editor textual configurado em
	 * {@link TranslatedStringsTable}.
	 *
	 * @param col índice da coluna consultada.
	 * @return {@code String.class}.
	 */
	@Override
	public Class getColumnClass(int col)
	{
		return String.class;
	}

	/**
	 * Retorna o título exibido no cabeçalho da coluna especificada.
	 * <p>
	 * A coluna {@code 0} recebe o rótulo {@code "String"}; o idioma base
	 * ({@code code == null}) recebe {@code "C"} (convenção POSIX para o locale
	 * padrão) e os demais idiomas exibem seu próprio código (ex.: {@code "pt_BR"}).
	 * </p>
	 *
	 * @param col índice da coluna.
	 * @return nome de cabeçalho da coluna.
	 */
	@Override
	public String getColumnName(int col)
	{
		if (col == 0) {
			return "String";
		}
		else {
			MyLocaleInfo l = locales.get(col-1);
			return l.code != null ? l.code : "C";
		}
	}

	/**
	 * Determina se uma célula pode ser editada pelo usuário na tabela.
	 * <p>
	 * A coluna de chaves ({@code col == 0}) e a coluna do idioma base
	 * ({@code l.code == null}) são protegidas contra edição; apenas colunas de
	 * traduções específicas são editáveis.
	 * </p>
	 *
	 * @param row índice da linha.
	 * @param col índice da coluna.
	 * @return {@code true} se a célula pertencer a um {@code Locale} traduzível;
	 *         {@code false} caso contrário.
	 */
	@Override
	public boolean isCellEditable(int row, int col)
	{
		if (col == 0) {
			return false;
		}
		else {
			MyLocaleInfo l = locales.get(col-1);
			return l.code != null;
		}
	}

	/**
	 * Atualiza o texto traduzido de uma célula após a confirmação de edição na
	 * {@link TranslatedStringsTable}, gravando o novo valor no {@link Properties}
	 * em memória e marcando o {@code Locale} como modificado ({@code dirty = true})
	 * para persistência futura em {@link #save()}.
	 *
	 * @param aValue novo texto digitado pelo usuário.
	 * @param row    índice da linha editada.
	 * @param col    índice da coluna editada.
	 */
	@Override
	public void setValueAt(Object aValue, int row, int col)
	{
		StringInfo si = strings[row];
		if (col == 0) {
			return;
		}

		MyLocaleInfo l = locales.get(col-1);
		Properties p = l.propsMap.get(si.file);
		p.setProperty(si.id, (String)aValue);
		l.dirty = true;
	}

	/**
	 * Resolve o caminho do arquivo {@code .properties} correspondente a um bundle
	 * e código de {@code Locale} dentro do diretório de trabalho do usuário
	 * ({@code <workingDirectory>/micropolisj/<file>[_<localeCode>].properties}).
	 *
	 * @param file       nome base do bundle (ex.: {@code "GuiStrings"}).
	 * @param localeCode código do {@code Locale} (ex.: {@code "pt_BR"}) ou {@code null}.
	 * @return objeto {@link File} apontando para o arquivo no diretório do usuário.
	 */
	File getPFile(String file, String localeCode)
	{
		File d = new File(workingDirectory, "micropolisj");
		return new File(d,
			file
			+(localeCode != null ? "_"+localeCode : "")
			+".properties");
	}

	/**
	 * Carrega os quatro arquivos {@code .properties} associados ao
	 * {@code localeCode} informado e adiciona uma nova coluna ao modelo.
	 * <p>
	 * Para cada bundle em {@link #FILES}, o carregamento segue uma estratégia em
	 * duas camadas: primeiro lê as traduções já empacotadas no JAR (se existirem)
	 * e, em seguida, sobrepõe eventuais traduções locais previamente salvas em
	 * {@link #workingDirectory}. O {@link Properties#load(InputStream)} decodifica
	 * automaticamente a codificação ISO-8859-1 e as sequências de escape Unicode.
	 * Ao final, chama {@link #fireTableStructureChanged()} para notificar a
	 * {@link javax.swing.JTable} de que uma nova coluna foi adicionada.
	 * </p>
	 *
	 * @param localeCode código do {@code Locale} a carregar (ex.: {@code "pt_BR"}) ou
	 *                   {@code null} para o conjunto base.
	 * @throws IOException se ocorrer erro ao ler os arquivos de propriedades.
	 */
	void addLocale(String localeCode)
		throws IOException
	{
		MyLocaleInfo li = new MyLocaleInfo(localeCode);
		for (String file : FILES)
		{
			Properties p = new Properties();
			{
				// Carrega as traduções existentes empacotadas dentro do arquivo JAR.
				String s = "/micropolisj/"+file+(localeCode != null ? "_"+localeCode : "") + ".properties";
				InputStream in = getClass().getResourceAsStream(s);
				if (in != null) {
					p.load(in);
				}
			}
			// Sobrepõe com alterações locais já salvas no diretório do usuário, se existirem.
			File f = getPFile(file, localeCode);
			if (f.exists()) {
				p.load(new FileInputStream(f));
			}
			li.propsMap.put(file, p);
		}

		locales.add(li);
		// Notifica a visão (JTable) para reconstruir suas colunas com o novo idioma.
		fireTableStructureChanged();
	}

	/**
	 * Retorna um vetor contendo os códigos de todos os {@code Locale}s atualmente
	 * carregados no modelo (incluindo {@code null} para o idioma base).
	 *
	 * @return array de códigos de {@code Locale} na ordem das colunas da tabela.
	 */
	String [] getAllLocaleCodes()
	{
		String [] rv = new String[locales.size()];
		for (int i = 0; i < rv.length; i++) {
			rv[i] = locales.get(i).code;
		}
		return rv;
	}

	/**
	 * Remove todas as ocorrências do {@code localeCode} especificado da tabela
	 * (apenas em memória, sem apagar os arquivos salvos em disco) e dispara
	 * {@link #fireTableStructureChanged()} para atualizar a visão.
	 *
	 * @param localeCode código não nulo do {@code Locale} a ser removido.
	 */
	void removeLocale(String localeCode)
	{
		assert localeCode != null;

		boolean found = false;
		for (int i = locales.size()-1; i >= 0; i--) {
			String loc = locales.get(i).code;
			if (localeCode.equals(loc)) {
				locales.remove(i);
				found = true;
			}
		}
		if (found) {
			fireTableStructureChanged();
		}
	}

	/**
	 * Garante que a hierarquia de diretórios pai do arquivo especificado exista
	 * antes da gravação em disco.
	 *
	 * @param f arquivo cujo diretório pai será criado se necessário.
	 * @throws IOException reservado para compatibilidade de assinatura em operações de I/O.
	 */
	void makeDirectories(File f)
		throws IOException
	{
		File d = f.getParentFile();
		if (d != null) {
			d.mkdirs();
		}
	}

	/**
	 * Persiste em disco todos os {@code Locale}s marcados como modificados
	 * ({@code dirty == true}), gravando os quatro arquivos {@code .properties} em
	 * {@link #workingDirectory}.
	 * <p>
	 * O método {@link Properties#store(OutputStream, String)} serializa cada mapa
	 * de chaves e valores no padrão ISO-8859-1 exigido pelo
	 * {@link java.util.ResourceBundle}, aplicando automaticamente escapes para
	 * caracteres especiais e sequências Unicode para caracteres fora da tabela
	 * ISO-8859-1.
	 * </p>
	 *
	 * @throws IOException se ocorrer erro ao criar diretórios ou gravar algum arquivo.
	 */
	void save()
		throws IOException
	{
		for (MyLocaleInfo l : locales)
		{
			if (!l.dirty) continue;

			for (String file : FILES)
			{
				Properties p = l.propsMap.get(file);
				File f = getPFile(file, l.code);
				makeDirectories(f);
				// Salva em formato .properties (ISO-8859-1 com escape automático de caracteres Unicode e especiais).
				p.store(new FileOutputStream(f), l.code);
			}
			l.dirty = false;
		}
	}
}

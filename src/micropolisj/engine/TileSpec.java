// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.*;

/**
 * Representa a especificação completa de um tipo de tile do mapa, carregada a
 * partir do arquivo declarativo {@code /tiles.rc}.
 * <p>
 * <b>Arquitetura orientada a dados ({@code tiles.rc}):</b><br>
 * Cada linha de {@code tiles.rc} associa um identificador (número de tile ou
 * nome simbólico de macro) a uma lista de especificações gráficas e atributos
 * entre parênteses. Exemplo típico:
 * <pre>
 *   916  coal@32,0|coal_smoke_frames@32,0  (conducts)(building-part=750,1,-1)(becomes=917)(onshutdown=747)
 * </pre>
 * <ul>
 *   <li><b>Camadas de imagem ({@link #images}):</b> especificações separadas por
 *       {@code |} ou {@code ,}, indicando folha de sprites e coordenadas do
 *       recorte (permite compor gráficos base + animações sobrepostas).</li>
 *   <li><b>Atributos ({@link #attributes}):</b> pares {@code (chave=valor)} ou
 *       flags booleanas {@code (chave)} (equivalentes a {@code chave="true"}).
 *       Os atributos mais consultados no laço da simulação são cacheados em
 *       campos booleanos diretos ({@link #canBulldoze}, {@link #canBurn},
 *       {@link #canConduct}, {@link #overWater} e {@link #zone}) para alto
 *       desempenho.</li>
 *   <li><b>Herança de atributos:</b> se o nome de uma chave de atributo também
 *       existir como entrada em {@code tiles.rc}, o método
 *       {@link #load(String, Properties)} expande recursivamente os atributos
 *       dessa entrada-pai, evitando duplicação de declarações comuns.</li>
 *   <li><b>Vinculação de prédios multiparte ({@link #owner}):</b> edificações
 *       maiores que 1x1 (como zonas 3x3 ou usinas 4x4) possuem um tile central
 *       com o atributo {@code building=LxA} ({@link BuildingInfo}). Os demais
 *       tiles que compõem o prédio apontam para esse tile central por meio de
 *       {@link #owner}, {@link #ownerOffsetX} e {@link #ownerOffsetY}, herdando
 *       propriedades como descrição e poluição.</li>
 * </ul>
 *
 * @see Tiles
 * @see TileConstants
 */
public class TileSpec
{
	/** Índice numérico único deste tile na tabela {@link Tiles#tiles}. */
	int tileNumber;

	/** Nome da entrada deste tile no arquivo {@code /tiles.rc} (ex.: {@code "244"}). */
	String name;

	/** Próximo tile na cadeia de animação (resolvido a partir do atributo {@code becomes}). */
	TileSpec animNext;

	/** Tile para o qual este se transforma ao receber energia elétrica (atributo {@code onpower}). */
	TileSpec onPower;

	/** Tile para o qual este reverte quando perde energia elétrica (atributo {@code onshutdown}). */
	TileSpec onShutdown;

	/** Cache do atributo {@code bulldozable}: indica se pode ser demolido com a escavadeira. */
	boolean canBulldoze;

	/** Cache derivado de {@code !noburn}: indica se o tile é combustível (pode pegar fogo). */
	boolean canBurn;

	/** Cache do atributo {@code conducts}: indica se conduz eletricidade para tiles vizinhos. */
	boolean canConduct;

	/** Cache do atributo {@code overwater}: indica se é uma estrutura construída sobre água (ex.: ponte). */
	boolean overWater;

	/** Cache do atributo {@code zone}: indica se este tile é o centro (âncora) de uma zona/prédio. */
	boolean zone;

	/**
	 * Referência ao tile central ("dono") do edifício ao qual este tile pertence,
	 * caso seja um tile periférico de uma construção multiparte (ou {@code null}
	 * se for um tile independente ou o próprio centro).
	 */
	public TileSpec owner;

	/**
	 * Deslocamento horizontal (em tiles) deste tile em relação ao seu
	 * {@link #owner} (por exemplo, {@code -1}, {@code 0} ou {@code +1} em um prédio 3x3).
	 */
	public int ownerOffsetX;

	/**
	 * Deslocamento vertical (em tiles) deste tile em relação ao seu
	 * {@link #owner}.
	 */
	public int ownerOffsetY;

	/**
	 * Metadados estruturais do edifício (largura, altura e lista de tiles membros),
	 * preenchidos apenas no tile central que declara o atributo {@code building}.
	 */
	BuildingInfo buildingInfo;

	/** Mapa chave-valor com todos os atributos declarados ou herdados em {@code /tiles.rc}. */
	Map<String,String> attributes;

	/** Lista ordenada das especificações de imagem/camadas usadas para desenhar este tile. */
	List<String> images;

	/**
	 * Construtor protegido que inicializa a estrutura vazia de um {@link TileSpec}.
	 *
	 * @param tileNumber índice numérico atribuído ao tile.
	 * @param tileName   nome (chave) do tile em {@code /tiles.rc}.
	 */
	protected TileSpec(int tileNumber, String tileName)
	{
		this.tileNumber = tileNumber;
		this.name = tileName;
		this.attributes = new HashMap<String,String>();
		this.images = new ArrayList<String>();
	}

	/**
	 * Método fábrica que cria um {@link TileSpec} e interpreta sua definição
	 * textual proveniente de {@code /tiles.rc}.
	 *
	 * @param tileNumber índice numérico do tile no array global.
	 * @param tileName   nome da chave em {@code /tiles.rc}.
	 * @param inStr      string bruta com imagens e atributos do tile.
	 * @param tilesRc    conjunto completo de propriedades de {@code /tiles.rc},
	 *                   usado para resolver herança de atributos.
	 * @return nova instância de {@link TileSpec} populada com imagens e atributos.
	 */
	public static TileSpec parse(int tileNumber, String tileName, String inStr, Properties tilesRc)
	{
		TileSpec ts = new TileSpec(tileNumber, tileName);
		ts.load(inStr, tilesRc);
		return ts;
	}

	/**
	 * Retorna o valor textual de um atributo deste tile.
	 *
	 * @param key nome do atributo (ex.: {@code "behavior"}, {@code "description"}).
	 * @return valor associado à chave, ou {@code null} se o atributo não existir.
	 */
	public String getAttribute(String key)
	{
		return attributes.get(key);
	}

	/**
	 * Consulta um atributo interpretando-o como valor booleano.
	 *
	 * @param key nome do atributo booleano (ex.: {@code "bulldozable"}, {@code "commercial-zone"}).
	 * @return {@code true} somente se o atributo existir e tiver valor exato {@code "true"}.
	 */
	public boolean getBooleanAttribute(String key)
	{
		String v = getAttribute(key);
		return (v != null && v.equals("true"));
	}

	/**
	 * Estrutura auxiliar que descreve a geometria de um edifício multiparte
	 * associado a um tile central.
	 */
	public static class BuildingInfo
	{
		/** Largura do edifício em tiles. */
		int width;
		/** Altura do edifício em tiles. */
		int height;
		/**
		 * IDs dos tiles que compõem o edifício, ordenados linha por linha
		 * (da esquerda para a direita, de cima para baixo).
		 */
		short [] members;
	}

	/**
	 * Retorna as informações estruturais do edifício caso este tile seja o
	 * centro de uma construção multiparte.
	 *
	 * @return objeto {@link BuildingInfo}, ou {@code null} se não declarar {@code building}.
	 */
	public BuildingInfo getBuildingInfo()
	{
		return buildingInfo;
	}

	/**
	 * Interpreta o atributo {@code building} (no formato {@code "LxA"}, ex.:
	 * {@code "3x3"} ou {@code "4x4"}) e gera o vetor {@link BuildingInfo#members}
	 * com a sequência contígua de IDs de tiles que formam a edificação.
	 * <p>
	 * Por convenção herdada do Micropolis original, em edifícios com largura
	 * ou altura {@code >= 3}, o tile central ({@code tileNumber}) fica na
	 * posição {@code (1, 1)} a partir do canto superior esquerdo; por isso
	 * {@code startTile} é recuado em 1 coluna e/ou 1 linha antes de preencher
	 * a matriz de membros.
	 *
	 * @param tileMap mapa global de tiles por nome (reservado para resoluções futuras).
	 */
	private void resolveBuildingInfo(Map<String,TileSpec> tileMap)
	{
		String tmp = getAttribute("building");
		if (tmp == null) { return; }

		BuildingInfo bi = new BuildingInfo();

		String [] p2 = tmp.split("x");
		bi.width = Integer.parseInt(p2[0]);
		bi.height = Integer.parseInt(p2[1]);

		bi.members = new short[bi.width*bi.height];
		int startTile = tileNumber;
		// Ajusta o índice inicial do canto superior esquerdo quando o centro
		// está deslocado internamente (edifícios 3x3, 4x4, 6x6 etc.)
		if (bi.width >= 3) { startTile--; }
		if (bi.height >= 3) { startTile -= bi.width; }

		for (int row = 0; row < bi.height; row++) {
			for (int col = 0; col < bi.width; col++) {
				bi.members[row*bi.width+col] = (short)startTile;
				startTile++;
			}
		}

		this.buildingInfo = bi;
	}

	/**
	 * Retorna as dimensões (largura x altura em tiles) do edifício representado
	 * por este tile.
	 *
	 * @return {@link CityDimension} do edifício, ou {@code null} se este tile
	 *         não possuir {@link BuildingInfo}.
	 */
	public CityDimension getBuildingSize()
	{
		if (buildingInfo != null) {
			return new CityDimension(
				buildingInfo.width,
				buildingInfo.height
				);
		}
		else {
			return null;
		}
	}

	/**
	 * Obtém o número de descrição utilizado pela ferramenta de consulta
	 * ({@link ZoneStatus#building}), extraído do atributo {@code description}
	 * (formato {@code "#N"}).
	 * <p>
	 * Caso o tile atual não defina sua própria descrição mas pertença a um
	 * edifício ({@link #owner} não nulo), delega recursivamente ao tile dono.
	 *
	 * @return índice numérico da descrição, ou {@code -1} se não houver descrição.
	 */
	public int getDescriptionNumber()
	{
		String v = getAttribute("description");
		if (v != null && v.startsWith("#")) {
			return Integer.parseInt(v.substring(1));
		}
		if (owner != null) {
			return owner.getDescriptionNumber();
		}
		return -1;
	}

	/**
	 * Retorna um array com as especificações de camadas de imagem configuradas
	 * para renderizar este tile.
	 *
	 * @return array de strings de especificação de imagem (em ordem de pintura).
	 */
	public String [] getImages()
	{
		return images.toArray(new String[0]);
	}

	/**
	 * Retorna o valor de poluição emitido por este tile (atributo {@code pollution}).
	 * <p>
	 * Se o atributo não estiver definido diretamente neste tile, mas ele for
	 * parte de um edifício ({@link #owner} != {@code null}), herda o valor de
	 * poluição do tile central do edifício.
	 *
	 * @return índice inteiro de poluição, ou {@code 0} se não poluente.
	 */
	public int getPollutionValue()
	{
		String v = getAttribute("pollution");
		if (v != null) {
			return Integer.parseInt(v);
		}
		else if (owner != null) {
			// A poluição é herdada do tile central do edifício proprietário
			return owner.getPollutionValue();
		}
		else {
			return 0;
		}
	}

	/**
	 * Retorna o valor de população associado a este tile (atributo {@code population}),
	 * usado no cálculo populacional de zonas residenciais, comerciais e industriais.
	 *
	 * @return valor inteiro do atributo {@code population}, ou {@code 0} se ausente.
	 */
	public int getPopulation()
	{
		String v = getAttribute("population");
		if (v != null) {
			return Integer.parseInt(v);
		}
		else {
			return 0;
		}
	}

	/**
	 * Analisa a string de definição de um tile utilizando {@link Scanner},
	 * extraindo atributos entre parênteses {@code (chave)} / {@code (chave=valor)}
	 * e especificações de imagem separadas por {@code |} ou {@code ,}.
	 * <p>
	 * <b>Mecanismo de herança de atributos:</b><br>
	 * Sempre que um novo atributo {@code k} é inserido pela primeira vez em
	 * {@link #attributes}, o método verifica se existe uma entrada com a chave
	 * {@code k} no próprio {@code tilesRc}. Em caso positivo, chama
	 * {@code load(sup, tilesRc)} recursivamente para herdar todos os atributos
	 * daquela definição-base (evitando ciclos por só expandir quando
	 * {@code !attributes.containsKey(k)}). Ao final, atualiza os campos
	 * booleanos de cache para consultas rápidas durante a simulação.
	 *
	 * @param inStr   texto da especificação a ser analisado.
	 * @param tilesRc tabela de propriedades de {@code /tiles.rc} para resolução de herança.
	 */
	protected void load(String inStr, Properties tilesRc)
	{
		Scanner in = new Scanner(inStr);

		while (in.hasMore()) {

			if (in.peekChar() == '(') {
				// Lê um atributo no formato (chave) ou (chave=valor)
				in.eatChar('(');
				String k = in.readAttributeKey();
				String v = "true";
				if (in.peekChar() == '=') {
					in.eatChar('=');
					v = in.readAttributeValue();
				}
				in.eatChar(')');

				if (!attributes.containsKey(k)) {
					attributes.put(k, v);
					// Herança de atributos: se a chave também existir como regra
					// em tiles.rc, carrega recursivamente seus atributos/imagens
					String sup = tilesRc.getProperty(k);
					if (sup != null) {
						load(sup, tilesRc);
					}
				}
				else {
					// Sobrescreve atributo previamente definido
					attributes.put(k, v);
				}
			}

			else if (in.peekChar() == '|' || in.peekChar() == ',') {
				// Ignora separadores de múltiplas camadas de imagem
				in.eatChar(in.peekChar());
			}

			else {
				// Qualquer outro token fora de parênteses é tratado como especificação de imagem
				String v = in.readImageSpec();
				images.add(v);
			}
		}

		// Atualiza os campos booleanos de acesso rápido usados pelo motor de simulação
		this.canBulldoze = getBooleanAttribute("bulldozable");
		this.canBurn = !getBooleanAttribute("noburn");
		this.canConduct = getBooleanAttribute("conducts");
		this.overWater = getBooleanAttribute("overwater");
		this.zone = getBooleanAttribute("zone");
	}

	/**
	 * Analisador léxico (parser) simples e leve utilizado exclusivamente por
	 * {@link TileSpec#load(String, Properties)} para percorrer uma linha de
	 * especificação de {@code /tiles.rc}.
	 * <p>
	 * Reconhece espaços em branco, delimitadores ({@code (}, {@code =}, {@code )},
	 * {@code |}, {@code ,}), chaves de atributos (letras, dígitos e hífen) e
	 * valores/especificações de imagem (com ou sem aspas duplas).
	 */
	static class Scanner
	{
		/** Cadeia de entrada completa sendo analisada. */
		String str;
		/** Posição (cursor) atual dentro de {@link #str}. */
		int off = 0;

		/**
		 * Cria um novo {@link Scanner} posicionado no início da string informada.
		 *
		 * @param str texto de entrada a ser tokenizado.
		 */
		Scanner(String str)
		{
			this.str = str;
		}

		/**
		 * Avança o cursor {@link #off} ignorando todos os caracteres de espaço
		 * em branco consecutivos.
		 */
		private void skipWhitespace()
		{
			while (off < str.length() && Character.isWhitespace(str.charAt(off))) {
				off++;
			}
		}

		/**
		 * Espia (sem consumir) o próximo caractere não-espaço da entrada.
		 *
		 * @return código do caractere seguinte, ou {@code -1} se chegou ao fim da string.
		 */
		public int peekChar()
		{
			skipWhitespace();
			if (off < str.length()) {
				return str.charAt(off);
			}
			else {
				return -1;
			}
		}

		/**
		 * Consome exatamente o caractere esperado {@code ch} (após pular espaços).
		 *
		 * @param ch caractere esperado na posição atual.
		 */
		public void eatChar(int ch)
		{
			skipWhitespace();
			assert str.charAt(off) == ch;
			off++;
		}

		/**
		 * Lê uma chave de atributo composta por letras, dígitos ou hífens
		 * (por exemplo, {@code "building-part"} ou {@code "noburn"}).
		 *
		 * @return chave lida, ou {@code null} se nenhum caractere válido foi encontrado.
		 */
		public String readAttributeKey()
		{
			skipWhitespace();

			int start = off;
			while (off < str.length() && (str.charAt(off) == '-' || Character.isLetterOrDigit(str.charAt(off)))) {
				off++;
			}

			if (off != start) {
				return str.substring(start, off);
			}
			else {
				return null;
			}
		}

		/**
		 * Lê o valor de um atributo após o sinal {@code '='}.
		 *
		 * @return valor textual do atributo.
		 */
		public String readAttributeValue()
		{
			return readString();
		}

		/**
		 * Lê uma especificação de camada de imagem (ex.: {@code "terrain@0,32"}).
		 *
		 * @return string de especificação de imagem.
		 */
		public String readImageSpec()
		{
			return readString();
		}

		/**
		 * Lê um token de texto, suportando tanto strings delimitadas por aspas
		 * duplas ({@code "..."}) quanto tokens sem aspas terminados por espaço,
		 * {@code ')'} ou {@code '|'}.
		 *
		 * @return substring correspondente ao token lido.
		 */
		protected String readString()
		{
			skipWhitespace();

			int endQuote = 0; // 0 indica término em espaço em branco ou pontuação delimitadora
			if (peekChar() == '"') {
				off++;
				endQuote = '"';
			}

			int start = off;
			while (off < str.length()) {
				int c = str.charAt(off);
				if (c == endQuote) {
					int end = off;
					off++;
					return str.substring(start,end);
				}
				else if (endQuote == 0 && (Character.isWhitespace(c) || c == ')' || c == '|')) {
					int end = off;
					return str.substring(start, end);
				}
				off++;
			}
			return str.substring(start);
		}

		/**
		 * Indica se ainda existem caracteres úteis (não-espaço) a serem lidos.
		 *
		 * @return {@code true} se houver mais tokens; {@code false} ao fim da string.
		 */
		public boolean hasMore()
		{
			return peekChar() != -1;
		}
	}

	/**
	 * Retorna uma representação textual concisa deste tile para depuração.
	 *
	 * @return string no formato {@code "{tile:<nome>}"}.
	 */
	public String toString()
	{
		return "{tile:"+name+"}";
	}

	/**
	 * Verifica se o nome desta entrada em {@code /tiles.rc} é puramente numérico
	 * (ou seja, corresponde a um ID de tile do mapa e não a uma macro nomeada).
	 *
	 * @return {@code true} se {@link #name} contiver apenas dígitos decimais.
	 */
	boolean isNumberedTile()
	{
		return name.matches("^\\d+$");
	}

	/**
	 * Segunda passada de inicialização: resolve referências simbólicas deste
	 * tile para outros objetos {@link TileSpec} já carregados em {@code tileMap}.
	 * <p>
	 * Conecta:
	 * <ul>
	 *   <li>{@code becomes} -&gt; {@link #animNext} (próximo quadro de animação);</li>
	 *   <li>{@code onpower} -&gt; {@link #onPower} (variante energizada);</li>
	 *   <li>{@code onshutdown} -&gt; {@link #onShutdown} (variante sem energia);</li>
	 *   <li>{@code building-part} -&gt; vinculação explícita ao {@link #owner};</li>
	 *   <li>{@code building} -&gt; construção do objeto {@link #buildingInfo}.</li>
	 * </ul>
	 *
	 * @param tileMap mapa global de todos os tiles indexados pelo nome em {@code /tiles.rc}.
	 */
	void resolveReferences(Map<String,TileSpec> tileMap)
	{
		String tmp = this.getAttribute("becomes");
		if (tmp != null) {
			this.animNext = tileMap.get(tmp);
		}
		tmp = this.getAttribute("onpower");
		if (tmp != null) {
			this.onPower = tileMap.get(tmp);
		}
		tmp = this.getAttribute("onshutdown");
		if (tmp != null) {
			this.onShutdown = tileMap.get(tmp);
		}
		tmp = this.getAttribute("building-part");
		if (tmp != null) {
			this.handleBuildingPart(tmp, tileMap);
		}

		resolveBuildingInfo(tileMap);
	}

	/**
	 * Interpreta o atributo {@code building-part} no formato
	 * {@code "<nomeDoDono>,<offsetX>,<offsetY>"} (usado, por exemplo, em tiles
	 * animados de fumaça de usina ou indústria que pertencem a um prédio mas
	 * possuem IDs fora do bloco contíguo do edifício).
	 *
	 * @param text    valor do atributo {@code building-part}.
	 * @param tileMap mapa global de tiles para localizar o {@link #owner}.
	 * @throws Error se a especificação não contiver exatamente 3 campos separados por vírgula.
	 */
	private void handleBuildingPart(String text, Map<String,TileSpec> tileMap)
	{
		String [] parts = text.split(",");
		if (parts.length != 3) {
			throw new Error("Invalid building-part specification");
		}

		this.owner = tileMap.get(parts[0]);
		this.ownerOffsetX = Integer.parseInt(parts[1]);
		this.ownerOffsetY = Integer.parseInt(parts[2]);

		assert this.owner != null;
		assert this.ownerOffsetX != 0 || this.ownerOffsetY != 0;
	}

	/**
	 * Gera um array ordenado com todas as chaves presentes em {@code tiles.rc},
	 * garantindo que todos os tiles numerados continuamente a partir de {@code 0}
	 * ({@code "0", "1", "2", ...}) ocupem exatamente seus respectivos índices
	 * no array resultante, seguidos pelas demais entradas (chaves simbólicas ou
	 * numéricas fora da sequência inicial).
	 *
	 * @param recipe objeto {@link Properties} carregado de {@code /tiles.rc}.
	 * @return array de nomes de tiles na ordem em que serão armazenados em {@link Tiles#tiles}.
	 */
	public static String [] generateTileNames(Properties recipe)
	{
		int ntiles = recipe.size();
		String [] tileNames = new String[ntiles];
		ntiles = 0;
		// Primeiro posiciona a sequência contígua 0, 1, 2, ..., naturalNumberTiles-1
		for (int i = 0; recipe.containsKey(Integer.toString(i)); i++) {
			tileNames[ntiles++] = Integer.toString(i);
		}
		int naturalNumberTiles = ntiles;

		// Em seguida anexa quaisquer outras chaves (macros simbólicas ou números esparsos)
		for (Object n_obj : recipe.keySet()) {
			String n = (String)n_obj;
			if (n.matches("^\\d+$")) {
				int x = Integer.parseInt(n);
				if (x >= 0 && x < naturalNumberTiles) {
					assert tileNames[x].equals(n);
					continue;
				}
			}
			assert ntiles < tileNames.length;
			tileNames[ntiles++] = n;
		}
		assert ntiles == tileNames.length;
		return tileNames;
	}
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.util.Arrays;

/**
 * Define os nomes simbólicos (IDs numéricos) dos tiles do mapa, as máscaras de
 * bits de estado e as funções auxiliares para consultar atributos e conexões
 * dos tiles na simulação.
 *
 * <h2>Codificação de cada célula do mapa (16 bits em {@code char})</h2>
 * Cada posição {@code (x, y)} da matriz {@code map} em {@link Micropolis}
 * armazena um inteiro sem sinal de 16 bits ({@code char}) dividido em duas partes:
 * <ul>
 *   <li><b>Bits 0 a 9 ({@link #LOMASK} = {@code 1023} = {@code 0x03FF}):</b>
 *       armazenam o <i>ID numérico do tile</i> (0 a 1023), que identifica o tipo
 *       de terreno, via, edificação ou quadro de animação (correspondente às
 *       entradas numeradas de {@code /tiles.rc}).</li>
 *   <li><b>Bits 10 a 15 ({@link #ALLBITS} = {@code 64512} = {@code 0xFC00}):</b>
 *       reservados para <i>bits de status</i> sobrepostos ao tile. No MicropolisJ
 *       (diferente do código original em C, que guardava mais flags no mapa),
 *       apenas o bit 15 ({@link #PWRBIT} = {@code 32768} = {@code 0x8000}) é
 *       utilizado para indicar se o tile está atualmente energizado; os bits
 *       10 a 14 ficam livres e os demais atributos são consultados via {@link Tiles}.</li>
 * </ul>
 * <p>
 * <b>Atenção:</b> a maioria dos métodos utilitários desta classe exige que o
 * parâmetro {@code tile} já esteja mascarado com {@code tile & LOMASK} (o que é
 * verificado por {@code assert (tile & LOMASK) == tile}).
 *
 * <h2>Organização das faixas numéricas de IDs de tiles</h2>
 * As constantes seguem a disposição contígua histórica do conjunto de sprites
 * do Micropolis, permitindo testes rápidos por intervalo numérico:
 * <ul>
 *   <li><b>0 – 20:</b> terreno vazio ({@link #DIRT}), água/rio ({@link #RIVER}, {@link #CHANNEL}) e margens ({@link #FIRSTRIVEDGE}–{@link #LASTRIVEDGE}).</li>
 *   <li><b>21 – 43:</b> árvores e florestas ({@link #TREEBASE}–{@link #WOODS5}).</li>
 *   <li><b>44 – 63:</b> escombros ({@link #RUBBLE}–{@link #LASTRUBBLE}), enchente ({@link #FLOOD}–{@link #LASTFLOOD}), radiação ({@link #RADTILE}) e fogo ({@link #FIRE}).</li>
 *   <li><b>64 – 206:</b> estradas, pontes, cruzamentos com fios e variantes com tráfego leve ({@link #LTRFBASE}) e pesado ({@link #HTRFBASE}).</li>
 *   <li><b>208 – 222:</b> linhas de transmissão elétrica ({@link #POWERBASE}–{@link #LASTPOWER}), incluindo cruzamentos sobre água e ferrovias.</li>
 *   <li><b>224 – 238:</b> trilhos ferroviários ({@link #RAILBASE}–{@link #LASTRAIL}), incluindo pontes ferroviárias e passagens de nível com estradas.</li>
 *   <li><b>240 – 422:</b> zonas residenciais ({@link #RESBASE}), casas ({@link #LHTHR}–{@link #HHTHR}), prédios residenciais, hospitais ({@link #HOSPITAL}) e igrejas ({@link #CHURCH}).</li>
 *   <li><b>423 – 611:</b> zonas comerciais ({@link #COMBASE}, {@link #CZB}).</li>
 *   <li><b>612 – 692:</b> zonas industriais ({@link #INDBASE}, {@link #IZB}).</li>
 *   <li><b>693 – 826:</b> serviços públicos e grandes estruturas — porto ({@link #PORT}), aeroporto ({@link #AIRPORT}), usina a carvão ({@link #POWERPLANT}), bombeiros ({@link #FIRESTATION}), polícia ({@link #POLICESTATION}), estádio ({@link #STADIUM}/{@link #FULLSTADIUM}) e usina nuclear ({@link #NUCLEAR}).</li>
 *   <li><b>827 – 956:</b> efeitos especiais e quadros de animação (raio de falta de energia {@link #LIGHTNINGBOLT}, pontes levadiças, chafariz, explosões, partidas no estádio e animação nuclear).</li>
 * </ul>
 *
 * <h3>Atributos principais consultados para um tile</h3>
 * <ul>
 *   <li><b>ZONE</b> – tile central (âncora) de uma zona ou edificação</li>
 *   <li><b>ANIM</b> – tile possui animação contínua ({@code becomes})</li>
 *   <li><b>BULL</b> – pode ser demolido com escavadeira</li>
 *   <li><b>BURN</b> – combustível (sujeito a incêndio)</li>
 *   <li><b>COND</b> – conduz energia elétrica</li>
 *   <li><b>Road / Rail</b> – via rodoviária / linha férrea</li>
 *   <li><b>Floodable / Wet / OverWater</b> – sujeito a enchente / sobre água</li>
 *   <li><b>Rubble / Tree</b> – escombros / vegetação</li>
 *   <li><b>Arsonable / Vulnerable</b> – sujeito a incêndio criminoso ou terremoto</li>
 *   <li><b>Bridge</b> – ponte rodoviária sobre água</li>
 *   <li><b>AutoDozeRRW / AutoDozeZ</b> – elegível para demolição automática ao traçar vias ou zonas</li>
 * </ul>
 */
public class TileConstants
{
	//
	// Mapeamento de IDs de terreno, infraestrutura, zonas e animações
	//

	/** Valor sentinela negativo usado em operações auxiliares para representar ausência de tile. */
	public static final short CLEAR = -1;
	/** Terreno limpo/terra vazia (ID 0). */
	public static final char DIRT = 0;
	/** Água profunda / leito de rio (ID 2). */
	static final char RIVER = 2;
	/** Margem inicial de rio (ID 3). */
	static final char REDGE = 3;
	/** Canal navegável de água usado por navios (ID 4). */
	static final char CHANNEL = 4;
	/** Primeiro tile de margem de rio (sinônimo de {@link #FIRSTRIVEDGE}, ID 5). */
	static final char RIVEDGE = 5;
	/** Início da faixa de tiles de margem de rio (ID 5). */
	static final char FIRSTRIVEDGE = 5;
	/** Fim da faixa de tiles de margem de rio (ID 20). */
	static final char LASTRIVEDGE = 20;
	/** Início da faixa de árvores e vegetação (ID 21). */
	static final char TREEBASE = 21;
	/** Limite inferior da faixa considerada árvore em {@link #isTree(char)} (ID 21). */
	static final char WOODS_LOW = TREEBASE;
	/** Tile padrão de floresta densa (ID 37). */
	static final char WOODS = 37;
	/** Limite superior da faixa considerada árvore em {@link #isTree(char)} (ID 39). */
	static final char WOODS_HIGH = 39;
	/** Início dos 4 tiles de variação adicional de mata (ID 40). */
	static final char WOODS2 = 40;
	/** Fim dos tiles de variação adicional de mata (ID 43). */
	static final char WOODS5 = 43;
	/** Início da faixa de escombros/entulho deixados por demolição ou desastre (ID 44). */
	static final char RUBBLE = 44;
	/** Fim da faixa de escombros (ID 47). */
	static final char LASTRUBBLE = 47;
	/** Início da faixa de tiles alagados por enchente (ID 48). */
	static final char FLOOD = 48;
	/** Fim da faixa de tiles alagados por enchente (ID 51). */
	static final char LASTFLOOD = 51;
	/** Tile contaminado por radiação após colapso nuclear (ID 52). */
	static final char RADTILE = 52;
	/** Início dos quadros animados de incêndio ativo (ID 56). */
	static final char FIRE = 56;
	/** Início da faixa de tiles de estrada (ID 64). */
	static final char ROADBASE = 64;
	/** Ponte rodoviária horizontal fechada sobre água (ID 64). */
	static final char HBRIDGE = 64;
	/** Ponte rodoviária vertical fechada sobre água (ID 65). */
	static final char VBRIDGE = 65;
	/** Estrada reta horizontal sem tráfego (ID 66). */
	static final char ROADS = 66;
	/** Estrada reta vertical sem tráfego (ID 67). */
	static final char ROADS2 = 67;
	/** Curva de estrada conectando Norte e Leste (ID 68). */
	private static final char ROADS3 = 68;
	/** Curva de estrada conectando Leste e Sul (ID 69). */
	private static final char ROADS4 = 69;
	/** Curva de estrada conectando Sul e Oeste (ID 70). */
	private static final char ROADS5 = 70;
	/** Curva de estrada conectando Oeste e Norte (ID 71). */
	private static final char ROADS6 = 71;
	/** Entroncamento em T (Oeste, Norte, Leste) (ID 72). */
	private static final char ROADS7 = 72;
	/** Entroncamento em T (Norte, Leste, Sul) (ID 73). */
	private static final char ROADS8 = 73;
	/** Entroncamento em T (Leste, Sul, Oeste) (ID 74). */
	private static final char ROADS9 = 74;
	/** Entroncamento em T (Sul, Oeste, Norte) (ID 75). */
	private static final char ROADS10 = 75;
	/** Cruzamento de 4 vias (Norte, Sul, Leste e Oeste) (ID 76). */
	static final char INTERSECTION = 76;
	/** Cruzamento de estrada horizontal com linha elétrica vertical (ID 77). */
	static final char HROADPOWER = 77;
	/** Cruzamento de estrada vertical com linha elétrica horizontal (ID 78). */
	static final char VROADPOWER = 78;
	/** Ponte levadiça horizontal aberta para passagem de navio (ID 79). */
	static final char BRWH = 79;
	/** Início da faixa de variantes de estrada com tráfego leve (ID 80). */
	static final char LTRFBASE = 80;
	/** Ponte levadiça vertical aberta para passagem de navio (ID 95). */
	static final char BRWV = 95;
	/** Início da faixa de variantes de estrada com tráfego pesado (ID 144). */
	static final char HTRFBASE = 144;
	/** Último ID pertencente à faixa de estradas e suas variantes de tráfego (ID 206). */
	private static final char LASTROAD = 206;
	/** Início da faixa de linhas de energia elétrica (ID 208). */
	static final char POWERBASE = 208;
	/** Linha elétrica horizontal sobre água (ID 208). */
	static final char HPOWER = 208;
	/** Linha elétrica vertical sobre água (ID 209). */
	static final char VPOWER = 209;
	/** Linha elétrica horizontal sobre terra (ID 210). */
	static final char LHPOWER = 210;
	/** Linha elétrica vertical sobre terra (ID 211). */
	static final char LVPOWER = 211;
	/** Curva de linha elétrica conectando Norte e Leste (ID 212). */
	static final char LVPOWER2 = 212;
	/** Curva de linha elétrica conectando Leste e Sul (ID 213). */
	private static final char LVPOWER3 = 213;
	/** Curva de linha elétrica conectando Sul e Oeste (ID 214). */
	private static final char LVPOWER4 = 214;
	/** Curva de linha elétrica conectando Oeste e Norte (ID 215). */
	private static final char LVPOWER5 = 215;
	/** Derivação em T de linha elétrica (Oeste, Norte, Leste) (ID 216). */
	private static final char LVPOWER6 = 216;
	/** Derivação em T de linha elétrica (Norte, Leste, Sul) (ID 217). */
	private static final char LVPOWER7 = 217;
	/** Derivação em T de linha elétrica (Leste, Sul, Oeste) (ID 218). */
	private static final char LVPOWER8 = 218;
	/** Derivação em T de linha elétrica (Sul, Oeste, Norte) (ID 219). */
	private static final char LVPOWER9 = 219;
	/** Cruzamento de 4 direções de linha elétrica (ID 220). */
	private static final char LVPOWER10 = 220;
	/** Cruzamento de ferrovia horizontal com linha elétrica vertical (ID 221). */
	static final char RAILHPOWERV = 221;
	/** Cruzamento de ferrovia vertical com linha elétrica horizontal (ID 222). */
	static final char RAILVPOWERH = 222;
	/** Último ID da faixa de linhas de energia elétrica (ID 222). */
	static final char LASTPOWER = 222;
	/** Início da faixa de ferrovias (ID 224). */
	static final char RAILBASE = 224;
	/** Ponte ferroviária horizontal sobre água (ID 224). */
	static final char HRAIL = 224;
	/** Ponte ferroviária vertical sobre água (ID 225). */
	static final char VRAIL = 225;
	/** Trilho ferroviário horizontal em terra firme (ID 226). */
	static final char LHRAIL = 226;
	/** Trilho ferroviário vertical em terra firme (ID 227). */
	static final char LVRAIL = 227;
	/** Curva ferroviária conectando Norte e Leste (ID 228). */
	static final char LVRAIL2 = 228;
	/** Curva ferroviária conectando Leste e Sul (ID 229). */
	private static final char LVRAIL3 = 229;
	/** Curva ferroviária conectando Sul e Oeste (ID 230). */
	private static final char LVRAIL4 = 230;
	/** Curva ferroviária conectando Oeste e Norte (ID 231). */
	private static final char LVRAIL5 = 231;
	/** Bifurcação ferroviária em T (Oeste, Norte, Leste) (ID 232). */
	private static final char LVRAIL6 = 232;
	/** Bifurcação ferroviária em T (Norte, Leste, Sul) (ID 233). */
	private static final char LVRAIL7 = 233;
	/** Bifurcação ferroviária em T (Leste, Sul, Oeste) (ID 234). */
	private static final char LVRAIL8 = 234;
	/** Bifurcação ferroviária em T (Sul, Oeste, Norte) (ID 235). */
	private static final char LVRAIL9 = 235;
	/** Cruzamento ferroviário de 4 direções (ID 236). */
	private static final char LVRAIL10 = 236;
	/** Passagem de nível: ferrovia horizontal cruzando estrada vertical (ID 237). */
	static final char HRAILROAD = 237;
	/** Passagem de nível: ferrovia vertical cruzando estrada horizontal (ID 238). */
	static final char VRAILROAD = 238;
	/** Último ID da faixa de ferrovias (ID 238). */
	static final char LASTRAIL = 238;
	/** Início da faixa de zonas residenciais (canto superior esquerdo de zona vazia, ID 240). */
	static final char RESBASE = 240;
	/** Tile central de uma zona residencial vazia 3x3 (ID 244). */
	static final char RESCLR = 244;
	/** Primeiro tile de casa individual construída dentro de zona residencial (ID 249). */
	static final char HOUSE = 249;
	/** Início dos 12 tiles de casas individuais de baixa a alta renda (ID 249). */
	static final char LHTHR = 249;
	/** Último dos 12 tiles de casas individuais (ID 260). */
	static final char HHTHR = 260;
	/** Tile central base dos edifícios residenciais desenvolvidos (ID 265). */
	static final char RZB = 265;
	/** Tile central do edifício de hospital 3x3 (ID 409). */
	static final char HOSPITAL = 409;
	/** Tile central do edifício de igreja 3x3 (ID 418). */
	static final char CHURCH = 418;
	/** Início da faixa de zonas comerciais (ID 423). */
	static final char COMBASE = 423;
	/** Tile central de uma zona comercial vazia 3x3 (ID 427). */
	static final char COMCLR = 427;
	/** Tile central base dos edifícios comerciais desenvolvidos (ID 436). */
	static final char CZB = 436;
	/** Início da faixa de zonas industriais (ID 612). */
	static final char INDBASE = 612;
	/** Tile central de uma zona industrial vazia 3x3 (ID 616). */
	static final char INDCLR = 616;
	/** Tile central base dos edifícios industriais desenvolvidos (ID 625). */
	static final char IZB = 625;
	/** Início dos tiles do porto marítimo 4x4 (ID 693). */
	static final char PORTBASE = 693;
	/** Tile central do porto marítimo 4x4 (ID 698). */
	static final char PORT = 698;
	/** Tile central do aeroporto 6x6 (ID 716). */
	static final char AIRPORT = 716;
	/** Tile central da usina termelétrica a carvão 4x4 (ID 750). */
	static final char POWERPLANT = 750;
	/** Tile central do corpo de bombeiros 3x3 (ID 765). */
	static final char FIRESTATION = 765;
	/** Tile central da delegacia de polícia 3x3 (ID 774). */
	static final char POLICESTATION = 774;
	/** Tile central do estádio vazio 4x4 (ID 784). */
	static final char STADIUM = 784;
	/** Tile central do estádio lotado durante partida 4x4 (ID 800). */
	static final char FULLSTADIUM = 800;
	/** Tile central da usina nuclear 4x4 (ID 816). */
	static final char NUCLEAR = 816;
	/** Último ID da faixa principal de zonas e edificações (ID 826). */
	static final char LASTZONE = 826;
	/** Ícone de raio exibido sobre zonas sem energia elétrica (ID 827). */
	public static final char LIGHTNINGBOLT = 827;
	/** Quadro 0 de ponte levadiça horizontal abrindo/fechando (ID 828). */
	static final char HBRDG0 = 828;
	/** Quadro 1 de ponte levadiça horizontal (ID 829). */
	static final char HBRDG1 = 829;
	/** Quadro 2 de ponte levadiça horizontal (ID 830). */
	static final char HBRDG2 = 830;
	/** Quadro 3 de ponte levadiça horizontal (ID 831). */
	static final char HBRDG3 = 831;
	/** Tile animado de chafariz/parque (ID 840). */
	static final char FOUNTAIN = 840;
	/** Início dos quadros animados de pequena explosão/demolição (ID 860). */
	static final char TINYEXP = 860;
	/** Último quadro da animação de pequena explosão (ID 867). */
	private static final char LASTTINYEXP = 867;
	/** Primeiro tile animado do campo de jogo no estádio lotado (ID 932). */
	static final char FOOTBALLGAME1 = 932;
	/** Segundo tile animado do campo de jogo no estádio lotado (ID 940). */
	static final char FOOTBALLGAME2 = 940;
	/** Quadro 0 de ponte levadiça vertical abrindo/fechando (ID 948). */
	static final char VBRDG0 = 948;
	/** Quadro 1 de ponte levadiça vertical (ID 949). */
	static final char VBRDG1 = 949;
	/** Quadro 2 de ponte levadiça vertical (ID 950). */
	static final char VBRDG2 = 950;
	/** Quadro 3 de ponte levadiça vertical (ID 951). */
	static final char VBRDG3 = 951;
	/** Primeiro índice além do último tile em uso na tabela padrão (ID 956). */
	public static final char LAST_TILE = 956;

	/**
	 * Tabela de lookup de 16 posições para auto-conexão de estradas.
	 * <p>
	 * O índice (0 a 15) é uma máscara de 4 bits indicando presença de estrada
	 * nos vizinhos: bit 0 = Norte (1), bit 1 = Leste (2), bit 2 = Sul (4) e
	 * bit 3 = Oeste (8). Retorna o ID do tile de estrada com a geometria
	 * apropriada (reta, curva, entroncamento em T ou cruzamento).
	 */
	static final char [] RoadTable = new char[] {
		ROADS, ROADS2, ROADS, ROADS3,
		ROADS2, ROADS2, ROADS4, ROADS8,
		ROADS, ROADS6, ROADS, ROADS7,
		ROADS5, ROADS10, ROADS9, INTERSECTION
		};

	/**
	 * Tabela de lookup de 16 posições para auto-conexão de trilhos ferroviários,
	 * indexada pela mesma máscara de 4 bits (Norte=1, Leste=2, Sul=4, Oeste=8)
	 * usada em {@link #RoadTable}.
	 */
	static final char [] RailTable = new char[] {
		LHRAIL, LVRAIL, LHRAIL, LVRAIL2,
		LVRAIL, LVRAIL, LVRAIL3, LVRAIL7,
		LHRAIL, LVRAIL5, LHRAIL, LVRAIL6,
		LVRAIL4, LVRAIL9, LVRAIL8, LVRAIL10
		};

	/**
	 * Tabela de lookup de 16 posições para auto-conexão de linhas de transmissão
	 * elétrica, indexada pela máscara de 4 bits de vizinhos condutores
	 * (Norte=1, Leste=2, Sul=4, Oeste=8).
	 */
	static final char [] WireTable = new char[] {
		LHPOWER, LVPOWER, LHPOWER, LVPOWER2,
		LVPOWER, LVPOWER, LVPOWER3, LVPOWER7,
		LHPOWER, LVPOWER5, LHPOWER, LVPOWER6,
		LVPOWER4, LVPOWER9, LVPOWER8, LVPOWER10
		};

	//
	// Máscaras e bits de status (6 bits mais significativos da célula de 16 bits)
	//

	/**
	 * Bit 15 ({@code 0x8000} = {@code 32768}): indica que o tile está atualmente
	 * recebendo energia elétrica da rede de distribuição.
	 */
	public static final char PWRBIT = 32768;  // bit 15 ... energizado atualmente
	// bit 14 ... não utilizado
	// bit 13 ... não utilizado
	// bit 12 ... não utilizado
	// bit 11 ... não utilizado
	// bit 10 ... não utilizado

	/**
	 * Máscara dos 6 bits superiores ({@code 0xFC00} = {@code 64512}), utilizada
	 * para isolar apenas os bits de status de uma célula do mapa (descartando o ID do tile).
	 */
	public static final char ALLBITS = 64512;   // máscara para os 6 bits superiores

	/**
	 * Máscara dos 10 bits inferiores ({@code 0x03FF} = {@code 1023}), utilizada
	 * para extrair apenas o ID numérico puro do tile ({@code rawTile & LOMASK}),
	 * removendo {@link #PWRBIT} e quaisquer outros bits de status.
	 */
	public static final char LOMASK = 1023; // máscara para os 10 bits inferiores

	/** Construtor privado para impedir instanciação desta classe utilitária. */
	private TileConstants() {}

	/**
	 * Verifica se um tile pode ser demolido automaticamente (auto-bulldoze) ao
	 * construir estradas, ferrovias ou linhas de energia elétrica (RRW = Road, Rail, Wire).
	 * <p>
	 * Inclui margens de rio, árvores, escombros ({@link #FIRSTRIVEDGE} a
	 * {@link #LASTRUBBLE}) e pequenas explosões residuais ({@link #TINYEXP} a
	 * {@link #LASTTINYEXP}).
	 *
	 * @param tileValue ID do tile já mascarado com {@link #LOMASK}.
	 * @return {@code true} se o tile puder ser removido automaticamente ao traçar RRW.
	 */
	public static boolean canAutoBulldozeRRW(int tileValue)
	{
		// Verifica se o tile está na faixa permitida para auto-demolição de vias/fios
		return (
		(tileValue >= FIRSTRIVEDGE && tileValue <= LASTRUBBLE) ||
		(tileValue >= TINYEXP && tileValue <= LASTTINYEXP)
		);
	}

	/**
	 * Verifica se um tile pode ser demolido automaticamente (auto-bulldoze) ao
	 * posicionar uma zona ou edificação sobre ele.
	 * <p>
	 * Além das faixas de vegetação/escombros e explosões, também permite
	 * sobrescrever linhas de energia em terra ({@code POWERBASE + 2} até
	 * {@code POWERBASE + 12}, ou seja, de {@link #LHPOWER} até {@link #LVPOWER10}),
	 * já que as próprias zonas conduzem eletricidade.
	 *
	 * @param tileValue ID do tile já mascarado com {@link #LOMASK}.
	 * @return {@code true} se o tile puder ser demolido automaticamente ao colocar uma zona.
	 */
	public static boolean canAutoBulldozeZ(char tileValue)
	{
		// Nota: POWERBASE+2 (210 = LHPOWER) até POWERBASE+12 (220 = LVPOWER10)
		// correspondem às linhas de energia em terra firme.

		// Verifica se o tile pode ser removido automaticamente ao posicionar uma zona
		if ((tileValue >= FIRSTRIVEDGE && tileValue <= LASTRUBBLE) ||
			(tileValue >= POWERBASE + 2 && tileValue <= POWERBASE + 12) ||
			(tileValue >= TINYEXP && tileValue <= LASTTINYEXP))
		{
			return true;
		}
		else
		{
			return false;
		}
	}

	/**
	 * Retorna o nome do comportamento de simulação ({@code behavior}) associado
	 * ao tile em {@code /tiles.rc}, usado por {@code scanTile} para despachar
	 * a lógica específica daquele tipo de estrutura.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return valor do atributo {@code behavior}, ou {@code null} se não definido.
	 */
	public static String getTileBehavior(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		return ts != null ? ts.getAttribute("behavior") : null;
	}

	/**
	 * Retorna o índice numérico de descrição do tile para exibição na ferramenta
	 * de consulta ({@code queryZoneStatus} / {@link ZoneStatus#building}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return número da descrição, ou {@code -1} se o tile não existir ou não possuir descrição.
	 */
	public static int getDescriptionNumber(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		if (ts != null) {
			return ts.getDescriptionNumber();
		}
		else {
			return -1;
		}
	}

	/**
	 * Retorna o valor base de poluição gerado por este tile (ou herdado de seu
	 * edifício proprietário em {@link TileSpec#getPollutionValue()}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return intensidade de poluição, ou {@code 0} se não poluir.
	 */
	public static int getPollutionValue(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null ? spec.getPollutionValue() : 0;
	}

	/**
	 * Verifica se o tile faz parte de uma sequência animada (isto é, possui um
	 * próximo quadro definido via atributo {@code becomes}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile possui animação.
	 */
	public static boolean isAnimated(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.animNext != null;
	}

	/**
	 * Verifica se um tile pode ser alvo de incêndio criminoso/espontâneo
	 * (usado em {@code setFire()}), selecionando tiles construídos de casas e
	 * edificações ({@link #LHTHR} até {@link #LASTZONE}) exceto centros de zona.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile puder ser incendiado por {@code setFire()}.
	 */
	public static boolean isArsonable(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (
			!isZoneCenter(tile) &&
			tile >= LHTHR &&
			tile <= LASTZONE
			);
	}

	/**
	 * Verifica se o tile representa uma ponte rodoviária sobre água (usado por
	 * {@code Sprite::destroyTile}), identificada como um tile de estrada que
	 * não é combustível.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for uma ponte rodoviária.
	 */
	public static boolean isBridge(int tile)
	{
		return isRoad(tile) && !isCombustible(tile);
	}

	/**
	 * Verifica se o tile é combustível (pode pegar fogo), conforme o cache
	 * {@link TileSpec#canBurn}.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile puder incendiar-se.
	 */
	public static boolean isCombustible(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.canBurn;
	}

	/**
	 * Verifica se o tile conduz eletricidade na grade de energia, conforme o
	 * cache {@link TileSpec#canConduct}.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for condutor de energia.
	 */
	public static boolean isConductive(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.canConduct;
	}

	/**
	 * Verifica se o tile está na faixa de obstáculos que não devem ser
	 * sobrescritos ao reparar uma zona ({@code repairZone()}): escombros,
	 * enchentes, radiação e fogo ({@link #RUBBLE} até {@code ROADBASE - 1}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile não puder ser reparado diretamente.
	 */
	public static boolean isIndestructible(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= RUBBLE && tile < ROADBASE;
	}

	/**
	 * Verifica se o tile impede a colocação de uma nova edificação em
	 * {@code zonePlop()}: enchente, radiação ou fogo ({@link #FLOOD} até
	 * {@code ROADBASE - 1}), permitindo porém construir sobre escombros.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile bloquear {@code zonePlop()}.
	 */
	public static boolean isIndestructible2(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= FLOOD && tile < ROADBASE;
	}

	/**
	 * Verifica se o tile representa uma estrutura construída sobre água
	 * (pontes, linhas elétricas ou ferrovias sobre rio), via {@link TileSpec#overWater}.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile ficar sobre água.
	 */
	public static boolean isOverWater(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.overWater;
	}

	/**
	 * Verifica se o tile é entulho/escombros ({@link #RUBBLE} a {@link #LASTRUBBLE}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for escombro.
	 */
	public static boolean isRubble(int tile)
	{
		assert (tile & LOMASK) == tile;

		return ((tile >= RUBBLE) &&
			(tile <= LASTRUBBLE));
	}

	/**
	 * Verifica se o tile representa árvore ou floresta ({@link #WOODS_LOW} a
	 * {@link #WOODS_HIGH}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for árvore/vegetação.
	 */
	public static boolean isTree(char tile)
	{
		assert (tile & LOMASK) == tile;

		return ((tile >= WOODS_LOW) &&
			(tile <= WOODS_HIGH));
	}

	/**
	 * Verifica se o tile é vulnerável a danos durante um terremoto (usado em
	 * {@code makeEarthquake}), abrangendo tiles periféricos de zonas e
	 * edificações ({@link #RESBASE} a {@link #LASTZONE}), mas preservando
	 * centros de zona.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile puder ser destruído por terremoto.
	 */
	public static boolean isVulnerable(int tile)
	{
		assert (tile & LOMASK) == tile;

		if (tile < RESBASE ||
			tile > LASTZONE ||
			isZoneCenter(tile)
			) {
			return false;
		} else {
			return true;
		}
	}

	/**
	 * Verifica se um tile construído sobre água corresponde a uma estrutura
	 * específica que, ao ser demolida, deve voltar a ser rio/água (fios sobre
	 * água, trilhos sobre água ou pontes levadiças abertas).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile pertencer ao conjunto de estruturas sobre água verificadas.
	 */
	public static boolean checkWet(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile == POWERBASE ||
			tile == POWERBASE+1 ||
			tile == RAILBASE ||
			tile == RAILBASE + 1 ||
			tile == BRWH ||
			tile == BRWV);
	}

	/**
	 * Retorna as dimensões (largura e altura em tiles) da zona ou edifício cujo
	 * tile central é {@code tile}.
	 *
	 * @param tile ID puro de um tile central de zona ({@link #isZoneCenter(int)} deve ser {@code true}).
	 * @return {@link CityDimension} da construção, ou {@code null} se não definida.
	 */
	public static CityDimension getZoneSizeFor(int tile)
	{
		assert isZoneCenter(tile);
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null ? spec.getBuildingSize() : null;
	}

	/**
	 * Verifica se o tile representa qualquer obra construída pelo homem
	 * (estradas, fios, trilhos, zonas ou edifícios — todos possuem ID {@code >= ROADBASE}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se for um tile construído (não natural nem efeito de terreno básico).
	 */
	public static boolean isConstructed(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= 0 && tile >= ROADBASE;
	}

	/**
	 * Verifica se o tile é uma margem de rio ({@link #FIRSTRIVEDGE} a
	 * {@link #LASTRIVEDGE}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for margem de rio.
	 */
	static boolean isRiverEdge(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= FIRSTRIVEDGE && tile <= LASTRIVEDGE;
	}

	/**
	 * Verifica se o tile pode ser demolido com a ferramenta de escavadeira
	 * (bulldozer), conforme {@link TileSpec#canBulldoze}.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile puder ser demolido.
	 */
	public static boolean isDozeable(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.canBulldoze;
	}

	/**
	 * Verifica se o tile pode ser alagado durante uma enchente (terra vazia ou
	 * qualquer tile simultaneamente demolível e combustível).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for suscetível a alagamento.
	 */
	static boolean isFloodable(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile == DIRT || (isDozeable(tile) && isCombustible(tile)));
	}

	/**
	 * Verifica se o tile está na faixa exclusiva de estradas ({@link #ROADBASE}
	 * até {@code POWERBASE - 1}).
	 * <p>
	 * <b>Observação:</b> não inclui tiles híbridos de passagem de nível
	 * ferrovia/estrada ({@link #HRAILROAD} e {@link #VRAILROAD}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se for um tile de estrada puro.
	 * @see #isRoadAny
	 */
	public static boolean isRoad(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= ROADBASE && tile < POWERBASE);
	}

	/**
	 * Verifica se o tile contém uma estrada, incluindo passagens de nível com
	 * ferrovias ({@link #HRAILROAD} e {@link #VRAILROAD}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se veículos rodoviários puderem trafegar neste tile.
	 */
	public static boolean isRoadAny(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= ROADBASE && tile < POWERBASE)
			|| (tile == HRAILROAD)
			|| (tile == VRAILROAD);
	}

	/**
	 * Verifica se o tile é uma estrada dinâmica em terra firme, ou seja, uma
	 * estrada comum que se reajusta automaticamente (via {@link #RoadTable})
	 * para conectar-se a estradas vizinhas (exclui pontes e cruzamentos fixos).
	 *
	 * @param tile ID puro do tile (com ou sem tráfego).
	 * @return {@code true} se a estrada puder mudar de forma ao conectar vizinhos.
	 */
	public static boolean isRoadDynamic(int tile)
	{
		int tmp = neutralizeRoad(tile);
		return (tmp >= ROADS && tmp <= INTERSECTION);
	}

	/**
	 * Verifica se um tile viário aceita conexão rodoviária pelo lado Leste (direita).
	 *
	 * @param tile ID puro do tile (com ou sem tráfego).
	 * @return {@code true} se o tile puder se conectar a uma estrada a Leste.
	 */
	public static boolean roadConnectsEast(int tile)
	{
		tile = neutralizeRoad(tile);
		return (((tile == VRAILROAD) ||
			(tile >= ROADBASE && tile <= VROADPOWER)
			) &&
			(tile != VROADPOWER) &&
			(tile != HRAILROAD) &&
			(tile != VBRIDGE));
	}

	/**
	 * Verifica se um tile viário aceita conexão rodoviária pelo lado Norte (cima).
	 *
	 * @param tile ID puro do tile (com ou sem tráfego).
	 * @return {@code true} se o tile puder se conectar a uma estrada ao Norte.
	 */
	public static boolean roadConnectsNorth(int tile)
	{
		tile = neutralizeRoad(tile);
		return (((tile == HRAILROAD) ||
			(tile >= ROADBASE && tile <= VROADPOWER)
			) &&
			(tile != HROADPOWER) &&
			(tile != VRAILROAD) &&
			(tile != ROADBASE));
	}

	/**
	 * Verifica se um tile viário aceita conexão rodoviária pelo lado Sul (baixo).
	 *
	 * @param tile ID puro do tile (com ou sem tráfego).
	 * @return {@code true} se o tile puder se conectar a uma estrada ao Sul.
	 */
	public static boolean roadConnectsSouth(int tile)
	{
		tile = neutralizeRoad(tile);
		return (((tile == HRAILROAD) ||
			(tile >= ROADBASE && tile <= VROADPOWER)
			) &&
			(tile != HROADPOWER) &&
			(tile != VRAILROAD) &&
			(tile != ROADBASE));
	}

	/**
	 * Verifica se um tile viário aceita conexão rodoviária pelo lado Oeste (esquerda).
	 *
	 * @param tile ID puro do tile (com ou sem tráfego).
	 * @return {@code true} se o tile puder se conectar a uma estrada a Oeste.
	 */
	public static boolean roadConnectsWest(int tile)
	{
		tile = neutralizeRoad(tile);
		return (((tile == VRAILROAD) ||
			(tile >= ROADBASE && tile <= VROADPOWER)	
			) &&
			(tile != VROADPOWER) &&
			(tile != HRAILROAD) &&
			(tile != VBRIDGE));
	}

	/**
	 * Verifica se o tile está na faixa principal de ferrovias ({@link #RAILBASE}
	 * até {@code RESBASE - 1}), sem incluir cruzamentos com fios elétricos
	 * ({@link #RAILHPOWERV} e {@link #RAILVPOWERH}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile pertencer à faixa principal de trilhos.
	 */
	public static boolean isRail(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= RAILBASE && tile < RESBASE);
	}

	/**
	 * Verifica se o tile contém trilhos ferroviários de qualquer tipo, incluindo
	 * cruzamentos com linhas de transmissão elétrica ({@link #RAILHPOWERV} e
	 * {@link #RAILVPOWERH}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se trens puderem circular por este tile.
	 */
	public static boolean isRailAny(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= RAILBASE && tile < RESBASE)
			|| (tile == RAILHPOWERV)
			|| (tile == RAILVPOWERH);
	}

	/**
	 * Verifica se o tile é um trilho ferroviário dinâmico em terra firme
	 * ({@link #LHRAIL} a {@link #LVRAIL10}), capaz de adaptar sua geometria via
	 * {@link #RailTable} ao se conectar a trilhos adjacentes.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o trilho puder se ajustar automaticamente.
	 */
	public static boolean isRailDynamic(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= LHRAIL && tile <= LVRAIL10);
	}

	/**
	 * Verifica se um tile ferroviário aceita conexão de trilho pelo lado Leste.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se houver compatibilidade ferroviária a Leste.
	 */
	public static boolean railConnectsEast(int tile)
	{
		tile = neutralizeRoad(tile);
		return (tile >= RAILHPOWERV && tile <= VRAILROAD &&
			tile != RAILVPOWERH &&
			tile != VRAILROAD &&
			tile != VRAIL);
	}

	/**
	 * Verifica se um tile ferroviário aceita conexão de trilho pelo lado Norte.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se houver compatibilidade ferroviária ao Norte.
	 */
	public static boolean railConnectsNorth(int tile)
	{
		tile = neutralizeRoad(tile);
		return (tile >= RAILHPOWERV && tile <= VRAILROAD &&
			tile != RAILHPOWERV &&
			tile != HRAILROAD &&
			tile != HRAIL);
	}

	/**
	 * Verifica se um tile ferroviário aceita conexão de trilho pelo lado Sul.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se houver compatibilidade ferroviária ao Sul.
	 */
	public static boolean railConnectsSouth(int tile)
	{
		tile = neutralizeRoad(tile);
		return (tile >= RAILHPOWERV && tile <= VRAILROAD &&
			tile != RAILHPOWERV &&
			tile != HRAILROAD &&
			tile != HRAIL);
	}

	/**
	 * Verifica se um tile ferroviário aceita conexão de trilho pelo lado Oeste.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se houver compatibilidade ferroviária a Oeste.
	 */
	public static boolean railConnectsWest(int tile)
	{
		tile = neutralizeRoad(tile);
		return (tile >= RAILHPOWERV && tile <= VRAILROAD &&
			tile != RAILVPOWERH &&
			tile != VRAILROAD &&
			tile != VRAIL);
	}

	/**
	 * Verifica se o tile é uma linha de transmissão elétrica dinâmica em terra
	 * firme ({@link #LHPOWER} a {@link #LVPOWER10}), capaz de se adaptar via
	 * {@link #WireTable} aos vizinhos condutores.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se a linha elétrica se ajusta automaticamente.
	 */
	public static boolean isWireDynamic(int tile)
	{
		assert (tile & LOMASK) == tile;

		return (tile >= LHPOWER && tile <= LVPOWER10);
	}

	/**
	 * Verifica se um tile condutor aceita conexão visual de linha elétrica pelo
	 * lado Leste (excluindo cruzamentos em que o fio corre estritamente na vertical).
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se o fio puder se conectar visualmente a Leste.
	 */
	public static boolean wireConnectsEast(int tile)
	{
		int ntile = neutralizeRoad(tile);
		return (isConductive(tile) &&
			ntile != HPOWER &&
			ntile != HROADPOWER &&
			ntile != RAILHPOWERV);
	}

	/**
	 * Verifica se um tile condutor aceita conexão visual de linha elétrica pelo
	 * lado Norte (excluindo cruzamentos em que o fio corre estritamente na horizontal).
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se o fio puder se conectar visualmente ao Norte.
	 */
	public static boolean wireConnectsNorth(int tile)
	{
		int ntile = neutralizeRoad(tile);
		return (isConductive(tile) &&
			ntile != VPOWER &&
			ntile != VROADPOWER &&
			ntile != RAILVPOWERH);
	}

	/**
	 * Verifica se um tile condutor aceita conexão visual de linha elétrica pelo
	 * lado Sul.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se o fio puder se conectar visualmente ao Sul.
	 */
	public static boolean wireConnectsSouth(int tile)
	{
		int ntile = neutralizeRoad(tile);
		return (isConductive(tile) &&
			ntile != VPOWER &&
			ntile != VROADPOWER &&
			ntile != RAILVPOWERH);
	}

	/**
	 * Verifica se um tile condutor aceita conexão visual de linha elétrica pelo
	 * lado Oeste.
	 *
	 * @param tile ID puro do tile.
	 * @return {@code true} se o fio puder se conectar visualmente a Oeste.
	 */
	public static boolean wireConnectsWest(int tile)
	{
		int ntile = neutralizeRoad(tile);
		return (isConductive(tile) &&
			ntile != HPOWER &&
			ntile != HROADPOWER &&
			ntile != RAILHPOWERV);
	}

	/**
	 * Verifica se o tile pertence a uma zona comercial, consultando o atributo
	 * {@code commercial-zone} no próprio {@link TileSpec} ou em seu
	 * {@link TileSpec#owner} (para tiles periféricos de prédios comerciais).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile fizer parte de uma zona comercial.
	 */
	public static boolean isCommercialZone(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		if (ts != null) {
			if (ts.owner != null) {
				ts = ts.owner;
			}
			return ts.getBooleanAttribute("commercial-zone");
		}
		return false;
	}

	/**
	 * Verifica se o tile pertence a um hospital ou a uma igreja ({@link #HOSPITAL}
	 * até {@code COMBASE - 1}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for parte de hospital ou igreja.
	 */
	public static boolean isHospitalOrChurch(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= HOSPITAL &&
			tile < COMBASE;
	}

	/**
	 * Verifica se o tile possui o atributo {@code industrial-zone} (no próprio
	 * {@link TileSpec} ou herdado de {@link TileSpec#owner}).
	 * <p>
	 * <b>Nota histórica:</b> a versão antiga baseada apenas em faixa numérica
	 * incluía erroneamente os tiles de fumaça da usina a carvão como se fossem
	 * zona industrial; o uso de atributos em {@code tiles.rc} corrigiu isso.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile pertencer a uma zona industrial.
	 */
	public static boolean isIndustrialZone(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		if (ts != null) {
			if (ts.owner != null) {
				ts = ts.owner;
			}
			return ts.getBooleanAttribute("industrial-zone");
		}
		return false;
	}

	/**
	 * Verifica se o tile faz parte de uma zona residencial vazia (os 9 tiles da
	 * grade 3x3 de {@link #RESBASE} até {@code RESBASE + 8}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se for um tile de zona residencial ainda não desenvolvida.
	 */
	public static boolean isResidentialClear(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= RESBASE && tile <= RESBASE+8;
	}

	/**
	 * Verifica se o tile pertence a uma zona residencial propriamente dita
	 * ({@link #RESBASE} até {@code HOSPITAL - 1}).
	 * <p>
	 * <b>Observação:</b> não inclui hospitais nem igrejas.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se for tile residencial (excluindo hospital/igreja).
	 * @see #isHospitalOrChurch
	 */
	public static boolean isResidentialZone(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= RESBASE &&
			tile < HOSPITAL;
	}

	/**
	 * Verifica se o tile pertence a qualquer zona marcada com o atributo
	 * {@code residential-zone} (incluindo hospitais e igrejas que se formam a
	 * partir de zonas residenciais).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile (ou seu {@code owner}) for zona residencial.
	 */
	public static boolean isResidentialZoneAny(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		if (ts != null) {
			if (ts.owner != null) {
				ts = ts.owner;
			}
			return ts.getBooleanAttribute("residential-zone");
		}
		return false;
	}

	/**
	 * Verifica se o tile representa parte de qualquer tipo de zona ou edificação
	 * (todos os tiles com ID {@code >= RESBASE}).
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile pertencer a alguma zona ou prédio.
	 */
	public static boolean isZoneAny(int tile)
	{
		assert (tile & LOMASK) == tile;

		return tile >= RESBASE;
	}

	/**
	 * Verifica se o tile é o tile central (âncora) de uma zona ou edificação,
	 * conforme o atributo booleano cacheado {@link TileSpec#zone}.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return {@code true} se o tile for o centro de uma zona.
	 */
	public static boolean isZoneCenter(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec spec = Tiles.get(tile);
		return spec != null && spec.zone;
	}

	/**
	 * Converte o ID de um tile de estrada com animação de tráfego (leve ou
	 * pesado) de volta ao seu ID equivalente de estrada sem tráfego.
	 * <p>
	 * Como os blocos de estradas com tráfego ({@link #LTRFBASE}, {@link #HTRFBASE}
	 * etc.) repetem os 16 padrões básicos de geometria de estrada em múltiplos
	 * de 16 a partir de {@link #ROADBASE}, a operação bit a bit
	 * {@code ((tile - ROADBASE) & 0xf) + ROADBASE} remove o deslocamento de
	 * densidade de tráfego mantendo intacta a forma geométrica da via.
	 *
	 * @param tile ID puro do tile (sem bits de status).
	 * @return ID da estrada equivalente sem tráfego, ou o próprio {@code tile}
	 *         se não estiver na faixa {@link #ROADBASE}–{@link #LASTROAD}.
	 */
	public static char neutralizeRoad(int tile)
	{
		assert (tile & LOMASK) == tile;

		if (tile >= ROADBASE && tile <= LASTROAD) {
			tile = ((tile - ROADBASE) & 0xf) + ROADBASE;
		}
		return (char)tile;
	}

	/**
	 * Determina o nível populacional de um tile central de zona residencial.
	 * <p>
	 * <b>Pré-condição:</b> o tile informado deve representar uma zona
	 * residencial desenvolvida (não uma zona vazia).
	 *
	 * @param tile ID puro do tile central de zona residencial.
	 * @return inteiro múltiplo de 8 entre 16 e 40.
	 */
	public static int residentialZonePop(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		return ts.getPopulation();
	}

	/**
	 * Determina o nível populacional de um tile central de zona comercial
	 * (aceita inclusive zona comercial vazia).
	 *
	 * @param tile ID puro do tile central de zona comercial.
	 * @return nível populacional inteiro entre 0 e 5 (atributo {@code population} dividido por 8).
	 */
	public static int commercialZonePop(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		return ts.getPopulation() / 8;
	}

	/**
	 * Determina o nível populacional de um tile central de zona industrial
	 * (aceita inclusive zona industrial vazia).
	 *
	 * @param tile ID puro do tile central de zona industrial.
	 * @return nível populacional inteiro entre 0 e 4 (atributo {@code population} dividido por 8).
	 */
	public static int industrialZonePop(int tile)
	{
		assert (tile & LOMASK) == tile;

		TileSpec ts = Tiles.get(tile);
		return ts.getPopulation() / 8;
	}
}

// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import java.io.*;
import java.util.*;

import static micropolisj.engine.TileConstants.*;

/**
 * Motor principal de simulação urbana do Micropolis.
 * <p>
 * Esta classe centraliza todo o estado da cidade (mapa de tiles, redes de energia,
 * matrizes de densidade populacional, poluição, criminalidade, valor do terreno,
 * orçamento, histórico, sprites e eventos de desastre) e coordena a evolução temporal
 * da simulação.
 * </p>
 * <p>
 * A interface gráfica (front-end) deve chamar {@link #animate()} periodicamente para
 * avançar a simulação no tempo e animar sprites e tiles. Para receber notificações de
 * alterações no mapa, finanças, censo, demanda ou mensagens da cidade, o front-end se
 * registra por meio do padrão Observer usando {@link #addListener(Listener)},
 * {@link #addMapListener(MapListener)} e {@link #addEarthquakeListener(EarthquakeListener)}.
 * </p>
 */
public class Micropolis
{
	/** Gerador de números pseudoaleatórios padrão compartilhado pelas instâncias. */
	static final Random DEFAULT_PRNG = new Random();

	/** Gerador de números pseudoaleatórios utilizado por esta instância da simulação. */
	Random PRNG;

	// =========================================================================
	// Matrizes em escala completa (1x1): 1 célula corresponde a 1 tile do mapa
	// =========================================================================

	/**
	 * Mapa principal da cidade em escala 1x1 ({@code map[y][x]}).
	 * Cada {@code char} de 16 bits armazena o identificador do tile nos bits inferiores
	 * (mascarado por {@code LOMASK}) e flags de estado nos bits superiores (como {@code PWRBIT}).
	 */
	char [][] map;

	/**
	 * Grade booleana em escala 1x1 indicando se cada tile está atualmente energizado
	 * pela rede elétrica; reconstruída a cada execução de {@link #powerScan()}.
	 */
	boolean [][] powerMap;

	// =========================================================================
	// Matrizes em meia escala (2x2): 1 célula agrega um bloco de 2x2 tiles
	// =========================================================================

	/**
	 * Valor do terreno para cada bloco 2x2 da cidade, no intervalo de 0 a 250.
	 * 0 representa o menor valor (ou área sem construção) e 250 o valor máximo.
	 * Atualizado a cada ciclo por {@link #ptlScan()}.
	 */
	int [][] landValueMem;

	/**
	 * Nível de poluição para cada bloco 2x2 da cidade, no intervalo de 0 a 255.
	 * 0 indica ausência de poluição e 255 indica poluição máxima.
	 * Atualizado a cada ciclo por {@link #ptlScan()}; reduz o valor do terreno.
	 */
	public int [][] pollutionMem;

	/**
	 * Nível de criminalidade para cada bloco 2x2 da cidade, no intervalo de 0 a 250.
	 * 0 indica ausência de crime e 250 indica criminalidade máxima.
	 * Atualizado a cada ciclo por {@link #crimeScan()}; reduz o valor do terreno.
	 */
	public int [][] crimeMem;

	/**
	 * Densidade populacional para cada bloco 2x2 da cidade (tipicamente 0 a 510 após suavização).
	 * Utilizada nas camadas de sobreposição do mapa e como fator no cálculo da criminalidade.
	 */
	public int [][] popDensity;

	/**
	 * Densidade de tráfego para cada bloco 2x2 da cidade, no intervalo de 0 a 255.
	 * Valores menores que 64 não exibem carros animados; entre 64 e 191 exibem
	 * animação de tráfego leve; a partir de 192 exibem animação de tráfego pesado.
	 */
	int [][] trfDensity;

	// =========================================================================
	// Matriz em um quarto de escala (4x4): 1 célula agrega um bloco de 4x4 tiles
	// =========================================================================

	/**
	 * Pontuação de caracteristicas naturais do terreno (água, árvores, etc.) para cada
	 * bloco 4x4 da cidade. Contribui positivamente para o valor do terreno nas proximidades.
	 */
	int [][] terrainMem;

	// =========================================================================
	// Matrizes em um oitavo de escala (8x8): 1 célula agrega um bloco de 8x8 tiles
	// =========================================================================

	/**
	 * Taxa de crescimento urbano para cada bloco 8x8 da cidade, limitada entre -200 e 200.
	 * Usada apenas para relatórios e visualização em sobreposição; não altera a mecânica.
	 */
	public int [][] rateOGMem;

	/** Mapa temporário de influência dos bombeiros (8x8), zerado e reconstruído a cada ciclo. */
	int [][] fireStMap;

	/** Alcance efetivo dos corpos de bombeiros (8x8) após suavização; usado nas sobreposições. */
	public int [][] fireRate;

	/** Mapa temporário de influência policial (8x8), zerado e reconstruído a cada ciclo. */
	int [][] policeMap;

	/** Alcance efetivo das delegacias de polícia (8x8) após suavização; usado nas sobreposições e crime. */
	public int [][] policeMapEffect;

	/**
	 * Índice de proximidade ao centro comercial para cada bloco 8x8 da cidade (0 a 64).
	 * Valores maiores indicam regiões mais próximas ao centro de massa da cidade.
	 */
	int [][] comRate;

	// =========================================================================
	// Dimensões padrão e opções gerais da simulação
	// =========================================================================

	/** Largura padrão da cidade em tiles (compatível com arquivos .cty clássicos). */
	static final int DEFAULT_WIDTH = 120;

	/** Altura padrão da cidade em tiles (compatível com arquivos .cty clássicos). */
	static final int DEFAULT_HEIGHT = 100;

	/** Estado financeiro e cofres da cidade (saldo total e reservas de orçamento). */
	public final CityBudget budget = new CityBudget(this);

	/** Se verdadeiro, demolições simples (árvores, escombros) ocorrem automaticamente ao construir. */
	public boolean autoBulldoze = true;

	/** Se verdadeiro, o orçamento anual é aplicado automaticamente sem pausar para janela de diálogo. */
	public boolean autoBudget = false;

	/** Velocidade atual da simulação (pausada, lenta, normal, rápida, etc.). */
	public Speed simSpeed = Speed.NORMAL;

	/** Se verdadeiro, desativa a ocorrência aleatória de desastres naturais/urbanos. */
	public boolean noDisasters = false;

	/** Nível de dificuldade do jogo (0 = Fácil, 1 = Médio, 2 = Difícil). */
	public int gameLevel;

	/** Indica se a câmera deve centralizar automaticamente em eventos importantes (compatibilidade .cty). */
	boolean autoGo;

	// =========================================================================
	// Contadores do censo: zerados na fase 0 de cada ciclo e somados na varredura
	// =========================================================================

	/** Quantidade de zonas que receberam energia no ciclo atual. */
	int poweredZoneCount;
	/** Quantidade de zonas sem energia no ciclo atual. */
	int unpoweredZoneCount;
	/** Total de tiles de estradas e pontes (ponderado) na cidade. */
	int roadTotal;
	/** Total de tiles de ferrovias na cidade. */
	int railTotal;
	/** Quantidade de focos de incêndio ativos na cidade. */
	int firePop;
	/** Quantidade de zonas residenciais demarcadas. */
	int resZoneCount;
	/** Quantidade de zonas comerciais demarcadas. */
	int comZoneCount;
	/** Quantidade de zonas industriais demarcadas. */
	int indZoneCount;
	/** População residencial bruta acumulada no censo (normalizada dividindo por 8). */
	int resPop;
	/** População comercial acumulada no censo. */
	int comPop;
	/** População industrial acumulada no censo. */
	int indPop;
	/** Número de hospitais na cidade. */
	int hospitalCount;
	/** Número de igrejas na cidade. */
	int churchCount;
	/** Número de delegacias de polícia na cidade. */
	int policeCount;
	/** Número de corpos de bombeiros na cidade. */
	int fireStationCount;
	/** Número de estádios na cidade. */
	int stadiumCount;
	/** Número de usinas termoelétricas a carvão na cidade. */
	int coalCount;
	/** Número de usinas nucleares na cidade. */
	int nuclearCount;
	/** Número de portos marítimos na cidade. */
	int seaportCount;
	/** Número de aeroportos na cidade. */
	int airportCount;

	/** População total normalizada usada nos cálculos internos de demanda e tributação. */
	int totalPop;
	/** Última população da cidade exibida ao jogador (em habitantes reais). */
	int lastCityPop;

	// Capturas do último ciclo usadas como base estável em generateBudget()
	int lastRoadTotal;
	int lastRailTotal;
	int lastTotalPop;
	int lastFireStationCount;
	int lastPoliceCount;

	// =========================================================================
	// Coordenadas de pontos críticos (máximos) e centro de massa da cidade
	// =========================================================================

	/** Coordenada X do ponto com maior congestionamento de tráfego registrado. */
	int trafficMaxLocationX;
	/** Coordenada Y do ponto com maior congestionamento de tráfego registrado. */
	int trafficMaxLocationY;
	/** Coordenada X do ponto com maior poluição registrada. */
	int pollutionMaxLocationX;
	/** Coordenada Y do ponto com maior poluição registrada. */
	int pollutionMaxLocationY;
	/** Coordenada X do ponto com maior criminalidade registrada. */
	int crimeMaxLocationX;
	/** Coordenada Y do ponto com maior criminalidade registrada. */
	int crimeMaxLocationY;
	/** Coordenada X do centro de massa urbano (média das posições das zonas). */
	public int centerMassX;
	/** Coordenada Y do centro de massa urbano (média das posições das zonas). */
	public int centerMassY;
	/** Localização do último acidente nuclear (pode ser {@code null}). */
	CityLocation meltdownLocation;
	/** Localização do último acidente/incêndio reportado (pode ser {@code null}). */
	CityLocation crashLocation;

	// =========================================================================
	// Demanda por equipamentos públicos e médias globais da cidade
	// =========================================================================

	/** Indicador de necessidade de hospitais: -1 excesso, 0 equilibrado, 1 déficit. */
	int needHospital;
	/** Indicador de necessidade de igrejas: -1 excesso, 0 equilibrado, 1 déficit. */
	int needChurch;

	/** Média global de criminalidade nas áreas edificadas. */
	int crimeAverage;
	/** Média global de poluição nas áreas poluídas. */
	int pollutionAverage;
	/** Média global do valor do terreno nas áreas edificadas. */
	int landValueAverage;
	/** Média global de densidade de tráfego. */
	int trafficAverage;

	// =========================================================================
	// Válvulas de demanda RCI (Residencial, Comercial, Industrial) e tetos
	// =========================================================================

	/** Válvula de demanda residencial (entre -2000 e 2000), atualizada por {@link #setValves()}. */
	int resValve;
	/** Válvula de demanda comercial (entre -1500 e 1500), atualizada por {@link #setValves()}. */
	int comValve;
	/** Válvula de demanda industrial (entre -1500 e 1500), atualizada por {@link #setValves()}. */
	int indValve;

	/** Quando verdadeiro, moradores exigem um estádio e {@code resValve} fica travada em no máximo 0. */
	boolean resCap;
	/** Quando verdadeiro, comércio exige um aeroporto e {@code comValve} fica travada em no máximo 0. */
	boolean comCap;
	/** Quando verdadeiro, indústria exige um porto marítimo e {@code indValve} fica travada em no máximo 0. */
	boolean indCap;
	/** Média móvel suavizada da criminalidade para gravação nos gráficos históricos. */
	int crimeRamp;
	/** Média móvel suavizada da poluição para gravação nos gráficos históricos. */
	int polluteRamp;

	// =========================================================================
	// Parâmetros de orçamento, impostos e eficiência dos serviços públicos
	// =========================================================================

	/** Alíquota de imposto municipal (tipicamente de 0 a 20%). */
	public int cityTax = 7;
	/** Percentual desejado de financiamento das estradas e ferrovias (0.0 a 1.0). */
	public double roadPercent = 1.0;
	/** Percentual desejado de financiamento da polícia (0.0 a 1.0). */
	public double policePercent = 1.0;
	/** Percentual desejado de financiamento dos bombeiros (0.0 a 1.0). */
	public double firePercent = 1.0;

	/** Alíquota de imposto efetivamente aplicada na última coleta parcial. */
	int taxEffect = 7;
	/** Eficiência efetiva da manutenção viária (escala de 0 a 32). */
	int roadEffect = 32;
	/** Eficiência efetiva da polícia (escala de 0 a 1000). */
	int policeEffect = 1000;
	/** Eficiência efetiva dos bombeiros (escala de 0 a 1000). */
	int fireEffect = 1000;

	/** Fluxo de caixa líquido (receita menos despesas) apurado no último ano fiscal. */
	int cashFlow;

	/** Flag indicando que a grade elétrica foi recalculada e os tiles precisam atualizar seu estado. */
	boolean newPower;

	/** Número restante de turnos em que uma enchente ativa continuará se propagando. */
	int floodCnt;
	/** Coordenada X de origem da enchente atual. */
	int floodX;
	/** Coordenada Y de origem da enchente atual. */
	int floodY;

	// =========================================================================
	// Relógio da cidade e contadores cíclicos do motor de simulação
	// =========================================================================

	/** Relógio principal da cidade: conta "semanas" simuladas (cada ano tem 48 unidades). */
	public int cityTime;
	/** Ciclo de simulação principal: incrementa junto com {@code cityTime}, em módulo 1024. */
	int scycle;
	/** Ciclo de passos finos: incrementa a cada chamada de {@link #step()} (módulo 1024); {@code fcycle % 16} define a fase. */
	int fcycle;
	/** Ciclo de animação: incrementa a cada chamada de {@link #animate()} (módulo 960); um {@link #step()} ocorre a cada 2 frames. */
	int acycle;

	/** Subsistema responsável pela avaliação anual da gestão e popularidade do prefeito. */
	public CityEval evaluation;

	/** Lista de sprites ativos no mapa (trens, navios, aviões, helicópteros, tornados, monstro, explosões). */
	ArrayList<Sprite> sprites = new ArrayList<Sprite>();

	/** Intervalo (em unidades de {@code scycle}) entre atualizações das válvulas de demanda. */
	static final int VALVERATE = 2;
	/** Intervalo (em unidades de {@code cityTime}) entre coletas mensais do censo (4 semanas = 1 mês). */
	public static final int CENSUSRATE = 4;
	/** Intervalo (em unidades de {@code cityTime}) entre encerramentos do ano fiscal (48 semanas = 1 ano). */
	static final int TAXFREQ = 48;

	/**
	 * Debita (ou credita, se negativo) um valor nos fundos da cidade e notifica os observadores.
	 *
	 * @param amount quantia a subtrair de {@code budget.totalFunds}
	 */
	public void spend(int amount)
	{
		budget.totalFunds -= amount;
		fireFundsChanged();
	}

	/**
	 * Cria uma nova instância do motor com as dimensões padrão (120x100 tiles).
	 */
	public Micropolis()
	{
		this(DEFAULT_WIDTH, DEFAULT_HEIGHT);
	}

	/**
	 * Cria uma nova instância do motor com largura e altura personalizadas.
	 *
	 * @param width  largura do mapa em tiles
	 * @param height altura do mapa em tiles
	 */
	public Micropolis(int width, int height)
	{
		PRNG = DEFAULT_PRNG;
		evaluation = new CityEval(this);
		init(width, height);
		initTileBehaviors();
	}

	/**
	 * Aloca todas as matrizes do mapa em suas respectivas escalas (1x1, 2x2, 4x4 e 8x8)
	 * e posiciona o centro de massa inicial no meio do mapa.
	 * <p>
	 * As expressões {@code (n + 1) / 2}, {@code (n + 3) / 4} e {@code (n + 7) / 8}
	 * implementam divisão inteira com arredondamento para cima (teto), garantindo que
	 * mapas com dimensões não múltiplas de 2, 4 ou 8 tenham células suficientes nas bordas.
	 * </p>
	 *
	 * @param width  largura do mapa em tiles
	 * @param height altura do mapa em tiles
	 */
	protected void init(int width, int height)
	{
		map = new char[height][width];
		powerMap = new boolean[height][width];

		// Dimensões em meia escala (blocos 2x2), arredondadas para cima
		int hX = (width+1)/2;
		int hY = (height+1)/2;

		landValueMem = new int[hY][hX];
		pollutionMem = new int[hY][hX];
		crimeMem = new int[hY][hX];
		popDensity = new int[hY][hX];
		trfDensity = new int[hY][hX];

		// Dimensões em um quarto de escala (blocos 4x4), arredondadas para cima
		int qX = (width+3)/4;
		int qY = (height+3)/4;

		terrainMem = new int[qY][qX];

		// Dimensões em um oitavo de escala (blocos 8x8), arredondadas para cima
		int smX = (width+7)/8;
		int smY = (height+7)/8;

		rateOGMem = new int[smY][smX];
		fireStMap = new int[smY][smX];
		policeMap = new int[smY][smX];
		policeMapEffect = new int[smY][smX];
		fireRate = new int[smY][smX];
		comRate = new int[smY][smX];

		centerMassX = hX;
		centerMassY = hY;
	}

	// =========================================================================
	// Métodos de disparo de eventos (Padrão Observer)
	// =========================================================================

	/** Notifica todos os {@link Listener}s de que o censo mensal foi atualizado. */
	void fireCensusChanged()
	{
		for (Listener l : listeners) {
			l.censusChanged();
		}
	}

	/** Notifica todos os {@link Listener}s de uma nova mensagem da cidade (com localização opcional). */
	void fireCityMessage(MicropolisMessage message, CityLocation loc)
	{
		for (Listener l : listeners) {
			l.cityMessage(message, loc);
		}
	}

	/** Notifica todos os {@link Listener}s para reproduzir um efeito sonoro em uma coordenada do mapa. */
	void fireCitySound(Sound sound, CityLocation loc)
	{
		for (Listener l : listeners) {
			l.citySound(sound, loc);
		}
	}

	/** Notifica todos os {@link Listener}s de que as válvulas de demanda RCI mudaram. */
	void fireDemandChanged()
	{
		for (Listener l : listeners) {
			l.demandChanged();
		}
	}

	/** Notifica todos os {@link EarthquakeListener}s do início de um terremoto (ex.: tremer a tela). */
	void fireEarthquakeStarted()
	{
		for (EarthquakeListener l : earthquakeListeners) {
			l.earthquakeStarted();
		}
	}

	/** Notifica todos os {@link Listener}s de que a avaliação anual da cidade foi recalculada. */
	void fireEvaluationChanged()
	{
		for (Listener l : listeners) {
			l.evaluationChanged();
		}
	}

	/** Notifica todos os {@link Listener}s de que o saldo financeiro da cidade mudou. */
	void fireFundsChanged()
	{
		for (Listener l : listeners) {
			l.fundsChanged();
		}
	}

	/** Notifica todos os {@link MapListener}s de que os dados de uma camada de sobreposição mudaram. */
	void fireMapOverlayDataChanged(MapState overlayDataType)
	{
		for (MapListener l : mapListeners) {
			l.mapOverlayDataChanged(overlayDataType);
		}
	}

	/** Notifica todos os {@link Listener}s de que alguma configuração da simulação foi alterada. */
	void fireOptionsChanged()
	{
		for (Listener l : listeners)
		{
			l.optionsChanged();
		}
	}

	/** Notifica todos os {@link MapListener}s de que um sprite mudou de posição ou quadro. */
	void fireSpriteMoved(Sprite sprite)
	{
		for (MapListener l : mapListeners)
		{
			l.spriteMoved(sprite);
		}
	}

	/** Notifica todos os {@link MapListener}s de que o tile na coordenada {@code (xpos, ypos)} mudou. */
	void fireTileChanged(int xpos, int ypos)
	{
		for (MapListener l : mapListeners)
		{
			l.tileChanged(xpos, ypos);
		}
	}

	/** Notifica todos os {@link MapListener}s de que todo o mapa precisa ser redesenhado (ex.: ao carregar cidade). */
	void fireWholeMapChanged()
	{
		for (MapListener l : mapListeners)
		{
			l.wholeMapChanged();
		}
	}

	/** Lista de observadores de eventos gerais da cidade (censo, finanças, mensagens, opções). */
	ArrayList<Listener> listeners = new ArrayList<Listener>();
	/** Lista de observadores de alterações visuais do mapa (tiles, sprites e sobreposições). */
	ArrayList<MapListener> mapListeners = new ArrayList<MapListener>();
	/** Lista de observadores específicos para o efeito visual de terremoto. */
	ArrayList<EarthquakeListener> earthquakeListeners = new ArrayList<EarthquakeListener>();

	/** Registra um observador para eventos gerais da simulação. */
	public void addListener(Listener l)
	{
		this.listeners.add(l);
	}

	/** Remove um observador previamente registrado para eventos gerais. */
	public void removeListener(Listener l)
	{
		this.listeners.remove(l);
	}

	/** Registra um observador para eventos de início de terremoto. */
	public void addEarthquakeListener(EarthquakeListener l)
	{
		this.earthquakeListeners.add(l);
	}

	/** Remove um observador de terremotos. */
	public void removeEarthquakeListener(EarthquakeListener l)
	{
		this.earthquakeListeners.remove(l);
	}

	/** Registra um observador para alterações no mapa, sprites e camadas de sobreposição. */
	public void addMapListener(MapListener l)
	{
		this.mapListeners.add(l);
	}

	/** Remove um observador do mapa. */
	public void removeMapListener(MapListener l)
	{
		this.mapListeners.remove(l);
	}

	/**
	 * Interface do padrão Observer para receber eventos gerais ocorridos na cidade.
	 * <p>
	 * Componentes da interface gráfica (como painéis de demanda, gráficos, caixa de mensagens
	 * e barra de status) implementam esta interface e se inscrevem através de
	 * {@link Micropolis#addListener(Listener)} para reagir de forma desacoplada as mudanças
	 * do motor de simulação.
	 * </p>
	 */
	public interface Listener
	{
		/**
		 * Disparado quando a cidade emite uma mensagem ou alerta ao prefeito.
		 *
		 * @param message código da mensagem
		 * @param loc     coordenada associada ao evento no mapa, ou {@code null} se for global
		 */
		void cityMessage(MicropolisMessage message, CityLocation loc);

		/**
		 * Disparado quando um evento da cidade requer a reprodução de um som.
		 *
		 * @param sound efeito sonoro a reproduzir
		 * @param loc   coordenada de origem do som no mapa
		 */
		void citySound(Sound sound, CityLocation loc);

		/**
		 * Disparado sempre que o censo é coletado e os contadores históricos são atualizados
		 * (uma vez por mês no tempo do jogo).
		 */
		void censusChanged();

		/**
		 * Disparado sempre que {@code resValve}, {@code comValve} ou {@code indValve} muda
		 * (duas vezes por mês no tempo do jogo).
		 */
		void demandChanged();

		/**
		 * Disparado sempre que a avaliação anual da cidade é recalculada (uma vez por ano).
		 */
		void evaluationChanged();

		/**
		 * Disparado sempre que o saldo financeiro da prefeitura e alterado.
		 */
		void fundsChanged();

		/**
		 * Disparado sempre que {@code autoBulldoze}, {@code autoBudget}, {@code noDisasters},
		 * {@code gameLevel} ou {@code simSpeed} muda.
		 */
		void optionsChanged();
	}

	// =========================================================================
	// Acesso e manipulação de tiles e bits de estado do mapa
	// =========================================================================

	/** Retorna a largura da cidade em tiles. */
	public int getWidth()
	{
		return map[0].length;
	}

	/** Retorna a altura da cidade em tiles. */
	public int getHeight()
	{
		return map.length;
	}

	/**
	 * Retorna o identificador puro do tile em {@code (xpos, ypos)}, descartando os bits de flags.
	 * <p>
	 * A operação bit a bit {@code & LOMASK} isola apenas os bits inferiores que identificam
	 * o tipo visual/lógico do tile, removendo bits de controle como {@code PWRBIT}.
	 * </p>
	 */
	public char getTile(int xpos, int ypos)
	{
		return (char)(map[ypos][xpos] & LOMASK);
	}

	/**
	 * Retorna o valor bruto de 16 bits armazenado em {@code map[ypos][xpos]},
	 * preservando tanto o identificador do tile quanto os bits de flags superiores.
	 */
	public char getTileRaw(int xpos, int ypos)
	{
		return map[ypos][xpos];
	}

	/**
	 * Verifica se o tile na origem do {@link ToolEffectIfc} pode ser demolido individualmente.
	 * <p>
	 * Tiles marcados como {@code canBulldoze} são sempre demolíveis. Já tiles pertencentes
	 * a uma zona maior (como um edifício 3x3) só podem ser demolidos isoladamente se o
	 * tile proprietário (centro da zona) já tiver sido destruído.
	 * </p>
	 */
	boolean isTileDozeable(ToolEffectIfc eff)
	{
		int myTile = eff.getTile(0, 0);
		TileSpec ts = Tiles.get(myTile);
		if (ts.canBulldoze) {
			return true;
		}

		if (ts.owner != null) {
			// Parte de uma zona maior: só pode ser demolido individualmente se
			// o tile central (proprietário) da zona não estiver mais intacto.

			int baseTile = eff.getTile(-ts.ownerOffsetX, -ts.ownerOffsetY);
			return !(ts.owner.tileNumber == baseTile);
		}

		return false;
	}

	/**
	 * Sobrecarga de conveniência para verificar se o tile em {@code (xpos, ypos)} pode ser demolido.
	 */
	boolean isTileDozeable(int xpos, int ypos)
	{
		return isTileDozeable(
			new ToolEffect(this, xpos, ypos)
			);
	}

	/**
	 * Verifica se o bit de energia ({@code PWRBIT}) está ligado no tile em {@code (xpos, ypos)}.
	 * A operação {@code (raw & PWRBIT) == PWRBIT} testa exclusivamente o bit correspondente.
	 */
	public boolean isTilePowered(int xpos, int ypos)
	{
		return (getTileRaw(xpos, ypos) & PWRBIT) == PWRBIT;
	}

	/**
	 * Define um novo tile em {@code (xpos, ypos)} e notifica os {@link MapListener}s caso haja mudança.
	 * <p>
	 * Atenção: este método exige que {@code newTile} contenha apenas o identificador do tile
	 * (sem bits superiores) e, portanto, limpa automaticamente o {@code PWRBIT} da célula.
	 * </p>
	 */
	public void setTile(int xpos, int ypos, char newTile)
	{
		// Garante por asserção que nenhum bit superior de flag foi passado indevidamente
		assert (newTile & LOMASK) == newTile;

		if (map[ypos][xpos] != newTile)
		{
			map[ypos][xpos] = newTile;
			fireTileChanged(xpos, ypos);
		}
	}

	/**
	 * Liga ou desliga o bit {@code PWRBIT} do tile em {@code (xpos, ypos)} sem alterar seu tipo.
	 * <p>
	 * Primeiro aplica a máscara inversa {@code & (~PWRBIT)} para zerar apenas o bit de energia,
	 * e então combina com {@code | PWRBIT} quando {@code power} for verdadeiro.
	 * </p>
	 */
	public void setTilePower(int xpos, int ypos, boolean power)
	{
		map[ypos][xpos] = (char)(map[ypos][xpos] & (~PWRBIT) | (power ? PWRBIT : 0));
	}

	/**
	 * Verifica se as coordenadas {@code (xpos, ypos)} estão dentro dos limites válidos do mapa.
	 */
	final public boolean testBounds(int xpos, int ypos)
	{
		return xpos >= 0 && xpos < getWidth() &&
			ypos >= 0 && ypos < getHeight();
	}

	/**
	 * Consulta a matriz {@code powerMap} para saber se o tile {@code (x, y)} recebeu energia
	 * na última execução de {@link #powerScan()}.
	 */
	final boolean hasPower(int x, int y)
	{
		return powerMap[y][x];
	}

	/**
	 * Verifica se a próxima chamada a {@link #animate()} irá arrecadar impostos e
	 * processar o fechamento anual do orçamento.
	 * <p>
	 * O fechamento ocorre quando {@code cityTime} é múltiplo não nulo de {@code TAXFREQ} (48)
	 * e a simulação está prestes a executar a fase 9 (próxima iteração de {@code fcycle}
	 * antes da transição de {@code acycle} par).
	 * </p>
	 */
	public boolean isBudgetTime()
	{
		return (
			cityTime != 0 &&
			(cityTime % TAXFREQ) == 0 &&
			((fcycle + 1) % 16) == 10 &&
			((acycle + 1) % 2) == 0
			);
	}

	/**
	 * Avança a simulação em um passo fino, incrementando {@code fcycle} (módulo 1024)
	 * e executando a fase correspondente de {@link #simulate(int)} (de 0 a 15).
	 */
	void step()
	{
		fcycle = (fcycle + 1) % 1024;
		simulate(fcycle % 16);
	}

	/**
	 * Zera todos os acumuladores do censo e os mapas temporários de influência de
	 * bombeiros e polícia no início de cada ciclo de 16 fases (fase 0).
	 * Esses valores serão recalculados durante as varreduras das fases 1 a 8.
	 */
	void clearCensus()
	{
		poweredZoneCount = 0;
		unpoweredZoneCount = 0;
		firePop = 0;
		roadTotal = 0;
		railTotal = 0;
		resPop = 0;
		comPop = 0;
		indPop = 0;
		resZoneCount = 0;
		comZoneCount = 0;
		indZoneCount = 0;
		hospitalCount = 0;
		churchCount = 0;
		policeCount = 0;
		fireStationCount = 0;
		stadiumCount = 0;
		coalCount = 0;
		nuclearCount = 0;
		seaportCount = 0;
		airportCount = 0;
		powerPlants.clear();

		for (int y = 0; y < fireStMap.length; y++) {
			for (int x = 0; x < fireStMap[y].length; x++) {
				fireStMap[y][x] = 0;
				policeMap[y][x] = 0;
			}
		}
	}

	/**
	 * Executa uma das 16 fases de um ciclo completo da simulação urbana.
	 * <p>
	 * Dividir o processamento em 16 fases evita picos de carga na CPU (distribuindo
	 * a varredura do mapa em 8 faixas verticais) e mantém a cadência clássica do SimCity:
	 * </p>
	 * <ul>
	 *   <li><b>Fase 0:</b> avança {@code cityTime}/{@code scycle}, atualiza válvulas RCI a cada 2 ciclos e zera o censo.</li>
	 *   <li><b>Fases 1 a 8:</b> varre o mapa em 8 faixas verticais via {@link #mapScan(int, int)}.</li>
	 *   <li><b>Fase 9:</b> consolida censo mensal/anual, arrecada impostos parciais e fecha orçamento/avaliação anuais.</li>
	 *   <li><b>Fase 10:</b> aplica decaimento de crescimento e tráfego, atualiza sobreposições e emite mensagens periódicas.</li>
	 *   <li><b>Fase 11:</b> recalcula a rede elétrica ({@link #powerScan()}).</li>
	 *   <li><b>Fase 12:</b> recalcula poluição, caracteristicas de terreno e valor do terreno ({@link #ptlScan()}).</li>
	 *   <li><b>Fase 13:</b> recalcula cobertura policial e criminalidade ({@link #crimeScan()}).</li>
	 *   <li><b>Fase 14:</b> recalcula densidade populacional, centro de massa e mercado interno ({@link #popDenScan()}).</li>
	 *   <li><b>Fase 15:</b> suaviza cobertura de bombeiros ({@link #fireAnalysis()}) e sorteia desastres ({@link #doDisasters()}).</li>
	 * </ul>
	 *
	 * @param mod16 índice da fase atual no intervalo {@code 0..15}
	 */
	void simulate(int mod16)
	{
		// Largura de cada uma das 8 faixas verticais para dividir a varredura do mapa
		final int band = getWidth() / 8;

		switch (mod16)
		{
		case 0:
			// Início de uma nova semana simulada: atualiza relógio, válvulas e prepara censo
			scycle = (scycle + 1) % 1024;
			cityTime++;
			if (scycle % 2 == 0) {
				setValves();
			}
			clearCensus();
			break;

		case 1:
			mapScan(0 * band, 1 * band);
			break;

		case 2:
			mapScan(1 * band, 2 * band);
			break;

		case 3:
			mapScan(2 * band, 3 * band);
			break;

		case 4:
			mapScan(3 * band, 4 * band);
			break;

		case 5:
			mapScan(4 * band, 5 * band);
			break;

		case 6:
			mapScan(5 * band, 6 * band);
			break;

		case 7:
			mapScan(6 * band, 7 * band);
			break;

		case 8:
			// Última faixa vai até getWidth() para absorver eventual resto da divisão por 8
			mapScan(7 * band, getWidth());
			break;

		case 9:
			// Consolidação do censo mensal (a cada 4 semanas) e de longo prazo (a cada 48 semanas)
			if (cityTime % CENSUSRATE == 0) {
				takeCensus();

				if (cityTime % (CENSUSRATE*12) == 0) {
					takeCensus2();
				}

				fireCensusChanged();
			}

			// Contabiliza fração semanal de impostos e despesas
			collectTaxPartial();

			// Ao completar 1 ano fiscal (48 semanas), fecha o orçamento e avalia a cidade
			if (cityTime % TAXFREQ == 0) {
				collectTax();
				evaluation.cityEvaluation();
			}
			break;

		case 10:
			// A cada 5 ciclos (~10 semanas no jogo original), atenua a taxa de crescimento
			if (scycle % 5 == 0) {
				decROGMem();
			}
			decTrafficMem();
			fireMapOverlayDataChanged(MapState.TRAFFIC_OVERLAY); // Mapa de densidade de tráfego (TDMAP)
			fireMapOverlayDataChanged(MapState.TRANSPORT);       // Mapa de transporte/vias (RDMAP)
			fireMapOverlayDataChanged(MapState.ALL);             // Visão geral (ALMAP)
			fireMapOverlayDataChanged(MapState.RESIDENTIAL);     // Camada residencial (REMAP)
			fireMapOverlayDataChanged(MapState.COMMERCIAL);      // Camada comercial (COMAP)
			fireMapOverlayDataChanged(MapState.INDUSTRIAL);      // Camada industrial (INMAP)
			doMessages();
			break;

		case 11:
			// Propaga energia das usinas pela rede condutora
			powerScan();
			fireMapOverlayDataChanged(MapState.POWER_OVERLAY);
			newPower = true;
			break;

		case 12:
			// Recalcula poluição, terreno natural e valor do terreno
			ptlScan();
			break;

		case 13:
			// Recalcula alcance policial e mapa de criminalidade
			crimeScan();
			break;

		case 14:
			// Recalcula densidade populacional, centro de massa e atratividade comercial
			popDenScan();
			break;

		case 15:
			// Recalcula alcance dos bombeiros e verifica ocorrência de desastres
			fireAnalysis();
			doDisasters();
			break;

		default:
			throw new Error("unreachable");
		}
	}

	/**
	 * Calcula a contribuição de densidade populacional de um tile central de zona.
	 * Zonas comerciais e industriais tem peso multiplicado por 8 para equilibrar
	 * sua escala com a contagem de população residencial.
	 */
	private int computePopDen(int x, int y, char tile)
	{
		if (tile == RESCLR)
			return doFreePop(x, y);

		if (tile < COMBASE)
			return residentialZonePop(tile);

		if (tile < INDBASE)
			return commercialZonePop(tile) * 8;

		if (tile < PORTBASE)
			return industrialZonePop(tile) * 8;

		return 0;
	}

	/**
	 * Aplica um filtro espacial de suavização (difusão) em uma matriz 2D.
	 * <p>
	 * Para cada célula, soma o próprio valor com o dos até 4 vizinhos ortogonais
	 * (esquerda, direita, cima, baixo), divide por 4 e limita o resultado a 255.
	 * Como a soma pode envolver 5 termos divididos por 4, o filtro tende a espalhar
	 * e reforçar levemente regiões concentradas (usado em densidade populacional e poluição).
	 * </p>
	 *
	 * @param tem matriz de entrada
	 * @return nova matriz suavizada com as mesmas dimensões
	 */
	private static int [][] doSmooth(int [][] tem)
	{
		final int h = tem.length;
		final int w = tem[0].length;
		int [][] tem2 = new int[h][w];

		for (int y = 0; y < h; y++)
		{
			for (int x = 0; x < w; x++)
			{
				int z = tem[y][x];
				if (x > 0)
					z += tem[y][x-1];
				if (x + 1 < w)
					z += tem[y][x+1];
				if (y > 0)
					z += tem[y-1][x];
				if (y + 1 < h)
					z += tem[y+1][x];
				// Divide por 4 (e não por 5) conforme o algoritmo clássico de difusão
				z /= 4;
				if (z > 255)
					z = 255;
				tem2[y][x] = z;
			}
		}
	
		return tem2;
	}

	/**
	 * Recalcula o centro de massa urbano delegando para {@link #popDenScan()}.
	 */
	public void calculateCenterMass()
	{
		popDenScan();
	}

	/**
	 * Varre o mapa para calcular a densidade populacional (escala 2x2), o centro de massa
	 * da cidade e o índice de proximidade ao mercado interno ({@code comRate}).
	 * <p>
	 * Etapas executadas:
	 * 1. Localiza todos os centros de zona, acumula suas coordenadas para o centro de massa
	 *    e projeta a densidade de cada zona na matriz temporária 2x2 ({@code [y/2][x/2]}).
	 * 2. Aplica {@link #doSmooth(int[][])} três vezes para difundir a densidade pelos arredores.
	 * 3. Armazena o dobro do valor suavizado em {@code popDensity}.
	 * 4. Atualiza {@code comRate}, {@code centerMassX}/{@code centerMassY} e notifica as sobreposições.
	 * </p>
	 */
	private void popDenScan()
	{
		int xtot = 0;
		int ytot = 0;
		int zoneCount = 0;
		int width = getWidth();
		int height = getHeight();
		int [][] tem = new int[(height+1)/2][(width+1)/2];

		for (int x = 0; x < width; x++)
		{
			for (int y = 0; y < height; y++)
			{
				char tile = getTile(x, y);
				if (isZoneCenter(tile))
				{
					int den = computePopDen(x, y, tile) * 8;
					if (den > 254)
						den = 254;
					// Conversão da escala 1x1 para 2x2 dividindo coordenadas por 2
					tem[y/2][x/2] = den;
					xtot += x;
					ytot += y;
					zoneCount++;
				}
			}
		}

		// Três passagens de suavização espalham a influência populacional para blocos vizinhos
		tem = doSmooth(tem);
		tem = doSmooth(tem);
		tem = doSmooth(tem);

		for (int x = 0; x < (width+1)/2; x++)
		{
			for (int y = 0; y < (height+1)/2; y++)
			{
				popDensity[y][x] = 2 * tem[y][x];
			}
		}

		distIntMarket(); // Atualiza o mapa de proximidade comercial (comRate)

		// Calcula o centro de massa da cidade pela média aritmética das posições das zonas
		if (zoneCount != 0)
		{
			centerMassX = xtot / zoneCount;
			centerMassY = ytot / zoneCount;
		}
		else
		{
			centerMassX = (width+1)/2;
			centerMassY = (height+1)/2;
		}

		fireMapOverlayDataChanged(MapState.POPDEN_OVERLAY);     // Sobreposição de densidade populacional (PDMAP)
		fireMapOverlayDataChanged(MapState.GROWTHRATE_OVERLAY); // Sobreposição de taxa de crescimento (RGMAP)
	}

	/**
	 * Calcula a matriz {@code comRate} (escala 8x8), que mede a atratividade comercial
	 * de cada setor com base na distância até o centro de massa da cidade.
	 * <p>
	 * Como {@code comRate} tem escala 8x8 e {@link #getDisCC(int, int)} opera em escala 2x2,
	 * as coordenadas são multiplicadas por 4 ({@code x*4, y*4}) na conversão de escala.
	 * </p>
	 */
	private void distIntMarket()
	{
		for (int y = 0; y < comRate.length; y++)
		{
			for (int x = 0; x < comRate[y].length; x++)
			{
				int z = getDisCC(x*4, y*4);
				z /= 4;
				z = 64 - z;
				comRate[y][x] = z;
			}
		}
	}

	/**
	 * Atenua gradualmente os valores de {@code rateOGMem} em direção a zero e
	 * garante o teto entre -200 e 200, evitando acumulação indefinida de crescimento histórico.
	 */
	private void decROGMem()
	{
		for (int y = 0; y < rateOGMem.length; y++)
		{
			for (int x = 0; x < rateOGMem[y].length; x++)
			{
				int z = rateOGMem[y][x];
				if (z == 0)
					continue;

				if (z > 0)
				{
					rateOGMem[y][x]--;
					if (z > 200)
					{
						rateOGMem[y][x] = 200; // Limite superior para evitar estouro
					}
					continue;
				}

				if (z < 0)
				{
					rateOGMem[y][x]++;
					if (z < -200)
					{
						rateOGMem[y][x] = -200; // Limite inferior simétrico
					}
					continue;
				}
			}
		}
	}

	/**
	 * Aplica decaimento periódico em {@code trfDensity} para que congestionamentos antigos
	 * se dissipem quando o fluxo de veículos diminui.
	 */
	private void decTrafficMem()
	{
		for (int y = 0; y < trfDensity.length; y++)
		{
			for (int x = 0; x < trfDensity[y].length; x++)
			{
				int z = trfDensity[y][x];
				if (z != 0)
				{
					if (z > 200)
						trfDensity[y][x] = z - 34;
					else if (z > 24)
						trfDensity[y][x] = z - 24;
					else
						trfDensity[y][x] = 0;
				}
			}
		}
	}

	/**
	 * Recalcula o alcance das delegacias de polícia (escala 8x8) e o mapa de criminalidade (escala 2x2).
	 * <p>
	 * Primeiro suaviza {@code policeMap} três vezes e copia o resultado para {@code policeMapEffect}.
	 * Em seguida, para cada bloco 2x2 edificado ({@code landValueMem != 0}), o crime cresce com
	 * a densidade populacional, diminui com o valor do terreno e e reduzido pela cobertura policial
	 * correspondente ({@code policeMap[hy/4][hx/4]}, convertendo da escala 2x2 para 8x8).
	 * Também registra a média global ({@code crimeAverage}) e o ponto de maior criminalidade.
	 * </p>
	 */
	void crimeScan()
	{
		// Espalha o raio de atuação das delegacias com 3 passagens de suavização
		policeMap = smoothFirePoliceMap(policeMap);
		policeMap = smoothFirePoliceMap(policeMap);
		policeMap = smoothFirePoliceMap(policeMap);

		for (int sy = 0; sy < policeMap.length; sy++) {
			for (int sx = 0; sx < policeMap[sy].length; sx++) {
				policeMapEffect[sy][sx] = policeMap[sy][sx];
			}
		}

		int count = 0;
		int sum = 0;
		int cmax = 0;
		for (int hy = 0; hy < landValueMem.length; hy++) {
			for (int hx = 0; hx < landValueMem[hy].length; hx++) {
				int val = landValueMem[hy][hx];
				if (val != 0) {
					count++;
					// Fórmula de crime: base (128 - valor do terreno) + densidade populacional
					int z = 128 - val + popDensity[hy][hx];
					z = Math.min(300, z);
					// Subtrai o efeito policial convertendo índice 2x2 -> 8x8 (divisão por 4)
					z -= policeMap[hy/4][hx/4];
					z = Math.min(250, z);
					z = Math.max(0, z);
					crimeMem[hy][hx] = z;

					sum += z;
					if (z > cmax || (z == cmax && PRNG.nextInt(4) == 0)) {
						cmax = z;
						// Converte coordenada 2x2 de volta para escala 1x1 do mapa
						crimeMaxLocationX = hx*2;
						crimeMaxLocationY = hy*2;
					}
				}
				else {
					crimeMem[hy][hx] = 0;
				}
			}
		}

		if (count != 0)
			crimeAverage = sum / count;
		else
			crimeAverage = 0;

		fireMapOverlayDataChanged(MapState.POLICE_OVERLAY);
	}

	/**
	 * Controla a duração de enchentes ativas e sorteia a ocorrência aleatória de desastres
	 * (incêndio, enchente, tornado, terremoto ou monstro) de acordo com o nível de dificuldade.
	 * <p>
	 * Em níveis mais difíceis ({@code gameLevel} 0, 1, 2), o denominador em {@code DisChance}
	 * diminui (480, 240, 60), tornando os desastres progressivamente mais frequentes.
	 * O monstro só aparece se a poluição média ultrapassar 60.
	 * </p>
	 */
	void doDisasters()
	{
		if (floodCnt > 0) {
			floodCnt--;
		}

		final int [] DisChance = { 480, 240, 60 };
		if (noDisasters)
			return;

		if (PRNG.nextInt(DisChance[gameLevel]+1) != 0)
			return;

		switch (PRNG.nextInt(9))
		{
		case 0:
		case 1:
			setFire();
			break;
		case 2:
		case 3:
			makeFlood();
			break;
		case 4:
			// Caso 4 reservado (nenhum desastre disparado neste sorteio)
			break;
		case 5:
			makeTornado();
			break;
		case 6:
			makeEarthquake();
			break;
		case 7:
		case 8:
			if (pollutionAverage > 60) {
				makeMonster();
			}
			break;
		}
	}

	/**
	 * Suaviza uma matriz 8x8 de cobertura de bombeiros ou polícia, calculando para cada célula
	 * a média ponderada entre seu valor atual e a média de seus até 4 vizinhos ortogonais:
	 * {@code ((mediaVizinhos + valorAtual) / 2)}.
	 */
	private int[][] smoothFirePoliceMap(int[][] omap)
	{
		int smX = omap[0].length;
		int smY = omap.length;
		int[][] nmap = new int[smY][smX];
		for (int sy = 0; sy < smY; sy++) {
			for (int sx = 0; sx < smX; sx++) {
				int edge = 0;
				if (sx > 0) { edge += omap[sy][sx-1]; }
				if (sx + 1 < smX) { edge += omap[sy][sx+1]; }
				if (sy > 0) { edge += omap[sy-1][sx]; }
				if (sy + 1 < smY) { edge += omap[sy+1][sx]; }
				edge = edge / 4 + omap[sy][sx];
				nmap[sy][sx] = edge / 2;
			}
		}
		return nmap;
	}

	/**
	 * Propaga o alcance efetivo dos corpos de bombeiros aplicando três passagens de
	 * {@link #smoothFirePoliceMap(int[][])}, copia o resultado para {@code fireRate}
	 * e notifica a camada de sobreposição de incêndios.
	 */
	void fireAnalysis()
	{
		fireStMap = smoothFirePoliceMap(fireStMap);
		fireStMap = smoothFirePoliceMap(fireStMap);
		fireStMap = smoothFirePoliceMap(fireStMap);
		for (int sy = 0; sy < fireStMap.length; sy++) {
			for (int sx = 0; sx < fireStMap[sy].length; sx++) {
				fireRate[sy][sx] = fireStMap[sy][sx];
			}
		}

		fireMapOverlayDataChanged(MapState.FIRE_OVERLAY);
	}

	/**
	 * Testa se o tile vizinho à {@code loc} na direção {@code dir} é um condutor elétrico
	 * válido ainda não energizado (desconsiderando centros de outras usinas).
	 * Restaura {@code loc} as coordenadas originais antes de retornar.
	 */
	private boolean testForCond(CityLocation loc, int dir)
	{
		int xsave = loc.x;
		int ysave = loc.y;

		boolean rv = false;
		if (movePowerLocation(loc,dir))
		{
			char t = getTile(loc.x, loc.y);
			rv = (
				isConductive(t) &&
				t != NUCLEAR &&
				t != POWERPLANT &&
				!hasPower(loc.x, loc.y)
				);
		}

		loc.x = xsave;
		loc.y = ysave;
		return rv;
	}

	/**
	 * Desloca {@code loc} em uma casa na direção indicada (0=Norte, 1=Leste, 2=Sul, 3=Oeste,
	 * 4=permanece no local), respeitando os limites do mapa.
	 *
	 * @return {@code true} se o movimento foi válido dentro do mapa
	 */
	private boolean movePowerLocation(CityLocation loc, int dir)
	{
		switch(dir)
		{
		case 0: // Norte
			if (loc.y > 0)
			{
				loc.y--;
				return true;
			}
			else
				return false;
		case 1: // Leste
			if (loc.x + 1 < getWidth())
			{
				loc.x++;
				return true;
			}
			else
				return false;
		case 2: // Sul
			if (loc.y + 1 < getHeight())
			{
				loc.y++;
				return true;
			}
			else
				return false;
		case 3: // Oeste
			if (loc.x > 0)
			{
				loc.x--;
				return true;
			}
			else
				return false;
		case 4: // Sem deslocamento (usado na primeira iteração ao sair da pilha)
			return true;
		}
		return false;
	}

	/**
	 * Recalcula toda a grade de distribuição de energia elétrica ({@code powerMap}) a partir
	 * das usinas registradas na pilha {@code powerPlants}.
	 * <p>
	 * O algoritmo realiza uma busca em profundidade (flood-fill iterativo) a partir de cada
	 * usina: sempre que encontra uma bifurcação ({@code conNum > 1}, ou seja, mais de um vizinho
	 * condutor ainda não energizado), empilha a coordenada atual em {@code powerPlants} para
	 * explorar os demais ramos posteriormente, seguindo imediatamente por um dos ramos.
	 * </p>
	 * <p>
	 * Cada usina a carvão fornece capacidade para 700 tiles e cada usina nuclear para 2000 tiles.
	 * Se {@code numPower} exceder {@code maxPower}, a propagação e interrompida imediatamente
	 * (causando apagões parciais / brownouts) e um alerta é enviado ao prefeito.
	 * </p>
	 */
	void powerScan()
	{
		// Limpa completamente a grade booleana de energia antes da nova varredura
		for (boolean [] bb : powerMap)
		{
			Arrays.fill(bb, false);
		}

		// Observação: apagões (brownouts) consideram o total de usinas existentes na cidade,
		// e não apenas as usinas efetivamente conectadas a um determinado segmento da rede.

		int maxPower = coalCount * 700 + nuclearCount * 2000;
		int numPower = 0;

		// Algoritmo clássico de busca iterativa com empilhamento apenas em bifurcações
		while (!powerPlants.isEmpty())
		{
			CityLocation loc = powerPlants.pop();

			// Na primeira iteração do laço, aDir = 4 mantém loc na posição retirada da pilha
			int aDir = 4;
			int conNum;
			do
			{
				if (++numPower > maxPower)
				{
					// Capacidade total excedida: alerta o jogador e encerra a propagação
					sendMessage(MicropolisMessage.BROWNOUTS_REPORT);
					return;
				}
				movePowerLocation(loc, aDir);
				powerMap[loc.y][loc.x] = true;

				// Procura até 2 direções condutoras ainda não visitadas a partir daqui
				conNum = 0;
				int dir = 0;
				while (dir < 4 && conNum < 2)
				{
					if (testForCond(loc, dir))
					{
						conNum++;
						aDir = dir;
					}
					else
					{
					}
					dir++;
				}
				// Se houver bifurcação (2 ou mais caminhos), salva este no na pilha para voltar depois
				if (conNum > 1)
				{
					powerPlants.add(new CityLocation(loc.x,loc.y));
				}
			}
			while (conNum != 0);
		}
	}

	/**
	 * Incrementa a densidade de tráfego no bloco 2x2 correspondente a {@code (mapX, mapY)}.
	 * Quando o tráfego ultrapassa 240 (com chance de 1 em 6), registra o ponto de congestionamento
	 * máximo e redireciona o sprite do helicóptero de trânsito para o local.
	 *
	 * @param mapX    coordenada X na escala 1x1 do mapa
	 * @param mapY    coordenada Y na escala 1x1 do mapa
	 * @param traffic quantidade de tráfego a adicionar
	 */
	void addTraffic(int mapX, int mapY, int traffic)
	{
		int z = trfDensity[mapY/2][mapX/2];
		z += traffic;

		// Comportamento herdado do original: limita a 240 apenas em 1/6 dos casos
		// para selecionar aleatoriamente qual ponto congestionado o helicóptero irá cobrir
		if (z > 240 && PRNG.nextInt(6) == 0)
		{
			z = 240;
			trafficMaxLocationX = mapX;
			trafficMaxLocationY = mapY;

			HelicopterSprite copter = (HelicopterSprite) getSprite(SpriteKind.COP);
			if (copter != null) {
				copter.destX = mapX;
				copter.destY = mapY;
			}
		}

		trfDensity[mapY/2][mapX/2] = z;
	}

	/** Retorna a cobertura de bombeiros para a coordenada 1x1 {@code (xpos, ypos)} (convertida para 8x8). */
	public int getFireStationCoverage(int xpos, int ypos)
	{
		return fireRate[ypos/8][xpos/8];
	}

	/** Retorna o valor do terreno para a coordenada 1x1 {@code (xpos, ypos)} (convertida para 2x2), ou 0 fora dos limites. */
	public int getLandValue(int xpos, int ypos)
	{
		if (testBounds(xpos, ypos)) {
			return landValueMem[ypos/2][xpos/2];
		}
		else {
			return 0;
		}
	}

	/** Retorna a densidade de tráfego para a coordenada 1x1 {@code (xpos, ypos)} (convertida para 2x2), ou 0 fora dos limites. */
	public int getTrafficDensity(int xpos, int ypos)
	{
		if (testBounds(xpos, ypos)) {
			return trfDensity[ypos/2][xpos/2];
		} else {
			return 0;
		}
	}

	/**
	 * Varredura de Poluição, Terreno natural e Valor do Terreno (PTL: Pollution, Terrain, Land Value).
	 * <p>
	 * Para cada bloco 2x2 da cidade (agrupando 4 tiles da escala 1x1):
	 * </p>
	 * <ul>
	 *   <li>Elementos naturais ({@code tile < RUBBLE}, como água e florestas) somam +15 na matriz
	 *       temporária de terreno em escala 4x4 ({@code qtem[y/2][x/2]}).</li>
	 *   <li>Tiles artificiais acumulam poluição bruta em {@code tem[y][x]} e sinalizam se há construção.</li>
	 *   <li>Se houver construção ({@code lvflag != 0}), o valor do terreno é calculado a partir da
	 *       proximidade ao centro de massa ({@code 34 - getDisCC}), acrescido do bônus de terreno natural
	 *       ({@code terrainMem[y/2][x/2]}), subtraído da poluição anterior e penalizado em -20 se o crime > 190.</li>
	 * </ul>
	 * <p>
	 * Ao final, suaviza o mapa de poluição duas vezes com {@link #doSmooth(int[][])}, calcula as médias
	 * globais ({@code landValueAverage}, {@code pollutionAverage}), encontra o foco máximo de poluição,
	 * suaviza {@code terrainMem} e notifica as camadas de sobreposição.
	 * </p>
	 */
	void ptlScan()
	{
		// Matriz temporária em escala 4x4 para acumular atratividade natural do terreno
		final int qX = (getWidth()+3)/4;
		final int qY = (getHeight()+3)/4;
		int [][] qtem = new int[qY][qX];

		int landValueTotal = 0;
		int landValueCount = 0;

		// Matriz temporária em escala 2x2 para acumular poluição antes da suavização
		final int HWLDX = (getWidth()+1)/2;
		final int HWLDY = (getHeight()+1)/2;
		int [][] tem = new int[HWLDY][HWLDX];
		for (int x = 0; x < HWLDX; x++)
		{
			for (int y = 0; y < HWLDY; y++)
			{
				int plevel = 0;
				int lvflag = 0;
				// Converte o índice 2x2 (x, y) para o canto superior esquerdo 1x1 (2*x, 2*y)
				int zx = 2*x;
				int zy = 2*y;

				for (int mx = zx; mx <= zx+1; mx++)
				{
					for (int my = zy; my <= zy+1; my++)
					{
						int tile = getTile(mx, my);
						if (tile != DIRT)
						{
							if (tile < RUBBLE) // Caracteristicas naturais do terreno (água, árvores, etc.)
							{
								// Converte escala 2x2 para 4x4 (y/2, x/2) e soma bônus natural
								qtem[y/2][x/2] += 15;
								continue;
							}
							plevel += getPollutionValue(tile);
							if (isConstructed(tile))
								lvflag++;
						}
					}
				}

				if (plevel < 0)
					plevel = 250; // Proteção herdada do código original contra eventual estouro negativo

				if (plevel > 255)
					plevel = 255;

				tem[y][x] = plevel;

				if (lvflag != 0)
				{
					// Equação do valor do terreno:
					// proximidade ao centro + bônus natural - poluição - penalidade de crime alto
					int dis = 34 - getDisCC(x, y);
					dis *= 4;
					dis += terrainMem[y/2][x/2];
					dis -= pollutionMem[y][x];
					if (crimeMem[y][x] > 190) {
						dis -= 20;
					}
					if (dis > 250)
						dis = 250;
					if (dis < 1)
						dis = 1;
					landValueMem[y][x] = dis;
					landValueTotal += dis;
					landValueCount++;
				}
				else
				{
					landValueMem[y][x] = 0;
				}
			}
		}

		landValueAverage = landValueCount != 0 ? (landValueTotal/landValueCount) : 0;

		// Difunde a poluição para blocos vizinhos com duas passagens de suavização
		tem = doSmooth(tem);
		tem = doSmooth(tem);

		int pcount = 0;
		int ptotal = 0;
		int pmax = 0;
		for (int x = 0; x < HWLDX; x++)
		{
			for (int y = 0; y < HWLDY; y++)
			{
				int z = tem[y][x];
				pollutionMem[y][x] = z;

				if (z != 0)
				{
					pcount++;
					ptotal += z;

					if (z > pmax ||
						(z == pmax && PRNG.nextInt(4) == 0))
					{
						pmax = z;
						// Converte coordenada 2x2 de volta para escala 1x1 do mapa
						pollutionMaxLocationX = 2*x;
						pollutionMaxLocationY = 2*y;
					}
				}
			}
		}

		pollutionAverage = pcount != 0 ? (ptotal / pcount) : 0;

		terrainMem = smoothTerrain(qtem);

		fireMapOverlayDataChanged(MapState.POLLUTE_OVERLAY);   // Sobreposição de poluição (PLMAP)
		fireMapOverlayDataChanged(MapState.LANDVALUE_OVERLAY); // Sobreposição de valor do terreno (LVMAP)
	}

	/** Retorna a coordenada (escala 1x1) do ponto de maior poluição encontrado em {@link #ptlScan()}. */
	public CityLocation getLocationOfMaxPollution()
	{
		return new CityLocation(pollutionMaxLocationX, pollutionMaxLocationY);
	}

	/**
	 * Tabela de impacto tributário nas válvulas de demanda RCI indexada por {@code taxEffect + gameLevel}
	 * (0 a 20). Impostos baixos impulsionam o crescimento (valores positivos até +200);
	 * alíquota efetiva 7 é neutra (0); impostos elevados freiam a demanda (até -600).
	 */
	static final int [] TaxTable = {
		200, 150, 120, 100, 80, 50, 30, 0, -10, -40, -100,
		-150, -200, -250, -300, -350, -400, -450, -500, -550, -600 };

	/**
	 * Estrutura de dados que armazena as séries históricas da cidade para exibição nos gráficos
	 * de 10 anos e 120 anos e para persistência no formato binário {@code .cty}.
	 * <p>
	 * Cada vetor possui 240 posições divididas em duas faixas de 120 amostras:
	 * </p>
	 * <ul>
	 *   <li>Índices {@code 0..119}: histórico de curto prazo (10 anos, 1 amostra por mês via {@link #takeCensus()}).</li>
	 *   <li>Índices {@code 120..239}: histórico de longo prazo (120 anos, 1 amostra por ano via {@link #takeCensus2()}).</li>
	 * </ul>
	 * <p>
	 * Em ambas as faixas, o índice inicial ({@code 0} ou {@code 120}) guarda sempre o registro mais recente.
	 * </p>
	 */
	public static class History
	{
		/** Carimbo de tempo ({@code cityTime}) da última atualização do censo. */
		public int cityTime;
		/** Série histórica da população residencial normalizada ({@code resPop / 8}). */
		public int [] res = new int[240];
		/** Série histórica da população comercial ({@code comPop}). */
		public int [] com = new int[240];
		/** Série histórica da população industrial ({@code indPop}). */
		public int [] ind = new int[240];
		/** Série histórica do fluxo de caixa escalado (0 a 255, centrado em 128). */
		public int [] money = new int[240];
		/** Série histórica da poluição média suavizada ({@code polluteRamp}). */
		public int [] pollution = new int[240];
		/** Série histórica da criminalidade média suavizada ({@code crimeRamp}). */
		public int [] crime = new int[240];
		/** Pico máximo registrado no histórico residencial recente. */
		int resMax;
		/** Pico máximo registrado no histórico comercial recente. */
		int comMax;
		/** Pico máximo registrado no histórico industrial recente. */
		int indMax;
	}
	/** Instância do histórico de gráficos da cidade. */
	public History history = new History();

	/**
	 * Recalcula as válvulas de demanda RCI ({@code resValve}, {@code comValve}, {@code indValve})
	 * que governam o crescimento ou retração das zonas residenciais, comerciais e industriais.
	 * <p>
	 * O modelo econômico calcula:
	 * 1. Taxa de emprego ({@code employment}) a partir da relação entre vagas (comércio + indústria)
	 *    e moradores, gerando migração e natalidade para projetar a população residencial.
	 * 2. Base de mão de obra ({@code laborBase}, limitada entre 0.0 e 1.3) e mercado interno
	 *    ({@code internalMarket}) para projetar a demanda comercial e industrial (ponderada por {@code gameLevel}).
	 * 3. Converte as razões projetadas em variações de velocidade somadas ao efeito tributário ({@code TaxTable}),
	 *    aplica os limites de cada válvula e impõe eventuais travas de infraestrutura
	 *    ({@code resCap} = estádio, {@code comCap} = aeroporto, {@code indCap} = porto).
	 * </p>
	 */
	void setValves()
	{
		double normResPop = (double)resPop / 8.0;
		totalPop = (int) (normResPop + comPop + indPop);

		// Taxa de emprego: compara empregos do mês anterior com a população residencial atual
		double employment;
		if (normResPop != 0.0)
		{
			employment = (history.com[1] + history.ind[1]) / normResPop;
		}
		else
		{
			employment = 1;
		}

		// Projeção residencial baseada em migração (atraida por empregos) + taxa fixa de natalidade (2%)
		double migration = normResPop * (employment - 1);
		final double BIRTH_RATE = 0.02;
		double births = (double)normResPop * BIRTH_RATE;
		double projectedResPop = normResPop + migration + births;

		// Base de mão de obra disponível para sustentar comércio e indústria
		double temp = (history.com[1] + history.ind[1]);
		double laborBase;
		if (temp != 0.0)
		{
			laborBase = history.res[1] / temp;
		}
		else
		{
			laborBase = 1;
		}

		// Limita laborBase ao intervalo [0.0, 1.3]
		laborBase = Math.max(0.0, Math.min(1.3, laborBase));

		// Projeção comercial proporcional ao mercado interno e à mão de obra
		double internalMarket = (double)(normResPop + comPop + indPop) / 3.7;
		double projectedComPop = internalMarket * laborBase;

		// Fator de demanda industrial externa conforme o nível de dificuldade
		int z = gameLevel;
		temp = 1.0;
		switch (z)
		{
		case 0: temp = 1.2; break;
		case 1: temp = 1.1; break;
		case 2: temp = 0.98; break;
		}

		double projectedIndPop = indPop * laborBase * temp;
		if (projectedIndPop < 5.0)
			projectedIndPop = 5.0;

		// Razões de crescimento projetado sobre a população atual de cada setor
		double resRatio;
		if (normResPop != 0)
		{
			resRatio = (double)projectedResPop / (double)normResPop;
		}
		else
		{
			resRatio = 1.3;
		}

		double comRatio;
		if (comPop != 0)
			comRatio = (double)projectedComPop / (double)comPop;
		else
			comRatio = projectedComPop;

		double indRatio;
		if (indPop != 0)
			indRatio = (double)projectedIndPop / (double)indPop;
		else
			indRatio = projectedIndPop;

		// Limita o multiplicador de crescimento a no máximo 2.0 por atualização
		if (resRatio > 2.0)
			resRatio = 2.0;

		if (comRatio > 2.0)
			comRatio = 2.0;

		if (indRatio > 2.0)
			indRatio = 2.0;

		// Índice na tabela de impostos combina a alíquota efetiva com a dificuldade
		int z2 = taxEffect + gameLevel;
		if (z2 > 20)
			z2 = 20;

		resRatio = (resRatio - 1) * 600 + TaxTable[z2];
		comRatio = (comRatio - 1) * 600 + TaxTable[z2];
		indRatio = (indRatio - 1) * 600 + TaxTable[z2];

		// As razões atuam como incrementos (velocidade de variação) sobre as válvulas
		resValve += (int) resRatio;
		comValve += (int) comRatio;
		indValve += (int) indRatio;

		// Limita cada válvula à sua faixa válida
		if (resValve > 2000)
			resValve = 2000;
		else if (resValve < -2000)
			resValve = -2000;

		if (comValve > 1500)
			comValve = 1500;
		else if (comValve < -1500)
			comValve = -1500;

		if (indValve > 1500)
			indValve = 1500;
		else if (indValve < -1500)
			indValve = -1500;


		// Aplica travas de demanda quando falta grande equipamento urbano
		if (resCap && resValve > 0) {
			// Moradores exigem um estádio para continuar crescendo
			resValve = 0;
		}

		if (comCap && comValve > 0) {
			// Comércio exige um aeroporto para continuar crescendo
			comValve = 0;
		}

		if (indCap && indValve > 0) {
			// Indústria exige um porto marítimo para continuar crescendo
			indValve = 0;
		}

		fireDemandChanged();
	}

	/**
	 * Suaviza a matriz de caracteristicas naturais do terreno (escala 4x4),
	 * combinando metade do valor próprio da célula com um quarto da soma dos até 4 vizinhos
	 * ({@code somaVizinhos / 4 + celula / 2}).
	 */
	int [][] smoothTerrain(int [][] qtem)
	{
		final int QWX = qtem[0].length;
		final int QWY = qtem.length;

		int [][] mem = new int[QWY][QWX];
		for (int y = 0; y < QWY; y++)
		{
			for (int x = 0; x < QWX; x++)
			{
				int z = 0;
				if (x > 0)
					z += qtem[y][x-1];
				if (x+1 < QWX)
					z += qtem[y][x+1];
				if (y > 0)
					z += qtem[y-1][x];
				if (y+1 < QWY)
					z += qtem[y+1][x];
				mem[y][x] = z / 4 + qtem[y][x] / 2;
			}
		}
		return mem;
	}

	/**
	 * Calcula a distância de Manhattan (em unidades de escala 2x2) entre a coordenada {@code (x, y)}
	 * e o centro de massa da cidade, limitada ao teto de 32.
	 */
	int getDisCC(int x, int y)
	{
		assert x >= 0 && x <= getWidth()/2;
		assert y >= 0 && y <= getHeight()/2;

		int xdis = Math.abs(x - centerMassX/2);
		int ydis = Math.abs(y - centerMassY/2);

		int z = (xdis + ydis);
		if (z > 32)
			return 32;
		else
			return z;
	}

	/** Mapeamento do nome simbólico de comportamento de cada tile para seu manipulador ({@link TileBehavior}). */
	Map<String,TileBehavior> tileBehaviors;

	/**
	 * Inicializa a tabela de despacho de comportamentos de tiles usada durante {@link #mapScan(int, int)}.
	 * Associa cada identificador de comportamento (definido nas especificações dos tiles) a uma
	 * instância de {@link TerrainBehavior} (fogo, enchente, estradas, trilhos, etc.) ou
	 * {@link MapScanner} (zonas RCI, serviços públicos, usinas, portos e aeroportos).
	 */
	void initTileBehaviors()
	{
		HashMap<String,TileBehavior> bb;
		bb = new HashMap<String,TileBehavior>();

		bb.put("FIRE", new TerrainBehavior(this, TerrainBehavior.B.FIRE));
		bb.put("FLOOD", new TerrainBehavior(this, TerrainBehavior.B.FLOOD));
		bb.put("RADIOACTIVE", new TerrainBehavior(this, TerrainBehavior.B.RADIOACTIVE));
		bb.put("ROAD", new TerrainBehavior(this, TerrainBehavior.B.ROAD));
		bb.put("RAIL", new TerrainBehavior(this, TerrainBehavior.B.RAIL));
		bb.put("EXPLOSION", new TerrainBehavior(this, TerrainBehavior.B.EXPLOSION));
		bb.put("RESIDENTIAL", new MapScanner(this, MapScanner.B.RESIDENTIAL));
		bb.put("HOSPITAL_CHURCH", new MapScanner(this, MapScanner.B.HOSPITAL_CHURCH));
		bb.put("COMMERCIAL", new MapScanner(this, MapScanner.B.COMMERCIAL));
		bb.put("INDUSTRIAL", new MapScanner(this, MapScanner.B.INDUSTRIAL));
		bb.put("COAL", new MapScanner(this, MapScanner.B.COAL));
		bb.put("NUCLEAR", new MapScanner(this, MapScanner.B.NUCLEAR));
		bb.put("FIRESTATION", new MapScanner(this, MapScanner.B.FIRESTATION));
		bb.put("POLICESTATION", new MapScanner(this, MapScanner.B.POLICESTATION));
		bb.put("STADIUM_EMPTY", new MapScanner(this, MapScanner.B.STADIUM_EMPTY));
		bb.put("STADIUM_FULL", new MapScanner(this, MapScanner.B.STADIUM_FULL));
		bb.put("AIRPORT", new MapScanner(this, MapScanner.B.AIRPORT));
		bb.put("SEAPORT", new MapScanner(this, MapScanner.B.SEAPORT));

		this.tileBehaviors = bb;
	}

	/**
	 * Varre uma faixa vertical do mapa no intervalo de colunas {@code [x0, x1)},
	 * processando o comportamento de cada tile encontrado.
	 */
	void mapScan(int x0, int x1)
	{
		for (int x = x0; x < x1; x++)
		{
			for (int y = 0; y < getHeight(); y++)
			{
				mapScanTile(x, y);
			}
		}
	}

	/**
	 * Consulta e executa o {@link TileBehavior} associado ao tile em {@code (xpos, ypos)}, caso exista.
	 */
	void mapScanTile(int xpos, int ypos)
	{
		int tile = getTile(xpos, ypos);
		String behaviorStr = getTileBehavior(tile);
		if (behaviorStr == null) {
			return; // Tile passivo (ex.: terra, água, árvores): nada a simular
		}

		TileBehavior b = tileBehaviors.get(behaviorStr);
		if (b != null) {
			b.processTile(xpos, ypos);
		}
		else {
			throw new Error("Unknown behavior: "+behaviorStr);
		}
	}

	// =========================================================================
	// Criação e consulta de sprites de transporte
	// =========================================================================

	/**
	 * Tenta gerar um navio ({@link ShipSprite}) entrando por uma das 4 bordas do mapa
	 * escolhida aleatoriamente, desde que exista um tile de canal navegável ({@code CHANNEL}) nessa borda.
	 */
	void generateShip()
	{
		int edge = PRNG.nextInt(4);

		if (edge == 0) {
			for (int x = 4; x < getWidth() - 2; x++) {
				if (getTile(x,0) == CHANNEL) {
					makeShipAt(x, 0, ShipSprite.NORTH_EDGE);
					return;
				}
			}
		}
		else if (edge == 1) {
			for (int y = 1; y < getHeight() - 2; y++) {
				if (getTile(0,y) == CHANNEL) {
					makeShipAt(0, y, ShipSprite.EAST_EDGE);
					return;
				}
			}
		}
		else if (edge == 2) {
			for (int x = 4; x < getWidth() - 2; x++) {
				if (getTile(x, getHeight()-1) == CHANNEL) {
					makeShipAt(x, getHeight()-1, ShipSprite.SOUTH_EDGE);
					return;
				}
			}
		}
		else {
			for (int y = 1; y < getHeight() - 2; y++) {
				if (getTile(getWidth()-1, y) == CHANNEL) {
					makeShipAt(getWidth()-1, y, ShipSprite.EAST_EDGE);
					return;
				}
			}
		}
	}

	/** Retorna o primeiro sprite ativo do tipo {@code kind}, ou {@code null} se não houver nenhum. */
	Sprite getSprite(SpriteKind kind)
	{
		for (Sprite s : sprites) {
			if (s.kind == kind)
				return s;
		}
		return null;
	}

	/** Indica se já existe ao menos um sprite ativo do tipo {@code kind} no mapa. */
	boolean hasSprite(SpriteKind kind)
	{
		return getSprite(kind) != null;
	}

	/** Instância um sprite de navio na coordenada e borda especificadas (exige que não haja outro navio ativo). */
	void makeShipAt(int xpos, int ypos, int edge)
	{
		assert !hasSprite(SpriteKind.SHI);

		sprites.add(new ShipSprite(this, xpos, ypos, edge));
	}

	/** Gera um helicóptero de trânsito em {@code (xpos, ypos)} caso ainda não exista um ativo. */
	void generateCopter(int xpos, int ypos)
	{
		if (!hasSprite(SpriteKind.COP)) {
			sprites.add(new HelicopterSprite(this, xpos, ypos));
		}
	}

	/** Gera um avião em {@code (xpos, ypos)} (tipicamente a partir de um aeroporto) se não houver outro ativo. */
	void generatePlane(int xpos, int ypos)
	{
		if (!hasSprite(SpriteKind.AIR)) {
			sprites.add(new AirplaneSprite(this, xpos, ypos));
		}
	}

	/** Gera um trem sobre os trilhos em {@code (xpos, ypos)} se a cidade tiver população > 20 e nenhum trem ativo. */
	void generateTrain(int xpos, int ypos)
	{
		if (totalPop > 20 &&
			!hasSprite(SpriteKind.TRA) &&
			PRNG.nextInt(26) == 0)
		{
			sprites.add(new TrainSprite(this, xpos, ypos));
		}
	}

	/** Pilha de coordenadas das usinas e bifurcações condutoras utilizada pelo algoritmo {@link #powerScan()}. */
	Stack<CityLocation> powerPlants = new Stack<CityLocation>();

	/**
	 * Conta quantas casas individuais ({@code LHTHR..HHTHR}) existem na vizinhança 3x3
	 * ao redor do centro de uma zona residencial de baixa densidade ({@code RESCLR}).
	 */
	int doFreePop(int xpos, int ypos)
	{
		int count = 0;

		for (int x = xpos - 1; x <= xpos + 1; x++)
		{
			for (int y = ypos - 1; y <= ypos + 1; y++)
			{
				if (testBounds(x,y))
				{
					char loc = getTile(x, y);
					if (loc >= LHTHR && loc <= HHTHR)
						count++;
				}
			}
		}

		return count;
	}

	/**
	 * Registra o censo mensal na faixa de curto prazo (índices {@code 0..119}, equivalente a 10 anos)
	 * do objeto {@link #history}.
	 * <p>
	 * Desloca os 119 registros anteriores uma posição à direita, grava os novos valores na posição 0
	 * (incluindo médias móveis suavizadas {@code crimeRamp} e {@code polluteRamp}, além do fluxo
	 * de caixa escalado em 0..255 centrado em 128) e atualiza os indicadores de necessidade de
	 * hospitais ({@code needHospital}) e igrejas ({@code needChurch}).
	 * </p>
	 */
	void takeCensus()
	{
		int resMax = 0;
		int comMax = 0;
		int indMax = 0;

		// Desloca o histórico de 10 anos (120 meses) para abrir espaço na posição 0
		for (int i = 118; i >= 0; i--)
		{
			if (history.res[i] > resMax)
				resMax = history.res[i];
			if (history.com[i] > comMax)
				comMax = history.res[i];
			if (history.ind[i] > indMax)
				indMax = history.ind[i];

			history.res[i + 1] = history.res[i];
			history.com[i + 1] = history.com[i];
			history.ind[i + 1] = history.ind[i];
			history.crime[i + 1] = history.crime[i];
			history.pollution[i + 1] = history.pollution[i];
			history.money[i + 1] = history.money[i];
		}

		history.resMax = resMax;
		history.comMax = comMax;
		history.indMax = indMax;

		// Grava os valores mais recentes do mês no índice 0
		history.res[0] = resPop / 8;
		history.com[0] = comPop;
		history.ind[0] = indPop;

		// Filtro exponencial simples (1/4 de convergência por mês) para suavizar curvas do gráfico
		crimeRamp += (crimeAverage - crimeRamp) / 4;
		history.crime[0] = Math.min(255, crimeRamp);

		polluteRamp += (pollutionAverage - polluteRamp) / 4;
		history.pollution[0] = Math.min(255, polluteRamp);

		// Converte o fluxo de caixa anual para a escala do gráfico (128 = equilíbrio zero)
		int moneyScaled = cashFlow / 20 + 128;
		if (moneyScaled < 0)
			moneyScaled = 0;
		if (moneyScaled > 255)
			moneyScaled = 255;
		history.money[0] = moneyScaled;

		history.cityTime = cityTime;

		// Avalia se há déficit (1), equilíbrio (0) ou excesso (-1) de hospitais e igrejas
		if (hospitalCount < resPop / 256)
		{
			needHospital = 1;
		}
		else if (hospitalCount > resPop / 256)
		{
			needHospital = -1;
		}
		else
		{
			needHospital = 0;
		}

		if (churchCount < resPop / 256)
		{
			needChurch = 1;
		}
		else if (churchCount > resPop / 256)
		{
			needChurch = -1;
		}
		else
		{
			needChurch = 0;
		}
	}

	/**
	 * Atualiza a faixa de longo prazo (índices {@code 120..239}, equivalente a 120 anos)
	 * dos gráficos históricos em {@link #history}, executada uma vez por ano no jogo.
	 */
	void takeCensus2()
	{
		// Desloca os registros anuais na segunda metade dos vetores de histórico (120..239)
		int resMax = 0;
		int comMax = 0;
		int indMax = 0;

		for (int i = 238; i >= 120; i--)
		{
			if (history.res[i] > resMax)
				resMax = history.res[i];
			if (history.com[i] > comMax)
				comMax = history.res[i];
			if (history.ind[i] > indMax)
				indMax = history.ind[i];

			history.res[i + 1] = history.res[i];
			history.com[i + 1] = history.com[i];
			history.ind[i + 1] = history.ind[i];
			history.crime[i + 1] = history.crime[i];
			history.pollution[i + 1] = history.pollution[i];
			history.money[i + 1] = history.money[i];
		}

		history.res[120] = resPop / 8;
		history.com[120] = comPop;
		history.ind[120] = indPop;
		history.crime[120] = history.crime[0];
		history.pollution[120] = history.pollution[0];
		history.money[120] = history.money[0];
	}

	/** Multiplicadores do custo de manutenção de estradas e ferrovias por nível de dificuldade (Fácil, Médio, Difícil). */
	static final double [] RLevels = { 0.7, 0.9, 1.2 };

	/** Multiplicadores da arrecadação de impostos por nível de dificuldade (Fácil, Médio, Difícil). */
	static final double [] FLevels = { 1.4, 1.2, 0.8 };

	/**
	 * Contabiliza a parcela semanal de impostos e despesas operacionais durante o ano fiscal.
	 * <p>
	 * Captura os totais atuais do censo ({@code last*}), calcula os números orçamentários via
	 * {@link #generateBudget()}, acumula os valores nas contas de reserva ({@code taxFund} e
	 * {@code *FundEscrow}) e atualiza a eficiência efetiva imediata de estradas ({@code roadEffect},
	 * 0..32), polícia ({@code policeEffect}, 0..1000) e bombeiros ({@code fireEffect}, 0..1000).
	 * </p>
	 */
	void collectTaxPartial()
	{
		lastRoadTotal = roadTotal;
		lastRailTotal = railTotal;
		lastTotalPop = totalPop;
		lastFireStationCount = fireStationCount;
		lastPoliceCount = policeCount;

		BudgetNumbers b = generateBudget();

		budget.taxFund += b.taxIncome;
		budget.roadFundEscrow -= b.roadFunded;
		budget.fireFundEscrow -= b.fireFunded;
		budget.policeFundEscrow -= b.policeFunded;

		taxEffect = b.taxRate;
		roadEffect = b.roadRequest != 0 ?
			(int)Math.floor(32.0 * (double)b.roadFunded / (double)b.roadRequest) :
			32;
		policeEffect = b.policeRequest != 0 ?
			(int)Math.floor(1000.0 * (double)b.policeFunded / (double)b.policeRequest) :
			1000;
		fireEffect = b.fireRequest != 0 ?
			(int)Math.floor(1000.0 * (double)b.fireFunded / (double)b.fireRequest) :
			1000;
	}

	/**
	 * Registro anual do balanço financeiro da cidade, mantido em {@link #financialHistory}
	 * para exibição na tela de orçamento/histórico financeiro.
	 */
	public static class FinancialHistory
	{
		/** Carimbo de tempo ({@code cityTime}) no fechamento do ano fiscal. */
		public int cityTime;
		/** Saldo total em caixa da prefeitura após aplicar o resultado anual. */
		public int totalFunds;
		/** Receita tributária média consolidada no ano. */
		public int taxIncome;
		/** Total de despesas operacionais (estradas, bombeiros e polícia) no ano. */
		public int operatingExpenses;
	}
	/** Histórico dos fechamentos financeiros anuais (o índice 0 guarda o ano mais recente). */
	public ArrayList<FinancialHistory> financialHistory = new ArrayList<FinancialHistory>();

	/**
	 * Executa o fechamento do ano fiscal (a cada {@code TAXFREQ = 48} semanas).
	 * Divide os acumuladores parciais por {@code TAXFREQ} para obter a média anual de receita
	 * e despesas, aplica o {@code cashFlow} resultante ao saldo da prefeitura, registra um
	 * novo {@link FinancialHistory} e zera as reservas temporárias para o próximo ano.
	 */
	void collectTax()
	{
		int revenue = budget.taxFund / TAXFREQ;
		int expenses = -(budget.roadFundEscrow + budget.fireFundEscrow + budget.policeFundEscrow) / TAXFREQ;

		FinancialHistory hist = new FinancialHistory();
		hist.cityTime = cityTime;
		hist.taxIncome = revenue;
		hist.operatingExpenses = expenses;

		cashFlow = revenue - expenses;
		spend(-cashFlow);

		hist.totalFunds = budget.totalFunds;
		financialHistory.add(0,hist);

		budget.taxFund = 0;
		budget.roadFundEscrow = 0;
		budget.fireFundEscrow = 0;
		budget.policeFundEscrow = 0;
	}

	/** Custo anual padrão de manutenção de cada delegacia de polícia. */
	static final int POLICE_STATION_MAINTENANCE = 100;

	/** Custo anual padrão de manutenção de cada corpo de bombeiros. */
	static final int FIRE_STATION_MAINTENANCE = 100;

	/**
	 * Calcula a previsão do orçamento atual da cidade (receita de impostos, custos solicitados,
	 * valores efetivamente financiados e saldo projetado).
	 * <p>
	 * Caso o dinheiro disponível ({@code totalFunds + taxIncome}) não seja suficiente para cobrir
	 * todas as despesas desejadas, o financiamento e priorizado rigidamente na seguinte ordem:
	 * <b>1. Estradas/Ferrovias -> 2. Bombeiros -> 3. Polícia</b>, cortando proporcionalmente
	 * (ou zerando) os departamentos de menor prioridade para impedir saldo negativo.
	 * </p>
	 *
	 * @return objeto {@link BudgetNumbers} preenchido com os valores calculados
	 */
	public BudgetNumbers generateBudget()
	{
		BudgetNumbers b = new BudgetNumbers();
		b.taxRate = Math.max(0, cityTax);
		b.roadPercent = Math.max(0.0, roadPercent);
		b.firePercent = Math.max(0.0, firePercent);
		b.policePercent = Math.max(0.0, policePercent);

		b.previousBalance = budget.totalFunds;
		b.taxIncome = (int)Math.round(lastTotalPop * landValueAverage / 120 * b.taxRate * FLevels[gameLevel]);
		assert b.taxIncome >= 0;

		b.roadRequest = (int)Math.round((lastRoadTotal + lastRailTotal * 2) * RLevels[gameLevel]);
		b.fireRequest = FIRE_STATION_MAINTENANCE * lastFireStationCount;
		b.policeRequest = POLICE_STATION_MAINTENANCE * lastPoliceCount;

		b.roadFunded = (int)Math.round(b.roadRequest * b.roadPercent);
		b.fireFunded = (int)Math.round(b.fireRequest * b.firePercent);
		b.policeFunded = (int)Math.round(b.policeRequest * b.policePercent);

		// Total disponível em caixa para pagar os serviços (saldo atual + arrecadação prevista)
		int yumDuckets = budget.totalFunds + b.taxIncome;
		assert yumDuckets >= 0;

		// Alocação por prioridade: estradas primeiro, depois bombeiros e por último polícia
		if (yumDuckets >= b.roadFunded)
		{
			yumDuckets -= b.roadFunded;
			if (yumDuckets >= b.fireFunded)
			{
				yumDuckets -= b.fireFunded;
				if (yumDuckets >= b.policeFunded)
				{
					yumDuckets -= b.policeFunded;
				}
				else
				{
					assert b.policeRequest != 0;

					b.policeFunded = yumDuckets;
					b.policePercent = (double)b.policeFunded / (double)b.policeRequest;
					yumDuckets = 0;
				}
			}
			else
			{
				assert b.fireRequest != 0;

				b.fireFunded = yumDuckets;
				b.firePercent = (double)b.fireFunded / (double)b.fireRequest;
				b.policeFunded = 0;
				b.policePercent = 0.0;
				yumDuckets = 0;
			}
		}
		else
		{
			assert b.roadRequest != 0;

			b.roadFunded = yumDuckets;
			b.roadPercent = (double)b.roadFunded / (double)b.roadRequest;
			b.fireFunded = 0;
			b.firePercent = 0.0;
			b.policeFunded = 0;
			b.policePercent = 0.0;
		}

		b.operatingExpenses = b.roadFunded + b.fireFunded + b.policeFunded;
		b.newBalance = b.previousBalance + b.taxIncome - b.operatingExpenses;

		return b;
	}

	/** Retorna a densidade populacional na coordenada 1x1 {@code (xpos, ypos)} (convertida para 2x2). */
	int getPopulationDensity(int xpos, int ypos)
	{
		return popDensity[ypos/2][xpos/2];
	}

	/**
	 * Executa o desastre de fusão nuclear na usina centrada em {@code (xpos, ypos)}.
	 * <p>
	 * Cria 4 explosões nos cantos do terreno 4x4 da usina, incendeia toda a área da usina,
	 * espalha até 200 pontos de radiação ({@code RADTILE}) em uma região de 41x31 tiles ao redor
	 * (poupando centros de zonas) e envia um alerta prioritário ao jogador.
	 * </p>
	 */
	void doMeltdown(int xpos, int ypos)
	{
		meltdownLocation = new CityLocation(xpos, ypos);

		makeExplosion(xpos - 1, ypos - 1);
		makeExplosion(xpos - 1, ypos + 2);
		makeExplosion(xpos + 2, ypos - 1);
		makeExplosion(xpos + 2, ypos + 2);

		for (int x = xpos - 1; x < xpos + 3; x++) {
			for (int y = ypos - 1; y < ypos + 3; y++) {
				setTile(x, y, (char)(FIRE + PRNG.nextInt(4)));
			}
		}

		// Espalha contaminação radioativa aleatória em volta da usina
		for (int z = 0; z < 200; z++) {
			int x = xpos - 20 + PRNG.nextInt(41);
			int y = ypos - 15 + PRNG.nextInt(31);
			if (!testBounds(x,y))
				continue;

			int t = map[y][x];
			if (isZoneCenter(t)) {
				continue;
			}
			if (isCombustible(t) || t == DIRT) {
				setTile(x, y, RADTILE);
			}
		}

		clearMes();
		sendMessageAt(MicropolisMessage.MELTDOWN_REPORT, xpos, ypos);
	}

	/** Inverso da probabilidade de ocorrência espontânea de fusão nuclear por nível de dificuldade. */
	static final int [] MltdwnTab = { 30000, 20000, 10000 };

	// =========================================================================
	// Persistência no formato binário clássico .cty (SimCity / Micropolis)
	// =========================================================================
	// Layout do arquivo .cty padrão (27.120 bytes em big-endian):
	//   - [128 bytes opcionais]: cabeçalho legado em certas edições (ignorado se tamanho > 27120)
	//   - 6 x 240 shorts (2.880 bytes): vetores históricos (res, com, ind, crime, pollution, money)
	//   - 120 shorts (240 bytes): bloco misc (populações, válvulas, tempo, fundos, opções, orçamento)
	//   - 120 x 100 shorts (24.000 bytes): matriz de tiles gravada coluna-por-coluna (x externo, y interno)

	/** Lê um vetor de histórico com 240 inteiros de 16 bits (big-endian) do fluxo {@code .cty}. */
	void loadHistoryArray(int [] array, DataInputStream dis)
		throws IOException
	{
		for (int i = 0; i < 240; i++)
		{
			array[i] = dis.readShort();
		}
	}

	/** Grava um vetor de histórico com 240 inteiros de 16 bits (big-endian) no fluxo {@code .cty}. */
	void writeHistoryArray(int [] array, DataOutputStream out)
		throws IOException
	{
		for (int i = 0; i < 240; i++)
		{
			out.writeShort(array[i]);
		}
	}

	/**
	 * Lê o bloco {@code misc} (120 palavras de 16 bits = 240 bytes) do formato {@code .cty}.
	 * <p>
	 * Inclui populações, válvulas RCI, {@code cityTime} (32 bits), médias históricas,
	 * nível de dificuldade, avaliação, fundos totais (32 bits), opções booleanas, alíquota
	 * de imposto, velocidade e percentuais de financiamento armazenados em ponto fixo 16.16
	 * (divididos por {@code 65536.0} para converter em {@code double}). Ao final, sanitiza
	 * valores fora da faixa válida.
	 * </p>
	 */
	void loadMisc(DataInputStream dis)
		throws IOException
	{
		dis.readShort(); // [0] reservado/ignorado
		dis.readShort(); // [1] externalMarket (ignorado)
		resPop = dis.readShort();  // [2..4] populações RCI
		comPop = dis.readShort();
		indPop = dis.readShort();
		resValve = dis.readShort(); // [5..7] válvulas de demanda RCI
		comValve = dis.readShort();
		indValve = dis.readShort();
		cityTime = dis.readInt();   // [8..9] relógio da cidade (int de 32 bits ocupa 2 shorts)
		crimeRamp = dis.readShort(); // [10..11] rampas suavizadas de crime e poluição
		polluteRamp = dis.readShort();
		landValueAverage = dis.readShort(); // [12..13] médias de valor do terreno e crime
		crimeAverage = dis.readShort();
		pollutionAverage = dis.readShort(); // [14..15] média de poluição e dificuldade
		gameLevel = dis.readShort();
		evaluation.cityClass = dis.readShort();  // [16..17] classe e pontuação da cidade
		evaluation.cityScore = dis.readShort();

		// [18..49] preenchimento/campos legados não utilizados
		for (int i = 18; i < 50; i++)
		{
			dis.readShort();
		}

		budget.totalFunds = dis.readInt();   // [50..51] saldo total (int de 32 bits)
		autoBulldoze = dis.readShort() != 0;    // [52] demolição automática
		autoBudget = dis.readShort() != 0;      // [53] orçamento automático
		autoGo = dis.readShort() != 0;          // [54] centralização automática
		dis.readShort();  // [55] userSoundOn (configuração de som não persistida nesta versão)
		cityTax = dis.readShort();              // [56] alíquota de imposto
		taxEffect = cityTax;
		int simSpeedAsInt = dis.readShort();    // [57] velocidade da simulação
		if (simSpeedAsInt >= 0 && simSpeedAsInt <= 4)
			simSpeed = Speed.values()[simSpeedAsInt];
		else
			simSpeed = Speed.NORMAL;

		// [58..63] percentuais de financiamento em ponto fixo 16.16 (1.0 == 65536)
		long n = dis.readInt();	               // [58..59] percentual da polícia
		policePercent = (double)n / 65536.0;
		n = dis.readInt();                     // [60..61] percentual dos bombeiros
		firePercent = (double)n / 65536.0;
		n = dis.readInt();                     // [62..63] percentual das estradas
		roadPercent = (double)n / 65536.0;

		// [64..119] preenchimento restante do bloco misc
		for (int i = 64; i < 120; i++)
		{
			dis.readShort();
		}

		// Sanitização defensiva para lidar com arquivos antigos ou corrompidos
		if (cityTime < 0) { cityTime = 0; }
		if (cityTax < 0 || cityTax > 20) { cityTax = 7; }
		if (gameLevel < 0 || gameLevel > 2) { gameLevel = 0; }
		if (evaluation.cityClass < 0 || evaluation.cityClass > 5) { evaluation.cityClass = 0; }
		if (evaluation.cityScore < 1 || evaluation.cityScore > 999) { evaluation.cityScore = 500; }

		resCap = false;
		comCap = false;
		indCap = false;
	}

	/**
	 * Serializa o bloco {@code misc} (120 palavras de 16 bits = 240 bytes) no formato {@code .cty},
	 * espelhando exatamente o layout binário esperado por {@link #loadMisc(DataInputStream)} e pelas
	 * versões clássicas do SimCity/Micropolis.
	 */
	void writeMisc(DataOutputStream out)
		throws IOException
	{
		out.writeShort(0);
		out.writeShort(0);
		out.writeShort(resPop);
		out.writeShort(comPop);
		out.writeShort(indPop);
		out.writeShort(resValve);
		out.writeShort(comValve);
		out.writeShort(indValve);
		// Palavra 8
		out.writeInt(cityTime);
		out.writeShort(crimeRamp);
		out.writeShort(polluteRamp);
		// Palavra 12
		out.writeShort(landValueAverage);
		out.writeShort(crimeAverage);
		out.writeShort(pollutionAverage);
		out.writeShort(gameLevel);
		// Palavra 16
		out.writeShort(evaluation.cityClass);
		out.writeShort(evaluation.cityScore);
		// Palavras 18..49 (espaço reservado preenchido com zeros)
		for (int i = 18; i < 50; i++) {
			out.writeShort(0);
		}
		// Palavra 50
		out.writeInt(budget.totalFunds);
		out.writeShort(autoBulldoze ? 1 : 0);
		out.writeShort(autoBudget ? 1 : 0);
		// Palavra 54
		out.writeShort(autoGo ? 1 : 0);
		out.writeShort(1); // userSoundOn (gravado sempre ligado por compatibilidade)
		out.writeShort(cityTax);
		out.writeShort(simSpeed.ordinal());

		// Palavras 58..63: converte percentuais double para ponto fixo 16.16 (* 65536)
		out.writeInt((int)(policePercent * 65536));
		out.writeInt((int)(firePercent * 65536));
		out.writeInt((int)(roadPercent * 65536));

		// Palavras 64..119 (espaço reservado final)
		for (int i = 64; i < 120; i++) {
			out.writeShort(0);
		}
	}

	/**
	 * Lê a matriz de tiles 120x100 do arquivo {@code .cty} em ordem coluna-primeiro ({@code x} externo, {@code y} interno).
	 * <p>
	 * Na importação, os bits de flags redundantes do formato clássico ({@code ZONEBIT=1024},
	 * {@code ANIMBIT=2048}, {@code BULLBIT=4096}, {@code BURNBIT=8192} e {@code CONDBIT=16384})
	 * são limpos com máscara bit a bit, pois no MicropolisJ essas propriedades são consultadas
	 * dinamicamente em {@link Tiles}. Apenas o número do tile e o bit {@code PWRBIT} (32768) permanecem.
	 * </p>
	 */
	void loadMap(DataInputStream dis)
		throws IOException
	{
		for (int x = 0; x < DEFAULT_WIDTH; x++)
		{
			for (int y = 0; y < DEFAULT_HEIGHT; y++)
			{
				int z = dis.readShort();
				// Limpa ZONEBIT, ANIMBIT, BULLBIT, BURNBIT e CONDBIT ao importar
				z &= ~(1024 | 2048 | 4096 | 8192 | 16384);
				map[y][x] = (char) z;
			}
		}
	}

	/**
	 * Grava a matriz de tiles 120x100 no formato {@code .cty} em ordem coluna-primeiro.
	 * <p>
	 * Para manter retrocompatibilidade total com o SimCity clássico, sintetiza novamente os
	 * bits de flags superiores ({@code CONDBIT}, {@code BURNBIT}, {@code BULLBIT}, {@code ANIMBIT}
	 * e {@code ZONEBIT}) usando operações bit a bit {@code |=} antes de gravar cada {@code short}.
	 * </p>
	 */
	void writeMap(DataOutputStream out)
		throws IOException
	{
		for (int x = 0; x < DEFAULT_WIDTH; x++)
		{
			for (int y = 0; y < DEFAULT_HEIGHT; y++)
			{
				int z = map[y][x];
				if (isConductive(z & LOMASK)) {
					z |= 16384;  // Sintetiza CONDBIT na exportação
				}
				if (isCombustible(z & LOMASK)) {
					z |= 8192;   // Sintetiza BURNBIT na exportação
				}
				if (isTileDozeable(x, y)) {
					z |= 4096;   // Sintetiza BULLBIT na exportação
				}
				if (isAnimated(z & LOMASK)) {
					z |= 2048;   // Sintetiza ANIMBIT na exportação
				}
				if (isZoneCenter(z & LOMASK)) {
					z |= 1024;   // Sintetiza ZONEBIT na exportação
				}
				out.writeShort(z);
			}
		}
	}

	/**
	 * Carrega uma cidade salva em disco no formato binário {@code .cty}.
	 * Detecta e descarta automaticamente o cabeçalho extra de 128 bytes presente em algumas
	 * edições clássicas do SimCity (arquivos maiores que 27.120 bytes).
	 *
	 * @param filename arquivo {@code .cty} a ser carregado
	 * @throws IOException em caso de erro de leitura
	 */
	public void load(File filename)
		throws IOException
	{
		FileInputStream fis = new FileInputStream(filename);
		if (fis.getChannel().size() > 27120) {
			// Algumas edições do SimCity clássico iniciam o arquivo com um cabeçalho
			// de 128 bytes mantendo o restante idêntico; lemos e descartamos esses 128 bytes.
			byte [] bbHeader = new byte[128];
			fis.read(bbHeader);
		}
		load(fis);
	}

	/**
	 * Varre o mapa recém-carregado para localizar todas as usinas a carvão e nucleares,
	 * popula a pilha {@code powerPlants} e executa {@link #powerScan()} imediatamente
	 * para reconstruir {@code powerMap}.
	 */
	void checkPowerMap()
	{
		coalCount = 0;
		nuclearCount = 0;

		powerPlants.clear();
		for (int y = 0; y < map.length; y++) {
			for (int x = 0; x < map[y].length; x++) {
				int tile = getTile(x,y);
				if (tile == NUCLEAR) {
					nuclearCount++;
					powerPlants.add(new CityLocation(x,y));
				}
				else if (tile == POWERPLANT) {
					coalCount++;
					powerPlants.add(new CityLocation(x,y));
				}
			}
		}

		powerScan();
		newPower = true;
	}

	/**
	 * Carrega o estado completo de uma cidade a partir de um {@link InputStream} no formato {@code .cty},
	 * reconstrói a grade de energia e notifica todos os observadores de mapa, demanda e finanças.
	 *
	 * @param inStream fluxo de entrada contendo os 27.120 bytes de dados da cidade
	 * @throws IOException em caso de erro de leitura
	 */
	public void load(InputStream inStream)
		throws IOException
	{
		DataInputStream dis = new DataInputStream(inStream);
		loadHistoryArray(history.res, dis);
		loadHistoryArray(history.com, dis);
		loadHistoryArray(history.ind, dis);
		loadHistoryArray(history.crime, dis);
		loadHistoryArray(history.pollution, dis);
		loadHistoryArray(history.money, dis);
		loadMisc(dis);
		loadMap(dis);
		dis.close();

		checkPowerMap();

		fireWholeMapChanged();
		fireDemandChanged();
		fireFundsChanged();
	}

	/**
	 * Salva a cidade atual em um arquivo {@code .cty}.
	 *
	 * @param filename arquivo de destino
	 * @throws IOException em caso de erro de gravação
	 */
	public void save(File filename)
		throws IOException
	{
		save(new FileOutputStream(filename));
	}

	/**
	 * Grava o estado completo da cidade em um {@link OutputStream} seguindo o formato binário {@code .cty}
	 * (6 vetores de histórico, bloco {@code misc} e matriz de tiles).
	 *
	 * @param outStream fluxo de saída de destino
	 * @throws IOException em caso de erro de gravação
	 */
	public void save(OutputStream outStream)
		throws IOException
	{
		DataOutputStream out = new DataOutputStream(outStream);
		writeHistoryArray(history.res, out);
		writeHistoryArray(history.com, out);
		writeHistoryArray(history.ind, out);
		writeHistoryArray(history.crime, out);
		writeHistoryArray(history.pollution, out);
		writeHistoryArray(history.money, out);
		writeMisc(out);
		writeMap(out);
		out.close();
	}

	// =========================================================================
	// Configurações interativas, loop principal animate() e sprites
	// =========================================================================

	/** Alterna o modo de orçamento automático ({@code autoBudget}) e notifica os observadores. */
	public void toggleAutoBudget()
	{
		autoBudget = !autoBudget;
		fireOptionsChanged();
	}

	/** Alterna o modo de demolição automática ({@code autoBulldoze}) e notifica os observadores. */
	public void toggleAutoBulldoze()
	{
		autoBulldoze = !autoBulldoze;
		fireOptionsChanged();
	}

	/** Alterna a ativação/desativação de desastres aleatórios ({@code noDisasters}) e notifica os observadores. */
	public void toggleDisasters()
	{
		noDisasters = !noDisasters;
		fireOptionsChanged();
	}

	/** Define uma nova velocidade de simulação ({@code simSpeed}) e notifica os observadores. */
	public void setSpeed(Speed newSpeed)
	{
		simSpeed = newSpeed;
		fireOptionsChanged();
	}

	/**
	 * Ponto de entrada periódico chamado pelo front-end para avançar animações e simulação.
	 * <p>
	 * Incrementa {@code acycle} (módulo 960): em quadros pares chama {@link #step()} (avançando
	 * 1 das 16 fases da simulação), e em todos os quadros movimenta os sprites ({@link #moveObjects()})
	 * e avança a animação cíclica dos tiles ({@link #animateTiles()}).
	 * </p>
	 */
	public void animate()
	{
		this.acycle = (this.acycle+1) % 960;
		if (this.acycle % 2 == 0) {
			step();
		}
		moveObjects();
		animateTiles();
	}

	/** Retorna uma cópia em array de todos os sprites atualmente ativos no mapa. */
	public Sprite [] allSprites()
	{
		return sprites.toArray(new Sprite[0]);
	}

	/**
	 * Atualiza a lógica e a posição de cada sprite ativo no mapa.
	 * Sprites cujo quadro ({@code frame}) chegou a 0 são considerados encerrados e removidos da lista.
	 */
	void moveObjects()
	{
		for (Sprite sprite : allSprites())
		{
			sprite.move();

			if (sprite.frame == 0) {
				sprites.remove(sprite);
			}
		}
	}

	/**
	 * Percorre todo o mapa avançando em um quadro os tiles que possuem cadeia de animação
	 * ({@code spec.animNext != null}, como fogo, fumaça de fábricas, radar, tráfego e estádios),
	 * preservando os bits de flags superiores ({@code tilevalue & ALLBITS}).
	 */
	void animateTiles()
	{
		for (int y = 0; y < map.length; y++)
		{
			for (int x = 0; x < map[y].length; x++)
			{
				char tilevalue = map[y][x];
				TileSpec spec = Tiles.get(tilevalue & LOMASK);
				if (spec != null && spec.animNext != null) {
					int flags = tilevalue & ALLBITS;
					setTile(x, y, (char)
						(spec.animNext.tileNumber | flags)
						);
				}
			}
		}
	}

	/** Retorna a última população total calculada da cidade (em número real de habitantes). */
	public int getCityPopulation()
	{
		return lastCityPop;
	}

	/** Emite uma notificação sonora na coordenada {@code (x, y)} para os observadores. */
	void makeSound(int x, int y, Sound sound)
	{
		fireCitySound(sound, new CityLocation(x,y));
	}

	// =========================================================================
	// Métodos de disparo de desastres (aleatórios ou acionados pelo usuário)
	// =========================================================================

	/**
	 * Dispara um terremoto na cidade: toca som de explosão, notifica os {@link EarthquakeListener}s
	 * para efeito de tremor na interface, sorteia entre 300 e 1000 pontos do mapa e transforma
	 * tiles vulneráveis em escombros (75%) ou fogo (25%).
	 */
	public void makeEarthquake()
	{
		makeSound(centerMassX, centerMassY, Sound.EXPLOSION_LOW);
		fireEarthquakeStarted();

		sendMessageAt(MicropolisMessage.EARTHQUAKE_REPORT, centerMassX, centerMassY);
		int time = PRNG.nextInt(701) + 300;
		for (int z = 0; z < time; z++) {
			int x = PRNG.nextInt(getWidth());
			int y = PRNG.nextInt(getHeight());
			assert testBounds(x, y);

			if (isVulnerable(getTile(x, y))) {
				if (PRNG.nextInt(4) != 0) {
					setTile(x, y, (char)(RUBBLE + PRNG.nextInt(4)));
				} else {
					setTile(x, y, (char)(FIRE + PRNG.nextInt(8)));
				}
			}
		}
	}

	/**
	 * Tenta iniciar um incêndio espontâneo (chamado por {@link #doDisasters()}) em uma única
	 * coordenada aleatória, caso o tile seja incendiável ({@code isArsonable}).
	 */
	void setFire()
	{
		int x = PRNG.nextInt(getWidth());
		int y = PRNG.nextInt(getHeight());
		int t = getTile(x, y);

		if (isArsonable(t)) {
			setTile(x, y, (char)(FIRE + PRNG.nextInt(8)));
			crashLocation = new CityLocation(x, y);
			sendMessageAt(MicropolisMessage.FIRE_REPORT, x, y);
		}
	}

	/**
	 * Inicia um incêndio (tipicamente acionado pelo menu de desastres), realizando até 40 tentativas
	 * para encontrar um tile combustível dentro de uma área edificada que não seja centro de zona.
	 */
	public void makeFire()
	{
		// Até 40 tentativas para encontrar um local adequado para iniciar o incêndio
		for (int t = 0; t < 40; t++)
		{
			int x = PRNG.nextInt(getWidth());
			int y = PRNG.nextInt(getHeight());
			int tile = getTile(x, y);
			if (!isZoneCenter(tile) && isCombustible(tile))
			{
				if (tile > 21 && tile < LASTZONE) {
					setTile(x, y, (char)(FIRE + PRNG.nextInt(8)));
					sendMessageAt(MicropolisMessage.FIRE_REPORT, x, y);
					return;
				}
			}
		}
	}

	/**
	 * Força uma fusão nuclear selecionando aleatoriamente uma das usinas nucleares existentes no mapa.
	 *
	 * @return {@code true} se ao menos uma usina nuclear foi encontrada e o desastre foi iniciado;
	 *         {@code false} caso contrário
	 */
	public boolean makeMeltdown()
	{
		ArrayList<CityLocation> candidates = new ArrayList<CityLocation>();
		for (int y = 0; y < map.length; y++) {
			for (int x = 0; x < map[y].length; x++) {
				if (getTile(x, y) == NUCLEAR) {
					candidates.add(new CityLocation(x,y));
				}
			}
		}

		if (candidates.isEmpty()) {
			// Informa ao chamador que não existe nenhuma usina nuclear na cidade
			return false;
		}

		int i = PRNG.nextInt(candidates.size());
		CityLocation p = candidates.get(i);
		doMeltdown(p.x, p.y);
		return true;
	}

	/**
	 * Invoca o monstro ({@link MonsterSprite}) na cidade.
	 * <p>
	 * Se já existir um monstro ativo, renova sua duração e o redireciona para o ponto de maior
	 * poluição. Caso contrário, realiza até 300 tentativas para fazê-lo emergir de um tile de rio
	 * ({@code RIVER}), recorrendo ao centro do mapa se nenhum rio for encontrado.
	 * </p>
	 */
	public void makeMonster()
	{
		MonsterSprite monster = (MonsterSprite) getSprite(SpriteKind.GOD);
		if (monster != null) {
			// Já há um monstro na cidade: prolonga sua permanência e redefine o alvo
			monster.soundCount = 1;
			monster.count = 1000;
			monster.flag = false;
			monster.destX = pollutionMaxLocationX;
			monster.destY = pollutionMaxLocationY;
			return;
		}

		// Tenta localizar um ponto de rio afastado das bordas para o monstro surgir

		for (int i = 0; i < 300; i++) {
			int x = PRNG.nextInt(getWidth() - 19) + 10;
			int y = PRNG.nextInt(getHeight() - 9) + 5;
			int t = getTile(x, y);
			if (t == RIVER) {
				makeMonsterAt(x, y);
				return;
			}
		}

		// Se nenhum ponto de rio adequado for encontrado, surge no centro do mapa
		makeMonsterAt(getWidth()/2, getHeight()/2);
	}

	/** Instância o sprite do monstro em {@code (xpos, ypos)} e envia o alerta ao jogador. */
	void makeMonsterAt(int xpos, int ypos)
	{
		assert !hasSprite(SpriteKind.GOD);
		sprites.add(new MonsterSprite(this, xpos, ypos));
		sendMessageAt(MicropolisMessage.MONSTER_REPORT, xpos, ypos);
	}

	/**
	 * Invoca um tornado ({@link TornadoSprite}) em uma posição aleatória afastada das bordas.
	 * Se já houver um tornado ativo, apenas estende sua duração para 200 passos.
	 */
	public void makeTornado()
	{
		TornadoSprite tornado = (TornadoSprite) getSprite(SpriteKind.TOR);
		if (tornado != null) {
			// Já existe um tornado ativo: apenas prolonga sua duração
			tornado.count = 200;
			return;
		}

		// Sorteia posição interna com margem de 10 tiles em relação às bordas
		int xpos = PRNG.nextInt(getWidth() - 19) + 10;
		int ypos = PRNG.nextInt(getHeight() - 19) + 10;
		sprites.add(new TornadoSprite(this, xpos, ypos));
		sendMessageAt(MicropolisMessage.TORNADO_REPORT, xpos, ypos);
	}

	/**
	 * Inicia uma enchente procurando (em até 300 tentativas) uma margem de rio ({@code isRiverEdge})
	 * adjacente a um tile inundável ({@code isFloodable}). Ao encontrar, inunda o tile e define
	 * {@code floodCnt = 30} para que a água continue se espalhando nos próximos ciclos.
	 */
	public void makeFlood()
	{
		final int [] DX = { 0, 1, 0, -1 };
		final int [] DY = { -1, 0, 1, 0 };

		for (int z = 0; z < 300; z++) {
			int x = PRNG.nextInt(getWidth());
			int y = PRNG.nextInt(getHeight());
			int tile = getTile(x, y);
			if (isRiverEdge(tile))
			{
				for (int t = 0; t < 4; t++) {
					int xx = x + DX[t];
					int yy = y + DY[t];
					if (testBounds(xx,yy)) {
						int c = map[yy][xx];
						if (isFloodable(c)) {
							setTile(xx, yy, FLOOD);
							floodCnt = 30;
							sendMessageAt(MicropolisMessage.FLOOD_REPORT, xx, yy);
							floodX = xx;
							floodY = yy;
							return;
						}
					}
				}
			}
		}
	}

	// =========================================================================
	// Ciclo de vida visual/energético de zonas e explosões
	// =========================================================================

	/**
	 * Trata a destruição do tile central de uma zona: penaliza a taxa de crescimento local
	 * em {@code rateOGMem} (-20) e desliga as animações da zona via {@link #shutdownZone}.
	 * Sem o tile central, os tiles restantes passam automaticamente a ser demolíveis individualmente.
	 *
	 * @see #shutdownZone
	 */
	void killZone(int xpos, int ypos, int zoneTile)
	{
		rateOGMem[ypos/8][xpos/8] -= 20;

		assert isZoneCenter(zoneTile);
		CityDimension dim = getZoneSizeFor(zoneTile);
		assert dim != null;
		assert dim.width >= 3;
		assert dim.height >= 3;

		int zoneBase = (zoneTile&LOMASK) - 1 - dim.width;

		// Interrompe animações (como fumaça ou radar) nos demais tiles da zona
		shutdownZone(xpos, ypos, dim);
	}

	/**
	 * Quando uma zona passa a receber energia, substitui cada tile componente que possua
	 * uma variante energizada/animada ({@code ts.onPower}) preservando os bits de flags.
	 * Observação: a poluição não é somada aqui; isso ocorre em {@link #ptlScan()}.
	 *
	 * @see #shutdownZone
	 */
	void powerZone(int xpos, int ypos, CityDimension zoneSize)
	{
		assert zoneSize.width >= 3;
		assert zoneSize.height >= 3;

		for (int dx = 0; dx < zoneSize.width; dx++) {
			for (int dy = 0; dy < zoneSize.height; dy++) {
				int x = xpos - 1 + dx;
				int y = ypos - 1 + dy;
				int tile = getTileRaw(x, y);
				TileSpec ts = Tiles.get(tile & LOMASK);
				if (ts != null && ts.onPower != null) {
					setTile(x, y,
					(char) (ts.onPower.tileNumber | (tile & ALLBITS))
					);
				}
			}
		}
	}

	/**
	 * Quando uma zona perde energia ou é destruída, reverte cada tile componente para sua
	 * imagem estática/desligada ({@code ts.onShutdown}), preservando os bits de flags.
	 *
	 * @see #powerZone
	 * @see #killZone
	 */
	void shutdownZone(int xpos, int ypos, CityDimension zoneSize)
	{
		assert zoneSize.width >= 3;
		assert zoneSize.height >= 3;

		for (int dx = 0; dx < zoneSize.width; dx++) {
			for (int dy = 0; dy < zoneSize.height; dy++) {
				int x = xpos - 1 + dx;
				int y = ypos - 1 + dy;
				int tile = getTileRaw(x, y);
				TileSpec ts = Tiles.get(tile & LOMASK);
				if (ts != null && ts.onShutdown != null) {
					setTile(x, y,
					(char) (ts.onShutdown.tileNumber | (tile & ALLBITS))
					);
				}
			}
		}
	}

	/** Cria um sprite de explosão centralizado no tile {@code (xpos, ypos)} (converte para subcoordenadas 1/16). */
	void makeExplosion(int xpos, int ypos)
	{
		makeExplosionAt(xpos*16+8, ypos*16+8);
	}

	/**
	 * Instância um sprite de explosão usando coordenadas de pixel/subtile (1/16 do tamanho de um tile).
	 */
	void makeExplosionAt(int x, int y)
	{
		sprites.add(new ExplosionSprite(this, x, y));
	}

	// =========================================================================
	// Marcos populacionais, mensagens periódicas e consulta de zonas
	// =========================================================================

	/**
	 * Recalcula a população real da cidade a cada mês ({@code cityTime % 4 == 0})
	 * pela fórmula {@code (resPop + comPop * 8 + indPop * 8) * 20} e dispara mensagens
	 * comemorativas quando a cidade cruza os marcos de 2k, 10k, 50k, 100k ou 500k habitantes.
	 */
	void checkGrowth()
	{
		if (cityTime % 4 == 0) {
			int newPop = (resPop + comPop * 8 + indPop * 8) * 20;
			if (lastCityPop != 0) {
				MicropolisMessage z = null;
				if (lastCityPop < 500000 && newPop >= 500000) {
					z = MicropolisMessage.POP_500K_REACHED;
				} else if (lastCityPop < 100000 && newPop >= 100000) {
					z = MicropolisMessage.POP_100K_REACHED;
				} else if (lastCityPop < 50000 && newPop >= 50000) {
					z = MicropolisMessage.POP_50K_REACHED;
				} else if (lastCityPop < 10000 && newPop >= 10000) {
					z = MicropolisMessage.POP_10K_REACHED;
				} else if (lastCityPop < 2000 && newPop >= 2000) {
					z = MicropolisMessage.POP_2K_REACHED;
				}
				if (z != null) {
					sendMessage(z);
				}
			}
			lastCityPop = newPop;
		}
	}

	/**
	 * Avalia periodicamente (em um ciclo de 64 semanas via {@code cityTime % 64})
	 * as condições da cidade para enviar avisos e recomendações ao prefeito
	 * (falta de zonas RCI, estradas, trilhos, energia, estádios, portos, aeroportos,
	 * apagões, poluição/crime/impostos/tráfego elevados e subfinanciamento de serviços).
	 * Também atualiza as travas de crescimento {@code resCap}, {@code indCap} e {@code comCap}.
	 */
	void doMessages()
	{
		// Espaço reservado para verificações futuras de cenários

		checkGrowth();

		int totalZoneCount = resZoneCount + comZoneCount + indZoneCount;
		int powerCount = nuclearCount + coalCount;

		int z = cityTime % 64;
		switch (z) {
		case 1:
			if (totalZoneCount / 4 >= resZoneCount) {
				sendMessage(MicropolisMessage.NEED_RES);
			}
			break;
		case 5:
			if (totalZoneCount / 8 >= comZoneCount) {
				sendMessage(MicropolisMessage.NEED_COM);
			}
			break;
		case 10:
			if (totalZoneCount / 8 >= indZoneCount) {
				sendMessage(MicropolisMessage.NEED_IND);
			}
			break;
		case 14:
			if (totalZoneCount > 10 && totalZoneCount * 2 > roadTotal) {
				sendMessage(MicropolisMessage.NEED_ROADS);
			}
			break;
		case 18:
			if (totalZoneCount > 50 && totalZoneCount > railTotal) {
				sendMessage(MicropolisMessage.NEED_RAILS);
			}
			break;
		case 22:
			if (totalZoneCount > 10 && powerCount == 0) {
				sendMessage(MicropolisMessage.NEED_POWER);
			}
			break;
		case 26:
			resCap = (resPop > 500 && stadiumCount == 0);
			if (resCap) {
				sendMessage(MicropolisMessage.NEED_STADIUM);
			}
			break;
		case 28:
			indCap = (indPop > 70 && seaportCount == 0);
			if (indCap) {
				sendMessage(MicropolisMessage.NEED_SEAPORT);
			}
			break;
		case 30:
			comCap = (comPop > 100 && airportCount == 0);
			if (comCap) {
				sendMessage(MicropolisMessage.NEED_AIRPORT);
			}
			break;
		case 32:
			int TM = unpoweredZoneCount + poweredZoneCount;
			if (TM != 0) {
				if ((double)poweredZoneCount / (double)TM < 0.7) {
					sendMessage(MicropolisMessage.BLACKOUTS);
				}
			}
			break;
		case 35:
			if (pollutionAverage > 60) { // Limiar clássico de alerta para poluição alta
				sendMessage(MicropolisMessage.HIGH_POLLUTION);
			}
			break;
		case 42:
			if (crimeAverage > 100) {
				sendMessage(MicropolisMessage.HIGH_CRIME);
			}
			break;
		case 45:
			if (totalPop > 60 && fireStationCount == 0) {
				sendMessage(MicropolisMessage.NEED_FIRESTATION);
			}
			break;
		case 48:
			if (totalPop > 60 && policeCount == 0) {
				sendMessage(MicropolisMessage.NEED_POLICE);
			}
			break;
		case 51:
			if (cityTax > 12) {
				sendMessage(MicropolisMessage.HIGH_TAXES);
			}
			break;
		case 54:
			if (roadEffect < 20 && roadTotal > 30) {
				sendMessage(MicropolisMessage.ROADS_NEED_FUNDING);
			}
			break;
		case 57:
			if (fireEffect < 700 && totalPop > 20) {
				sendMessage(MicropolisMessage.FIRE_NEED_FUNDING);
			}
			break;
		case 60:
			if (policeEffect < 700 && totalPop > 20) {
				sendMessage(MicropolisMessage.POLICE_NEED_FUNDING);
			}
			break;
		case 63:
			if (trafficAverage > 60) {
				sendMessage(MicropolisMessage.HIGH_TRAFFIC);
			}
			break;
		default:
			// Nenhuma verificação agendada para esta semana do ciclo
		}
	}

	/**
	 * Ponto de extensão herdado do código original (ainda não implementado nesta versão):
	 * no SimCity clássico, limpa o histórico da última mensagem para garantir que um alerta
	 * crítico seja entregue mesmo se for repetido.
	 */
	void clearMes()
	{
		// Pendente de implementação: no código original limpa o estado da "última mensagem"
		// para forçar a exibição imediata da próxima mensagem, mesmo sendo repetida.
	}

	/** Envia uma mensagem global da cidade (sem coordenada específica no mapa). */
	void sendMessage(MicropolisMessage message)
	{
		fireCityMessage(message, null);
	}

	/** Envia uma mensagem da cidade associada à coordenada {@code (x, y)}. */
	void sendMessageAt(MicropolisMessage message, int x, int y)
	{
		fireCityMessage(message, new CityLocation(x,y));
	}

	/**
	 * Consulta as estatísticas detalhadas de um tile para a ferramenta de inspeção (Query),
	 * convertendo os valores brutos das matrizes 2x2 ({@code popDensity}, {@code landValueMem},
	 * {@code crimeMem}, {@code pollutionMem}) e 8x8 ({@code rateOGMem}) nos índices de descrição
	 * textual esperados por {@link ZoneStatus}.
	 */
	public ZoneStatus queryZoneStatus(int xpos, int ypos)
	{
		ZoneStatus zs = new ZoneStatus();
		zs.building = getDescriptionNumber(getTile(xpos, ypos));

		int z;
		z = (popDensity[ypos/2][xpos/2] / 64) % 4;
		zs.popDensity = z + 1;

		z = landValueMem[ypos/2][xpos/2];
		z = z < 30 ? 4 : z < 80 ? 5 : z < 150 ? 6 : 7;
		zs.landValue = z + 1;

		z = ((crimeMem[ypos/2][xpos/2] / 64) % 4) + 8;
		zs.crimeLevel = z + 1;

		z = Math.max(13,((pollutionMem[ypos/2][xpos/2] / 64) % 4) + 12);
		zs.pollution = z + 1;

		z = rateOGMem[ypos/8][xpos/8];
		z = z < 0 ? 16 : z == 0 ? 17 : z <= 100 ? 18 : 19;
		zs.growthRate = z + 1;

		return zs;
	}

	/** Retorna o valor atual da válvula de demanda residencial ({@code -2000..2000}). */
	public int getResValve()
	{
		return resValve;
	}

	/** Retorna o valor atual da válvula de demanda comercial ({@code -1500..1500}). */
	public int getComValve()
	{
		return comValve;
	}

	/** Retorna o valor atual da válvula de demanda industrial ({@code -1500..1500}). */
	public int getIndValve()
	{
		return indValve;
	}

	/** Define o nível de dificuldade do jogo ({@link GameLevel}) e notifica os observadores. */
	public void setGameLevel(int newLevel)
	{
		assert GameLevel.isValid(newLevel);

		gameLevel = newLevel;
		fireOptionsChanged();
	}

	/** Define diretamente o saldo total em caixa da prefeitura (usado em inicializações e cenários). */
	public void setFunds(int totalFunds)
	{
		budget.totalFunds = totalFunds;
	}
}

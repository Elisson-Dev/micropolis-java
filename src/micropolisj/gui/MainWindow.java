// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.*;
import java.awt.event.*;
import java.io.*;
import java.net.URL;
import java.text.MessageFormat;
import java.text.NumberFormat;
import java.text.SimpleDateFormat;
import java.util.*;
import java.util.prefs.*;
import javax.sound.sampled.*;
import javax.swing.*;
import javax.swing.Timer;
import javax.swing.filechooser.FileNameExtensionFilter;

import micropolisj.engine.*;
import micropolisj.util.TranslationTool;

/**
 * Janela principal e controlador central da interface gráfica Swing do MicropolisJ.
 *
 * <p>Esta classe estende {@link JFrame} e organiza toda a área de trabalho do jogo:
 * barra de menus, barra lateral de ferramentas de construção, área principal de desenho
 * do mapa com rolagem e zoom, minimapa com camadas de sobreposição (overlays),
 * indicador de demanda RCI, painel de mensagens, painel de notificações, além dos
 * painéis retráteis de avaliação da cidade e gráficos históricos.</p>
 *
 * <p>Arquiteturalmente, {@code MainWindow} aplica o padrão <b>Observer</b> ao implementar
 * {@link Micropolis.Listener} e {@link EarthquakeListener}: ela se registra no motor de
 * simulação ({@link Micropolis}) para reagir automaticamente a eventos como mudanças de
 * fundos, mensagens da cidade, efeitos sonoros, alterações de opções e início de terremotos.
 * Também coordena o loop de simulação na Event Dispatch Thread (EDT) do Swing por meio
 * de {@link javax.swing.Timer} e centraliza os pacotes de internacionalização
 * ({@link ResourceBundle}), oferecendo troca de idioma em tempo de execução via menu
 * <i>Opções &rarr; Idioma</i> ({@link #applySavedLanguage()}, {@link #applyLanguage(String)}
 * e {@link #onLanguageClicked(String)}).</p>
 */
public class MainWindow extends JFrame
	implements Micropolis.Listener, EarthquakeListener
{
	/** Instância atual do motor de simulação da cidade. */
	Micropolis engine;
	/** Área principal de renderização interativa do mapa da cidade. */
	MicropolisDrawingArea drawingArea;
	/** Painel com barras de rolagem que envolve {@link #drawingArea} e controla a viewport. */
	JScrollPane drawingAreaScroll;
	/** Indicador gráfico da demanda residencial, comercial e industrial (RCI). */
	DemandIndicator demandInd;
	/** Painel de histórico textual com mensagens e avisos emitidos pela simulação. */
	MessagesPane messagesPane;
	/** Rótulo exibido na barra do minimapa para mostrar a imagem de legenda da camada ativa. */
	JLabel mapLegendLbl;
	/** Minimapa com suporte a filtros de zonas e sobreposições de dados (tráfego, poluição etc.). */
	OverlayMapView mapView;
	/** Painel de notificações contextuais e inspeção detalhada de tiles (ferramenta Query). */
	NotificationPane notificationPane;
	/** Painel expansível com a avaliação anual da cidade (aprovação, problemas e estatísticas). */
	EvaluationPane evaluationPane;
	/** Painel expansível com os gráficos históricos de evolução da cidade. */
	GraphsPane graphsPane;
	/** Rótulo que exibe a data atual dentro da simulação. */
	JLabel dateLbl;
	/** Rótulo que exibe o saldo atual de recursos financeiros (fundos) da cidade. */
	JLabel fundsLbl;
	/** Rótulo que exibe a população total estimada da cidade. */
	JLabel popLbl;
	/** Rótulo na barra de ferramentas com o nome da ferramenta selecionada. */
	JLabel currentToolLbl;
	/** Rótulo na barra de ferramentas com o custo unitário da ferramenta selecionada. */
	JLabel currentToolCostLbl;
	/** Mapeamento entre cada ferramenta do jogo e seu botão alternável na barra lateral. */
	Map<MicropolisTool,JToggleButton> toolBtns;
	/** Mapeamento entre cada modo de visualização do minimapa e seu item de menu correspondente. */
	EnumMap<MapState,JMenuItem> mapStateMenuItems = new EnumMap<MapState,JMenuItem>(MapState.class);
	/** Ferramenta de edição/consulta atualmente selecionada pelo jogador. */
	MicropolisTool currentTool;
	/** Arquivo {@code .cty} associado à cidade aberta/salva atualmente, ou {@code null} se ainda não foi salva. */
	File currentFile;
	/** Indica se a reprodução de efeitos sonoros está habilitada (persistido nas preferências do usuário). */
	boolean doSounds = true;
	/** Indica se alguma ferramenta, opção ou desastre foi aplicado com sucesso desde o último salvamento. */
	boolean dirty1 = false;
	/** Indica se o simulador avançou ao menos um passo desde o último salvamento. */
	boolean dirty2 = false;
	/** Instante em milissegundos (relógio real) do último salvamento ou limpeza do estado da cidade. */
	long lastSavedTime = 0;
	/** Marca que a janela de orçamento anual deve ser aberta assim que o jogador encerrar o arrasto de ferramenta. */
	boolean autoBudgetPending;

	/** Ícone principal da aplicação usado na janela e no diálogo "Sobre". */
	static ImageIcon appIcon;
	static {
		appIcon = new ImageIcon(MainWindow.class.getResource("/micropolism.png"));
	}

	/** Locale padrão original da JVM capturado na inicialização (usado na opção "Padrão do sistema"). */
	static final Locale SYSTEM_DEFAULT_LOCALE = Locale.getDefault();
	/** Chave utilizada em {@link Preferences} para persistir o idioma selecionado pelo usuário. */
	static final String LANGUAGE_PREF = "language";
	/** Controle de ResourceBundle sem fallback para o Locale padrão da JVM ao buscar um idioma explícito. */
	static final ResourceBundle.Control NO_FALLBACK_CONTROL =
		ResourceBundle.Control.getNoFallbackControl(ResourceBundle.Control.FORMAT_PROPERTIES);

	/**
	 * Descritor de uma opção de idioma disponível no menu "Opções -> Idioma".
	 */
	static final class LanguageOption
	{
		/** Código BCP 47 do idioma (ex.: {@code "pt-BR"}, {@code "en"}). */
		final String code;
		/** Nome nativo do idioma exibido no item de menu. */
		final String displayName;

		/**
		 * Cria um descritor de opção de idioma.
		 *
		 * @param code        código do idioma (ex.: {@code "pt-BR"}).
		 * @param displayName nome exibido ao usuário em seu próprio idioma.
		 */
		LanguageOption(String code, String displayName)
		{
			this.code = code;
			this.displayName = displayName;
		}
	}

	/** Idiomas suportados pelo jogo (nomes exibidos em cada idioma nativo). */
	static final LanguageOption[] SUPPORTED_LANGUAGES = {
		new LanguageOption("en", "English"),
		new LanguageOption("pt-BR", "Portugu\u00EAs (Brasil)"),
		new LanguageOption("de", "Deutsch"),
		new LanguageOption("fr", "Fran\u00E7ais"),
		new LanguageOption("sv", "Svenska")
	};

	/** Código do idioma atualmente ativo ({@code ""} indica o padrão do sistema). */
	static String currentLanguageCode = "";
	/** Pacote de recursos internacionalizados contendo textos, atalhos e caminhos de ícones da GUI. */
	static ResourceBundle strings;
	/** Pacote de recursos internacionalizados contendo nomes de problemas, classes de cidade e níveis. */
	static ResourceBundle cityStrings;
	/** Pacote de recursos internacionalizados contendo mensagens curtas e detalhadas da cidade. */
	static ResourceBundle cityMessageStrings;
	/** Pacote de recursos internacionalizados contendo descrições de zonas e status de inspeção. */
	static ResourceBundle statusStrings;
	/** Nome do produto exibido nos títulos de diálogos. */
	static String PRODUCT_NAME;

	static {
		applySavedLanguage();
	}

	/**
	 * Carrega a preferência de idioma persistida do usuário e inicializa os pacotes de strings.
	 * Se a propriedade de sistema {@code micropolisj.ignore_language_pref} estiver ativa (por exemplo,
	 * ao testar uma tradução via {@link TranslationTool}), respeita o {@link Locale} da JVM.
	 */
	static void applySavedLanguage()
	{
		String savedLang = "";
		if (!Boolean.getBoolean("micropolisj.ignore_language_pref")) {
			Preferences prefs = Preferences.userNodeForPackage(MainWindow.class);
			savedLang = prefs.get(LANGUAGE_PREF, "");
		}
		applyLanguage(savedLang);
	}

	/**
	 * Aplica o código de idioma informado à JVM, limpa o cache de {@link ResourceBundle}
	 * e recarrega todos os pacotes de strings utilizados pela interface gráfica.
	 *
	 * @param langCode código de idioma (ex.: {@code "pt-BR"}, {@code "en"}, {@code "de"},
	 *                 {@code "fr"}, {@code "sv"}) ou {@code ""} para o padrão do sistema.
	 */
	static void applyLanguage(String langCode)
	{
		String normalized = (langCode == null) ? "" : langCode.trim();
		Locale targetLocale = normalized.isEmpty()
			? SYSTEM_DEFAULT_LOCALE
			: Locale.forLanguageTag(normalized.replace('_', '-'));

		currentLanguageCode = normalized;
		Locale.setDefault(targetLocale);
		JComponent.setDefaultLocale(targetLocale);
		ResourceBundle.clearCache();

		strings = ResourceBundle.getBundle("micropolisj.GuiStrings", targetLocale, NO_FALLBACK_CONTROL);
		cityStrings = ResourceBundle.getBundle("micropolisj.CityStrings", targetLocale, NO_FALLBACK_CONTROL);
		cityMessageStrings = ResourceBundle.getBundle("micropolisj.CityMessages", targetLocale, NO_FALLBACK_CONTROL);
		statusStrings = ResourceBundle.getBundle("micropolisj.StatusMessages", targetLocale, NO_FALLBACK_CONTROL);
		PRODUCT_NAME = strings.getString("PRODUCT");
	}

	/**
	 * Cria a janela principal inicializando um novo motor {@link Micropolis} padrão.
	 */
	public MainWindow()
	{
		this(new Micropolis());
	}

	/**
	 * Cria a janela principal vinculada a uma instância específica do motor de simulação.
	 *
	 * <p>Monta toda a hierarquia de componentes Swing, registra os atalhos de teclado
	 * ({@link InputMap}/{@link ActionMap}), conecta ouvintes de mouse e janela, carrega as
	 * preferências do usuário e inicia o loop de simulação.</p>
	 *
	 * @param engine instância do motor {@link Micropolis} a ser controlada e exibida.
	 */
	public MainWindow(Micropolis engine)
	{
		setIconImage(appIcon.getImage());

		this.engine = engine;

		// Área central: engloba o mapa principal, a barra vertical de ferramentas e os painéis inferiores
		JPanel mainArea = new JPanel(new BorderLayout());
		add(mainArea, BorderLayout.CENTER);

		drawingArea = new MicropolisDrawingArea(engine);
		drawingAreaScroll = new JScrollPane(drawingArea);
		mainArea.add(drawingAreaScroll);

		// Monta a barra de menus superior e a barra lateral de ferramentas
		makeMenu();
		JToolBar tb = makeToolbar();
		mainArea.add(tb, BorderLayout.WEST);

		// Contêiner inferior para os painéis opcionais de gráficos e avaliação (inicialmente ocultos)
		Box evalGraphsBox = new Box(BoxLayout.Y_AXIS);
		mainArea.add(evalGraphsBox, BorderLayout.SOUTH);

		graphsPane = new GraphsPane(engine);
		graphsPane.setVisible(false);
		evalGraphsBox.add(graphsPane);

		evaluationPane = new EvaluationPane(engine);
		evaluationPane.setVisible(false);
		evalGraphsBox.add(evaluationPane, BorderLayout.SOUTH);

		// Painel esquerdo: demanda RCI, data/fundos/população, minimapa, histórico de mensagens e notificações
		JPanel leftPane = new JPanel(new GridBagLayout());
		add(leftPane, BorderLayout.WEST);

		GridBagConstraints c = new GridBagConstraints();
		c.gridx = c.gridy = 0;
		c.anchor = GridBagConstraints.SOUTHWEST;
		c.insets = new Insets(4,4,4,4);
		c.weightx = 1.0;

		demandInd = new DemandIndicator();
		leftPane.add(demandInd, c);

		c.gridx = 1;
		c.weightx = 0.0;
		c.fill = GridBagConstraints.BOTH;
		c.insets = new Insets(4, 20, 4, 4);

		leftPane.add(makeDateFunds(), c);

		// Contêiner do minimapa com sua própria barra de menus para seleção de zonas e overlays
		c.gridx = 0;
		c.gridy = 1;
		c.gridwidth = 2;
		c.weighty = 0.0;
		c.anchor = GridBagConstraints.NORTH;
		c.insets = new Insets(0,0,0,0);

		JPanel mapViewContainer = new JPanel(new BorderLayout());
		mapViewContainer.setBorder(BorderFactory.createLineBorder(Color.BLACK));
		leftPane.add(mapViewContainer, c);

		JMenuBar mapMenu = new JMenuBar();
		mapViewContainer.add(mapMenu, BorderLayout.NORTH);

		JMenu zonesMenu = new JMenu(strings.getString("menu.zones"));
		setupKeys(zonesMenu, "menu.zones");
		mapMenu.add(zonesMenu);

		zonesMenu.add(makeMapStateMenuItem("menu.zones.ALL", MapState.ALL));
		zonesMenu.add(makeMapStateMenuItem("menu.zones.RESIDENTIAL", MapState.RESIDENTIAL));
		zonesMenu.add(makeMapStateMenuItem("menu.zones.COMMERCIAL", MapState.COMMERCIAL));
		zonesMenu.add(makeMapStateMenuItem("menu.zones.INDUSTRIAL", MapState.INDUSTRIAL));
		zonesMenu.add(makeMapStateMenuItem("menu.zones.TRANSPORT", MapState.TRANSPORT));

		JMenu overlaysMenu = new JMenu(strings.getString("menu.overlays"));
		setupKeys(overlaysMenu, "menu.overlays");
		mapMenu.add(overlaysMenu);

		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.POPDEN_OVERLAY", MapState.POPDEN_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.GROWTHRATE_OVERLAY", MapState.GROWTHRATE_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.LANDVALUE_OVERLAY", MapState.LANDVALUE_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.CRIME_OVERLAY", MapState.CRIME_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.POLLUTE_OVERLAY", MapState.POLLUTE_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.TRAFFIC_OVERLAY", MapState.TRAFFIC_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.POWER_OVERLAY", MapState.POWER_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.FIRE_OVERLAY", MapState.FIRE_OVERLAY));
		overlaysMenu.add(makeMapStateMenuItem("menu.overlays.POLICE_OVERLAY", MapState.POLICE_OVERLAY));

		mapMenu.add(Box.createHorizontalGlue());
		mapLegendLbl = new JLabel();
		mapMenu.add(mapLegendLbl);

		// Conecta o minimapa à área principal para sincronizar o retângulo de navegação (viewport)
		mapView = new OverlayMapView(engine);
		mapView.connectView(drawingArea, drawingAreaScroll);
		mapViewContainer.add(mapView, BorderLayout.CENTER);

		setMapState(MapState.ALL);

		// Área de histórico de mensagens com rolagem vertical permanente
		c.gridx = 0;
		c.gridy = 2;
		c.gridwidth = 2;
		c.weighty = 1.0;
		c.fill = GridBagConstraints.BOTH;
		c.insets = new Insets(0,0,0,0);

		messagesPane = new MessagesPane();
		JScrollPane scroll2 = new JScrollPane(messagesPane);
		scroll2.setVerticalScrollBarPolicy(JScrollPane.VERTICAL_SCROLLBAR_ALWAYS);
		scroll2.setPreferredSize(new Dimension(0,0));
		scroll2.setMinimumSize(new Dimension(0,0));
		leftPane.add(scroll2, c);

		// Painel de notificações e alertas da cidade na base da coluna esquerda
		c.gridy = 3;
		c.weighty = 0.0;
		notificationPane = new NotificationPane(engine);
		leftPane.add(notificationPane, c);

		// Ajusta o tamanho da janela aos componentes; o fechamento é interceptado por WindowListener
		pack();
		setDefaultCloseOperation(WindowConstants.DO_NOTHING_ON_CLOSE);
		setLocationRelativeTo(null);

		// Configura atalhos globais da janela via InputMap/ActionMap (zoom e cancelamento com ESC)
		InputMap inputMap = ((JComponent)getContentPane()).getInputMap(JComponent.WHEN_ANCESTOR_OF_FOCUSED_COMPONENT);
		inputMap.put(KeyStroke.getKeyStroke("ADD"), "zoomIn");
		inputMap.put(KeyStroke.getKeyStroke("shift EQUALS"), "zoomIn");
		inputMap.put(KeyStroke.getKeyStroke("SUBTRACT"), "zoomOut");
		inputMap.put(KeyStroke.getKeyStroke("MINUS"), "zoomOut");
		inputMap.put(KeyStroke.getKeyStroke("ESCAPE"), "escape");

		ActionMap actionMap = ((JComponent)getContentPane()).getActionMap();
		actionMap.put("zoomIn", new AbstractAction() {
			public void actionPerformed(ActionEvent evt) {
				doZoom(1);
			}
			});
		actionMap.put("zoomOut", new AbstractAction() {
			public void actionPerformed(ActionEvent evt) {
				doZoom(-1);
			}
			});
		actionMap.put("escape", new AbstractAction() {
			public void actionPerformed(ActionEvent evt) {
				onEscapePressed();
			}
			});

		// Registra ouvintes de mouse na área de desenho, encapsulando falhas em showErrorMessage
		MouseAdapter mouse = new MouseAdapter() {
			public void mousePressed(MouseEvent ev)
			{
				try {
					onToolDown(ev);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			public void mouseReleased(MouseEvent ev)
			{
				try {
					onToolUp(ev);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			public void mouseDragged(MouseEvent ev)
			{
				try {
					onToolDrag(ev);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			public void mouseMoved(MouseEvent ev)
			{
				try {
					onToolHover(ev);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			public void mouseExited(MouseEvent ev)
			{
				try {
					onToolExited(ev);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			public void mouseWheelMoved(MouseWheelEvent evt)
			{
				try {
					onMouseWheelMoved(evt);
				} catch (Throwable e) {
					showErrorMessage(e);
				}
			}
			};
		drawingArea.addMouseListener(mouse);
		drawingArea.addMouseMotionListener(mouse);
		drawingArea.addMouseWheelListener(mouse);

		// Intercepta o fechamento da janela para perguntar se deseja salvar e encerrar os timers
		addWindowListener(new WindowAdapter() {
			public void windowClosing(WindowEvent ev)
			{
				closeWindow();
			}
			public void windowClosed(WindowEvent ev)
			{
				onWindowClosed(ev);
			}
			});

		// Carrega a preferência persistida de áudio do usuário
		Preferences prefs = Preferences.userNodeForPackage(MainWindow.class);
		doSounds = prefs.getBoolean(SOUNDS_PREF, true);

		// Inicializa os observadores, sincroniza a interface e inicia o timer da simulação
		demandInd.setEngine(engine);
		mapView.setEngine(engine);
		engine.addListener(this);
		engine.addEarthquakeListener(this);
		reloadFunds();
		reloadOptions();
		startTimer();
		makeClean();
	}

	/**
	 * Substitui o motor de simulação ativo na janela (por exemplo, ao carregar ou criar uma nova cidade).
	 *
	 * <p>Remove os listeners do motor anterior, registra-os no novo motor, pausa temporariamente
	 * o timer de simulação, interrompe eventual tremor de terremoto e propaga a nova instância
	 * para todos os subcomponentes visuais.</p>
	 *
	 * @param newEngine nova instância de {@link Micropolis} a ser exibida.
	 */
	public void setEngine(Micropolis newEngine)
	{
		if (engine != null) { // desvincula o motor anterior
			engine.removeListener(this);
			engine.removeEarthquakeListener(this);
		}

		engine = newEngine;

		if (engine != null) { // registra esta janela como observadora do novo motor
			engine.addListener(this);
			engine.addEarthquakeListener(this);
		}

		boolean timerEnabled = isTimerActive();
		if (timerEnabled) {
			stopTimer();
		}
		stopEarthquake();

		drawingArea.setEngine(engine);
		mapView.setEngine(engine);   // mapView deve ser atualizado após drawingArea
		evaluationPane.setEngine(engine);
		demandInd.setEngine(engine);
		graphsPane.setEngine(engine);
		reloadFunds();
		reloadOptions();
		notificationPane.setVisible(false);

		if (timerEnabled) {
			startTimer();
		}
	}

	/**
	 * Determina se existem alterações relevantes na cidade que justificam perguntar ao usuário
	 * se deseja salvar antes de sair ou abrir outra cidade.
	 *
	 * @return {@code true} se houver modificações diretas do jogador ou se a simulação
	 *         tiver avançado há mais de 30 segundos desde o último salvamento.
	 */
	boolean needsSaved()
	{
		if (dirty1)    // o jogador construiu ou alterou algo desde o último salvamento
			return true;

		if (!dirty2)   // nenhum passo de simulação ocorreu desde o último salvamento
			return false;

		// O tempo de simulação avançou desde o último salvamento, mas o jogador
		// não realizou ações diretas. A decisão de perguntar sobre o salvamento
		// depende de quanto tempo real se passou (limite de 30 segundos).

		return (System.currentTimeMillis() - lastSavedTime > 30000);
	}

	/**
	 * Caso existam alterações não salvas, pausa a simulação e pergunta ao usuário se deseja
	 * salvar a cidade antes de prosseguir com a operação solicitada.
	 *
	 * @return {@code true} se o fluxo puder continuar (salvo, descartado ou sem pendências);
	 *         {@code false} se o usuário cancelar a operação.
	 */
	boolean maybeSaveCity()
	{
		if (needsSaved())
		{
			boolean timerEnabled = isTimerActive();
			if (timerEnabled) {
				stopTimer();
			}

			try {
			int rv = JOptionPane.showConfirmDialog(
				this,
				strings.getString("main.save_query"),
				PRODUCT_NAME,
				JOptionPane.YES_NO_CANCEL_OPTION,
				JOptionPane.WARNING_MESSAGE);
			if (rv == JOptionPane.CANCEL_OPTION)
				return false;

			if (rv == JOptionPane.YES_OPTION) {
				if (!onSaveCityClicked()) {
					// usuário cancelou o diálogo de salvamento
					return false;
				}
			}
			}
			finally {
				if (timerEnabled) { startTimer(); }
			}
		}
		return true;
	}

	/**
	 * Tenta fechar a janela principal, confirmando primeiro o salvamento de alterações pendentes.
	 */
	void closeWindow()
	{
		if (maybeSaveCity()) {
			dispose();
		}
	}

	/**
	 * Constrói o painel de resumo com os rótulos de data, fundos e população exibidos no topo esquerdo.
	 *
	 * @return componente Swing pronto para ser inserido no painel lateral.
	 */
	JComponent makeDateFunds()
	{
		JPanel pane = new JPanel(new GridBagLayout());
		GridBagConstraints c0 = new GridBagConstraints();
		GridBagConstraints c1 = new GridBagConstraints();

		c0.gridx = 0;
		c1.gridx = 1;
		c0.gridy = c1.gridy = 0;
		c0.weightx = 1.0;
		c0.weighty = c1.weighty = 1.0;
		c0.anchor = GridBagConstraints.WEST;
		c1.anchor = GridBagConstraints.EAST;

		pane.add(new JLabel(strings.getString("main.date_label")), c0);
		dateLbl = new JLabel();
		pane.add(dateLbl, c1);

		c0.gridy = c1.gridy = 1;

		pane.add(new JLabel(strings.getString("main.funds_label")), c0);
		fundsLbl = new JLabel();
		pane.add(fundsLbl, c1);

		c0.gridy = c1.gridy = 2;

		pane.add(new JLabel(strings.getString("main.population_label")), c0);
		popLbl = new JLabel();
		pane.add(popLbl, c1);

		return pane;
	}

	/**
	 * Configura a tecla mnemônica (Alt + letra) de um {@link JMenu} a partir do bundle de traduções.
	 *
	 * @param menu   menu alvo.
	 * @param prefix prefixo da chave no arquivo de propriedades (consulta {@code prefix + ".key"}).
	 */
	private void setupKeys(JMenu menu, String prefix)
	{
		if (strings.containsKey(prefix+".key")) {
			String mnemonic = strings.getString(prefix+".key");
			menu.setMnemonic(
				KeyStroke.getKeyStroke(mnemonic).getKeyCode()
				);
		}
	}

	/**
	 * Configura a tecla mnemônica e o atalho acelerador (accelerator) de um {@link JMenuItem}
	 * a partir das chaves {@code prefix + ".key"} e {@code prefix + ".shortcut"} do bundle.
	 *
	 * @param menuItem item de menu alvo.
	 * @param prefix   prefixo da chave no arquivo de propriedades.
	 */
	private void setupKeys(JMenuItem menuItem, String prefix)
	{
		if (strings.containsKey(prefix+".key")) {
			String mnemonic = strings.getString(prefix+".key");
			menuItem.setMnemonic(
				KeyStroke.getKeyStroke(mnemonic).getKeyCode()
				);
		}
		if (strings.containsKey(prefix+".shortcut")) {
			String shortcut = strings.getString(prefix+".shortcut");
			menuItem.setAccelerator(
				KeyStroke.getKeyStroke(shortcut)
				);
		}
	}

	/**
	 * Constrói e instala a barra de menus superior ({@link JMenuBar}) da janela principal.
	 *
	 * <p>Organiza os menus Jogo (novo, carregar, salvar, sair), Opções (dificuldade, orçamento
	 * automático, demolição automática, desastres, som, idioma e zoom), Desastres (disparo manual),
	 * Velocidade, Janelas (orçamento, avaliação, gráficos) e Ajuda (ferramenta de tradução e Sobre).
	 * A maioria dos listeners é envolvida por {@link #wrapActionListener(ActionListener)} para
	 * exibir exceções inesperadas em diálogo amigável.</p>
	 */
	private void makeMenu()
	{
		JMenuBar menuBar = new JMenuBar();

		// Menu "Jogo": operações de ciclo de vida e persistência da cidade
		JMenu gameMenu = new JMenu(strings.getString("menu.game"));
		setupKeys(gameMenu, "menu.game");
		menuBar.add(gameMenu);

		JMenuItem menuItem;
		menuItem = new JMenuItem(strings.getString("menu.game.new"));
		setupKeys(menuItem, "menu.game.new");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onNewCityClicked();
			}
			}));
		gameMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.game.load"));
		setupKeys(menuItem, "menu.game.load");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onLoadGameClicked();
			}
			}));
		gameMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.game.save"));
		setupKeys(menuItem, "menu.game.save");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onSaveCityClicked();
			}
			}));
		gameMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.game.save_as"));
		setupKeys(menuItem, "menu.game.save_as");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onSaveCityAsClicked();
			}
			}));
		gameMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.game.exit"));
		setupKeys(menuItem, "menu.game.exit");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				closeWindow();
			}
			}));
		gameMenu.add(menuItem);

		// Menu "Opções": dificuldade, automações do jogo, som e controle de zoom
		JMenu optionsMenu = new JMenu(strings.getString("menu.options"));
		setupKeys(optionsMenu, "menu.options");
		menuBar.add(optionsMenu);

		JMenu levelMenu = new JMenu(strings.getString("menu.difficulty"));
		setupKeys(levelMenu, "menu.difficulty");
		optionsMenu.add(levelMenu);

		difficultyMenuItems = new HashMap<Integer,JMenuItem>();
		for (int i = GameLevel.MIN_LEVEL; i <= GameLevel.MAX_LEVEL; i++)
		{
			final int level = i;
			menuItem = new JRadioButtonMenuItem(strings.getString("menu.difficulty."+level));
			setupKeys(menuItem, "menu.difficulty."+level);
			menuItem.addActionListener(wrapActionListener(
				new ActionListener() {
				public void actionPerformed(ActionEvent evt) {
					onDifficultyClicked(level);
				}
			}));
			levelMenu.add(menuItem);
			difficultyMenuItems.put(level, menuItem);
		}

		autoBudgetMenuItem = new JCheckBoxMenuItem(strings.getString("menu.options.auto_budget"));
		setupKeys(autoBudgetMenuItem, "menu.options.auto_budget");
		autoBudgetMenuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onAutoBudgetClicked();
			}
			}));
		optionsMenu.add(autoBudgetMenuItem);

		autoBulldozeMenuItem = new JCheckBoxMenuItem(strings.getString("menu.options.auto_bulldoze"));
		setupKeys(autoBulldozeMenuItem, "menu.options.auto_bulldoze");
		autoBulldozeMenuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onAutoBulldozeClicked();
			}
			}));
		optionsMenu.add(autoBulldozeMenuItem);

		disastersMenuItem = new JCheckBoxMenuItem(strings.getString("menu.options.disasters"));
		setupKeys(disastersMenuItem, "menu.options.disasters");
		disastersMenuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onDisastersClicked();
			}
			}));
		optionsMenu.add(disastersMenuItem);

		soundsMenuItem = new JCheckBoxMenuItem(strings.getString("menu.options.sound"));
		setupKeys(soundsMenuItem, "menu.options.sound");
		soundsMenuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onSoundClicked();
			}
			}));
		optionsMenu.add(soundsMenuItem);

		JMenu languageMenu = new JMenu(strings.getString("menu.language"));
		setupKeys(languageMenu, "menu.language");
		optionsMenu.add(languageMenu);

		languageMenuItems = new LinkedHashMap<String,JMenuItem>();
		menuItem = new JRadioButtonMenuItem(strings.getString("menu.language.default"));
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onLanguageClicked("");
			}
			}));
		languageMenu.add(menuItem);
		languageMenuItems.put("", menuItem);
		languageMenu.addSeparator();

		for (final LanguageOption lang : SUPPORTED_LANGUAGES)
		{
			menuItem = new JRadioButtonMenuItem(lang.displayName);
			menuItem.addActionListener(wrapActionListener(
				new ActionListener() {
				public void actionPerformed(ActionEvent ev)
				{
					onLanguageClicked(lang.code);
				}
				}));
			languageMenu.add(menuItem);
			languageMenuItems.put(lang.code, menuItem);
		}

		optionsMenu.addSeparator();

		menuItem = new JMenuItem(strings.getString("menu.options.zoom_in"));
		setupKeys(menuItem, "menu.options.zoom_in");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				doZoom(1);
			}}));
		optionsMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.options.zoom_out"));
		setupKeys(menuItem, "menu.options.zoom_out");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				doZoom(-1);
			}}));
		optionsMenu.add(menuItem);

		// Menu "Desastres": permite invocar desastres manualmente na cidade
		JMenu disastersMenu = new JMenu(strings.getString("menu.disasters"));
		setupKeys(disastersMenu, "menu.disasters");
		menuBar.add(disastersMenu);

		menuItem = new JMenuItem(strings.getString("menu.disasters.MONSTER"));
		setupKeys(menuItem, "menu.disasters.MONSTER");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.MONSTER);
			}
			}));
		disastersMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.disasters.FIRE"));
		setupKeys(menuItem, "menu.disasters.FIRE");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.FIRE);
			}
			}));
		disastersMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.disasters.FLOOD"));
		setupKeys(menuItem, "menu.disasters.FLOOD");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.FLOOD);
			}
			}));
		disastersMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.disasters.MELTDOWN"));
		setupKeys(menuItem, "menu.disasters.MELTDOWN");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.MELTDOWN);
			}
			}));
		disastersMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.disasters.TORNADO"));
		setupKeys(menuItem, "menu.disasters.TORNADO");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.TORNADO);
			}
			}));
		disastersMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.disasters.EARTHQUAKE"));
		setupKeys(menuItem, "menu.disasters.EARTHQUAKE");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onInvokeDisasterClicked(Disaster.EARTHQUAKE);
			}
			}));
		disastersMenu.add(menuItem);

		// Menu "Velocidade": seleciona a taxa de simulação ou pausa o jogo
		JMenu priorityMenu = new JMenu(strings.getString("menu.speed"));
		setupKeys(priorityMenu, "menu.speed");
		menuBar.add(priorityMenu);

		priorityMenuItems = new EnumMap<Speed,JMenuItem>(Speed.class);
		menuItem = new JRadioButtonMenuItem(strings.getString("menu.speed.SUPER_FAST"));
		setupKeys(menuItem, "menu.speed.SUPER_FAST");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onPriorityClicked(Speed.SUPER_FAST);
			}
			}));
		priorityMenu.add(menuItem);
		priorityMenuItems.put(Speed.SUPER_FAST, menuItem);

		menuItem = new JRadioButtonMenuItem(strings.getString("menu.speed.FAST"));
		setupKeys(menuItem, "menu.speed.FAST");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onPriorityClicked(Speed.FAST);
			}
			}));
		priorityMenu.add(menuItem);
		priorityMenuItems.put(Speed.FAST, menuItem);

		menuItem = new JRadioButtonMenuItem(strings.getString("menu.speed.NORMAL"));
		setupKeys(menuItem, "menu.speed.NORMAL");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onPriorityClicked(Speed.NORMAL);
			}
			}));
		priorityMenu.add(menuItem);
		priorityMenuItems.put(Speed.NORMAL, menuItem);

		menuItem = new JRadioButtonMenuItem(strings.getString("menu.speed.SLOW"));
		setupKeys(menuItem, "menu.speed.SLOW");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onPriorityClicked(Speed.SLOW);
			}
			}));
		priorityMenu.add(menuItem);
		priorityMenuItems.put(Speed.SLOW, menuItem);

		menuItem = new JRadioButtonMenuItem(strings.getString("menu.speed.PAUSED"));
		setupKeys(menuItem, "menu.speed.PAUSED");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onPriorityClicked(Speed.PAUSED);
			}
			}));
		priorityMenu.add(menuItem);
		priorityMenuItems.put(Speed.PAUSED, menuItem);

		// Menu "Janelas": abre o diálogo de orçamento e exibe os painéis de avaliação e gráficos
		JMenu windowsMenu = new JMenu(strings.getString("menu.windows"));
		setupKeys(windowsMenu, "menu.windows");
		menuBar.add(windowsMenu);

		menuItem = new JMenuItem(strings.getString("menu.windows.budget"));
		setupKeys(menuItem, "menu.windows.budget");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onViewBudgetClicked();
			}
			}));
		windowsMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.windows.evaluation"));
		setupKeys(menuItem, "menu.windows.evaluation");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onViewEvaluationClicked();
			}
			}));
		windowsMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.windows.graph"));
		setupKeys(menuItem, "menu.windows.graph");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onViewGraphClicked();
			}
			}));
		windowsMenu.add(menuItem);

		// Menu "Ajuda": ferramenta de tradução da interface e caixa "Sobre"
		JMenu helpMenu = new JMenu(strings.getString("menu.help"));
		setupKeys(helpMenu, "menu.help");
		menuBar.add(helpMenu);

		menuItem = new JMenuItem(strings.getString("menu.help.launch-translation-tool"));
		setupKeys(menuItem, "menu.help.launch-translation-tool");
		menuItem.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt)
			{
				onLaunchTranslationToolClicked();
			}});
		helpMenu.add(menuItem);

		menuItem = new JMenuItem(strings.getString("menu.help.about"));
		setupKeys(menuItem, "menu.help.about");
		menuItem.addActionListener(wrapActionListener(
			new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				onAboutClicked();
			}
			}));
		helpMenu.add(menuItem);

		setJMenuBar(menuBar);
	}

	/**
	 * Retorna o motor de simulação atualmente associado à janela.
	 *
	 * @return instância atual de {@link Micropolis}.
	 */
	private Micropolis getEngine()
	{
		return engine;
	}

	/** Item de menu de marcação para ativar/desativar o orçamento automático. */
	JMenuItem autoBudgetMenuItem;
	/** Item de menu de marcação para ativar/desativar a demolição automática ao construir. */
	JMenuItem autoBulldozeMenuItem;
	/** Item de menu de marcação para habilitar/desabilitar desastres aleatórios. */
	JMenuItem disastersMenuItem;
	/** Item de menu de marcação para ligar/desligar os efeitos sonoros. */
	JMenuItem soundsMenuItem;
	/** Mapeamento entre cada velocidade de simulação e seu item de menu correspondente. */
	Map<Speed,JMenuItem> priorityMenuItems;
	/** Mapeamento entre cada nível de dificuldade e seu item de menu correspondente. */
	Map<Integer,JMenuItem> difficultyMenuItems;
	/** Mapeamento entre cada código de idioma suportado e seu item de menu correspondente. */
	Map<String,JMenuItem> languageMenuItems;

	/**
	 * Alterna a opção de orçamento automático no motor e marca a cidade como modificada.
	 */
	private void onAutoBudgetClicked()
	{
		dirty1 = true;
		getEngine().toggleAutoBudget();
	}

	/**
	 * Alterna a opção de demolição automática no motor e marca a cidade como modificada.
	 */
	private void onAutoBulldozeClicked()
	{
		dirty1 = true;
		getEngine().toggleAutoBulldoze();
	}

	/**
	 * Alterna a ocorrência de desastres aleatórios no motor e marca a cidade como modificada.
	 */
	private void onDisastersClicked()
	{
		dirty1 = true;
		getEngine().toggleDisasters();
	}

	/** Chave utilizada em {@link Preferences} para persistir a preferência de som do usuário. */
	static final String SOUNDS_PREF = "enable_sounds";

	/**
	 * Alterna a habilitação de efeitos sonoros, salva a escolha nas preferências do usuário
	 * e atualiza o estado visual do menu de opções.
	 */
	private void onSoundClicked()
	{
		doSounds = !doSounds;
		Preferences prefs = Preferences.userNodeForPackage(MainWindow.class);
		prefs.putBoolean(SOUNDS_PREF, doSounds);
		reloadOptions();
	}

	/**
	 * Altera o idioma ativo da interface gráfica, persiste a escolha nas preferências do usuário
	 * e reconstrói a janela principal preservando o estado atual da cidade e da visualização.
	 *
	 * @param langCode código de idioma selecionado (ou {@code ""} para o padrão do sistema).
	 */
	private void onLanguageClicked(String langCode)
	{
		String normalized = (langCode == null) ? "" : langCode.trim();
		if (normalized.equals(currentLanguageCode)) {
			reloadOptions();
			return;
		}

		Preferences prefs = Preferences.userNodeForPackage(MainWindow.class);
		prefs.put(LANGUAGE_PREF, normalized);
		applyLanguage(normalized);

		// Captura o estado atual da sessão e da janela antes de recriar a interface
		Micropolis curEngine = this.engine;
		File savedFile = this.currentFile;
		boolean savedDirty1 = this.dirty1;
		boolean savedDirty2 = this.dirty2;
		long savedLastSavedTime = this.lastSavedTime;
		boolean savedAutoBudgetPending = this.autoBudgetPending;
		MicropolisTool savedTool = this.currentTool;
		MapState savedMapState = this.mapView.getMapState();
		int savedTileSize = this.drawingArea.getTileSize();
		Point savedViewPos = this.drawingAreaScroll.getViewport().getViewPosition();
		boolean evalVisible = this.evaluationPane.isVisible();
		boolean graphsVisible = this.graphsPane.isVisible();
		String savedMessages = this.messagesPane.getText();
		Rectangle savedBounds = this.getBounds();
		int savedExtendedState = this.getExtendedState();

		// Interrompe timers e desvincula todos os ouvintes da janela antiga para evitar vazamentos
		if (isTimerActive()) {
			stopTimer();
		}
		stopEarthquake();
		curEngine.removeListener(this);
		curEngine.removeEarthquakeListener(this);
		curEngine.removeListener(demandInd);
		curEngine.removeListener(graphsPane);
		curEngine.removeListener(evaluationPane);
		curEngine.removeMapListener(drawingArea);
		curEngine.removeMapListener(mapView);

		// Constrói a nova janela no idioma escolhido reutilizando o mesmo motor da cidade
		MainWindow newWin = new MainWindow(curEngine);
		newWin.currentFile = savedFile;
		newWin.dirty1 = savedDirty1;
		newWin.dirty2 = savedDirty2;
		newWin.lastSavedTime = savedLastSavedTime;
		newWin.autoBudgetPending = savedAutoBudgetPending;
		newWin.updateTitle();

		if (savedTool != null) {
			newWin.selectTool(savedTool);
		}
		newWin.setMapState(savedMapState);
		newWin.evaluationPane.setVisible(evalVisible);
		newWin.graphsPane.setVisible(graphsVisible);
		if (savedMessages != null && !savedMessages.isEmpty()) {
			newWin.messagesPane.setText(savedMessages);
		}

		if ((savedExtendedState & Frame.MAXIMIZED_BOTH) != 0) {
			newWin.setExtendedState(savedExtendedState);
		} else {
			newWin.setBounds(savedBounds);
		}

		if (savedTileSize != newWin.drawingArea.getTileSize()) {
			newWin.drawingArea.selectTileSize(savedTileSize);
		}

		newWin.setVisible(true);
		newWin.drawingAreaScroll.validate();
		newWin.drawingAreaScroll.getViewport().setViewPosition(
			new Point(Math.max(0, savedViewPos.x), Math.max(0, savedViewPos.y))
		);

		dispose();
	}

	/**
	 * Atualiza o título da janela conforme o arquivo da cidade atualmente associado ({@link #currentFile}).
	 */
	void updateTitle()
	{
		if (currentFile != null) {
			String fileName = currentFile.getName();
			if (fileName.endsWith("."+EXTENSION)) {
				fileName = fileName.substring(0, fileName.length() - 1 - EXTENSION.length());
			}
			setTitle(MessageFormat.format(strings.getString("main.caption_named_city"), fileName));
		}
		else {
			setTitle(strings.getString("main.caption_unnamed_city"));
		}
	}

	/**
	 * Reinicia os indicadores de alteração pendente ({@link #dirty1} e {@link #dirty2}),
	 * registra o instante atual como último salvamento e atualiza o título da janela
	 * com o nome do arquivo da cidade (sem a extensão {@code .cty}).
	 */
	void makeClean()
	{
		dirty1 = false;
		dirty2 = false;
		lastSavedTime = System.currentTimeMillis();
		updateTitle();
	}

	/**
	 * Salva a cidade no arquivo atual ({@link #currentFile}) ou delega para "Salvar Como"
	 * caso a cidade ainda não possua um arquivo associado.
	 *
	 * @return {@code true} se o salvamento for concluído com sucesso; {@code false} em caso de erro ou cancelamento.
	 */
	private boolean onSaveCityClicked()
	{
		if (currentFile == null)
		{
			return onSaveCityAsClicked();
		}

		try
		{
			getEngine().save(currentFile);
			makeClean();
			return true;
		}
		catch (IOException e)
		{
			e.printStackTrace(System.err);
			JOptionPane.showMessageDialog(this, e, strings.getString("main.error_caption"),
				JOptionPane.ERROR_MESSAGE);
			return false;
		}
	}

	/** Extensão padrão dos arquivos de cidades salvas pelo MicropolisJ. */
	static final String EXTENSION = "cty";

	/**
	 * Pausa a simulação, exibe o seletor de arquivos para escolher o destino de salvamento
	 * e grava a cidade em formato {@code .cty}, adicionando a extensão automaticamente se necessário.
	 *
	 * @return {@code true} se o arquivo foi salvo com sucesso; {@code false} se cancelado ou falhar.
	 */
	private boolean onSaveCityAsClicked()
	{
		boolean timerEnabled = isTimerActive();
		if (timerEnabled) {
			stopTimer();
		}
		try
		{
			JFileChooser fc = new JFileChooser();
			FileNameExtensionFilter filter1 = new FileNameExtensionFilter(strings.getString("cty_file"), EXTENSION);
			fc.setFileFilter(filter1);
			int rv = fc.showSaveDialog(this);
			if (rv == JFileChooser.APPROVE_OPTION) {
				currentFile = fc.getSelectedFile();
				if (!currentFile.getName().endsWith("."+EXTENSION)) {
					currentFile = new File(currentFile.getPath()+"."+EXTENSION);
				}
				getEngine().save(currentFile);
				makeClean();
				return true;
			}
		}
		catch (Exception e)
		{
			e.printStackTrace(System.err);
			JOptionPane.showMessageDialog(this, e, strings.getString("main.error_caption"),
				JOptionPane.ERROR_MESSAGE);
		}
		finally
		{
			if (timerEnabled) { startTimer(); }
		}
		return false;
	}

	/**
	 * Abre um arquivo de cidade {@code .cty} existente, após verificar se a cidade atual
	 * precisa ser salva. A simulação é pausada enquanto o diálogo de abertura está visível
	 * e um novo motor {@link Micropolis} é carregado e instalado via {@link #setEngine(Micropolis)}.
	 */
	private void onLoadGameClicked()
	{
		// verifica se o usuário deseja salvar a cidade atual antes de carregar outra
		if (!maybeSaveCity()) {
			return;
		}

		boolean timerEnabled = isTimerActive();
		if (timerEnabled) {
			stopTimer();
		}

		try
		{
			JFileChooser fc = new JFileChooser();
			FileNameExtensionFilter filter1 = new FileNameExtensionFilter(strings.getString("cty_file"), EXTENSION);
			fc.setFileFilter(filter1);

			assert !isTimerActive();

			int rv = fc.showOpenDialog(this);
			if (rv == JFileChooser.APPROVE_OPTION) {
				File file = fc.getSelectedFile();
				Micropolis newEngine = new Micropolis();
				newEngine.load(file);
				setEngine(newEngine);
				currentFile = file;
				makeClean();
			}
		}
		catch (Exception e)
		{
			e.printStackTrace(System.err);
			JOptionPane.showMessageDialog(this, e, strings.getString("main.error_caption"),
				JOptionPane.ERROR_MESSAGE);
		}
		finally {
			if (timerEnabled) {
				startTimer();
			}
		}
	}

	/**
	 * Cria um botão alternável ({@link JToggleButton}) para uma ferramenta específica,
	 * carregando seus ícones normal/selecionado e tooltip a partir do bundle de strings
	 * e registrando-o no mapa {@link #toolBtns}.
	 *
	 * @param tool ferramenta do motor a ser representada pelo botão.
	 * @return botão configurado e pronto para ser inserido na barra de ferramentas.
	 */
	private JToggleButton makeToolBtn(final MicropolisTool tool)
	{
		String iconName = strings.containsKey("tool."+tool.name()+".icon") ?
			strings.getString("tool."+tool.name()+".icon") :
			"/graphics/tools/"+tool.name().toLowerCase()+".png";
		String iconSelectedName = strings.containsKey("tool."+tool.name()+".selected_icon") ?
			strings.getString("tool."+tool.name()+".selected_icon") :
			iconName;
		String tipText = strings.containsKey("tool."+tool.name()+".tip") ?
			strings.getString("tool."+tool.name()+".tip") :
			tool.name();

		JToggleButton btn = new JToggleButton();
		btn.setIcon(new ImageIcon(MainWindow.class.getResource(iconName)));
		btn.setSelectedIcon(new ImageIcon(MainWindow.class.getResource(iconSelectedName)));
		btn.setToolTipText(tipText);
		btn.setMargin(new Insets(0,0,0,0));
		btn.setBorderPainted(false);
		btn.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent ev)
			{
				selectTool(tool);
			}
			});
		toolBtns.put(tool, btn);
		return btn;
	}

	/**
	 * Constrói a barra vertical de ferramentas de construção e consulta exibida à esquerda
	 * do mapa principal, agrupando os botões por categoria (infraestrutura, zonas, serviços,
	 * energia e grandes estruturas) e exibindo nome e custo da ferramenta ativa no topo.
	 *
	 * @return {@link JToolBar} vertical configurada.
	 */
	private JToolBar makeToolbar()
	{
		toolBtns = new EnumMap<MicropolisTool, JToggleButton>(MicropolisTool.class);

		JToolBar toolBar = new JToolBar(strings.getString("main.tools_caption"), JToolBar.VERTICAL);
		toolBar.setFloatable(false);
		toolBar.setRollover(false);

		JPanel gridBox = new JPanel(new GridBagLayout());
		toolBar.add(gridBox);

		GridBagConstraints c = new GridBagConstraints();
		c.gridx = c.gridy = 0;
		c.anchor = GridBagConstraints.NORTH;
		c.insets = new Insets(8,0,0,0);
		currentToolLbl = new JLabel(" ");
		gridBox.add(currentToolLbl, c);

		c.gridy = 1;
		c.insets = new Insets(0,0,12,0);
		currentToolCostLbl = new JLabel(" ");
		gridBox.add(currentToolCostLbl, c);

		c.gridy++;
		c.fill = GridBagConstraints.NONE;
		c.weightx = 1.0;
		c.insets = new Insets(0,0,0,0);
		Box b0 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b0,c);

		b0.add(makeToolBtn(MicropolisTool.BULLDOZER));
		b0.add(makeToolBtn(MicropolisTool.WIRE));
		b0.add(makeToolBtn(MicropolisTool.PARK));

		c.gridy++;
		Box b1 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b1,c);

		b1.add(makeToolBtn(MicropolisTool.ROADS));
		b1.add(makeToolBtn(MicropolisTool.RAIL));

		c.gridy++;
		Box b2 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b2,c);

		b2.add(makeToolBtn(MicropolisTool.RESIDENTIAL));
		b2.add(makeToolBtn(MicropolisTool.COMMERCIAL));
		b2.add(makeToolBtn(MicropolisTool.INDUSTRIAL));

		c.gridy++;
		Box b3 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b3,c);

		b3.add(makeToolBtn(MicropolisTool.FIRE));
		b3.add(makeToolBtn(MicropolisTool.QUERY));
		b3.add(makeToolBtn(MicropolisTool.POLICE));

		c.gridy++;
		Box b4 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b4,c);

		b4.add(makeToolBtn(MicropolisTool.POWERPLANT));
		b4.add(makeToolBtn(MicropolisTool.NUCLEAR));

		c.gridy++;
		Box b5 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b5,c);

		b5.add(makeToolBtn(MicropolisTool.STADIUM));
		b5.add(makeToolBtn(MicropolisTool.SEAPORT));

		c.gridy++;
		Box b6 = new Box(BoxLayout.X_AXIS);
		gridBox.add(b6,c);

		b6.add(makeToolBtn(MicropolisTool.AIRPORT));

		// adiciona um espaço elástico inferior para manter todos os botões alinhados ao topo
		c.gridy++;
		c.weighty = 1.0;
		gridBox.add(new JLabel(), c);

		return toolBar;
	}

	/**
	 * Seleciona uma ferramenta ativa na barra lateral, garantindo seleção exclusiva
	 * entre os botões e atualizando os rótulos de nome e custo da ferramenta.
	 *
	 * @param newTool ferramenta escolhida pelo jogador.
	 */
	private void selectTool(MicropolisTool newTool)
	{
		toolBtns.get(newTool).setSelected(true);
		if (newTool == currentTool) {
			return;
		}

		if (currentTool != null) {
			toolBtns.get(currentTool).setSelected(false);
		}

		currentTool = newTool;

		currentToolLbl.setText(
			strings.containsKey("tool."+currentTool.name()+".name") ?
			strings.getString("tool."+currentTool.name()+".name") :
			currentTool.name()
			);

		int cost = currentTool.getToolCost();
		currentToolCostLbl.setText(cost != 0 ? formatFunds(cost) : " ");
	}

	/**
	 * Trata o clique em "Nova Cidade", confirmando primeiro o salvamento de alterações pendentes.
	 */
	private void onNewCityClicked()
	{
		if (maybeSaveCity()) {
			doNewCity(false);
		}
	}

	/**
	 * Exibe o diálogo de geração/seleção de nova cidade ({@link NewCityDialog}),
	 * pausando o timer da simulação enquanto a janela modal estiver aberta.
	 *
	 * @param firstTime {@code true} na inicialização do jogo (esconde o botão de cancelar);
	 *                  {@code false} quando acionado a partir de uma cidade já aberta.
	 */
	public void doNewCity(boolean firstTime)
	{
		boolean timerEnabled = isTimerActive();
		if (timerEnabled) {
			stopTimer();
		}

		new NewCityDialog(this, !firstTime).setVisible(true);

		if (timerEnabled) {
			startTimer();
		}
	}

	/**
	 * Executa a ferramenta de inspeção (Query) nas coordenadas de tile especificadas,
	 * consultando o motor e exibindo os dados da zona no {@link #notificationPane}.
	 *
	 * @param xpos coordenada X do tile no mapa.
	 * @param ypos coordenada Y do tile no mapa.
	 */
	void doQueryTool(int xpos, int ypos)
	{
		if (!engine.testBounds(xpos, ypos))
			return;

		ZoneStatus z = engine.queryZoneStatus(xpos, ypos);
		notificationPane.showZoneStatus(engine, xpos, ypos, z);
	}

	/**
	 * Altera o nível de zoom do mapa (dobrando ou dividindo por 2 o tamanho do tile,
	 * entre 8 e 32 pixels) preservando o ponto sob o cursor do mouse na mesma posição
	 * relativa dentro da viewport do {@link JScrollPane}.
	 *
	 * @param dir     direção do zoom (positivo aproxima; negativo afasta).
	 * @param mousePt ponto de referência em coordenadas de {@link #drawingArea}.
	 */
	private void doZoom(int dir, Point mousePt)
	{
		int oldZoom = drawingArea.getTileSize();
		int newZoom = dir < 0 ? (oldZoom / 2) : (oldZoom * 2);
		if (newZoom < 8) { newZoom = 8; }
		if (newZoom > 32) { newZoom = 32; }

		if (oldZoom != newZoom)
		{
			// preserva a posição efetiva do ponteiro na viewport ao alterar o nível de zoom
			double f = (double)newZoom / (double)oldZoom;
			Point pos = drawingAreaScroll.getViewport().getViewPosition();
			int newX = (int)Math.round(mousePt.x * f - (mousePt.x - pos.x));
			int newY = (int)Math.round(mousePt.y * f - (mousePt.y - pos.y));
			drawingArea.selectTileSize(newZoom);
			drawingAreaScroll.validate();
			drawingAreaScroll.getViewport().setViewPosition(new Point(newX, newY));
		}
	}

	/**
	 * Sobrecarga de conveniência para zoom acionado por teclado ou menu,
	 * utilizando o centro da área visível atual como ponto focal.
	 *
	 * @param dir direção do zoom (positivo aproxima; negativo afasta).
	 */
	private void doZoom(int dir)
	{
		Rectangle rect = drawingAreaScroll.getViewport().getViewRect();
		doZoom(dir,
			new Point(rect.x + rect.width/2,
				rect.y + rect.height/2
				)
			);
	}

	/**
	 * Trata a rolagem da roda do mouse sobre o mapa para aproximar ou afastar o zoom
	 * ancorado na posição atual do cursor.
	 *
	 * @param evt evento de rolagem da roda do mouse.
	 */
	private void onMouseWheelMoved(MouseWheelEvent evt)
	{
		if (evt.getWheelRotation() < 0) {
			doZoom(1, evt.getPoint());
		}
		else {
			doZoom(-1, evt.getPoint());
		}
	}

	/** Traço ativo da ferramenta enquanto o botão esquerdo do mouse permanece pressionado. */
	ToolStroke toolStroke;

	/** Última coordenada X de tile processada durante o arrasto atual da ferramenta. */
	int lastX;
	/** Última coordenada Y de tile processada durante o arrasto atual da ferramenta. */
	int lastY;

	/**
	 * Trata o pressionamento de botão do mouse sobre o mapa principal.
	 *
	 * <p>O botão direito executa diretamente a inspeção (Query) em qualquer ferramenta;
	 * o botão esquerdo inicia um {@link ToolStroke} e exibe a pré-visualização da construção,
	 * ou consulta o tile caso a ferramenta selecionada seja {@link MicropolisTool#QUERY}.</p>
	 *
	 * @param ev evento de pressionamento do mouse.
	 */
	private void onToolDown(MouseEvent ev)
	{
		if (ev.getButton() == MouseEvent.BUTTON3) {
			CityLocation loc = drawingArea.getCityLocation(ev.getX(), ev.getY());
			doQueryTool(loc.x, loc.y);
			return;
		}

		if (ev.getButton() != MouseEvent.BUTTON1)
			return;

		if (currentTool == null)
			return;

		CityLocation loc = drawingArea.getCityLocation(ev.getX(), ev.getY());
		int x = loc.x;
		int y = loc.y;

		if (currentTool == MicropolisTool.QUERY) {
			doQueryTool(x, y);
			this.toolStroke = null;
		}
		else {
			this.toolStroke = currentTool.beginStroke(engine, x, y);
			previewTool();
		}

		this.lastX = x;
		this.lastY = y;
	}

	/**
	 * Trata a tecla ESC: cancela a operação de arrasto de ferramenta em andamento
	 * (descartando o {@link ToolStroke} sem aplicá-lo) ou oculta o painel de notificações.
	 */
	private void onEscapePressed()
	{
		// se houver uma ferramenta sendo arrastada no momento...
		if (toolStroke != null) {
			// cancela a operação atual do mouse sem modificar o mapa
			toolStroke = null;
			drawingArea.setToolPreview(null);
			drawingArea.setToolCursor(null);
		}
		else {
			// dispensa quaisquer alertas atualmente visíveis
			notificationPane.setVisible(false);
		}
	}

	/**
	 * Trata a liberação do botão do mouse: efetiva o {@link ToolStroke} acumulado no motor,
	 * fornece feedback visual/sonoro do resultado e, se o orçamento anual estava adiado
	 * devido ao arrasto, abre a janela de orçamento em seguida.
	 *
	 * @param ev evento de liberação do mouse.
	 */
	private void onToolUp(MouseEvent ev)
	{
		if (toolStroke != null) {
			drawingArea.setToolPreview(null);

			CityLocation loc = toolStroke.getLocation();
			ToolResult tr = toolStroke.apply();
			showToolResult(loc, tr);
			toolStroke = null;
		}

		onToolHover(ev);

		// Abre o diálogo de orçamento anual caso ele tenha disparado durante o arrasto
		if (autoBudgetPending) {
			autoBudgetPending = false;
			showBudgetWindow(true);
		}
	}

	/**
	 * Atualiza na área de desenho o retângulo do cursor e a pré-visualização temporária
	 * dos tiles que serão afetados pelo {@link #toolStroke} em andamento.
	 */
	void previewTool()
	{
		assert this.toolStroke != null;
		assert this.currentTool != null;

		drawingArea.setToolCursor(
			toolStroke.getBounds(),
			currentTool
			);
		drawingArea.setToolPreview(
			toolStroke.getPreview()
			);
	}

	/**
	 * Trata o arrasto do mouse com o botão esquerdo pressionado, estendendo o traço da
	 * ferramenta ({@link ToolStroke#dragTo(int, int)}) sempre que o cursor mudar de tile.
	 *
	 * @param ev evento de arrasto do mouse.
	 */
	private void onToolDrag(MouseEvent ev)
	{
		if (currentTool == null)
			return;
		if ((ev.getModifiersEx() & MouseEvent.BUTTON1_DOWN_MASK) == 0)
			return;

		CityLocation loc = drawingArea.getCityLocation(ev.getX(), ev.getY());
		int x = loc.x;
		int y = loc.y;
		if (x == lastX && y == lastY)
			return;

		if (toolStroke != null) {
			toolStroke.dragTo(x, y);
			previewTool();
		}
		else if (currentTool == MicropolisTool.QUERY) {
			doQueryTool(x, y);
		}

		lastX = x;
		lastY = y;
	}

	/**
	 * Trata o movimento do cursor sobre o mapa sem clique, desenhando a moldura indicativa
	 * com a largura e altura da ferramenta atual (centralizada para ferramentas de 3x3 ou maiores).
	 *
	 * @param ev evento de movimento do mouse.
	 */
	private void onToolHover(MouseEvent ev)
	{
		if (currentTool == null || currentTool == MicropolisTool.QUERY)
		{
			drawingArea.setToolCursor(null);
			return;
		}

		CityLocation loc = drawingArea.getCityLocation(ev.getX(), ev.getY());
		int x = loc.x;
		int y = loc.y;
		int w = currentTool.getWidth();
		int h = currentTool.getHeight();

		if (w >= 3)
			x--;
		if (h >= 3)
			y--;

		drawingArea.setToolCursor(new CityRect(x,y,w,h), currentTool);
	}

	/**
	 * Remove o cursor visual da ferramenta quando o ponteiro do mouse deixa a área do mapa.
	 *
	 * @param ev evento de saída do mouse.
	 */
	private void onToolExited(MouseEvent ev)
	{
		drawingArea.setToolCursor(null);
	}

	/**
	 * Processa o {@link ToolResult} retornado pela aplicação de uma ferramenta,
	 * disparando o efeito sonoro apropriado, registrando mensagens de aviso quando há falha
	 * e marcando {@link #dirty1} em caso de construção/demolição bem-sucedida.
	 *
	 * @param loc    localização no mapa onde a ferramenta foi aplicada.
	 * @param result código de resultado produzido pelo motor.
	 */
	private void showToolResult(CityLocation loc, ToolResult result)
	{
		switch (result) {
		case SUCCESS:
			citySound(currentTool == MicropolisTool.BULLDOZER ? Sound.BULLDOZE : Sound.BUILD, loc);
			dirty1 = true;
			break;

		case NONE: break;
		case UH_OH:
			messagesPane.appendCityMessage(MicropolisMessage.BULLDOZE_FIRST);
			citySound(Sound.UHUH, loc);
			break;

		case INSUFFICIENT_FUNDS:
			messagesPane.appendCityMessage(MicropolisMessage.INSUFFICIENT_FUNDS);
			citySound(Sound.SORRY, loc);
			break;

		default:
			assert false;
		}
	}

	/**
	 * Formata um valor monetário inteiro utilizando o padrão de moeda definido
	 * no bundle de strings da interface.
	 *
	 * @param funds valor financeiro a ser formatado.
	 * @return texto formatado (por exemplo, "$20,000").
	 */
	public static String formatFunds(int funds)
	{
		return MessageFormat.format(
			strings.getString("funds"), funds
			);
	}

	/**
	 * Converte o contador interno de tempo da simulação ({@code cityTime}) em uma data legível.
	 *
	 * <p>No Micropolis, cada ano possui 48 ticks (12 meses de 4 semanas), iniciando em janeiro
	 * de 1900, sendo cada semana representada em passos de 7 dias.</p>
	 *
	 * @param cityTime contador interno de tempo da cidade no motor.
	 * @return data formatada de acordo com o padrão {@code citytime} do bundle.
	 */
	public static String formatGameDate(int cityTime)
	{
		Calendar c = Calendar.getInstance();
		c.set(1900 + cityTime/48,
			(cityTime%48)/4,
			(cityTime%4)*7 + 1
			);

		return MessageFormat.format(
			strings.getString("citytime"),
			c.getTime()
			);
	}

	/**
	 * Atualiza os rótulos de data da simulação e população atual no painel lateral.
	 */
	private void updateDateLabel()
	{
		dateLbl.setText(formatGameDate(engine.cityTime));

		NumberFormat nf = NumberFormat.getInstance();
		popLbl.setText(nf.format(getEngine().getCityPopulation()));
	}

	/** Timer Swing responsável pelo loop principal de passos da simulação na EDT. */
	Timer simTimer;
	/** Timer Swing temporário que controla os passos da animação de tremor durante um terremoto. */
	Timer shakeTimer;

	/**
	 * Inicia o timer apropriado na Event Dispatch Thread (EDT) do Swing.
	 *
	 * <p>Se a simulação estiver pausada ({@link Speed#PAUSED}), nenhum timer é criado.
	 * Se houver um terremoto ativo ({@link #currentEarthquake}), inicia {@link #shakeTimer}
	 * para animar o tremor do mapa durante aproximadamente 3 segundos antes de retomar o
	 * loop normal. Caso contrário, inicia {@link #simTimer} conforme o atraso e a quantidade
	 * de passos por atualização definidos em {@link Speed}.</p>
	 */
	private void startTimer()
	{
		final Micropolis engine = getEngine();
		final int count = engine.simSpeed.simStepsPerUpdate;

		assert !isTimerActive();

		if (engine.simSpeed == Speed.PAUSED)
			return;

		// Durante um terremoto, substitui temporariamente o loop normal pelo timer de tremor
		if (currentEarthquake != null)
		{
			int interval = 3000 / MicropolisDrawingArea.SHAKE_STEPS;
			shakeTimer = new Timer(interval, new ActionListener() {
				public void actionPerformed(ActionEvent evt) {
					currentEarthquake.oneStep();
					if (currentEarthquake.count == 0) {
						stopTimer();
						currentEarthquake = null;
						startTimer();
					}
				}});
			shakeTimer.start();
			return;
		}

		// Tarefa periódica executada na EDT para avançar a simulação e atualizar data/população
		ActionListener taskPerformer = new ActionListener() {
		public void actionPerformed(ActionEvent evt)
		{
			for (int i = 0; i < count; i++)
			{
				engine.animate();
				// Se o orçamento automático estiver desligado e chegar o fim do ano, exibe o diálogo
				if (!engine.autoBudget && engine.isBudgetTime())
				{
					showAutoBudget();
					return;
				}
			}
			updateDateLabel();
			dirty2 = true;
		}};
		taskPerformer = wrapActionListener(taskPerformer);

		assert simTimer == null;
		simTimer = new Timer(engine.simSpeed.animationDelay, taskPerformer);
		simTimer.start();
	}

	/**
	 * Envolve um {@link ActionListener} em um bloco {@code try/catch} genérico para capturar
	 * qualquer exceção lançada na EDT e exibi-la ao usuário via {@link #showErrorMessage(Throwable)}.
	 *
	 * @param l listener original a ser protegido.
	 * @return novo listener com tratamento centralizado de erros.
	 */
	ActionListener wrapActionListener(final ActionListener l)
	{
		return new ActionListener() {
		public void actionPerformed(ActionEvent evt) {
			try {
				l.actionPerformed(evt);
			} catch (Throwable e) {
				showErrorMessage(e);
			}
		}};
	}

	/**
	 * Exibe um diálogo modal para erros inesperados, oferecendo ao usuário opções para
	 * inspecionar o rastreamento de pilha (stack trace), continuar a execução ou encerrar
	 * a aplicação com confirmação.
	 *
	 * @param e exceção ou erro capturado.
	 */
	private void showErrorMessage(Throwable e)
	{
		StringWriter w = new StringWriter();
		e.printStackTrace(new PrintWriter(w));

		JTextPane stackTracePane = new JTextPane();
		stackTracePane.setEditable(false);
		stackTracePane.setText(w.toString());

		final JScrollPane detailsPane = new JScrollPane(stackTracePane);
		detailsPane.setVerticalScrollBarPolicy(JScrollPane.VERTICAL_SCROLLBAR_ALWAYS);
		detailsPane.setPreferredSize(new Dimension(480,240));
		detailsPane.setMinimumSize(new Dimension(0,0));

		int rv = JOptionPane.showOptionDialog(this, e,
			strings.getString("main.error_unexpected"),
			JOptionPane.DEFAULT_OPTION,
			JOptionPane.ERROR_MESSAGE,
			null,
			new String[] {
				strings.getString("main.error_show_stacktrace"),
				strings.getString("main.error_close"),
				strings.getString("main.error_shutdown")
				},
			1
			);
		if (rv == 0)
		{
			JOptionPane.showMessageDialog(this, detailsPane,
				strings.getString("main.error_unexpected"),
				JOptionPane.ERROR_MESSAGE);
		}
		if (rv == 2)
		{
			rv = JOptionPane.showConfirmDialog(
				this,
				strings.getString("error.shutdown_query"),
				strings.getString("main.error_unexpected"),
				JOptionPane.OK_CANCEL_OPTION,
				JOptionPane.WARNING_MESSAGE);
			if (rv == JOptionPane.OK_OPTION) {
				System.exit(1);
			}
		}
	}

	/**
	 * Controlador de estado auxiliar para a animação de tremor de tela durante um terremoto.
	 *
	 * <p>Mantém um contador cíclico de 0 até {@link MicropolisDrawingArea#SHAKE_STEPS} - 1;
	 * a cada passo disparado por {@link #shakeTimer}, desloca a renderização de {@link #drawingArea}
	 * até completar o ciclo e retornar a 0.</p>
	 */
	class EarthquakeStepper
	{
		/** Índice atual do quadro da animação de tremor (retorna a 0 ao concluir o ciclo). */
		int count = 0;

		/**
		 * Avança a animação de tremor em um passo e aplica o deslocamento na área de desenho.
		 */
		void oneStep()
		{
			count = (count + 1) % MicropolisDrawingArea.SHAKE_STEPS;
			drawingArea.shake(count);
		}
	}
	/** Instância ativa do controlador de tremor quando um terremoto está em andamento, ou {@code null}. */
	EarthquakeStepper currentEarthquake;

	/**
	 * Callback do padrão Observer ({@link EarthquakeListener}) invocado pelo motor quando
	 * um terremoto começa. Interrompe o timer atual, inicia a animação de tremor na tela
	 * e reprograma o timer para animar o efeito.
	 */
	public void earthquakeStarted()
	{
		if (isTimerActive()) {
			stopTimer();
		}

		currentEarthquake = new EarthquakeStepper();
		currentEarthquake.oneStep();
		startTimer();
	}

	/**
	 * Cancela imediatamente qualquer animação de terremoto em andamento e restaura
	 * a posição normal da área de desenho.
	 */
	void stopEarthquake()
	{
		drawingArea.shake(0);
		currentEarthquake = null;
	}

	/**
	 * Interrompe e descarta qualquer timer Swing ativo ({@link #simTimer} ou {@link #shakeTimer}).
	 */
	private void stopTimer()
	{
		assert isTimerActive();

		if (simTimer != null) {
			simTimer.stop();
			simTimer = null;
		}
		if (shakeTimer != null) {
			shakeTimer.stop();
			shakeTimer = null;
		}
	}

	/**
	 * Verifica se algum dos timers da janela ({@link #simTimer} ou {@link #shakeTimer})
	 * está atualmente em execução.
	 *
	 * @return {@code true} se houver um timer ativo; {@code false} caso contrário.
	 */
	boolean isTimerActive()
	{
		return simTimer != null || shakeTimer != null;
	}

	/**
	 * Garante que os timers da EDT sejam parados quando a janela for definitivamente descartada.
	 *
	 * @param ev evento de janela fechada.
	 */
	private void onWindowClosed(WindowEvent ev)
	{
		if (isTimerActive()) {
			stopTimer();
		}
	}

	/**
	 * Altera o nível de dificuldade da cidade no motor de simulação.
	 *
	 * @param newDifficulty código do nível de dificuldade escolhido (ver {@link GameLevel}).
	 */
	private void onDifficultyClicked(int newDifficulty)
	{
		getEngine().setGameLevel(newDifficulty);
	}

	/**
	 * Altera a velocidade da simulação, reiniciando o timer para refletir imediatamente
	 * o novo intervalo de atualização (ou mantendo-o parado em caso de pausa).
	 *
	 * @param newSpeed nova velocidade desejada.
	 */
	private void onPriorityClicked(Speed newSpeed)
	{
		if (isTimerActive()) {
			stopTimer();
		}

		getEngine().setSpeed(newSpeed);
		startTimer();
	}

	/**
	 * Dispara manualmente um desastre na cidade a partir do menu Desastres e marca
	 * a cidade como modificada ({@link #dirty1}).
	 *
	 * @param disaster tipo de desastre selecionado pelo jogador.
	 */
	private void onInvokeDisasterClicked(Disaster disaster)
	{
		dirty1 = true;
		switch (disaster) {
		case FIRE:
			getEngine().makeFire();
			break;
		case FLOOD:
			getEngine().makeFlood();
			break;
		case MONSTER:
			getEngine().makeMonster();
			break;
		case MELTDOWN:
			if (!getEngine().makeMeltdown()) {
				messagesPane.appendCityMessage(MicropolisMessage.NO_NUCLEAR_PLANTS);
			}
			break;
		case TORNADO:
			getEngine().makeTornado();
			break;
		case EARTHQUAKE:
			getEngine().makeEarthquake();
			break;
		default:
			assert false; // desastre desconhecido
		}
	}

	/**
	 * Atualiza o rótulo de saldo financeiro ({@link #fundsLbl}) com os fundos atuais do motor.
	 */
	private void reloadFunds()
	{
		fundsLbl.setText(formatFunds(getEngine().budget.totalFunds));
	}

	/**
	 * Callback do padrão Observer ({@link Micropolis.Listener}) chamado quando a simulação
	 * emite uma mensagem ao prefeito. Registra o texto no histórico ({@link #messagesPane}) e,
	 * se configurado, exibe o alerta destacado com localização no {@link #notificationPane}.
	 *
	 * @param m mensagem emitida pelo motor.
	 * @param p coordenada associada ao evento, ou {@code null} se for global.
	 */
	public void cityMessage(MicropolisMessage m, CityLocation p)
	{
		messagesPane.appendCityMessage(m);

		if (m.useNotificationPane && p != null)
		{
			notificationPane.showMessage(engine, m, p.x, p.y);
		}
	}

	/**
	 * Callback do padrão Observer ({@link Micropolis.Listener}) invocado sempre que o saldo
	 * financeiro da cidade muda.
	 */
	public void fundsChanged()
	{
		reloadFunds();
	}

	/**
	 * Callback do padrão Observer ({@link Micropolis.Listener}) invocado quando alguma opção
	 * do motor (orçamento automático, demolição, desastres, velocidade ou dificuldade) é alterada.
	 */
	public void optionsChanged()
	{
		reloadOptions();
	}

	/**
	 * Sincroniza o estado visual de seleção de todos os itens de menu de opções, velocidade,
	 * dificuldade e idioma com a configuração atual do motor, da preferência de áudio e do idioma ativo.
	 */
	private void reloadOptions()
	{
		autoBudgetMenuItem.setSelected(getEngine().autoBudget);
		autoBulldozeMenuItem.setSelected(getEngine().autoBulldoze);
		disastersMenuItem.setSelected(!getEngine().noDisasters);
		soundsMenuItem.setSelected(doSounds);
		for (Speed spd : priorityMenuItems.keySet())
		{
			priorityMenuItems.get(spd).setSelected(getEngine().simSpeed == spd);
		}
		for (int i = GameLevel.MIN_LEVEL; i <= GameLevel.MAX_LEVEL; i++)
		{
			difficultyMenuItems.get(i).setSelected(getEngine().gameLevel == i);
		}
		for (Map.Entry<String,JMenuItem> entry : languageMenuItems.entrySet())
		{
			entry.getValue().setSelected(entry.getKey().equals(currentLanguageCode));
		}
	}

	/**
	 * Callback do padrão Observer ({@link Micropolis.Listener}) responsável por reproduzir
	 * efeitos sonoros da cidade usando a API {@link javax.sound.sampled.AudioSystem}.
	 *
	 * <p>Ignora a reprodução se o áudio estiver desabilitado ou se o som de buzina de tráfego
	 * ({@link Sound#HONKHONK_LOW}) ocorrer fora da área visível na viewport atual.</p>
	 *
	 * @param sound efeito sonoro solicitado.
	 * @param loc   localização no mapa onde o som ocorreu.
	 */
	public void citySound(Sound sound, CityLocation loc)
	{
		if (!doSounds)
			return;

		URL afile = sound.getAudioFile();
		if (afile == null)
			return;

		// Filtra buzinas de tráfego ocorridas fora da região atualmente visível na tela
		boolean isOnScreen = drawingAreaScroll.getViewport().getViewRect().contains(
				drawingArea.getTileBounds(loc.x, loc.y)
			);
		if (sound == Sound.HONKHONK_LOW && !isOnScreen)
			return;

		try
		{
			Clip clip = AudioSystem.getClip();
			clip.open(AudioSystem.getAudioInputStream(afile));
			clip.start();
		}
		catch (Exception e)
		{
			e.printStackTrace(System.err);
		}
	}

	// Callbacks de Micropolis.Listener sem ação direta na janela principal
	// (tratados individualmente por EvaluationPane, DemandIndicator e GraphsPane)
	public void censusChanged() { }
	public void demandChanged() { }
	public void evaluationChanged() { }

	/**
	 * Abre a janela de orçamento sob demanda do jogador e marca a cidade como modificada.
	 */
	void onViewBudgetClicked()
	{
		dirty1 = true;
		showBudgetWindow(false);
	}

	/**
	 * Torna visível o painel inferior de avaliação da cidade.
	 */
	void onViewEvaluationClicked()
	{
		evaluationPane.setVisible(true);
	}

	/**
	 * Torna visível o painel inferior de gráficos históricos.
	 */
	void onViewGraphClicked()
	{
		graphsPane.setVisible(true);
	}

	/**
	 * Aciona a exibição da janela de orçamento no fechamento do ano fiscal.
	 * Se o jogador estiver no meio do arrasto de uma ferramenta, adia a abertura via
	 * {@link #autoBudgetPending} para não interromper o gesto do mouse.
	 */
	private void showAutoBudget()
	{
		if (toolStroke == null) {
			showBudgetWindow(true);
		}
		else {
			autoBudgetPending = true;
		}
	}

	/**
	 * Pausa o timer da simulação, exibe o diálogo modal de orçamento ({@link BudgetDialog})
	 * e retoma a simulação após o fechamento do diálogo.
	 *
	 * @param isEndOfYear indica se a abertura foi disparada pelo fim do ano fiscal.
	 */
	private void showBudgetWindow(boolean isEndOfYear)
	{
		boolean timerEnabled = isTimerActive();
		if (timerEnabled) {
			stopTimer();
		}

		BudgetDialog dlg = new BudgetDialog(this, getEngine());
		dlg.setModal(true);
		dlg.setVisible(true);

		if (timerEnabled) {
			startTimer();
		}
	}

	/**
	 * Cria um item de menu do tipo rádio para selecionar uma camada ou filtro de zona
	 * no minimapa e o registra em {@link #mapStateMenuItems}.
	 *
	 * @param stringPrefix chave de texto/atalho no bundle de strings.
	 * @param state        estado do minimapa ({@link MapState}) associado ao item.
	 * @return item de menu configurado.
	 */
	private JMenuItem makeMapStateMenuItem(String stringPrefix, final MapState state)
	{
		String caption = strings.getString(stringPrefix);
		JMenuItem menuItem = new JRadioButtonMenuItem(caption);
		setupKeys(menuItem, stringPrefix);
		menuItem.addActionListener(new ActionListener() {
			public void actionPerformed(ActionEvent evt) {
				setMapState(state);
			}
			});
		mapStateMenuItems.put(state, menuItem);
		return menuItem;
	}

	/**
	 * Altera o modo de visualização ativo do minimapa, atualizando a seleção exclusiva
	 * dos menus e a imagem de legenda exibida na barra do minimapa.
	 *
	 * @param state novo {@link MapState} a ser exibido.
	 */
	private void setMapState(MapState state)
	{
		mapStateMenuItems.get(mapView.getMapState()).setSelected(false);
		mapStateMenuItems.get(state).setSelected(true);
		mapView.setMapState(state);
		setMapLegend(state);
	}

	/**
	 * Carrega e exibe no rótulo {@link #mapLegendLbl} o ícone de legenda correspondente
	 * ao {@link MapState} selecionado, ou limpa o ícone se não houver legenda configurada.
	 *
	 * @param state estado atual do minimapa.
	 */
	private void setMapLegend(MapState state)
	{
		String k = "legend_image."+state.name();
		java.net.URL iconUrl = null;
		if (strings.containsKey(k)) {
			String iconName = strings.getString(k);
			iconUrl = MainWindow.class.getResource(iconName);
		}
		if (iconUrl != null) {
			mapLegendLbl.setIcon(new ImageIcon(iconUrl));
		}
		else {
			mapLegendLbl.setIcon(null);
		}
	}

	/**
	 * Fecha a janela do jogo (verificando antes se há alterações não salvas) e abre
	 * a ferramenta auxiliar de tradução da interface ({@link TranslationTool}).
	 */
	private void onLaunchTranslationToolClicked()
	{
		if (maybeSaveCity()) {
			dispose();
			TranslationTool tt = new TranslationTool();
			tt.setVisible(true);
		}
	}

	/**
	 * Exibe o diálogo "Sobre" contendo a versão do MicropolisJ, informações da JVM em execução
	 * e os créditos/detalhes do projeto.
	 */
	private void onAboutClicked()
	{
		String version = getClass().getPackage().getImplementationVersion();
		String versionStr = MessageFormat.format(strings.getString("main.version_string"), version);
		versionStr = versionStr.replace("%java.version%", System.getProperty("java.version"));
		versionStr = versionStr.replace("%java.vendor%", System.getProperty("java.vendor"));

		JLabel appNameLbl = new JLabel(versionStr);
		JLabel appDetailsLbl = new JLabel(strings.getString("main.about_text"));
		JComponent [] inputs = new JComponent[] {  appNameLbl, appDetailsLbl };
		JOptionPane.showMessageDialog(this,
			inputs,
			strings.getString("main.about_caption"),
			JOptionPane.PLAIN_MESSAGE,
			appIcon);
	}
}

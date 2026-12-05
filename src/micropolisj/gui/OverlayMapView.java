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
import java.awt.image.*;
import java.net.URL;
import java.util.*;
import javax.swing.*;
import javax.swing.event.*;

import micropolisj.engine.*;
import static micropolisj.engine.TileConstants.*;

/**
 * Minimapa panorâmico da cidade com suporte a filtros temáticos e overlays de mapa de calor,
 * implementado como componente Swing customizado ({@link JComponent}) que implementa
 * {@link Scrollable} e o padrão <b>Observer</b> ({@link MapListener}).
 *
 * <p>Principais responsabilidades e mecanismos gráficos:
 * <ul>
 *   <li><b>Renderização em miniatura (3x3 pixels por tile)</b>: utiliza o atlas reduzido
 *       {@code /sm/tiles.png} e o recorte de pintura ({@code clipRect}) em
 *       {@link #paintComponent(Graphics)} para copiar apenas os tiles visíveis para uma
 *       {@link BufferedImage} intermediária antes de enviá-la ao contexto {@link Graphics};</li>
 *   <li><b>Overlays de mapa de calor e filtros ({@link MapState})</b>:
 *       <ul>
 *         <li><i>Filtros e overlays por tile (resolução 3x3 px)</i>: zonas R/C/I isoladas,
 *             rede elétrica ({@link #checkPower}), tráfego ({@link #checkTrafficOverlay}) e
 *             valor do terreno ({@link #checkLandValueOverlay});</li>
 *         <li><i>Overlays de grade grossa desenhados por cima da imagem</i>: poluição, crime e
 *             densidade populacional em blocos 2x2 tiles (6x6 px); taxa de crescimento e
 *             cobertura policial/bombeiros em blocos 8x8 tiles (24x24 px), usando escalas
 *             térmicas ({@link #getCI}) e divergentes positivo/negativo ({@link #getCI_rog});</li>
 *       </ul>
 *   </li>
 *   <li><b>Sincronização bidirecional de viewport</b>: mantém uma lista de {@link ConnectedView}
 *       que escutam o {@code JViewport} do mapa principal via {@link ChangeListener}. Quando o
 *       mapa principal rola, o retângulo amarelo de destaque é reposicionado no minimapa; quando
 *       o jogador clica ou arrasta no minimapa, {@link #dragViewTo(Point)} move o viewport do
 *       mapa principal proporcionalmente.</li>
 * </ul>
 */
public class OverlayMapView extends JComponent
	implements Scrollable, MapListener
{
	/** Motor de simulação cuja cidade e matrizes de dados são renderizadas. */
	Micropolis engine;
	/** Visualizações principais conectadas para sincronização de retângulo de viewport. */
	ArrayList<ConnectedView> views = new ArrayList<ConnectedView>();
	/** Modo de visualização / overlay temático atualmente selecionado (padrão: mapa completo). */
	MapState mapState = MapState.ALL;

	/**
	 * Constrói o minimapa, registra ouvintes de mouse (clique e arraste com o botão esquerdo)
	 * para navegação rápida pelo mapa principal e vincula o motor inicial.
	 *
	 * @param _engine instância não nula do motor {@link Micropolis}
	 */
	public OverlayMapView(Micropolis _engine)
	{
		assert _engine != null;

		MouseAdapter mouse = new MouseAdapter() {
			@Override
			public void mousePressed(MouseEvent ev)
			{
				onMousePressed(ev);
			}
			@Override
			public void mouseDragged(MouseEvent ev)
			{
				onMouseDragged(ev);
			}
		};
		addMouseListener(mouse);
		addMouseMotionListener(mouse);

		setEngine(_engine);
	}

	/**
	 * Retorna o motor de simulação atualmente associado ao minimapa.
	 *
	 * @return instância de {@link Micropolis}
	 */
	public Micropolis getEngine()
	{
		return engine;
	}

	/**
	 * Troca o motor observado, atualizando a inscrição como {@link MapListener},
	 * recalculando o centro de massa da cidade e centralizando o viewport conectado.
	 *
	 * @param newEngine novo motor de simulação (não nulo)
	 */
	public void setEngine(Micropolis newEngine)
	{
		assert newEngine != null;

		if (engine != null) { // Remove a inscrição de MapListener do motor anterior
			engine.removeMapListener(this);
		}
		engine = newEngine;
		if (engine != null) { // Inscreve-se no novo motor para receber atualizações do mapa e overlays
			engine.addMapListener(this);
		}

		invalidate();  // O tamanho do mapa pode ter mudado, exigindo recálculo de layout
		repaint();
		engine.calculateCenterMass();
		dragViewToCityCenter();
	}

	/**
	 * Retorna o modo de overlay temático atualmente ativo.
	 *
	 * @return estado atual do mapa ({@link MapState})
	 */
	public MapState getMapState()
	{
		return mapState;
	}

	@Override
	public Dimension getPreferredSize()
	{
		return new Dimension(
			getInsets().left + getInsets().right + TILE_WIDTH*engine.getWidth(),
			getInsets().top + getInsets().bottom + TILE_HEIGHT*engine.getHeight()
			);
	}

	/**
	 * Altera o modo de filtro ou overlay de calor exibido no minimapa e solicita repintura.
	 *
	 * @param newState novo {@link MapState} a exibir
	 */
	public void setMapState(MapState newState)
	{
		if (mapState == newState)
			return;

		mapState = newState;
		repaint();
	}

	/** Atlas vertical estático com miniaturas de 3x3 pixels para cada tile do jogo. */
	static BufferedImage tileArrayImage = loadImage("/sm/tiles.png");
	/** Largura em pixels de cada tile no minimapa. */
	static final int TILE_WIDTH = 3;
	/** Altura em pixels de cada tile no minimapa. */
	static final int TILE_HEIGHT = 3;
	/** Deslocamento vertical em pixels entre tiles consecutivos no atlas {@code /sm/tiles.png}. */
	static final int TILE_OFFSET_Y = 3;

	/**
	 * Carrega a folha de miniaturas do classpath para uma {@link BufferedImage} RGB,
	 * permitindo leitura direta de pixels via {@code getRGB}.
	 *
	 * @param resourceName caminho do recurso no classpath
	 * @return imagem carregada em memória
	 */
	static BufferedImage loadImage(String resourceName)
	{
		URL iconUrl = MicropolisDrawingArea.class.getResource(resourceName);
		Image refImage = new ImageIcon(iconUrl).getImage();

		BufferedImage bi = new BufferedImage(refImage.getWidth(null), refImage.getHeight(null),
					BufferedImage.TYPE_INT_RGB);
		Graphics2D gr = bi.createGraphics();
		gr.drawImage(refImage, 0, 0, null);

		return bi;
	}

	// Paleta de cores do mapa de calor (intensidade baixa -> muito alta: cinza, amarelo, laranja, vermelho)
	static final Color VAL_LOW       = new Color(0xbfbfbf);
	static final Color VAL_MEDIUM    = new Color(0xffff00);
	static final Color VAL_HIGH      = new Color(0xff7f00);
	static final Color VAL_VERYHIGH  = new Color(0xff0000);
	// Paleta divergente para taxa de crescimento (verde = crescimento, laranja/amarelo = retração)
	static final Color VAL_PLUS      = new Color(0x007f00);
	static final Color VAL_VERYPLUS  = new Color(0x00e600);
	static final Color VAL_MINUS     = new Color(0xff7f00);
	static final Color VAL_VERYMINUS = new Color(0xffff00);

	/**
	 * Mapeia um índice de intensidade (0..255) para a escala de cores de calor
	 * usada em poluição, crime, densidade populacional, valor do terreno, tráfego e cobertura.
	 * Valores abaixo de 50 retornam {@code null} (transparente, deixando o mapa base visível).
	 *
	 * @param x valor numérico da métrica na célula
	 * @return cor correspondente à faixa ou {@code null} se irrelevante
	 */
	private Color getCI(int x)
	{
		if (x < 50)
			return null;
		else if (x < 100)
			return VAL_LOW;
		else if (x < 150)
			return VAL_MEDIUM;
		else if (x < 200)
			return VAL_HIGH;
		else
			return VAL_VERYHIGH;
	}

	/**
	 * Mapeia a taxa de crescimento populacional (valores positivos e negativos) para a paleta
	 * divergente: tons de verde indicam crescimento e tons de laranja/amarelo indicam declínio.
	 *
	 * @param x taxa de crescimento da região
	 * @return cor indicativa ou {@code null} para regiões estáveis entre -20 e 20
	 */
	private Color getCI_rog(int x)
	{
		if (x > 100)
			return VAL_VERYPLUS;
		else if (x > 20)
			return VAL_PLUS;
		else if (x < -100)
			return VAL_VERYMINUS;
		else if (x < -20)
			return VAL_MINUS;
		else
			return null;
	}

	/** Desenha o overlay de poluição; cada célula de {@code pollutionMem} cobre 2x2 tiles (6x6 px). */
	private void drawPollutionMap(Graphics gr)
	{
		int [][] A = engine.pollutionMem;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI(10 + A[y][x]),x*6,y*6,6,6);
			}
		}
	}

	/** Desenha o overlay de criminalidade; cada célula de {@code crimeMem} cobre 2x2 tiles (6x6 px). */
	private void drawCrimeMap(Graphics gr)
	{
		int [][] A = engine.crimeMem;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI(A[y][x]),x*6,y*6,6,6);
			}
		}
	}

	/** Desenha o overlay de densidade populacional; cada célula cobre 2x2 tiles (6x6 px). */
	private void drawPopDensity(Graphics gr)
	{
		int [][] A = engine.popDensity;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI(A[y][x]),x*6,y*6,6,6);
			}
		}
	}

	/** Desenha o overlay de taxa de crescimento; cada célula de {@code rateOGMem} cobre 8x8 tiles (24x24 px). */
	private void drawRateOfGrowth(Graphics gr)
	{
		int [][] A = engine.rateOGMem;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI_rog(A[y][x]),x*24,y*24,24,24);
			}
		}
	}

	/** Desenha o overlay de raio de cobertura dos bombeiros; cada célula cobre 8x8 tiles (24x24 px). */
	private void drawFireRadius(Graphics gr)
	{
		int [][] A = engine.fireRate;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI(A[y][x]),x*24,y*24,24,24);
			}
		}
	}

	/** Desenha o overlay de raio de cobertura policial; cada célula cobre 8x8 tiles (24x24 px). */
	private void drawPoliceRadius(Graphics gr)
	{
		int [][] A = engine.policeMapEffect;

		for (int y = 0; y < A.length; y++) {
			for (int x = 0; x < A[y].length; x++) {
				maybeDrawRect(gr, getCI(A[y][x]),x*24,y*24,24,24);
			}
		}
	}

	/**
	 * Preenche um retângulo de calor somente se a cor calculada não for {@code null},
	 * preservando a visibilidade do terreno abaixo onde a intensidade é baixa.
	 */
	private void maybeDrawRect(Graphics gr, Color col, int x, int y, int width, int height)
	{
		if (col != null) {
			gr.setColor(col);
			gr.fillRect(x,y,width,height);
		}
	}

	/** Cor RGB para zonas sem energia no modo {@code POWER_OVERLAY} (azul claro). */
	static final int UNPOWERED  = 0x6666e6;   // azul claro
	/** Cor RGB para zonas energizadas no modo {@code POWER_OVERLAY} (vermelho). */
	static final int POWERED    = 0xff0000;   // vermelho
	/** Cor RGB para linhas de transmissão e tiles condutivos no modo {@code POWER_OVERLAY} (cinza claro). */
	static final int CONDUCTIVE = 0xbfbfbf;   // cinza claro

	/**
	 * Avalia um tile no modo de visualização de rede elétrica ({@code POWER_OVERLAY}).
	 *
	 * <p>Mantém tiles naturais (água, árvores, terreno com índice {@code <= 63}), pinta
	 * centros de zona diretamente em vermelho (energizada) ou azul claro (sem energia),
	 * pinta condutores em cinza claro e substitui o restante por {@code DIRT}.
	 *
	 * @param img buffer de destino do minimapa
	 * @param x coordenada X do tile
	 * @param y coordenada Y do tile
	 * @param rawTile valor completo da célula (incluindo o bit {@code PWRBIT})
	 * @return {@code -1} se o bloco 3x3 já foi pintado diretamente em {@code img}, ou o índice
	 *         do tile substituto a ser copiado por {@link #paintTile}
	 */
	private int checkPower(BufferedImage img, int x, int y, int rawTile)
	{
		int pix;

		if ((rawTile & LOMASK) <= 63) {
			return rawTile & LOMASK;
		}
		else if (isZoneCenter(rawTile)) {
			// Centro de zona: verifica o bit de energia (PWRBIT) para escolher vermelho ou azul claro
			pix = ((rawTile & PWRBIT) != 0) ? POWERED : UNPOWERED;
		}
		else if (isConductive(rawTile)) {
			pix = CONDUCTIVE;
		}
		else {
			return DIRT;
		}

		for (int yy = 0; yy < TILE_HEIGHT; yy++)
		{
			for (int xx = 0; xx < TILE_WIDTH; xx++)
			{
				img.setRGB(x*TILE_WIDTH+xx,y*TILE_HEIGHT+yy, pix);
			}
		}
		return -1; // Valor sentinela: indica ao chamador para pular paintTile, pois o bloco já foi preenchido aqui
	}

	/**
	 * Aplica o overlay de valor do terreno diretamente nos pixels do buffer caso o valor
	 * local atinja ao menos o limiar mínimo de {@link #getCI(int)}.
	 *
	 * @return {@code CLEAR} se pintado com cor de calor, ou o próprio {@code tile} caso contrário
	 */
	private int checkLandValueOverlay(BufferedImage img, int xpos, int ypos, int tile)
	{
		int v = engine.getLandValue(xpos, ypos);
		Color c = getCI(v);
		if (c == null) {
			return tile;
		}

		int pix = c.getRGB();
		for (int yy = 0; yy < TILE_HEIGHT; yy++) {
			for (int xx = 0; xx < TILE_WIDTH; xx++) {
				img.setRGB(
					xpos*TILE_WIDTH+xx,
					ypos*TILE_HEIGHT+yy,
					pix);
			}
		}
		return CLEAR;
	}

	/**
	 * Aplica o overlay de densidade de tráfego diretamente nos pixels do buffer caso o
	 * tráfego no tile atinja o limiar mínimo de {@link #getCI(int)}.
	 *
	 * @return {@code CLEAR} se pintado com cor de calor, ou o próprio {@code tile} caso contrário
	 */
	private int checkTrafficOverlay(BufferedImage img, int xpos, int ypos, int tile)
	{
		int d = engine.getTrafficDensity(xpos, ypos);
		Color c = getCI(d);
		if (c == null) {
			return tile;
		}

		int pix = c.getRGB();
		for (int yy = 0; yy < TILE_HEIGHT; yy++) {
			for (int xx = 0; xx < TILE_WIDTH; xx++) {
				img.setRGB(
					xpos*TILE_WIDTH+xx,
					ypos*TILE_HEIGHT+yy,
					pix);
			}
		}
		return CLEAR;
	}

	/**
	 * Renderiza o minimapa em três etapas:
	 * <ol>
	 *   <li><b>Mapa base + filtros/overlays por tile com recorte ({@code clipRect})</b>:
	 *       converte o {@code clipRect} do Swing (descontando os {@code insets} da borda)
	 *       em índices de tiles {@code [minX..maxX)} x {@code [minY..maxY)}, aplicando filtros
	 *       de zonas/transporte ou coloração de energia/tráfego/valor do terreno em uma
	 *       {@link BufferedImage} e desenhando-a no contexto {@link Graphics};</li>
	 *   <li><b>Overlays de grade grossa</b>: cria um contexto gráfico transladado pelos
	 *       {@code insets} e desenha retângulos de calor de polícia, bombeiros, crime,
	 *       poluição, crescimento ou densidade populacional sobre o mapa base;</li>
	 *   <li><b>Moldura de viewport conectado</b>: para cada {@link ConnectedView}, desenha
	 *       um retângulo triplo (branco, preto e amarelo para contraste em qualquer fundo)
	 *       indicando a exata região atualmente visível no mapa principal.</li>
	 * </ol>
	 *
	 * @param gr contexto gráfico fornecido pelo Swing
	 */
	@Override
	public void paintComponent(Graphics gr)
	{
		final int width = engine.getWidth();
		final int height = engine.getHeight();

		BufferedImage img = new BufferedImage(width*TILE_WIDTH, height*TILE_HEIGHT,
				BufferedImage.TYPE_INT_RGB);

		// Converte o retângulo de recorte (clipRect) para coordenadas de tiles para evitar pintar fora da área suja
		final Insets INSETS = getInsets();
		Rectangle clipRect = gr.getClipBounds();
		int minX = Math.max(0, (clipRect.x - INSETS.left) / TILE_WIDTH);
		int minY = Math.max(0, (clipRect.y - INSETS.top) / TILE_HEIGHT);
		int maxX = Math.min(width, 1 + (clipRect.x - INSETS.left + clipRect.width-1) / TILE_WIDTH);
		int maxY = Math.min(height, 1 + (clipRect.y - INSETS.top + clipRect.height-1) / TILE_HEIGHT);

		for (int y = minY; y < maxY; y++)
		{
			for (int x = minX; x < maxX; x++)
			{
				int tile = engine.getTile(x,y);
				switch (mapState) {
				case RESIDENTIAL:
					if (isZoneAny(tile) &&
						!isResidentialZoneAny(tile))
					{
						tile = DIRT;
					}
					break;
				case COMMERCIAL:
					if (isZoneAny(tile) &&
						!isCommercialZone(tile))
					{
						tile = DIRT;
					}
					break;
				case INDUSTRIAL:
					if (isZoneAny(tile) &&
						!isIndustrialZone(tile))
					{
						tile = DIRT;
					}
					break;
				case POWER_OVERLAY:
					tile = checkPower(img, x, y, engine.getTile(x,y));
					break;
				case TRANSPORT:
				case TRAFFIC_OVERLAY:
					if (isConstructed(tile)
						&& !isRoadAny(tile)
						&& !isRailAny(tile))
					{
						tile = DIRT;
					}
					if (mapState == MapState.TRAFFIC_OVERLAY)
					{
						tile = checkTrafficOverlay(img, x, y, tile);
					}
					break;

				case LANDVALUE_OVERLAY:
					tile = checkLandValueOverlay(img, x, y, tile);
					break;

				default:
				}

				// tile == -1 significa que o bloco 3x3 já foi desenhado diretamente
				// pela função checkPower

				if (tile != -1) {
					paintTile(img, x, y, tile);
				}
			}
		}

		gr.drawImage(img, INSETS.left, INSETS.top, null);

		// Cria uma cópia isolada do contexto gráfico deslocada pela borda para overlays e retângulo de viewport
		gr = gr.create();
		gr.translate(INSETS.left, INSETS.top);

		switch (mapState) {
		case POLICE_OVERLAY:
			drawPoliceRadius(gr); break;
		case FIRE_OVERLAY:
			drawFireRadius(gr); break;
		case CRIME_OVERLAY:
			drawCrimeMap(gr); break;
		case POLLUTE_OVERLAY:
			drawPollutionMap(gr); break;
		case GROWTHRATE_OVERLAY:
			drawRateOfGrowth(gr); break;
		case POPDEN_OVERLAY:
			drawPopDensity(gr); break;
		default:
		}

		// Desenha o indicador de viewport (contorno branco, sombra preta e linha central amarela)
		for (ConnectedView cv : views)
		{
			Rectangle rect = getViewRect(cv);
			gr.setColor(Color.WHITE);
			gr.drawRect(rect.x-2,rect.y-2,rect.width+2,rect.height+2);

			gr.setColor(Color.BLACK);
			gr.drawRect(rect.x-0,rect.y-0,rect.width+2,rect.height+2);

			gr.setColor(Color.YELLOW);
			gr.drawRect(rect.x-1,rect.y-1,rect.width+2,rect.height+2);
		}
	}

	/**
	 * Copia os 3x3 pixels correspondentes ao índice {@code tile} do atlas {@link #tileArrayImage}
	 * para a posição ({@code x}, {@code y}) na imagem de destino {@code img}.
	 */
	void paintTile(BufferedImage img, int x, int y, int tile)
	{
		assert tile >= 0;

		for (int yy = 0; yy < TILE_HEIGHT; yy++)
		{
			for (int xx = 0; xx < TILE_WIDTH; xx++)
			{
				img.setRGB(x*TILE_WIDTH+xx,y*TILE_HEIGHT+yy,
					tileArrayImage.getRGB(xx,tile*TILE_OFFSET_Y+yy));
			}
		}
	}

	/**
	 * Converte o retângulo visível do {@code JViewport} principal (em pixels da escala de zoom
	 * de {@link MicropolisDrawingArea}) para coordenadas equivalentes no minimapa (3 pixels por tile).
	 *
	 * @param cv vínculo com o mapa principal e seu {@link JScrollPane}
	 * @return retângulo proporcional em coordenadas do minimapa
	 */
	Rectangle getViewRect(ConnectedView cv)
	{
		Rectangle rawRect = cv.scrollPane.getViewport().getViewRect();
		return new Rectangle(
			rawRect.x * 3 / cv.view.getTileSize(), 
			rawRect.y * 3 / cv.view.getTileSize(),
			rawRect.width * 3 / cv.view.getTileSize(),
			rawRect.height * 3 / cv.view.getTileSize()
			);
	}

	/**
	 * Centraliza o {@code JViewport} do mapa principal conectado no ponto {@code p} clicado
	 * ou arrastado no minimapa, convertendo de escala 3 px/tile para {@code getTileSize()} px/tile
	 * e limitando o resultado aos limites válidos do mapa para não ultrapassar as bordas.
	 *
	 * @param p ponto em pixels dentro do minimapa
	 */
	private void dragViewTo(Point p)
	{
		if (views.isEmpty())
			return;

		ConnectedView cv = views.get(0);
		Dimension d = cv.scrollPane.getViewport().getExtentSize();
		Dimension mapSize = cv.scrollPane.getViewport().getViewSize();

		// Converte o ponto central clicado para o canto superior esquerdo do viewport principal
		Point np = new Point(
				p.x * cv.view.getTileSize() / 3 - d.width / 2,
				p.y * cv.view.getTileSize() / 3 - d.height / 2
				);
		// Garante que a posição de rolagem permaneça dentro da área válida do mapa
		np.x = Math.max(0, Math.min(np.x, mapSize.width - d.width));
		np.y = Math.max(0, Math.min(np.y, mapSize.height - d.height));

		cv.scrollPane.getViewport().setViewPosition(np);
	}

	// Implementação de Scrollable: tamanho preferido de janela de rolagem para o minimapa
	public Dimension getPreferredScrollableViewportSize()
	{
		return new Dimension(120,120);
	}

	// Implementação de Scrollable: rolagem por página equivale à altura/largura visível
	public int getScrollableBlockIncrement(Rectangle visibleRect, int orientation, int direction)
	{
		if (orientation == SwingConstants.VERTICAL)
			return visibleRect.height;
		else
			return visibleRect.width;
	}

	// Implementação de Scrollable: mantém largura própria sem esticar ao tamanho do viewport
	public boolean getScrollableTracksViewportWidth()
	{
		return false;
	}

	// Implementação de Scrollable: mantém altura própria sem esticar ao tamanho do viewport
	public boolean getScrollableTracksViewportHeight()
	{
		return false;
	}

	// Implementação de Scrollable: passo unitário de rolagem igual a 1 tile (3 pixels)
	public int getScrollableUnitIncrement(Rectangle visibleRect, int orientation, int direction)
	{
		if (orientation == SwingConstants.VERTICAL)
			return TILE_HEIGHT;
		else
			return TILE_WIDTH;
	}

	// Implementação de MapListener: repinta o minimapa quando dados de overlay (crime, poluição, etc.) mudam
	public void mapOverlayDataChanged(MapState overlayDataType)
	{
		repaint();
	}

	// Implementação de MapListener: sprites móveis não são desenhados no minimapa
	public void spriteMoved(Sprite sprite)
	{
	}

	// Implementação de MapListener: repinta apenas o retângulo 3x3 do tile alterado (otimização via clipRect)
	public void tileChanged(int xpos, int ypos)
	{
		Rectangle r = new Rectangle(xpos*TILE_WIDTH, ypos * TILE_HEIGHT, TILE_WIDTH, TILE_HEIGHT);
		repaint(r);
	}

	// Implementação de MapListener: ao trocar/gerar o mapa inteiro, repinta e centraliza no centro de massa
	public void wholeMapChanged()
	{
		repaint();
		engine.calculateCenterMass();
		dragViewToCityCenter();
	}

	/**
	 * Move a câmera do mapa principal conectado para o centro de massa calculado da cidade
	 * ({@code centerMassX}, {@code centerMassY}).
	 */
	public void dragViewToCityCenter()
	{
		dragViewTo(new Point(TILE_WIDTH * engine.centerMassX + 1,
			TILE_HEIGHT * engine.centerMassY + 1));
	}

	/**
	 * Representa o vínculo de observação entre este minimapa e um {@link MicropolisDrawingArea}
	 * envolvido em um {@link JScrollPane}.
	 *
	 * <p>Implementa {@link ChangeListener} no {@code JViewport} do mapa principal para que
	 * qualquer rolagem ou redimensionamento da janela dispare {@code repaint()} no minimapa,
	 * mantendo o retângulo amarelo de localização sempre sincronizado.
	 */
	class ConnectedView implements ChangeListener
	{
		/** Área de desenho principal vinculada. */
		MicropolisDrawingArea view;
		/** Contêiner de rolagem cujo viewport é monitorado. */
		JScrollPane scrollPane;

		/**
		 * Cria o vínculo e registra este observador no {@code JViewport} do {@link JScrollPane}.
		 */
		ConnectedView(MicropolisDrawingArea view, JScrollPane scrollPane)
		{
			this.view = view;
			this.scrollPane = scrollPane;
			scrollPane.getViewport().addChangeListener(this);
		}

		/** Acionado pelo Swing sempre que a posição ou tamanho do viewport principal muda. */
		public void stateChanged(ChangeEvent ev)
		{
			repaint();
		}
	}

	/**
	 * Conecta um mapa principal ({@link MicropolisDrawingArea}) e seu {@link JScrollPane}
	 * a este minimapa para sincronização mútua de câmera e exibição do retângulo de viewport.
	 *
	 * @param view componente principal de desenho da cidade
	 * @param scrollPane painel de rolagem que contém {@code view}
	 */
	public void connectView(MicropolisDrawingArea view, JScrollPane scrollPane)
	{
		ConnectedView cv = new ConnectedView(view, scrollPane);
		views.add(cv);
		repaint();
	}

	/** Ao pressionar o botão esquerdo do mouse, centraliza o mapa principal no ponto clicado. */
	private void onMousePressed(MouseEvent ev)
	{
		if (ev.getButton() == MouseEvent.BUTTON1)
			dragViewTo(ev.getPoint());
	}

	/** Ao arrastar com o botão esquerdo pressionado, desloca continuamente o mapa principal. */
	private void onMouseDragged(MouseEvent ev)
	{
		if ((ev.getModifiersEx() & MouseEvent.BUTTON1_DOWN_MASK) == 0)
			return;

		dragViewTo(ev.getPoint());
	}
}

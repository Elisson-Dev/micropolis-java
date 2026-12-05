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
import javax.swing.Timer;

import micropolisj.engine.*;
import static micropolisj.engine.TileConstants.*;
import static micropolisj.gui.ColorParser.parseColor;

/**
 * Área principal de renderização interativa do mapa da cidade, baseada em {@link JComponent}
 * com suporte a rolagem ({@link Scrollable}) e atualização reativa pelo padrão <b>Observer</b>
 * ({@link MapListener}).
 *
 * <p>Consome as texturas pré-recortadas e compartilhadas pelo cache Flyweight {@link TileImages}
 * e implementa diversas otimizações e efeitos visuais característicos do MicropolisJ:
 * <ul>
 *   <li><b>Recorte de pintura ({@code clipRect})</b>: em {@link #paintComponent(Graphics)},
 *       calcula apenas o intervalo de tiles {@code [minX..maxX)} x {@code [minY..maxY)} que
 *       intersecta a região suja do Swing, evitando redesenhar os 120x100 tiles a cada quadro;</li>
 *   <li><b>Repintura cirúrgica (dirty rectangles)</b>: os métodos de {@link MapListener}
 *       ({@link #tileChanged}, {@link #spriteMoved}), o cursor ({@link #setToolCursor}) e o
 *       preview de construção ({@link #setToolPreview}) invalidam apenas o retângulo exato
 *       afetado;</li>
 *   <li><b>Piscamento de zonas sem energia</b>: durante a pintura, centros de zona sem energia
 *       são coletados em {@link #unpoweredZones}; um {@link Timer} Swing de 500 ms (ligado ao
 *       ciclo de vida do componente via {@link AncestorListener}) alterna a flag {@link #blink}
 *       e repinta somente esses tiles com o ícone {@code LIGHTNINGBOLT};</li>
 *   <li><b>Navegação por arraste (panning)</b>: arrastar com o botão do meio do mouse
 *       ({@code BUTTON2}) desloca diretamente as barras de rolagem do {@link JScrollPane} pai;</li>
 *   <li><b>Efeito de terremoto</b>: {@link #shake(int)} aplica um deslocamento horizontal
 *       senoidal por linha ({@link #getShakeModifier(int)}).</li>
 * </ul>
 */
public class MicropolisDrawingArea extends JComponent
	implements Scrollable, MapListener
{
	/** Referência ao motor de simulação da cidade. */
	Micropolis m;
	/** Controla se centros de zona sem energia devem piscar com o símbolo de raio. */
	boolean blinkUnpoweredZones = true;
	/** Conjunto de coordenadas de zonas sem energia detectadas no quadro atual para repintura periódica. */
	HashSet<Point> unpoweredZones = new HashSet<Point>();
	/** Estado atual do piscamento ({@code true} exibe {@code LIGHTNINGBOLT}, {@code false} exibe o tile normal). */
	boolean blink;
	/** Temporizador Swing (500 ms) que alterna {@link #blink} enquanto o componente está na tela. */
	Timer blinkTimer;
	/** Moldura colorida que destaca a área sob o ponteiro do mouse para a ferramenta ativa. */
	ToolCursor toolCursor;
	/** Pré-visualização em tempo real dos tiles que uma ferramenta de arraste (estrada, fios, etc.) criará. */
	ToolPreview toolPreview;
	/** Passo atual da animação de tremor de terremoto (0 significa sem tremor). */
	int shakeStep;

	/** Tamanho preferido inicial da área visível dentro de um {@link JScrollPane}. */
	static final Dimension PREFERRED_VIEWPORT_SIZE = new Dimension(640,640);
	/** Recursos internacionalizados (usados para cores de borda/fundo dos cursores; campo de instância para acompanhar trocas de idioma em {@link MainWindow}). */
	final ResourceBundle strings = MainWindow.strings;

	/** Dimensão padrão (zoom 100%) de cada tile em pixels. */
	static final int DEFAULT_TILE_SIZE = 16;
	/** Instância Flyweight em cache com as imagens de tiles e sprites para o nível de zoom atual. */
	TileImages tileImages;
	/** Largura atual de um tile em pixels (depende do zoom). */
	int TILE_WIDTH;
	/** Altura atual de um tile em pixels (depende do zoom). */
	int TILE_HEIGHT;
	/** Coordenadas de referência do ponteiro ao iniciar arraste com o botão do meio. */
	int dragX, dragY;
	/** Indica se o usuário está atualmente arrastando o mapa com o botão do meio do mouse. */
	boolean dragging;

	/**
	 * Constrói a área de desenho vinculada ao motor fornecido, carrega os tiles no tamanho
	 * padrão, registra o {@link AncestorListener} que controla o {@link Timer} de piscamento
	 * e instala os ouvintes de mouse para rolagem por arraste com o botão do meio.
	 *
	 * @param engine instância do motor {@link Micropolis}
	 */
	public MicropolisDrawingArea(Micropolis engine)
	{
		this.m = engine;
		selectTileSize(DEFAULT_TILE_SIZE);
		m.addMapListener(this);

		// Inicia/para o Timer de piscamento automaticamente quando o componente entra ou sai da árvore Swing
		addAncestorListener(new AncestorListener() {
		public void ancestorAdded(AncestorEvent evt) {
			startBlinkTimer();
		}
		public void ancestorRemoved(AncestorEvent evt) {
			stopBlinkTimer();
		}
		public void ancestorMoved(AncestorEvent evt) {}
		});
		
		// Permite arrastar o mapa (pan) segurando o botão do meio do mouse (BUTTON2)
		addMouseListener(new MouseListener() {
			
			@Override
			public void mousePressed(MouseEvent e) {
				if(e.getButton()==MouseEvent.BUTTON2)
					startDrag(e.getX(), e.getY());
			}
			
			@Override
			public void mouseReleased(MouseEvent e) {
				if(e.getButton()==MouseEvent.BUTTON2)
					endDrag(e.getX(), e.getY());
			}
			
			@Override
			public void mouseEntered(MouseEvent e) {
			}
			
			@Override
			public void mouseExited(MouseEvent e) {
			}
			
			@Override
			public void mouseClicked(MouseEvent e) {
			}
		});
		
		addMouseMotionListener(new MouseMotionListener() {
			
			@Override
			public void mouseMoved(MouseEvent e) {
			}
			
			@Override
			public void mouseDragged(MouseEvent e) {
				if(dragging)
					continueDrag(e.getX(), e.getY());
			}
		});
	}

	/**
	 * Altera o nível de zoom do mapa selecionando a instância Flyweight correspondente em
	 * {@link TileImages#getInstance(int)} e revalidando o tamanho preferido para o {@link JScrollPane}.
	 *
	 * @param newTileSize nova largura/altura do tile em pixels
	 */
	public void selectTileSize(int newTileSize)
	{
		tileImages = TileImages.getInstance(newTileSize);
		TILE_WIDTH = tileImages.TILE_WIDTH;
		TILE_HEIGHT = tileImages.TILE_HEIGHT;
		revalidate();
	}

	/**
	 * Retorna o tamanho atual (largura em pixels) de cada tile renderizado.
	 *
	 * @return dimensão do tile em pixels
	 */
	public int getTileSize()
	{
		return TILE_WIDTH;
	}

	/**
	 * Converte coordenadas em pixels deste componente para coordenadas de célula (tile) no mapa.
	 *
	 * @param x coordenada horizontal em pixels
	 * @param y coordenada vertical em pixels
	 * @return localização correspondente em coordenadas de tiles ({@link CityLocation})
	 */
	public CityLocation getCityLocation(int x, int y)
	{
		return new CityLocation(x / TILE_WIDTH, y / TILE_HEIGHT);
	}

	@Override
	public Dimension getPreferredSize()
	{
		assert this.m != null;

		return new Dimension(TILE_WIDTH*m.getWidth(),TILE_HEIGHT*m.getHeight());
	}

	/**
	 * Substitui o motor observado por esta área de desenho, transferindo o registro de
	 * {@link MapListener} e disparando revalidação e repintura completa.
	 *
	 * @param newEngine novo motor {@link Micropolis} (não nulo)
	 */
	public void setEngine(Micropolis newEngine)
	{
		assert newEngine != null;

		if (this.m != null) { // Remove o listener do motor anterior
			this.m.removeMapListener(this);
		}
		this.m = newEngine;
		if (this.m != null) { // Registra-se como observador no novo motor
			this.m.addMapListener(this);
		}

		// As dimensões da nova cidade podem ser diferentes
		invalidate();
		repaint();
	}

	/**
	 * Desenha um sprite móvel (trem, navio, avião, helicóptero, tornado, monstro) convertendo
	 * suas coordenadas internas (baseadas em 16 unidades por tile) para a escala de zoom atual.
	 * Caso o quadro de imagem não exista, desenha um quadrado vermelho de depuração com o índice do quadro.
	 *
	 * @param gr contexto gráfico de pintura
	 * @param sprite sprite visível a desenhar
	 */
	void drawSprite(Graphics gr, Sprite sprite)
	{
		assert sprite.isVisible();

		Point p = new Point(
			(sprite.x + sprite.offx) * TILE_WIDTH / 16,
			(sprite.y + sprite.offy) * TILE_HEIGHT / 16
			);

		Image img = tileImages.getSpriteImage(sprite.kind, sprite.frame-1);
		if (img != null) {
			gr.drawImage(img, p.x, p.y, null);
		}
		else {
			gr.setColor(Color.RED);
			gr.fillRect(p.x, p.y, 16, 16);
			gr.setColor(Color.WHITE);
			gr.drawString(Integer.toString(sprite.frame-1),p.x,p.y);
		}
	}

	/**
	 * Renderiza a região visível/invalidada do mapa em três camadas ordenadas:
	 * <ol>
	 *   <li><b>Camada de tiles com recorte ({@code clipRect})</b>: lê {@code gr.getClipBounds()}
	 *       e percorre somente os tiles dentro do retângulo sujo. Substitui centros de zona sem
	 *       energia por {@code LIGHTNINGBOLT} quando {@link #blink} está ativo (registrando suas
	 *       posições em {@link #unpoweredZones}), aplica sobreposições de {@link #toolPreview}
	 *       e aplica eventual deslocamento horizontal de terremoto ({@link #shakeStep});</li>
	 *   <li><b>Camada de sprites dinâmicos</b>: desenha todos os sprites visíveis do motor;</li>
	 *   <li><b>Camada do cursor de ferramenta ({@link #toolCursor})</b>: desenha a moldura
	 *       tridimensional em alto contraste (contorno preto/branco + borda colorida +
	 *       preenchimento translúcido opcional).</li>
	 * </ol>
	 *
	 * @param gr contexto gráfico fornecido pelo Swing
	 */
	public void paintComponent(Graphics gr)
	{
		final int width = m.getWidth();
		final int height = m.getHeight();

		// Calcula o subconjunto exato de tiles que intersecta a área de recorte (clipRect)
		Rectangle clipRect = gr.getClipBounds();
		int minX = Math.max(0, clipRect.x / TILE_WIDTH);
		int minY = Math.max(0, clipRect.y / TILE_HEIGHT);
		int maxX = Math.min(width, 1 + (clipRect.x + clipRect.width-1) / TILE_WIDTH);
		int maxY = Math.min(height, 1 + (clipRect.y + clipRect.height-1) / TILE_HEIGHT);

		for (int y = minY; y < maxY; y++)
		{
			for (int x = maxX-1; x >= minX; x--)
			{
				int cell = m.getTile(x,y);
				// Detecta centros de zona sem energia para alternar com o ícone de raio a cada 500 ms
				if (blinkUnpoweredZones &&
					isZoneCenter(cell) &&
					!m.isTilePowered(x, y))
				{
					unpoweredZones.add(new Point(x,y));
					if (blink)
						cell = LIGHTNINGBOLT;
				}

				// Sobrepõe o preview da ferramenta ativa (ex.: traçado de estrada antes de soltar o mouse)
				if (toolPreview != null) {
					int c = toolPreview.getTile(x, y);
					if (c != CLEAR) {
						cell = c;
					}
				}

				gr.drawImage(tileImages.getTileImage(cell),
					x*TILE_WIDTH + (shakeStep != 0 ? getShakeModifier(y) : 0),
					y*TILE_HEIGHT,
					null);
			}
		}

		// Segunda camada: sprites animados (trens, navios, helicópteros, desastres, etc.)
		for (Sprite sprite : m.allSprites())
		{
			if (sprite.isVisible())
			{
				drawSprite(gr, sprite);
			}
		}

		// Terceira camada: moldura destacada do cursor da ferramenta selecionada
		if (toolCursor != null)
		{
			int x0 = toolCursor.rect.x * TILE_WIDTH;
			int x1 = (toolCursor.rect.x + toolCursor.rect.width) * TILE_WIDTH;
			int y0 = toolCursor.rect.y * TILE_HEIGHT;
			int y1 = (toolCursor.rect.y + toolCursor.rect.height) * TILE_HEIGHT;

			// Contorno interno/externo em preto e branco para dar efeito de relevo sobre qualquer terreno
			gr.setColor(Color.BLACK);
			gr.fillRect(x0-1, y0-1, x1-(x0-1), 1);
			gr.fillRect(x0-1, y0, 1, y1-y0);
			gr.fillRect(x0-3, y1+3, x1+4-(x0-3), 1);
			gr.fillRect(x1+3, y0-3, 1, y1+3-(y0-3));

			gr.setColor(Color.WHITE);
			gr.fillRect(x0-4, y0-4, x1+4-(x0-4), 1);
			gr.fillRect(x0-4, y0-3, 1, (y1+4)-(y0-3));
			gr.fillRect(x0-1, y1, x1+1-(x0-1), 1);
			gr.fillRect(x1, y0-1, 1, y1-(y0-1));

			// Faixa principal de 2 pixels na cor da ferramenta
			gr.setColor(toolCursor.borderColor);
			gr.fillRect(x0-3, y0-3, x1+1-(x0-3), 2);
			gr.fillRect(x1+1, y0-3, 2, y1+1-(y0-3));
			gr.fillRect(x0-1, y1+1, x1+3-(x0-1), 2);
			gr.fillRect(x0-3, y0-1, 2, y1+3-(y0-1));

			// Preenchimento opcional (geralmente RGBA semitransparente) sobre a área da ferramenta
			if (toolCursor.fillColor != null) {
				gr.setColor(toolCursor.fillColor);
				gr.fillRect(x0,y0,x1-x0,y1-y0);
			}
		}
	}

	/**
	 * Estrutura de dados que descreve a aparência e o retângulo em tiles do cursor
	 * da ferramenta atualmente posicionada sobre o mapa.
	 */
	static class ToolCursor
	{
		/** Retângulo em coordenadas de tiles coberto pela ferramenta (ex.: 3x3 para zonas). */
		CityRect rect;
		/** Cor da borda principal do cursor. */
		Color borderColor;
		/** Cor de preenchimento (normalmente semitransparente) da área selecionada. */
		Color fillColor;
	}

	/**
	 * Atualiza o cursor da ferramenta resolvendo automaticamente suas cores de borda e fundo
	 * a partir do {@link ResourceBundle} (com fallback para {@code tool.*.border} / {@code bgcolor}).
	 *
	 * @param newRect área em tiles sob o ponteiro
	 * @param tool ferramenta ativa
	 */
	public void setToolCursor(CityRect newRect, MicropolisTool tool)
	{
		ToolCursor tp = new ToolCursor();
		tp.rect = newRect;
		tp.borderColor = parseColor(
			strings.containsKey("tool."+tool.name()+".border") ?
			strings.getString("tool."+tool.name()+".border") :
			strings.getString("tool.*.border")
			);
		tp.fillColor = parseColor(
			strings.containsKey("tool."+tool.name()+".bgcolor") ?
			strings.getString("tool."+tool.name()+".bgcolor") :
			strings.getString("tool.*.bgcolor")
			);
		setToolCursor(tp);
	}

	/**
	 * Substitui o cursor atual e solicita repintura apenas dos retângulos antigo e novo
	 * (incluindo a margem externa de 4 pixels usada pelas bordas em relevo).
	 *
	 * @param newCursor novo cursor ou {@code null} para ocultá-lo
	 */
	public void setToolCursor(ToolCursor newCursor)
	{
		if (toolCursor == newCursor)
			return;
		if (toolCursor != null && toolCursor.equals(newCursor))
			return;

		if (toolCursor != null)
		{
			repaint(new Rectangle(
				toolCursor.rect.x*TILE_WIDTH - 4,
				toolCursor.rect.y*TILE_HEIGHT - 4,
				toolCursor.rect.width*TILE_WIDTH + 8,
				toolCursor.rect.height*TILE_HEIGHT + 8
				));
		}
		toolCursor = newCursor;
		if (toolCursor != null)
		{
			repaint(new Rectangle(
				toolCursor.rect.x*TILE_WIDTH - 4,
				toolCursor.rect.y*TILE_HEIGHT - 4,
				toolCursor.rect.width*TILE_WIDTH + 8,
				toolCursor.rect.height*TILE_HEIGHT + 8
				));
		}
	}

	/**
	 * Define a pré-visualização de construção em curso e repinta exclusivamente as caixas
	 * delimitadoras do preview anterior e do novo.
	 *
	 * @param newPreview novo preview de ferramenta ou {@code null} para limpar
	 */
	public void setToolPreview(ToolPreview newPreview)
	{
		if (toolPreview != null) {
			CityRect b = toolPreview.getBounds();
			Rectangle r = new Rectangle(
				b.x*TILE_WIDTH,
				b.y*TILE_HEIGHT,
				b.width*TILE_WIDTH,
				b.height*TILE_HEIGHT
				);
			repaint(r);
		}

		toolPreview = newPreview;
		if (toolPreview != null) {

			CityRect b = toolPreview.getBounds();
			Rectangle r = new Rectangle(
				b.x*TILE_WIDTH,
				b.y*TILE_HEIGHT,
				b.width*TILE_WIDTH,
				b.height*TILE_HEIGHT
				);
			repaint(r);
		}
	}

	// Implementação de Scrollable: tamanho inicial preferido do viewport (640x640)
	public Dimension getPreferredScrollableViewportSize()
	{
		return PREFERRED_VIEWPORT_SIZE;
	}

	// Implementação de Scrollable: clique na trilha da barra rola uma tela inteira
	public int getScrollableBlockIncrement(Rectangle visibleRect, int orientation, int direction)
	{
		if (orientation == SwingConstants.VERTICAL)
			return visibleRect.height;
		else
			return visibleRect.width;
	}

	// Implementação de Scrollable: permite rolagem horizontal livre (não força caber na largura)
	public boolean getScrollableTracksViewportWidth()
	{
		return false;
	}

	// Implementação de Scrollable: permite rolagem vertical livre (não força caber na altura)
	public boolean getScrollableTracksViewportHeight()
	{
		return false;
	}

	// Implementação de Scrollable: passo unitário (setas/roda do mouse) equivale a 3 tiles
	public int getScrollableUnitIncrement(Rectangle visibleRect, int orientation, int direction)
	{
		if (orientation == SwingConstants.VERTICAL)
			return TILE_HEIGHT * 3;
		else
			return TILE_WIDTH * 3;
	}

	/**
	 * Calcula a caixa delimitadora em pixels de um {@link Sprite} na posição ({@code x}, {@code y})
	 * considerando seu deslocamento ({@code offx}, {@code offy}) e o nível de zoom atual.
	 */
	private Rectangle getSpriteBounds(Sprite sprite, int x, int y)
	{
		return new Rectangle(
			(x+sprite.offx)*TILE_WIDTH/16,
			(y+sprite.offy)*TILE_HEIGHT/16,
			sprite.width*TILE_WIDTH/16,
			sprite.height*TILE_HEIGHT/16
			);
	}

	/**
	 * Retorna o retângulo em pixels ocupado pelo tile ({@code xpos}, {@code ypos}) na escala atual.
	 *
	 * @param xpos coordenada X do tile
	 * @param ypos coordenada Y do tile
	 * @return retângulo em coordenadas deste componente
	 */
	public Rectangle getTileBounds(int xpos, int ypos)
	{
		return new Rectangle(xpos*TILE_WIDTH, ypos * TILE_HEIGHT,
			TILE_WIDTH, TILE_HEIGHT);
	}

	// Implementação de MapListener: dados de overlay são exclusivos do minimapa, ignorados aqui
	public void mapOverlayDataChanged(MapState overlayDataType)
	{
	}

	// Implementação de MapListener: repinta apenas a posição anterior e a nova posição do sprite
	public void spriteMoved(Sprite sprite)
	{
		repaint(getSpriteBounds(sprite, sprite.lastX, sprite.lastY));
		repaint(getSpriteBounds(sprite, sprite.x, sprite.y));
	}

	// Implementação de MapListener: repinta cirurgicamente apenas o retângulo do tile modificado
	public void tileChanged(int xpos, int ypos)
	{
		repaint(getTileBounds(xpos, ypos));
	}

	// Implementação de MapListener: solicita repintura total quando todo o mapa é trocado/gerado
	public void wholeMapChanged()
	{
		repaint();
	}

	/** Inicia o modo de arraste (panning) do mapa memorizando o ponto inicial do mouse. */
	protected void startDrag(int x, int y)
	{
		dragging = true;
		dragX = x;
		dragY = y;
	}
	/** Encerra o modo de arraste do mapa ao soltar o botão do meio. */
	protected void endDrag(int x, int y)
	{
		dragging = false;
	}
	/**
	 * Desloca as barras de rolagem do {@link JScrollPane} pai (avô deste componente, acima
	 * do {@code JViewport}) na direção oposta ao movimento do cursor, produzindo arraste natural.
	 */
	protected void continueDrag(int x, int y)
	{
		int dx = x - dragX;		
		int dy = y - dragY;
		JScrollPane js = (JScrollPane)getParent().getParent();
		js.getHorizontalScrollBar().setValue(
				js.getHorizontalScrollBar().getValue()-dx);
		js.getVerticalScrollBar().setValue(
				js.getVerticalScrollBar().getValue()-dy);
	}
	
	/**
	 * Alterna o estado {@link #blink} e agenda repintura apenas para os tiles presentes em
	 * {@link #unpoweredZones}, limpando o conjunto em seguida (ele voltará a ser preenchido
	 * durante a próxima execução de {@link #paintComponent(Graphics)} se continuarem sem energia).
	 */
	void doBlink()
	{
		if (!unpoweredZones.isEmpty())
		{
			blink = !blink;
			for (Point loc : unpoweredZones)
			{
				repaint(getTileBounds(loc.x, loc.y));
			}
			unpoweredZones.clear();
		}
	}

	/** Inicia o {@link Timer} Swing de 500 ms que dirige o piscamento de zonas sem energia. */
	void startBlinkTimer()
	{
		assert blinkTimer == null;

		ActionListener callback = new ActionListener() {
		public void actionPerformed(ActionEvent evt)
		{
			doBlink();
		}
		};

		blinkTimer = new Timer(500, callback);
		blinkTimer.start();
	}

	/** Interrompe e libera o {@link Timer} de piscamento quando o componente é removido da tela. */
	void stopBlinkTimer()
	{
		if (blinkTimer != null) {
			blinkTimer.stop();
			blinkTimer = null;
		}
	}

	/**
	 * Atualiza o passo da animação de terremoto e solicita repintura total do mapa.
	 *
	 * @param i índice do passo de tremor (0 restaura a posição normal)
	 */
	void shake(int i)
	{
		shakeStep = i;
		repaint();
	}

	/** Número total de quadros da animação de tremor durante um terremoto. */
	static final int SHAKE_STEPS = 40;
	/**
	 * Calcula o deslocamento horizontal (em pixels, entre -4 e +4) para uma linha de tiles
	 * durante um terremoto usando uma onda senoidal dependente do passo e da linha.
	 *
	 * @param row índice Y da linha de tiles
	 * @return deslocamento horizontal em pixels
	 */
	int getShakeModifier(int row)
	{
		return (int)Math.round(4.0 * Math.sin((double)(shakeStep+row/2)/2.0));
	}
}

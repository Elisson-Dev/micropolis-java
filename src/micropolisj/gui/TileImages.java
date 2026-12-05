// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.*;
import java.awt.image.*;
import java.net.URL;
import java.util.*;
import javax.swing.*;

import micropolisj.engine.*;
import static micropolisj.engine.TileConstants.*;

/**
 * Gerenciador e cache de imagens de tiles (blocos do mapa) e sprites animados do jogo.
 *
 * <p>Aplica o padrão de projeto <b>Flyweight / Cache</b> (também conhecido como
 * Multiton parametrizado pelo tamanho do tile): para cada dimensão de tile solicitada
 * (por exemplo, 16x16, 24x24 ou 32x32 pixels no zoom), existe apenas uma instância
 * compartilhada armazenada em {@link #savedInstances}. Assim, múltiplos componentes Swing
 * (como o mapa principal e a miniatura do {@link NotificationPane}) reutilizam exatamente
 * os mesmos objetos {@link Image} em memória sem recarregar nem duplicar texturas.
 *
 * <p>Para maximizar o desempenho de pintura em {@link Graphics2D}, cada tile recortado da
 * folha de sprites ({@code tiles.png}) é convertido em uma {@link BufferedImage} compatível
 * com a {@link GraphicsConfiguration} do monitor atual ({@code createCompatibleImage}),
 * reduzindo conversões de formato de pixel em tempo de renderização.
 */
public class TileImages
{
	/** Largura de cada tile em pixels para esta instância (nível de zoom). */
	final int TILE_WIDTH;
	/** Altura de cada tile em pixels para esta instância (nível de zoom). */
	final int TILE_HEIGHT;
	/** Vetor indexado pelo identificador do tile contendo todas as imagens pré-recortadas. */
	Image [] images;
	/** Mapa de sprites indexado por tipo ({@link SpriteKind}) e número do quadro de animação. */
	Map<SpriteKind, Map<Integer, Image> > spriteImages;

	/**
	 * Construtor privado: carrega e recorta o atlas de tiles e todos os quadros de sprites
	 * correspondentes ao tamanho solicitado.
	 *
	 * @param size dimensão (largura e altura em pixels) de cada tile
	 */
	private TileImages(int size)
	{
		this.TILE_WIDTH = size;
		this.TILE_HEIGHT = size;

		this.images = loadTileImages("/"+size+"x"+size+"/tiles.png", size);
		loadSpriteImages();
	}

	/** Cache estático (Flyweight) que associa cada tamanho de tile à sua única instância carregada. */
	static Map<Integer,TileImages> savedInstances = new HashMap<Integer,TileImages>();

	/**
	 * Obtém a instância compartilhada de {@link TileImages} para o tamanho de tile informado,
	 * criando-a e armazenando-a em cache sob demanda (lazy initialization).
	 *
	 * @param size tamanho do tile em pixels (ex.: 16)
	 * @return instância em cache contendo os tiles e sprites na escala solicitada
	 */
	public static TileImages getInstance(int size)
	{
		if (!savedInstances.containsKey(size)) {
			savedInstances.put(size, new TileImages(size));
		}
		return savedInstances.get(size);
	}

	/**
	 * Retorna a imagem correspondente a uma célula do mapa.
	 *
	 * <p>Aplica a máscara {@code LOMASK} para descartar os bits de estado (como energia,
	 * condutividade ou queimável) e extrair apenas o índice visual do tile.
	 *
	 * @param cell valor bruto da célula do mapa no motor {@link Micropolis}
	 * @return objeto {@link Image} compartilhado para desenho no mapa
	 */
	public Image getTileImage(int cell)
	{
		int tile = (cell & LOMASK) % images.length;
		return images[tile];
	}

	/**
	 * Carrega a folha vertical de tiles ({@code tiles.png}) e a fatia em imagens individuais
	 * compatíveis com o dispositivo gráfico nativo.
	 *
	 * @param resourceName caminho do recurso no classpath (ex.: {@code /16x16/tiles.png})
	 * @param srcSize tamanho (largura e altura) de cada fatia na imagem de origem
	 * @return vetor com todas as imagens de tiles prontas para desenho rápido
	 */
	private Image [] loadTileImages(String resourceName, int srcSize)
	{
		URL iconUrl = TileImages.class.getResource(resourceName);
		Image refImage = new ImageIcon(iconUrl).getImage();

		// Obtém a configuração gráfica da tela para criar imagens aceleradas por hardware
		GraphicsEnvironment env = GraphicsEnvironment.getLocalGraphicsEnvironment();
		GraphicsDevice dev = env.getDefaultScreenDevice();
		GraphicsConfiguration conf = dev.getDefaultConfiguration();

		// A folha de tiles é uma tira vertical: cada bloco ocupa uma faixa de srcSize pixels de altura
		Image [] images = new Image[refImage.getHeight(null) / srcSize];
		for (int i = 0; i < images.length; i++)
		{
			BufferedImage bi = conf.createCompatibleImage(TILE_WIDTH, TILE_HEIGHT, Transparency.OPAQUE);
			Graphics2D gr = bi.createGraphics();
			gr.drawImage(refImage, 0, 0, TILE_WIDTH, TILE_HEIGHT,
				0, i * srcSize,
				0 + srcSize, i * srcSize + srcSize,
				null);
			
			images[i] = bi;
		}
		return images;
	}

	/**
	 * Recupera a imagem em cache de um quadro específico de um sprite dinâmico
	 * (como trem, helicóptero, avião, navio, tornado ou monstro).
	 *
	 * @param kind tipo do sprite
	 * @param frameNumber índice base-0 do quadro de animação
	 * @return imagem do sprite ou {@code null} se o quadro não existir
	 */
	public Image getSpriteImage(SpriteKind kind, int frameNumber)
	{
		return spriteImages.get(kind).get(frameNumber);
	}

	/**
	 * Pré-carrega em {@link #spriteImages} todos os quadros de animação de cada {@link SpriteKind}.
	 */
	private void loadSpriteImages()
	{
		spriteImages = new EnumMap<SpriteKind, Map<Integer,Image> >(SpriteKind.class);
		for (SpriteKind kind : SpriteKind.values())
		{
			HashMap<Integer,Image> imgs = new HashMap<Integer,Image>();
			for (int i = 0; i < kind.numFrames; i++) {
				Image img = loadSpriteImage(kind, i);
				if (img != null) {
					imgs.put(i, img);
				}
			}
			spriteImages.put(kind, imgs);
		}
	}

	/**
	 * Carrega um quadro individual de sprite, priorizando uma arte específica para o tamanho
	 * de tile atual e recorrendo ao redimensionamento via {@link Graphics2D} a partir da
	 * imagem base (escala 16x16) quando não há arquivo dedicado.
	 *
	 * @param kind tipo do sprite
	 * @param frameNo índice base-0 do quadro de animação
	 * @return imagem translúcida do sprite na escala atual, ou {@code null} se ausente
	 */
	Image loadSpriteImage(SpriteKind kind, int frameNo)
	{
		String resourceName = "/obj"+kind.objectId+"-"+frameNo;

		// Primeiro tenta carregar uma imagem dedicada exatamente ao tamanho de tile atual
		URL iconUrl = TileImages.class.getResource(resourceName+"_"+TILE_WIDTH+"x"+TILE_HEIGHT+".png");
		if (iconUrl != null) {
			return new ImageIcon(iconUrl).getImage();
		}

		// Caso não exista versão dedicada, busca o recurso padrão (projetado para tiles 16x16)
		iconUrl = TileImages.class.getResource(resourceName+".png");
		if (iconUrl == null)
			return null;

		if (TILE_WIDTH==16 && TILE_HEIGHT==16) {
			return new ImageIcon(iconUrl).getImage();
		}

		// Redimensiona a imagem base proporcionalmente à razão TILE_WIDTH/16 usando buffer translúcido
		ImageIcon ii = new ImageIcon(iconUrl);
		int destWidth = ii.getIconWidth() * TILE_WIDTH / 16;
		int destHeight = ii.getIconHeight() * TILE_HEIGHT / 16;

		GraphicsEnvironment env = GraphicsEnvironment.getLocalGraphicsEnvironment();
		GraphicsDevice dev = env.getDefaultScreenDevice();
		GraphicsConfiguration conf = dev.getDefaultConfiguration();
		BufferedImage bi = conf.createCompatibleImage(destWidth, destHeight, Transparency.TRANSLUCENT);
		Graphics2D gr = bi.createGraphics();

		gr.drawImage(ii.getImage(),
			0, 0, destWidth, destHeight,
			0, 0,
			ii.getIconWidth(), ii.getIconHeight(),
			null);
		return bi;
	}

}

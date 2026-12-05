// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Representa uma área retangular no espaço de coordenadas (em tiles) da cidade.
 * <p>
 * Esta classe é funcionalmente equivalente à classe {@code java.awt.Rectangle},
 * mas foi implementada de forma independente para manter o motor de simulação
 * portável a edições e ambientes Java que não possuem o pacote AWT.
 */
public class CityRect
{
	/** Coordenada X (coluna) do canto superior esquerdo do retângulo. */
	public int x;

	/** Coordenada Y (linha) do canto superior esquerdo do retângulo. */
	public int y;

	/** Largura do retângulo, em número de tiles. */
	public int width;

	/** Altura do retângulo, em número de tiles. */
	public int height;

	/**
	 * Construtor padrão que inicializa um retângulo vazio na origem
	 * ({@code x=0, y=0, width=0, height=0}).
	 */
	public CityRect()
	{
	}

	/**
	 * Construtor que inicializa o retângulo com posição e dimensões explícitas.
	 *
	 * @param x      coordenada X do canto superior esquerdo.
	 * @param y      coordenada Y do canto superior esquerdo.
	 * @param width  largura do retângulo em tiles.
	 * @param height altura do retângulo em tiles.
	 */
	public CityRect(int x, int y, int width, int height)
	{
		this.x = x;
		this.y = y;
		this.width = width;
		this.height = height;
	}

	/**
	 * Compara este retângulo com outro objeto quanto à igualdade estrutural
	 * (mesmos {@code x}, {@code y}, {@code width} e {@code height}).
	 *
	 * @param obj objeto a comparar.
	 * @return {@code true} se {@code obj} for um {@link CityRect} com os mesmos
	 *         valores de posição e tamanho; caso contrário, {@code false}.
	 */
	@Override
	public boolean equals(Object obj)
	{
		if (obj instanceof CityRect) {
			CityRect rhs = (CityRect)obj;
			return this.x == rhs.x &&
				this.y == rhs.y &&
				this.width == rhs.width &&
				this.height == rhs.height;
		}
		else {
			return false;
		}
	}

	/**
	 * Retorna uma representação textual legível do retângulo no formato
	 * {@code [x,y,widthxheight]} (útil para depuração e logs).
	 *
	 * @return string descrevendo posição e dimensões do retângulo.
	 */
	@Override
	public String toString()
	{
		return "["+x+","+y+","+width+"x"+height+"]";
	}
}

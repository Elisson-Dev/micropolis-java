// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Encapsula a largura ({@code width}) e a altura ({@code height}), em número
 * de tiles, de uma seção retangular de uma cidade ou de uma edificação do
 * Micropolis (por exemplo, uma zona residencial {@code 3x3} ou um estádio
 * {@code 4x4}).
 * <p>
 * Evita dependência de {@code java.awt.Dimension} dentro do motor de simulação.
 */
public class CityDimension
{
	/** Largura em número de tiles (eixo horizontal). */
	public int width;

	/** Altura em número de tiles (eixo vertical). */
	public int height;

	/**
	 * Constrói um objeto de dimensão com a largura e a altura especificadas.
	 *
	 * @param width  largura em tiles.
	 * @param height altura em tiles.
	 */
	public CityDimension(int width, int height)
	{
		this.width = width;
		this.height = height;
	}

	/**
	 * Calcula o código hash combinando largura e altura, mantendo consistência
	 * com {@link #equals(Object)}.
	 *
	 * @return código hash correspondente a esta dimensão.
	 */
	@Override
	public int hashCode()
	{
		return width*33+height;
	}

	/**
	 * Compara esta dimensão com outro objeto quanto à igualdade de largura e
	 * altura.
	 *
	 * @param obj objeto a comparar.
	 * @return {@code true} se {@code obj} for um {@link CityDimension} com os
	 *         mesmos valores de {@code width} e {@code height}.
	 */
	@Override
	public boolean equals(Object obj)
	{
		if (obj instanceof CityDimension) {
			CityDimension rhs = (CityDimension) obj;
			return this.width == rhs.width && this.height == rhs.height;
		}
		else {
			return false;
		}
	}

	/**
	 * Retorna a dimensão formatada como {@code LARGURAxALTURA} (por exemplo, {@code 3x3}).
	 *
	 * @return representação textual desta dimensão.
	 */
	@Override
	public String toString()
	{
		return width+"x"+height;
	}
}

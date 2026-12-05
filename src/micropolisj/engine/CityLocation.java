// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Representa um par de coordenadas {@code (x, y)} de um tile específico no
 * mapa da cidade.
 * <p>
 * Assim como {@link CityDimension} e {@link CityRect}, evita dependência de
 * classes gráficas como {@code java.awt.Point} no núcleo do motor.
 */
public class CityLocation
{
	/**
	 * Coordenada horizontal (X) da localização no mapa.
	 * Valores crescentes de X avançam para o Leste (direita), e valores
	 * decrescentes avançam para o Oeste (esquerda).
	 */
	public int x;

	/**
	 * Coordenada vertical (Y) da localização no mapa.
	 * Valores crescentes de Y avançam para o Sul (baixo), e valores
	 * decrescentes avançam para o Norte (cima).
	 */
	public int y;

	/**
	 * Constrói e inicializa uma localização com as coordenadas informadas.
	 *
	 * @param x coordenada X (coluna do tile).
	 * @param y coordenada Y (linha do tile).
	 */
	public CityLocation(int x, int y)
	{
		this.x = x;
		this.y = y;
	}

	/**
	 * Calcula um código hash combinando as coordenadas {@code x} e {@code y},
	 * permitindo o uso seguro de {@link CityLocation} como chave em coleções
	 * baseadas em hash (como {@code HashMap} e {@code HashSet}).
	 *
	 * @return valor de hash calculado a partir de {@code x} e {@code y}.
	 */
	@Override
	public int hashCode()
	{
		return x*33+y;
	}

	/**
	 * Verifica se outro objeto representa a mesma coordenada {@code (x, y)}.
	 *
	 * @param obj objeto a comparar.
	 * @return {@code true} se {@code obj} for uma instância de
	 *         {@link CityLocation} com os mesmos {@code x} e {@code y}.
	 */
	@Override
	public boolean equals(Object obj)
	{
		if (obj instanceof CityLocation) {
			CityLocation rhs = (CityLocation)obj;
			return this.x == rhs.x && this.y == rhs.y;
		}
		else {
			return false;
		}
	}

	/**
	 * Retorna a coordenada formatada como {@code (x,y)}.
	 *
	 * @return representação textual do par de coordenadas.
	 */
	@Override
	public String toString()
	{
		return "("+x+","+y+")";
	}
}

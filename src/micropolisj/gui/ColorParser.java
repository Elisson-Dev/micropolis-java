// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.gui;

import java.awt.Color;

/**
 * Utilitário de conversão de strings de cor em objetos {@link Color} do AWT/Swing.
 *
 * <p>Suporta os formatos CSS mais usados nos arquivos de recursos ({@code ResourceBundle})
 * da interface gráfica do MicropolisJ:
 * <ul>
 *   <li>Hexadecimal RGB de 6 dígitos: {@code #RRGGBB}</li>
 *   <li>Funcional RGBA com alfa normalizado entre 0.0 e 1.0: {@code rgba(r,g,b,a)}</li>
 * </ul>
 *
 * <p>É uma classe utilitária pura (construtor privado), utilizada por componentes Swing
 * como {@link MicropolisDrawingArea}, {@link GraphsPane} e {@link NotificationPane}
 * para estilizar cursores de ferramentas, linhas de gráficos e cabeçalhos de alertas.
 */
public class ColorParser
{
	/** Construtor privado para impedir a instanciação desta classe utilitária. */
	private ColorParser() {}

	/**
	 * Interpreta uma representação textual de cor e retorna o objeto {@link Color} correspondente.
	 *
	 * @param str string no formato {@code #RRGGBB} ou {@code rgba(r,g,b,a)}
	 * @return instância de {@link Color} pronta para uso em {@code Graphics}/{@code Graphics2D}
	 * @throws Error se o formato da string não corresponder a nenhum dos padrões suportados
	 */
	static Color parseColor(String str)
	{
		if (str.startsWith("#") && str.length() == 7) {
			// Converte os 6 dígitos hexadecimais (RRGGBB) em um inteiro RGB opaco
			return new Color(Integer.parseInt(str.substring(1), 16));
		}
		else if (str.startsWith("rgba(") && str.endsWith(")")) {
			// Extrai os 4 componentes separados por vírgula: R, G, B (0-255) e alfa (0.0-1.0)
			String [] parts = str.substring(5,str.length()-1).split(",");
			int r = Integer.parseInt(parts[0]);
			int g = Integer.parseInt(parts[1]);
			int b = Integer.parseInt(parts[2]);
			double aa = Double.parseDouble(parts[3]);
			// Converte o canal alfa fracionário para o intervalo inteiro [0, 255]
			int a = Math.min(255, (int)Math.floor(aa*256.0));
			return new Color(r,g,b,a);
		}
		else {
			throw new Error("invalid color format: "+str);
		}
	}
}

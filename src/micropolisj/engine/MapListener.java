// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

/**
 * Interface de ouvinte (padrão Observer) para receber notificações sempre que
 * ocorre uma alteração no mapa da cidade ou nos sprites em movimento.
 * <p>
 * Utilizada principalmente pelas visões de mapa e minimapa da interface gráfica
 * para redesenhar apenas as regiões afetadas (ou o mapa inteiro, quando necessário),
 * mantendo o motor {@link Micropolis} desacoplado da camada de exibição.
 */
public interface MapListener
{
	/**
	 * Invocado sempre que os dados de uma camada de sobreposição (overlay)
	 * específica são recalculados pela simulação.
	 *
	 * @param overlayDataType tipo de camada de sobreposição cujos dados foram
	 *                        atualizados (por exemplo, crime, poluição ou tráfego).
	 */
	void mapOverlayDataChanged(MapState overlayDataType);

	/**
	 * Invocado quando um sprite (como trem, avião, helicóptero, navio,
	 * tornado ou monstro) se move ou muda de estado/quadro de animação.
	 *
	 * @param sprite o sprite que sofreu movimentação ou atualização.
	 */
	void spriteMoved(Sprite sprite);

	/**
	 * Invocado quando um único tile do mapa é alterado, incluindo transições
	 * de quadros de animação, construção, demolição ou energia.
	 *
	 * @param xpos coordenada X (coluna) do tile alterado.
	 * @param ypos coordenada Y (linha) do tile alterado.
	 */
	void tileChanged(int xpos, int ypos);

	/**
	 * Invocado quando o mapa inteiro sofreu uma mudança abrangente (como ao
	 * carregar uma cidade ou gerar um novo terreno) e precisa ser totalmente
	 * relido e renderizado novamente.
	 */
	void wholeMapChanged();
}

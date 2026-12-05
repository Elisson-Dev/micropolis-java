// This file is part of MicropolisJ.
// Copyright (C) 2013 Jason Long
// Portions Copyright (C) 1989-2007 Electronic Arts Inc.
//
// MicropolisJ is free software; you can redistribute it and/or modify
// it under the terms of the GNU GPLv3, with additional terms.
// See the README file, included in this distribution, for details.

package micropolisj.engine;

import static micropolisj.engine.TileConstants.*;

/**
 * Subclasse de {@link ToolStroke} especializada na ferramenta trator/demolidora
 * ({@link MicropolisTool#BULLDOZER}), instanciada pelo Factory Method
 * {@link MicropolisTool#beginStroke}.
 *
 * <p>A demolição ocorre em <b>duas passadas</b> sobre a área selecionada para
 * lidar corretamente tanto com tiles isolados (árvores, escombros, estradas,
 * pontes, fios, trilhos) quanto com <b>zonas e edifícios multi-tile</b> (3x3,
 * 4x4 e 6x6):</p>
 * <ol>
 *   <li>Primeira passada ({@link #dozeField}): remove tiles individuais
 *       demolíveis, restaurando {@code RIVER} em estruturas sobre a água ou
 *       {@code DIRT} em terra firme, e reconecta os vizinhos com
 *       {@link #fixZone(ToolEffectIfc)}.</li>
 *   <li>Segunda passada ({@link #dozeZone}): localiza tiles marcados como
 *       centro de zona ({@code isZoneCenter}) e demole toda a pegada
 *       {@code w x h} da construção de uma só vez, convertendo-a em escombros
 *       ({@code TINYEXP}) e emitindo um som de explosão proporcional ao porte
 *       da edificação.</li>
 * </ol>
 */
class Bulldozer extends ToolStroke
{
	Bulldozer(Micropolis city, int xpos, int ypos)
	{
		super(city, MicropolisTool.BULLDOZER, xpos, ypos);
	}

	/**
	 * Executa as duas varreduras de demolição (tiles simples e depois centros
	 * de zonas multi-tile) dentro do retângulo selecionado.
	 */
	@Override
	protected void applyArea(ToolEffectIfc eff)
	{
		CityRect b = getBounds();

		// 1ª passada: varre a área selecionada em busca de escombros, floresta, estradas, etc.
		for (int y = 0; y < b.height; y++) {
			for (int x = 0; x < b.width; x++) {

				ToolEffectIfc subEff = new TranslatedToolEffect(eff, b.x+x, b.y+y);
				if (city.isTileDozeable(subEff)) {

					dozeField(subEff);
				}

			}
		}

		// 2ª passada: varre a área em busca de centros de zonas multi-tile para demolição completa
		for (int y = 0; y < b.height; y++) {
			for (int x = 0; x < b.width; x++) {

				if (isZoneCenter(eff.getTile(b.x+x,b.y+y))) {
					dozeZone(new TranslatedToolEffect(eff, b.x+x, b.y+y));
				}
			}
		}
	}

	/**
	 * Demole integralmente uma zona ou edifício multi-tile cujo tile central
	 * está em {@code (0, 0)}.
	 *
	 * <p>No Micropolis, o tile central de toda zona (3x3, 4x4 ou 6x6) localiza-se
	 * sempre no deslocamento {@code (+1, +1)} a partir do canto superior
	 * esquerdo da construção. Por isso, {@link #putRubble} recebe um
	 * {@link TranslatedToolEffect} deslocado em {@code (-1, -1)}, alinhando a
	 * varredura {@code 0..width-1} x {@code 0..height-1} exatamente à pegada
	 * completa da edificação.</p>
	 */
	void dozeZone(ToolEffectIfc eff)
	{
		int currTile = eff.getTile(0, 0);

		// O bit de centro de zona deve estar ativo neste tile
		assert isZoneCenter(currTile);

		CityDimension dim = getZoneSizeFor(currTile);
		assert dim != null;
		assert dim.width >= 3;
		assert dim.height >= 3;

		eff.spend(1);

		// Emite som de explosão proporcional à área da zona demolida:
		// zonas maiores (4x4, 6x6) produzem explosões mais graves/intensas
		if (dim.width * dim.height < 16) {
			eff.makeSound(0, 0, Sound.EXPLOSION_HIGH);
		}
		else if (dim.width * dim.height < 36) {
			eff.makeSound(0, 0, Sound.EXPLOSION_LOW);
		}
		else {
			eff.makeSound(0, 0, Sound.EXPLOSION_BOTH);
		}

		putRubble(new TranslatedToolEffect(eff, -1, -1), dim.width, dim.height);
		return;
	}

	/**
	 * Demole um único tile simples em {@code (0, 0)}, substituindo estruturas
	 * sobre água (pontes, túneis, cabos subaquáticos) por {@code RIVER} e
	 * estruturas em terra por {@code DIRT}, reajustando as conexões dos
	 * vizinhos via {@link #fixZone(ToolEffectIfc)} e cobrando $1.
	 */
	void dozeField(ToolEffectIfc eff)
	{
		int tile = eff.getTile(0, 0);

		if (isOverWater(tile))
		{
			// Demolindo estrutura sobre a água: restaura água (RIVER)
			eff.setTile(0, 0, RIVER);
		}
		else
		{
			// Demolindo em terra firme: restaura terra limpa (DIRT)
			eff.setTile(0, 0, DIRT);
		}

		fixZone(eff);
		eff.spend(1);
		return;
	}

	/**
	 * Preenche a pegada {@code w x h} de uma zona demolida (a partir do seu
	 * canto superior esquerdo local {@code (0, 0)}) com tiles de escombros
	 * ({@code TINYEXP} + 0..2), preservando tiles vazios ({@code CLEAR}),
	 * radiação ({@code RADTILE}) e terra já limpa ({@code DIRT}).
	 *
	 * <p>Ao final, chama {@link #fixBorder(ToolEffectIfc, int, int)} para
	 * recalcular conexões de estradas, trilhos e fios ao redor do perímetro.</p>
	 */
	void putRubble(ToolEffectIfc eff, int w, int h)
	{
		for (int yy = 0; yy < h; yy++) {
			for (int xx = 0; xx < w; xx++) {
				int tile = eff.getTile(xx,yy);
				if (tile == CLEAR)
					continue;

				if (tile != RADTILE && tile != DIRT) {
					int z = inPreview ? 0 : city.PRNG.nextInt(3);
					int nTile = TINYEXP + z;
					eff.setTile(xx, yy, nTile);
				}
			}
		}
		fixBorder(eff, w, h);
	}
}

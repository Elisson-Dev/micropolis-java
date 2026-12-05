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
 * Subclasse de {@link ToolStroke} responsável pelas ferramentas de redes
 * lineares de 1x1 tile: estradas ({@link MicropolisTool#ROADS}), ferrovias
 * ({@link MicropolisTool#RAIL}) e linhas de energia ({@link MicropolisTool#WIRE}),
 * instanciada pelo Factory Method {@link MicropolisTool#beginStroke}.
 *
 * <p>Principais regras implementadas nesta classe:</p>
 * <ul>
 *   <li><b>Traço estritamente linear ({@link #getBounds()}):</b> restringe o
 *       arrasto a uma linha horizontal ou vertical de espessura 1 tile,
 *       escolhendo o eixo com maior deslocamento absoluto.</li>
 *   <li><b>Propagação bidirecional ({@link #applyArea}):</b> alterna varreduras
 *       para frente ({@link #applyForward}) e para trás ({@link #applyBackward})
 *       até estabilizar. Isso é indispensável para travessias sobre água
 *       (pontes, túneis ferroviários e cabos subaquáticos), pois cada segmento
 *       sobre água exige um segmento compatível já construído em uma das
 *       extremidades adjacentes — a alternância permite que a travessia avance
 *       a partir de qualquer margem.</li>
 *   <li><b>Cruzamentos e conexões automáticas:</b> {@link #layRoad},
 *       {@link #layRail} e {@link #layWire} detectam sobreposições ortogonais
 *       (ex.: estrada cruzando fiação ou trilho) e travessias aquáticas, e em
 *       seguida acionam {@link ToolStroke#fixZone(ToolEffectIfc)} para aplicar
 *       as máscaras de vizinhança de 4 bits sobre o tile e seus 4 vizinhos
 *       cardinais.</li>
 * </ul>
 */
class RoadLikeTool extends ToolStroke
{
	RoadLikeTool(Micropolis city, MicropolisTool tool, int xpos, int ypos)
	{
		super(city, tool, xpos, ypos);
	}

	/**
	 * Aplica a ferramenta repetidamente em passadas alternadas (frente e trás)
	 * até que nenhuma nova alteração ocorra no segmento.
	 *
	 * <p>Como {@link ToolEffect#getTile} lê as próprias escritas já registradas
	 * na transação, cada passada enxerga os tiles colocados anteriormente,
	 * permitindo que pontes, túneis e cabos subaquáticos se estendam a partir
	 * de qualquer extremidade conectada.</p>
	 */
	@Override
	protected void applyArea(ToolEffectIfc eff)
	{
		for (;;) {
			if (!applyForward(eff)) {
				break;
			}
			if (!applyBackward(eff)) {
				break;
			}
		}
	}

	/**
	 * Varre o retângulo linear do fim para o início, tentando construir em cada
	 * tile por meio de {@link TranslatedToolEffect}.
	 *
	 * @return {@code true} se ao menos um tile foi modificado nesta passada
	 */
	boolean applyBackward(ToolEffectIfc eff)
	{
		boolean anyChange = false;

		CityRect b = getBounds();
		for (int i = b.height - 1; i >= 0; i--) {
			for (int j = b.width - 1; j >= 0; j--) {
				TranslatedToolEffect tte = new TranslatedToolEffect(eff, b.x+j, b.y+i);
				// Nota: o operador || em curto-circuito interrompe novas chamadas nesta
				// passada assim que um tile muda; o laço em applyArea continua até convergir.
				anyChange = anyChange || applySingle(tte);
			}
		}
		return anyChange;
	}

	/**
	 * Varre o retângulo linear do início para o fim, tentando construir em cada
	 * tile por meio de {@link TranslatedToolEffect}.
	 *
	 * @return {@code true} se ao menos um tile foi modificado nesta passada
	 */
	boolean applyForward(ToolEffectIfc eff)
	{
		boolean anyChange = false;

		CityRect b = getBounds();
		for (int i = 0; i < b.height; i++) {
			for (int j = 0; j < b.width; j++) {
				TranslatedToolEffect tte = new TranslatedToolEffect(eff, b.x+j, b.y+i);
				// Mesmo comportamento em curto-circuito de applyBackward.
				anyChange = anyChange || applySingle(tte);
			}
		}
		return anyChange;
	}

	/**
	 * Restringe os limites do arrasto a uma linha reta de largura 1 (vertical)
	 * ou altura 1 (horizontal), conforme o eixo de maior deslocamento.
	 */
	@Override
	public CityRect getBounds()
	{
		// Restringe o retângulo para ter largura OU altura igual a 1 tile.

		assert tool.getWidth() == 1;
		assert tool.getHeight() == 1;

		if (Math.abs(xdest-xpos) >= Math.abs(ydest-ypos)) {
			// linha horizontal
			CityRect r = new CityRect();
			r.x = Math.min(xpos, xdest);
			r.width = Math.abs(xdest-xpos) + 1;
			r.y = ypos;
			r.height = 1;
			return r;
		}
		else {
			// linha vertical
			CityRect r = new CityRect();
			r.x = xpos;
			r.width = 1;
			r.y = Math.min(ypos, ydest);
			r.height = Math.abs(ydest-ypos) + 1;
			return r;
		}
	}

	/**
	 * Despacha a aplicação em um único tile {@code (0, 0)} para o método
	 * específico de ferrovia, estrada ou fiação elétrica.
	 */
	boolean applySingle(ToolEffectIfc eff)
	{
		switch (tool)
		{
		case RAIL:
			return applyRailTool(eff);

		case ROADS:
			return applyRoadTool(eff);

		case WIRE:
			return applyWireTool(eff);

		default:
			throw new Error("Unexpected tool: " + tool);
		}
	}

	/** Tenta assentar um trilho em {@code (0, 0)} e recalcula as conexões vizinhas. */
	boolean applyRailTool(ToolEffectIfc eff)
	{
		if (layRail(eff)) {
			fixZone(eff);
			return true;
		}
		else {
			return false;
		}
	}

	/** Tenta assentar uma estrada em {@code (0, 0)} e recalcula as conexões vizinhas. */
	boolean applyRoadTool(ToolEffectIfc eff)
	{
		if (layRoad(eff)) {
			fixZone(eff);
			return true;
		}
		else {
			return false;
		}
	}

	/** Tenta assentar fiação elétrica em {@code (0, 0)} e recalcula as conexões vizinhas. */
	boolean applyWireTool(ToolEffectIfc eff)
	{
		if (layWire(eff)) {
			fixZone(eff);
			return true;
		}
		else {
			return false;
		}
	}

	/**
	 * Regras de assentamento de ferrovia em {@code (0, 0)}:
	 * <ul>
	 *   <li><b>Sobre água ({@code RIVER}, {@code REDGE}, {@code CHANNEL}):</b>
	 *       constrói trilho sobre/sob a água ({@code HRAIL} ou {@code VRAIL}) ao
	 *       custo de $100, exigindo um trilho compatível ao Leste, Oeste, Sul ou
	 *       Norte para definir a orientação.</li>
	 *   <li><b>Sobre linha de energia ou estrada:</b> cria o respectivo tile de
	 *       cruzamento ({@code RAILVPOWERH}, {@code RAILHPOWERV},
	 *       {@code VRAILROAD} ou {@code HRAILROAD}).</li>
	 *   <li><b>Sobre terra (ou obstáculo auto-demolível):</b> coloca o trilho
	 *       base {@code LHRAIL} (que {@link #fixZone} ajustará via máscara de
	 *       vizinhança) ao custo de $20 (+$1 se houver auto-demolição).</li>
	 * </ul>
	 */
	private boolean layRail(ToolEffectIfc eff)
	{
		final int RAIL_COST = 20;
		final int TUNNEL_COST = 100;

		int cost = RAIL_COST;

		char tile = (char) eff.getTile(0, 0);
		// Remove variações de tráfego em estradas para facilitar a comparação de tipo
		tile = neutralizeRoad(tile);

		switch (tile)
		{
		case RIVER:		// trilho sobre água (túnel/ponte ferroviária)
		case REDGE:
		case CHANNEL:

			cost = TUNNEL_COST;

			// verifica vizinho a leste para continuar segmento horizontal
			{
				char eTile = neutralizeRoad(eff.getTile(1, 0));
				if (eTile == RAILHPOWERV ||
					eTile == HRAIL ||
					(eTile >= LHRAIL && eTile <= HRAILROAD))
				{
					eff.setTile(0, 0, HRAIL);
					break;
				}
			}

			// verifica vizinho a oeste para continuar segmento horizontal
			{
				char wTile = neutralizeRoad(eff.getTile(-1, 0));
				if (wTile == RAILHPOWERV ||
					wTile == HRAIL ||
					(wTile > VRAIL && wTile < VRAILROAD))
				{
					eff.setTile(0, 0, HRAIL);
					break;
				}
			}

			// verifica vizinho ao sul para continuar segmento vertical
			{
				char sTile = neutralizeRoad(eff.getTile(0, 1));
				if (sTile == RAILVPOWERH ||
					sTile == VRAILROAD ||
					(sTile > HRAIL && sTile < HRAILROAD))
				{
					eff.setTile(0, 0, VRAIL);
					break;
				}
			}

			// verifica vizinho ao norte para continuar segmento vertical
			{
				char nTile = neutralizeRoad(eff.getTile(0, -1));
				if (nTile == RAILVPOWERH ||
					nTile == VRAILROAD ||
					(nTile > HRAIL && nTile < HRAILROAD))
				{
					eff.setTile(0, 0, VRAIL);
					break;
				}
			}

			// não é possível iniciar trilho isolado no meio da água
			return false;

		case LHPOWER: // trilho vertical cruzando fio horizontal
			eff.setTile(0, 0, RAILVPOWERH);
			break;

		case LVPOWER: // trilho horizontal cruzando fio vertical
			eff.setTile(0, 0, RAILHPOWERV);
			break;

		case TileConstants.ROADS:	// trilho vertical cruzando estrada horizontal (caso 1)
			eff.setTile(0, 0, VRAILROAD);
			break;

		case ROADS2:	// trilho horizontal cruzando estrada vertical (caso 2)
			eff.setTile(0, 0, HRAILROAD);
			break;

		default:
			if (tile != DIRT) {
				if (city.autoBulldoze && canAutoBulldozeRRW(tile)) {
					cost += 1; // taxa extra de auto-demolição
				}
				else {
					// obstáculo impede a construção do trilho
					return false;
				}
			}

			// trilho sobre terra limpa; fixZone definirá a forma exata pelas conexões
			eff.setTile(0, 0, LHRAIL);
			break;
		}

		eff.spend(cost);
		return true;
	}

	/**
	 * Regras de assentamento de estrada em {@code (0, 0)}:
	 * <ul>
	 *   <li><b>Sobre água ({@code RIVER}, {@code REDGE}, {@code CHANNEL}):</b>
	 *       constrói ponte ({@code HBRIDGE} ou {@code VBRIDGE}) ao custo de $50,
	 *       exigindo uma estrada ou ponte compatível em um dos 4 vizinhos
	 *       cardinais.</li>
	 *   <li><b>Sobre linha de energia ou ferrovia:</b> cria o tile de cruzamento
	 *       correspondente ({@code VROADPOWER}, {@code HROADPOWER},
	 *       {@code HRAILROAD} ou {@code VRAILROAD}).</li>
	 *   <li><b>Sobre terra (ou obstáculo auto-demolível):</b> posiciona uma
	 *       estrada básica ({@code TileConstants.ROADS}) ao custo de $10 (+$1 se
	 *       houver auto-demolição), deixando o formato final para
	 *       {@link #fixZone}.</li>
	 * </ul>
	 */
	private boolean layRoad(ToolEffectIfc eff)
	{
		final int ROAD_COST = 10;
		final int BRIDGE_COST = 50;

		int cost = ROAD_COST;

		char tile = (char) eff.getTile(0, 0);
		switch (tile)
		{
		case RIVER:		// estrada sobre água
		case REDGE:
		case CHANNEL:	// verifica se é possível construir ponte a partir de um vizinho

			cost = BRIDGE_COST;

			// verifica vizinho a leste para ponte horizontal
			{
				char eTile = neutralizeRoad(eff.getTile(1, 0));
				if (eTile == VRAILROAD ||
					eTile == HBRIDGE ||
					(eTile >= TileConstants.ROADS && eTile <= HROADPOWER))
				{
					eff.setTile(0, 0, HBRIDGE);
					break;
				}
			}

			// verifica vizinho a oeste para ponte horizontal
			{
				char wTile = neutralizeRoad(eff.getTile(-1, 0));
				if (wTile == VRAILROAD ||
					wTile == HBRIDGE ||
					(wTile >= TileConstants.ROADS && wTile <= INTERSECTION))
				{
					eff.setTile(0, 0, HBRIDGE);
					break;
				}
			}

			// verifica vizinho ao sul para ponte vertical
			{
				char sTile = neutralizeRoad(eff.getTile(0, 1));
				if (sTile == HRAILROAD ||
					sTile == VROADPOWER ||
					(sTile >= VBRIDGE && sTile <= INTERSECTION))
				{
					eff.setTile(0, 0, VBRIDGE);
					break;
				}
			}

			// verifica vizinho ao norte para ponte vertical
			{
				char nTile = neutralizeRoad(eff.getTile(0, -1));
				if (nTile == HRAILROAD ||
					nTile == VROADPOWER ||
					(nTile >= VBRIDGE && nTile <= INTERSECTION))
				{
					eff.setTile(0, 0, VBRIDGE);
					break;
				}
			}

			// não é possível construir estrada isolada sobre a água
			return false;

		case LHPOWER: // estrada vertical cruzando fio horizontal
			eff.setTile(0, 0, VROADPOWER);
			break;

		case LVPOWER: // estrada horizontal cruzando fio vertical (#2)
			eff.setTile(0, 0, HROADPOWER);
			break;

		case LHRAIL: // estrada cruzando ferrovia horizontal
			eff.setTile(0, 0, HRAILROAD);
			break;

		case LVRAIL: // estrada cruzando ferrovia vertical (#2)
			eff.setTile(0, 0, VRAILROAD);
			break;

		default:
			if (tile != DIRT) {
				if (city.autoBulldoze && canAutoBulldozeRRW(tile)) {
					cost += 1; // taxa extra de auto-demolição
				}
				else {
					// obstáculo impede a construção da estrada
					return false;
				}
			}

			// Estrada sobre terra limpa: posiciona um tile simples e
			// deixa fixZone ajustar curvas e cruzamentos pela máscara de vizinhança.
			eff.setTile(0, 0, TileConstants.ROADS);
			break;
		}
	
		eff.spend(cost);
		return true;
	}

	/**
	 * Regras de assentamento de fiação elétrica em {@code (0, 0)}:
	 * <ul>
	 *   <li><b>Sobre água ({@code RIVER}, {@code REDGE}, {@code CHANNEL}):</b>
	 *       instala cabo subaquático ({@code VPOWER} ou {@code HPOWER}) ao custo
	 *       de $25, exigindo um tile condutor ({@code isConductive}) compatível
	 *       em um dos 4 vizinhos cardinais (excluindo orientações perpendiculares
	 *       que não se conectam).</li>
	 *   <li><b>Sobre estrada ou ferrovia:</b> cria o cruzamento aéreo apropriado
	 *       ({@code HROADPOWER}, {@code VROADPOWER}, {@code RAILHPOWERV} ou
	 *       {@code RAILVPOWERH}).</li>
	 *   <li><b>Sobre terra (ou obstáculo auto-demolível):</b> posiciona o fio
	 *       básico {@code LHPOWER} ao custo de $5 (+$1 se houver auto-demolição),
	 *       deixando {@link #fixZone} ajustar as conexões.</li>
	 * </ul>
	 */
	private boolean layWire(ToolEffectIfc eff)
	{
		final int WIRE_COST = 5;
		final int UNDERWATER_WIRE_COST = 25;

		int cost = WIRE_COST;

		char tile = (char) eff.getTile(0, 0);
		tile = neutralizeRoad(tile);

		switch (tile)
		{
		case RIVER:		// linha de energia sobre água
		case REDGE:
		case CHANNEL:

			cost = UNDERWATER_WIRE_COST;

			// verifica condutor a leste (gera segmento horizontal/VPOWER sobre água)
			{
				int tmp = eff.getTile(1, 0);
				char tmpn = neutralizeRoad(tmp);

				if (isConductive(tmp) &&
					tmpn != HROADPOWER &&
					tmpn != RAILHPOWERV &&
					tmpn != HPOWER)
				{
					eff.setTile(0, 0, VPOWER);
					break;
				}
			}

			// verifica condutor a oeste
			{
				int tmp = eff.getTile(-1, 0);
				char tmpn = neutralizeRoad(tmp);

				if (isConductive(tmp) &&
					tmpn != HROADPOWER &&
					tmpn != RAILHPOWERV &&
					tmpn != HPOWER)
				{
					eff.setTile(0, 0, VPOWER);
					break;
				}
			}

			// verifica condutor ao sul (gera segmento vertical/HPOWER sobre água)
			{
				int tmp = eff.getTile(0, 1);
				char tmpn = neutralizeRoad(tmp);

				if (isConductive(tmp) &&
					tmpn != VROADPOWER &&
					tmpn != RAILVPOWERH &&
					tmpn != VPOWER)
				{
					eff.setTile(0, 0, HPOWER);
					break;
				}
			}

			// verifica condutor ao norte
			{
				int tmp = eff.getTile(0, -1);
				char tmpn = neutralizeRoad(tmp);

				if (isConductive(tmp) &&
					tmpn != VROADPOWER &&
					tmpn != RAILVPOWERH &&
					tmpn != VPOWER)
				{
					eff.setTile(0, 0, HPOWER);
					break;
				}
			}

			// não é possível instalar cabo subaquático sem vizinho condutor compatível
			return false;

		case TileConstants.ROADS: // fiação cruzando estrada Leste/Oeste
			eff.setTile(0, 0, HROADPOWER);
			break;

		case ROADS2: // fiação cruzando estrada Norte/Sul
			eff.setTile(0, 0, VROADPOWER);
			break;

		case LHRAIL:	// fiação cruzando trilho Leste/Oeste
			eff.setTile(0, 0, RAILHPOWERV);
			break;

		case LVRAIL:	// fiação cruzando trilho Norte/Sul
			eff.setTile(0, 0, RAILVPOWERH);
			break;

		default:
			if (tile != DIRT) {
				if (city.autoBulldoze && canAutoBulldozeRRW(tile)) {
					cost += 1; // taxa extra de auto-demolição
				}
				else {
					// obstáculo impede a instalação da linha de energia
					return false;
				}
			}

			// fiação sobre terra limpa; fixZone ajustará conexões pela vizinhança
			eff.setTile(0, 0, LHPOWER);
			break;
		}

		eff.spend(cost);
		return true;
	}
}

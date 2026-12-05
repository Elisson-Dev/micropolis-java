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
 * Representa um traço (operação interativa de clique ou arrasto) de uma
 * ferramenta sobre o mapa da cidade.
 *
 * <p>Esta classe é o núcleo da arquitetura transacional (Command/Transaction)
 * do subsistema de ferramentas:</p>
 * <ul>
 *   <li>{@link #getPreview()} executa {@link #applyArea(ToolEffectIfc)} sobre um
 *       {@link ToolEffect} temporário (com {@link #inPreview} ativo para suprimir
 *       aleatoriedade visual durante o arrasto) e devolve o {@link ToolPreview}
 *       sem modificar a cidade.</li>
 *   <li>{@link #apply()} executa exatamente a mesma lógica {@link #applyArea(ToolEffectIfc)}
 *       e chama {@link ToolEffect#apply()} para validar limites e fundos antes
 *       de confirmar atomicamente as alterações no mapa real.</li>
 * </ul>
 *
 * <p>Na implementação base, {@code ToolStroke} trata ferramentas de zonas em
 * grade ({@code RESIDENTIAL}, {@code COMMERCIAL}, {@code INDUSTRIAL}) e parques
 * ({@code PARK}), além de fornecer rotinas reutilizáveis pelas subclasses
 * ({@link Bulldozer}, {@link BuildingTool} e {@link RoadLikeTool}), como o
 * posicionamento de zonas multi-tile ({@link #applyZone}) e a reconexão
 * automática de estradas, trilhos e fios por máscara de vizinhança
 * ({@link #fixZone(ToolEffectIfc)} e {@link #fixBorder(ToolEffectIfc, int, int)}).</p>
 */
public class ToolStroke
{
	/** Motor da cidade onde o traço será pré-visualizado ou aplicado. */
	final Micropolis city;

	/** Tipo de ferramenta associada a este traço. */
	final MicropolisTool tool;

	/** Coordenada X onde o jogador iniciou o clique/arrasto. */
	int xpos;

	/** Coordenada Y onde o jogador iniciou o clique/arrasto. */
	int ypos;

	/** Coordenada X atual do cursor durante o arrasto. */
	int xdest;

	/** Coordenada Y atual do cursor durante o arrasto. */
	int ydest;

	/**
	 * Indica se a execução atual é apenas uma pré-visualização ({@code true}),
	 * evitando variações aleatórias (ex.: escolha de árvore/fonte em parques ou
	 * variantes de escombros) a cada movimento do mouse.
	 */
	boolean inPreview;

	ToolStroke(Micropolis city, MicropolisTool tool, int xpos, int ypos)
	{
		this.city = city;
		this.tool = tool;
		this.xpos = xpos;
		this.ypos = ypos;
		this.xdest = xpos;
		this.ydest = ypos;
	}

	/**
	 * Calcula a pré-visualização do traço atual sem alterar o estado real da
	 * cidade.
	 *
	 * <p>Reutiliza {@link #applyArea(ToolEffectIfc)} sobre um {@link ToolEffect}
	 * isolado, retornando o {@link ToolPreview} resultante com tiles previstos e
	 * custo acumulado.</p>
	 */
	public final ToolPreview getPreview()
	{
		ToolEffect eff = new ToolEffect(city);
		inPreview = true;
		try {
			applyArea(eff);
		}
		finally {
			inPreview = false;
		}
		return eff.preview;
	}

	/**
	 * Executa a lógica da ferramenta sobre um {@link ToolEffect} e tenta
	 * confirmar atomicamente todas as alterações no mapa da cidade.
	 *
	 * @return resultado transacional retornado por {@link ToolEffect#apply()}
	 */
	public final ToolResult apply()
	{
		ToolEffect eff = new ToolEffect(city);
		applyArea(eff);
		return eff.apply();
	}

	/**
	 * Aplica a ferramenta a toda a área delimitada por {@link #getBounds()},
	 * avançando em passos iguais à largura e altura da ferramenta.
	 *
	 * <p>Cada célula/bloco recebe um {@link TranslatedToolEffect} ancorado em
	 * seu canto superior esquerdo {@code (r.x + j, r.y + i)}, permitindo que
	 * {@link #apply1(ToolEffectIfc)} trabalhe em coordenadas locais a partir de
	 * {@code (0, 0)}.</p>
	 */
	protected void applyArea(ToolEffectIfc eff)
	{
		CityRect r = getBounds();

		for (int i = 0; i < r.height; i += tool.getHeight()) {
			for (int j = 0; j < r.width; j += tool.getWidth()) {
				apply1(new TranslatedToolEffect(eff, r.x+j, r.y+i));
			}
		}
	}

	/**
	 * Aplica uma única instância da ferramenta na origem local {@code (0, 0)}
	 * do efeito transladado recebido.
	 */
	boolean apply1(ToolEffectIfc eff)
	{
		switch (tool)
		{
		case PARK:
			return applyParkTool(eff);

		case RESIDENTIAL:
			return applyZone(eff, RESCLR);

		case COMMERCIAL:
			return applyZone(eff, COMCLR);

		case INDUSTRIAL:
			return applyZone(eff, INDCLR);

		default:
			// não esperado: outras ferramentas usam subclasses especializadas
			throw new Error("unexpected tool: "+tool);
		}
	}

	/**
	 * Atualiza o ponto final do arrasto do mouse.
	 *
	 * <p>Subclasses como {@link BuildingTool} sobrescrevem este método quando o
	 * arrasto deve apenas reposicionar uma única construção em vez de expandir
	 * uma área retangular.</p>
	 */
	public void dragTo(int xdest, int ydest)
	{
		this.xdest = xdest;
		this.ydest = ydest;
	}

	/**
	 * Calcula o retângulo da área coberta pelo arrasto entre {@code (xpos, ypos)}
	 * e {@code (xdest, ydest)}, alinhado a múltiplos das dimensões da ferramenta.
	 *
	 * <p>Para ferramentas com dimensão {@code >= 3} (zonas e edifícios), recua
	 * a origem em 1 tile em X e Y para alinhar o cursor ao ponto de referência
	 * interno {@code (1, 1)} da estrutura (o centro em zonas 3x3).</p>
	 */
	public CityRect getBounds()
	{
		CityRect r = new CityRect();

		r.x = xpos;
		if (tool.getWidth() >= 3) {
			r.x--;
		}
		if (xdest >= xpos) {
			r.width = ((xdest-xpos) / tool.getWidth() + 1) * tool.getWidth();
		}
		else {
			r.width = ((xpos-xdest) / tool.getWidth() + 1) * tool.getHeight();
			r.x += tool.getWidth() - r.width;
		}

		r.y = ypos;
		if (tool.getHeight() >= 3) {
			r.y--;
		}
		if (ydest >= ypos) {
			r.height = ((ydest-ypos) / tool.getHeight() + 1) * tool.getHeight();
		}
		else {
			r.height = ((ypos-ydest) / tool.getHeight() + 1) * tool.getHeight();
			r.y += tool.getHeight() - r.height;
		}

		return r;
	}

	/**
	 * Retorna a posição inicial (âncora) do traço no mapa.
	 */
	public CityLocation getLocation()
	{
		return new CityLocation(xpos, ypos);
	}

	/**
	 * Posiciona uma zona ou edifício multi-tile identificado pelo seu tile
	 * central {@code base}, a partir do canto superior esquerdo local
	 * {@code (0, 0)}.
	 *
	 * <p>Passos executados:</p>
	 * <ol>
	 *   <li>Consulta {@link TileSpec.BuildingInfo} para obter largura, altura e
	 *       os tiles componentes ({@code bi.members}).</li>
	 *   <li>Verifica cada célula da pegada: exige terra limpa ({@code DIRT}) ou
	 *       terreno compatível com auto-demolição ({@code city.autoBulldoze} e
	 *       {@code canAutoBulldozeZ}), somando $1 ao custo por tile limpo.</li>
	 *   <li>Se houver qualquer obstáculo inválido, registra
	 *       {@link ToolResult#UH_OH} e aborta.</li>
	 *   <li>Debita o custo, grava todos os tiles da estrutura e chama
	 *       {@link #fixBorder(ToolEffectIfc, int, int)} para ajustar conexões
	 *       nas bordas adjacentes.</li>
	 * </ol>
	 */
	boolean applyZone(ToolEffectIfc eff, int base)
	{
		assert isZoneCenter(base);

		TileSpec.BuildingInfo bi = Tiles.get(base).getBuildingInfo();
		if (bi == null) {
			throw new Error("Cannot applyZone to #"+base);
		}

		int cost = tool.getToolCost();
		boolean canBuild = true;
		for (int rowNum = 0; rowNum < bi.height; rowNum++) {
			for (int columnNum = 0; columnNum < bi.width; columnNum++)
			{
				int tileValue = eff.getTile(columnNum, rowNum);
				tileValue = tileValue & LOMASK;

				if (tileValue != DIRT) {
					if (city.autoBulldoze && canAutoBulldozeZ((char)tileValue)) {
						cost++;
					}
					else {
						canBuild = false;
					}
				}
			}
		}
		if (!canBuild) {
			eff.toolResult(ToolResult.UH_OH);
			return false;
		}

		eff.spend(cost);

		int i = 0;
		for (int rowNum = 0; rowNum < bi.height; rowNum++)
		{
			for (int columnNum = 0; columnNum < bi.width; columnNum++)
			{
				eff.setTile(columnNum, rowNum, (char) bi.members[i]);
				i++;
			}
		}

		fixBorder(eff, bi.width, bi.height);
		return true;
	}

	/**
	 * Sobrecarga de compatibilidade que ajusta as bordas de um retângulo em
	 * coordenadas absolutas do mapa, criando e confirmando um {@link ToolEffect}
	 * dedicado.
	 */
	void fixBorder(int left, int top, int right, int bottom)
	{
		ToolEffect eff = new ToolEffect(city, left, top);
		fixBorder(eff, right+1-left, bottom+1-top);
		eff.apply();
	}

	/**
	 * Revisa as conexões de estradas, trilhos e fios ao longo de todo o
	 * perímetro de um retângulo {@code width x height} com origem em
	 * {@code (0, 0)}.
	 *
	 * <p>Chama {@link #fixZone(ToolEffectIfc)} em cada célula da borda superior,
	 * inferior, esquerda e direita, o que também atualiza os vizinhos
	 * imediatamente externos à área alterada.</p>
	 */
	void fixBorder(ToolEffectIfc eff, int width, int height)
	{
		for (int x = 0; x < width; x++)
		{
			fixZone(new TranslatedToolEffect(eff, x, 0));
			fixZone(new TranslatedToolEffect(eff, x, height-1));
		}
		for (int y = 1; y < height - 1; y++)
		{
			fixZone(new TranslatedToolEffect(eff, 0, y));
			fixZone(new TranslatedToolEffect(eff, width-1, y));
		}
	}

	/**
	 * Constrói um parque em {@code (0, 0)}, escolhendo um tile de árvores
	 * ({@code WOODS2..WOODS5}) ou uma fonte ({@code FOUNTAIN}).
	 *
	 * <p>Durante a pré-visualização ({@link #inPreview}), fixa {@code z = 0}
	 * para manter a imagem estável; na aplicação real, sorteia entre 5 opções.
	 * Se o tile não for {@code DIRT}, permite auto-demolição apenas sobre
	 * escombros ({@code isRubble}), com custo extra de $1.</p>
	 */
	boolean applyParkTool(ToolEffectIfc eff)
	{
		int cost = tool.getToolCost();

		if (eff.getTile(0, 0) != DIRT) {
			// É necessário limpar o terreno antes de construir o parque
			if (!city.autoBulldoze) {
				eff.toolResult(ToolResult.UH_OH);
				return false;
			}

			// Nota pendente do original (FIXME): usar uma função no estilo canAutoBulldoze aqui
			if (isRubble(eff.getTile(0, 0))) {
				// Escombros podem ser limpos automaticamente por $1 extra
				cost++;
			}
			else {
				// Obstáculo não pode ser removido automaticamente
				eff.toolResult(ToolResult.UH_OH);
				return false;
			}
		}

		int z = inPreview ? 0 : city.PRNG.nextInt(5);
		int tile;
		if (z < 4) {
			tile = WOODS2 + z;
		} else {
			tile = FOUNTAIN;
		}

		eff.spend(cost);
		eff.setTile(0, 0, tile);

		return true;
	}

	/**
	 * Sobrecarga de conveniência que executa {@link #fixZone(ToolEffectIfc)} em
	 * uma coordenada absoluta do mapa dentro de uma transação própria.
	 */
	protected void fixZone(int xpos, int ypos)
	{
		ToolEffect eff = new ToolEffect(city, xpos, ypos);
		fixZone(eff);
		eff.apply();
	}

	/**
	 * Atualiza o desenho de conexão automática do tile em {@code (0, 0)} e de
	 * seus 4 vizinhos cardinais (Norte, Oeste, Leste e Sul).
	 *
	 * <p>Utiliza {@link TranslatedToolEffect} para reaproveitar
	 * {@link #fixSingle(ToolEffectIfc)} em cada posição relativa, garantindo que
	 * tanto o tile recém-colocado/removido quanto os tiles adjacentes adotem
	 * formatos consistentes (retas, curvas, entroncamentos em T e cruzamentos).</p>
	 */
	protected void fixZone(ToolEffectIfc eff)
	{
		fixSingle(eff);

		// Reajusta as células vizinhas ao norte, oeste, leste e sul
		fixSingle(new TranslatedToolEffect(eff, 0, -1));
		fixSingle(new TranslatedToolEffect(eff, -1, 0));
		fixSingle(new TranslatedToolEffect(eff, 1, 0));
		fixSingle(new TranslatedToolEffect(eff, 0, 1));
	}

	/**
	 * Recalcula o sprite/tile exato de uma célula dinâmica de estrada, ferrovia
	 * ou fiação elétrica na posição local {@code (0, 0)} usando uma <b>máscara
	 * de vizinhança de 4 bits</b> ({@code adjTile}, de 0 a 15).
	 *
	 * <p>Codificação dos bits da máscara {@code adjTile}:</p>
	 * <ul>
	 *   <li><b>Bit 0 ({@code 1}):</b> vizinho ao Norte {@code (0, -1)} conecta-se ao Sul;</li>
	 *   <li><b>Bit 1 ({@code 2}):</b> vizinho a Leste {@code (1, 0)} conecta-se a Oeste;</li>
	 *   <li><b>Bit 2 ({@code 4}):</b> vizinho ao Sul {@code (0, 1)} conecta-se ao Norte;</li>
	 *   <li><b>Bit 3 ({@code 8}):</b> vizinho a Oeste {@code (-1, 0)} conecta-se a Leste.</li>
	 * </ul>
	 *
	 * <p>O inteiro resultante serve diretamente como índice nas tabelas de
	 * consulta {@code RoadTable}, {@code RailTable} ou {@code WireTable}. Tiles
	 * especiais que não são dinâmicos (como pontes, túneis ou cruzamentos
	 * mistos) não são alterados por este método.</p>
	 */
	private void fixSingle(ToolEffectIfc eff)
	{
		int tile = eff.getTile(0, 0);

		if (isRoadDynamic(tile))
		{
			// Recalcula a máscara de conexões da estrada (N=1, L=2, S=4, O=8)
			int adjTile = 0;

			// verifica conexão com estrada ao norte
			if (roadConnectsSouth(eff.getTile(0, -1)))
			{
				adjTile |= 1;
			}

			// verifica conexão com estrada a leste
			if (roadConnectsWest(eff.getTile(1, 0)))
			{
				adjTile |= 2;
			}

			// verifica conexão com estrada ao sul
			if (roadConnectsNorth(eff.getTile(0, 1)))
			{
				adjTile |= 4;
			}

			// verifica conexão com estrada a oeste
			if (roadConnectsEast(eff.getTile(-1, 0)))
			{
				adjTile |= 8;
			}

			eff.setTile(0, 0, RoadTable[adjTile]);
		} // fim do ajuste de estrada

		else if (isRailDynamic(tile))
		{
			// Recalcula a máscara de conexões da ferrovia (N=1, L=2, S=4, O=8)
			int adjTile = 0;

			// verifica conexão com trilho ao norte
			if (railConnectsSouth(eff.getTile(0, -1)))
			{
				adjTile |= 1;
			}

			// verifica conexão com trilho a leste
			if (railConnectsWest(eff.getTile(1, 0)))
			{
				adjTile |= 2;
			}

			// verifica conexão com trilho ao sul
			if (railConnectsNorth(eff.getTile(0, 1)))
			{
				adjTile |= 4;
			}

			// verifica conexão com trilho a oeste
			if (railConnectsEast(eff.getTile(-1, 0)))
			{
				adjTile |= 8;
			}

			eff.setTile(0, 0, RailTable[adjTile]);
		} // fim do ajuste de ferrovia

		else if (isWireDynamic(tile))
		{
			// Recalcula a máscara de conexões da linha de energia (N=1, L=2, S=4, O=8)
			int adjTile = 0;

			// verifica conexão com fiação ao norte
			if (wireConnectsSouth(eff.getTile(0, -1)))
			{
				adjTile |= 1;
			}

			// verifica conexão com fiação a leste
			if (wireConnectsWest(eff.getTile(1, 0)))
			{
				adjTile |= 2;
			}

			// verifica conexão com fiação ao sul
			if (wireConnectsNorth(eff.getTile(0, 1)))
			{
				adjTile |= 4;
			}

			// verifica conexão com fiação a oeste
			if (wireConnectsEast(eff.getTile(-1, 0)))
			{
				adjTile |= 8;
			}

			eff.setTile(0, 0, WireTable[adjTile]);
		} // fim do ajuste de fiação elétrica

		return;
	}
}

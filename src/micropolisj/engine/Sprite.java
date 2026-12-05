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
 * Classe base abstrata que representa uma entidade móvel ou animada no mapa da
 * cidade, como um tornado, um trem, um navio ou um avião. Pode existir qualquer
 * quantidade de sprites simultâneos na cidade, e cada um tem a oportunidade de
 * agir a cada tick da simulação.
 *
 * <p><strong>Sistema de coordenadas (1/16 de tile):</strong> as posições
 * {@link #x} e {@link #y} são armazenadas em subunidades equivalentes a 1/16 do
 * tamanho de um tile do mapa (ou seja, cada tile ocupa um quadrado de 16x16
 * unidades, correspondendo a 16x16 pixels na escala padrão). Para converter uma
 * coordenada de sprite em coordenada de tile, usa-se divisão inteira por 16
 * ({@code x / 16}, {@code y / 16}); o centro de um tile {@code (xpos, ypos)}
 * situa-se em {@code (xpos * 16 + 8, ypos * 16 + 8)}.</p>
 *
 * <p><strong>Ciclo de vida:</strong> o campo {@link #frame} indica o quadro de
 * animação atual ({@code 1..kind.numFrames} enquanto o sprite está ativo).
 * Atribuir {@code frame = 0} torna {@link #isVisible()} falso e sinaliza ao
 * motor ({@link Micropolis#moveObjects()}) que o sprite deve ser desalocado e
 * removido da simulação.</p>
 *
 * <p><strong>Padrão Template Method:</strong> o método final {@link #move()}
 * define o esqueleto da atualização por tick — salva a posição anterior
 * ({@link #lastX}, {@link #lastY}), invoca o gancho abstrato
 * {@link #moveImpl()} implementado por cada subclasse e notifica os ouvintes da
 * interface gráfica via {@link Micropolis#fireSpriteMoved(Sprite)}.</p>
 *
 * <p><strong>Direções, colisões e destruição:</strong> esta classe também
 * fornece utilitários compartilhados para cálculo de rumo em 8 direções
 * ({@link #getDir} com a tabela {@code Gdtab}), rotação gradual
 * ({@link #turnTo}), distância de Manhattan ({@link #getDis}), detecção de
 * colisões entre sprites ({@link #checkSpriteCollision}), explosões
 * ({@link #explodeSprite}) e destruição de tiles do mapa
 * ({@link #destroyTile}).</p>
 *
 * @see Micropolis#moveObjects
 */
public abstract class Sprite
{
	/** Referência ao motor de simulação da cidade ao qual este sprite pertence. */
	Micropolis city;

	// A fazer: garantir a natureza somente leitura das propriedades a seguir
	// (isto é, impedir que outras classes as modifiquem diretamente).

	/** Tipo do sprite, que define seu conjunto de gráficos e número de quadros. */
	public SpriteKind kind;

	/** Deslocamento horizontal (em pixels/subunidades) do ponto de desenho em relação a {@code x}. */
	public int offx;
	/** Deslocamento vertical (em pixels/subunidades) do ponto de desenho em relação a {@code y}. */
	public int offy;
	/** Largura visual do sprite, em unidades de 1/16 de tile (padrão: 32, equivalente a 2 tiles). */
	public int width = 32;
	/** Altura visual do sprite, em unidades de 1/16 de tile (padrão: 32, equivalente a 2 tiles). */
	public int height = 32;

	/** Quadro atual de animação ({@code 1..kind.numFrames}); {@code 0} marca o sprite para remoção. */
	public int frame;
	/** Posição horizontal atual em unidades de 1/16 de tile. */
	public int x;
	/** Posição vertical atual em unidades de 1/16 de tile. */
	public int y;

	/** Posição horizontal registrada antes do último movimento, usada para redesenho incremental. */
	public int lastX;
	/** Posição vertical registrada antes do último movimento, usada para redesenho incremental. */
	public int lastY;

	/** Direção interna de deslocamento, interpretada conforme a convenção de cada subclasse. */
	int dir;

	/**
	 * Inicializa a parte comum de um sprite associando-o à cidade e ao seu tipo.
	 *
	 * @param engine instância do motor {@link Micropolis}
	 * @param kind   tipo do sprite sendo criado
	 */
	protected Sprite(Micropolis engine, SpriteKind kind)
	{
		this.city = engine;
		this.kind = kind;
	}

	/**
	 * Consulta o código do tile do mapa localizado sob a coordenada de sprite
	 * informada (em unidades de 1/16 de tile).
	 *
	 * @param x coordenada horizontal em 1/16 de tile
	 * @param y coordenada vertical em 1/16 de tile
	 * @return identificador do tile na posição correspondente, ou {@code -1} se estiver fora do mapa
	 */
	protected final int getChar(int x, int y)
	{
		// Converte coordenadas de 1/16 de tile para índices inteiros da grade do mapa
		int xpos = x / 16;
		int ypos = y / 16;
		if (city.testBounds(xpos, ypos)) {
			return city.getTile(xpos, ypos);
		} else {
			return -1;
		}
	}

	/**
	 * Gancho do padrão Template Method sobrescrito por cada subclasse.
	 * Executa a lógica específica de movimentação, animação, colisão e interação
	 * com o terreno deste sprite. Definir {@code this.frame = 0} faz com que o
	 * sprite seja desalocado ao término do ciclo.
	 */
	protected abstract void moveImpl();

	/**
	 * Executa um passo de movimentação e animação deste sprite seguindo o padrão
	 * Template Method: registra a posição anterior, delega o comportamento a
	 * {@link #moveImpl()} e notifica os observadores sobre o deslocamento.
	 */
	public final void move()
	{
		lastX = x;
		lastY = y;
		moveImpl();
		city.fireSpriteMoved(this);
	}

	/**
	 * Informa se este sprite ainda está visível e ativo na simulação.
	 *
	 * @return {@code true} se {@link #frame} for diferente de zero; {@code false} caso contrário
	 */
	public final boolean isVisible()
	{
		return this.frame != 0;
	}

	/**
	 * Calcula a direção discreta (em 8 pontos da rosa dos ventos) de um ponto
	 * de origem até um ponto de destino, sem usar trigonometria nem ponto flutuante.
	 *
	 * <p>A tabela interna {@code Gdtab} mapeia 12 setores intermediários (3 por
	 * quadrante) para os 8 rumos cardeais e diagonais:</p>
	 * <ul>
	 *   <li>1 = Norte, 2 = Nordeste, 3 = Leste, 4 = Sudeste,</li>
	 *   <li>5 = Sul, 6 = Sudoeste, 7 = Oeste, 8 = Noroeste.</li>
	 * </ul>
	 *
	 * @param orgX coordenada X de origem
	 * @param orgY coordenada Y de origem
	 * @param desX coordenada X de destino
	 * @param desY coordenada Y de destino
	 * @return inteiro entre 1 e 8 representando o rumo (1 = norte, 3 = leste, 5 = sul, 7 = oeste)
	 */
	static final int getDir(int orgX, int orgY, int desX, int desY)
	{
		// Tabela de mapeamento de setor (índices 1..12; índice 0 não utilizado) para direção (1..8):
		//   Quadrante NE (base z=2):  z=1 -> 3 (L),  z=2 -> 2 (NE), z=3 -> 1 (N)
		//   Quadrante SE (base z=5):  z=4 -> 3 (L),  z=5 -> 4 (SE), z=6 -> 5 (S)
		//   Quadrante SO (base z=8):  z=7 -> 7 (O),  z=8 -> 6 (SO), z=9 -> 5 (S)
		//   Quadrante NO (base z=11): z=10 -> 7 (O), z=11 -> 8 (NO), z=12 -> 1 (N)
		final int Gdtab [] = { 0, 3, 2, 1, 3, 4, 5, 7, 6, 5, 7, 8, 1 };
		int dispX = desX - orgX;
		int dispY = desY - orgY;

		// Seleciona o índice central (diagonal) do quadrante conforme os sinais de dispX e dispY
		int z = dispX < 0 ? (dispY < 0 ? 11 : 8) : (dispY < 0 ? 2 : 5);

		dispX = Math.abs(dispX);
		dispY = Math.abs(dispY);
		int absDist = dispX + dispY;

		// Refina o quadrante: se um eixo for menos da metade do outro, desloca para a direção cardeal vizinha
		if (dispX * 2 < dispY)      z++;
		else if (dispY * 2 < dispX) z--;

		if (z >= 1 && z <= 12) {
			return Gdtab[z];
		}
		else {
			assert false;
			return 0;
		}
	}

	/**
	 * Calcula a distância de Manhattan (soma das diferenças absolutas em X e Y)
	 * entre dois pontos. É usada como aproximação rápida de distância para
	 * checagem de chegada ao destino e detecção de colisões.
	 *
	 * @param x0 coordenada X do primeiro ponto
	 * @param y0 coordenada Y do primeiro ponto
	 * @param x1 coordenada X do segundo ponto
	 * @param y1 coordenada Y do segundo ponto
	 * @return distância de Manhattan entre os dois pontos
	 */
	static final int getDis(int x0, int y0, int x1, int y1)
	{
		return Math.abs(x0-x1) + Math.abs(y0-y1);
	}

	/**
	 * Encerra este sprite ({@code frame = 0}) e o substitui por um sprite de
	 * explosão na mesma posição, registrando o local do acidente, emitindo a
	 * notícia apropriada ao tipo de veículo e reproduzindo o efeito sonoro.
	 */
	final void explodeSprite()
	{
		// Marca este sprite como inativo para remoção no ciclo atual
		this.frame = 0;

		city.makeExplosionAt(x, y);
		int xpos = x/16;
		int ypos = y/16;

		// Envia o relatório de desastre correspondente ao tipo de sprite destruído
		switch (kind) {
		case AIR:
			city.crashLocation = new CityLocation(xpos, ypos);
			city.sendMessageAt(MicropolisMessage.PLANECRASH_REPORT, xpos, ypos);
			break;
		case SHI:
			city.crashLocation = new CityLocation(xpos, ypos);
			city.sendMessageAt(MicropolisMessage.SHIPWRECK_REPORT, xpos, ypos);
			break;
		case TRA:
		case BUS:
			city.crashLocation = new CityLocation(xpos, ypos);
			city.sendMessageAt(MicropolisMessage.TRAIN_CRASH_REPORT, xpos, ypos);
			break;
		case COP:
			city.crashLocation = new CityLocation(xpos, ypos);
			city.sendMessageAt(MicropolisMessage.COPTER_CRASH_REPORT, xpos, ypos);
			break;
		}

		city.makeSound(xpos, ypos, Sound.EXPLOSION_HIGH);
	}

	/**
	 * Verifica se outro sprite está dentro do alcance de colisão com este.
	 * Ambos os sprites precisam estar visíveis ({@code frame != 0}) e a
	 * distância de Manhattan entre suas posições deve ser menor que 30 unidades
	 * de 1/16 de tile (pouco menos de 2 tiles).
	 *
	 * @param otherSprite o outro sprite a ser testado
	 * @return {@code true} se e somente se os dois sprites estiverem em alcance de colisão
	 */
	final boolean checkSpriteCollision(Sprite otherSprite)
	{
		if (!isVisible()) return false;
		if (!otherSprite.isVisible()) return false;

		return (getDis(this.x, this.y, otherSprite.x, otherSprite.y) < 30);
	}

	/**
	 * Destrói o que estiver presente na célula de mapa especificada,
	 * substituindo-o por escombros/miniexplosão ({@code TINYEXP}) ou água
	 * ({@code RIVER}) conforme o tipo de terreno original.
	 *
	 * @param xpos coordenada horizontal do tile no mapa
	 * @param ypos coordenada vertical do tile no mapa
	 */
	final void destroyTile(int xpos, int ypos)
	{
		if (!city.testBounds(xpos, ypos))
			return;

		int t = city.getTile(xpos, ypos);

		// Tiles abaixo de TREEBASE representam terreno natural básico (terra/água) e não são destruídos
		if (t >= TREEBASE) {
			if (isBridge(t)) {
				// Pontes destruídas voltam a ser rio aberto
				city.setTile(xpos, ypos, RIVER);
				return;
			}
			if (!isCombustible(t)) {
				return; // não pode ser destruído
			}
			if (isZoneCenter(t)) {
				// Centros de zona perdem sua população/status e zonas maiores disparam explosão
				city.killZone(xpos, ypos, t);
				if (t > RZB) {
					city.makeExplosion(xpos, ypos);
				}
			}
			if (checkWet(t)) {
				// Estruturas sobre água (como fiação/trilhos sobre rio) revertem para água
				city.setTile(xpos, ypos, RIVER);
			}
			else {
				// Demais estruturas em terra viram escombros/fumaça de explosão
				city.setTile(xpos, ypos, TINYEXP);
			}
		}
	}

	/**
	 * Função auxiliar para rotacionar gradualmente um sprite em 45 graus por
	 * chamada, escolhendo sempre o menor arco circular entre as 8 direções
	 * (1 a 8, com fechamento cíclico entre 8 e 1).
	 *
	 * @param p orientação atual do sprite (1 a 8)
	 * @param d orientação desejada (1 a 8)
	 * @return nova orientação após um passo de rotação (1 a 8)
	 */
	static final int turnTo(int p, int d)
	{
		if (p == d)
			return p;
		if (p < d) {
			// Gira no sentido horário se a diferença for menor que meia volta (4 passos)
			if (d - p < 4) p++;
			else           p--;
		}
		else {
			// Gira no sentido anti-horário se a diferença for menor que meia volta
			if (p - d < 4) p--;
			else           p++;
		}
		// Garante o fechamento circular no intervalo [1, 8]
		if (p > 8) return 1;
		if (p < 1) return 8;
		return p;
	}

}

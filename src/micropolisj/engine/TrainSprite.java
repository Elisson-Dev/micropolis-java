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
 * Implementa o sprite do trem de passageiros (ferrovia urbana).
 * O trem surge quando a cidade possui uma quantidade mínima de trilhos e
 * percorre aleatoriamente a malha ferroviária disponível, evitando retornar
 * imediatamente pelo trilho de origem, exceto em fins de linha.
 *
 * <p><strong>Sistema de coordenadas e ciclo de vida:</strong> a posição
 * ({@link #x}, {@link #y}) utiliza unidades de 1/16 de tile. O trem desloca-se
 * 4 subunidades por tick ({@link #Dx}/{@link #Dy}), percorrendo exatamente
 * 1 tile (16 subunidades) a cada 4 ticks — momento em que {@code acycle % 4 == 0}
 * realinha o trem ao centro da célula ({@link #TRA_GROOVE_X}, {@link #TRA_GROOVE_Y})
 * e escolhe o próximo trilho adjacente. Seguindo o padrão Template Method
 * ({@link Sprite#move()} -&gt; {@link #moveImpl()}), o trem é removido
 * ({@code frame = 0}) caso fique totalmente isolado sem trilhos vizinhos
 * (ou se explodido por colisão com monstro ou tornado).</p>
 *
 * <p><strong>Direções e tabelas de deslocamento:</strong> diferentemente dos
 * sprites de 8 rumos, o trem usa 4 direções cardeais ({@code 0=N, 1=L, 2=S, 3=O})
 * mais o estado parado ({@link #DIR_NONE} = 4). {@link #Cx}/{@link #Cy} medem
 * um salto de 16 subunidades (1 tile) para sondar o próximo trilho,
 * {@link #Dx}/{@link #Dy} definem a velocidade por tick e {@link #TrainPic2}
 * associa cada direção ao seu quadro padrão de exibição.</p>
 */
public class TrainSprite extends Sprite
{
	// Deslocamento de 1 tile inteiro (16 subunidades) para consultar o tile vizinho em cada direção (N, L, S, O)
	static int [] Cx = { 0, 16, 0, -16 };
	static int [] Cy = { -16, 0, 16, 0 };
	// Velocidade por tick em 1/16 de tile (4 ticks = 1 tile): índices 0=N, 1=L, 2=S, 3=O, 4=parado
	static int [] Dx = { 0, 4, 0, -4, 0 };
	static int [] Dy = { -4, 0, 4, 0, 0 };
	// Quadro de animação padrão para cada direção (N/S -> 1, L/O -> 2, parado/subaquático -> 5)
	static int [] TrainPic2 = { 1, 2, 1, 2, 5 };
	/** Deslocamento horizontal até o centro do trilho dentro de um tile (8/16 = metade do tile). */
	static final int TRA_GROOVE_X = 8;
	/** Deslocamento vertical até o centro do trilho dentro de um tile (8/16 = metade do tile). */
	static final int TRA_GROOVE_Y = 8;

	/** Quadro do trem alinhado no eixo Norte-Sul. */
	static final int FRAME_NORTHSOUTH = 1;
	/** Quadro do trem alinhado no eixo Leste-Oeste. */
	static final int FRAME_EASTWEST = 2;
	/** Quadro transitório do trem fazendo curva na diagonal Noroeste-Sudeste. */
	static final int FRAME_NW_SE = 3;
	/** Quadro transitório do trem fazendo curva na diagonal Sudoeste-Nordeste. */
	static final int FRAME_SW_NE = 4;
	/** Quadro do trem atravessando ponte/túnel ferroviário sobre água. */
	static final int FRAME_UNDERWATER = 5;

	/** Direção Norte (índice 0 nas tabelas Cx/Cy/Dx/Dy). */
	static final int DIR_NORTH = 0;
	/** Direção Leste (índice 1 nas tabelas Cx/Cy/Dx/Dy). */
	static final int DIR_EAST = 1;
	/** Direção Sul (índice 2 nas tabelas Cx/Cy/Dx/Dy). */
	static final int DIR_SOUTH = 2;
	/** Direção Oeste (índice 3 nas tabelas Cx/Cy/Dx/Dy). */
	static final int DIR_WEST = 3;
	/** Estado parado / sem direção definida (índice 4 em Dx/Dy/TrainPic2). */
	static final int DIR_NONE = 4; // parado

	/**
	 * Cria um trem posicionado no centro do trilho do tile informado,
	 * inicialmente parado até escolher sua primeira direção no próximo ciclo de decisão.
	 *
	 * @param engine instância do motor da cidade
	 * @param xpos   coordenada horizontal do tile inicial
	 * @param ypos   coordenada vertical do tile inicial
	 */
	public TrainSprite(Micropolis engine, int xpos, int ypos)
	{
		super(engine, SpriteKind.TRA);
		// Posiciona no centro do tile em coordenadas de 1/16 de tile
		this.x = xpos * 16 + TRA_GROOVE_X;
		this.y = ypos * 16 + TRA_GROOVE_Y;
		this.offx = -16;
		this.offy = -16;
		this.dir = DIR_NONE;   // parado
	}

	/**
	 * Avança o trem ao longo dos trilhos e, a cada 4 ciclos, decide o próximo
	 * segmento ferroviário a seguir (gancho do padrão Template Method chamado
	 * por {@link Sprite#move()}).
	 */
	@Override
	public void moveImpl()
	{
		// Após exibir um quadro diagonal de curva por 1 tick, restaura o quadro alinhado à nova direção
		if (frame == 3 || frame == 4) {
			frame = TrainPic2[this.dir];
		}
		// Move 1/4 de tile (4 subunidades) na direção atual
		x += Dx[this.dir];
		y += Dy[this.dir];
		if (city.acycle % 4 == 0) {
			// Deve estar exatamente no centro da célula; caso contrário, corrige o alinhamento
			x = (x/16) * 16 + TRA_GROOVE_X;
			y = (y/16) * 16 + TRA_GROOVE_Y;
			// Testa as 4 direções cardeais em ordem circular a partir de um sorteio aleatório
			int d1 = city.PRNG.nextInt(4);
			for (int z = d1; z < d1 + 4; z++) {
				int d2 = z % 4;
				if (this.dir != DIR_NONE) { // em movimento: evita inverter imediatamente o sentido
					if (d2 == (this.dir + 2) % 4)
						continue;
				}

				int c = getChar(this.x + Cx[d2], this.y + Cy[d2]);
				if (((c >= RAILBASE) && (c <= LASTRAIL)) || // é um tile de trilho ou cruzamento ferroviário?
					(c == RAILVPOWERH) ||
					(c == RAILHPOWERV))
				{
					if ((this.dir != d2) && (this.dir != DIR_NONE)) {
						// Houve curva de 90 graus: seleciona o quadro diagonal correspondente
						// (dir + d2 == 3 ocorre nos pares N<->O [0+3] e L<->S [1+2])
						if (this.dir + d2 == 3)
							this.frame = FRAME_NW_SE;
						else
							this.frame = FRAME_SW_NE;
					}
					else {
						this.frame = TrainPic2[d2];
					}

					if ((c == RAILBASE) || (c == (RAILBASE+1))) {
						// Trilho sobre água (travessia subaquática/ponte ferroviária)
						this.frame = FRAME_UNDERWATER;
					}
					this.dir = d2;
					return;
				}
			}
			if (this.dir == DIR_NONE) {
				// Mesmo parado (permitindo qualquer direção), não há trilho adjacente: remove o trem
				this.frame = 0;
				return;
			}
			// Fim de linha: para por um ciclo para poder inverter o sentido na próxima decisão
			this.dir = DIR_NONE;
		}
	}
}

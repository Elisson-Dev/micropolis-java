package micropolisj.build_tool;

import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.util.*;
import javax.imageio.*;
import javax.swing.ImageIcon;

/**
 * Utilitário auxiliar de manutenção gráfica escrito para reorganizar um
 * spritesheet de tiles 16x16 em uma grade bidimensional com outra quantidade
 * de colunas ({@link #DEST_COLUMNS}). Não faz parte do build oficial do
 * MicropolisJ.
 * <p>
 * Enquanto {@link MakeTiles} gera os spritesheets {@code tiles.png} em uma
 * única coluna vertical (indexada pelo arquivo {@code tiles.idx}, a partir da
 * receita {@code tiles.rc}, nas resoluções 3x3, 8x8, 16x16 e 32x32) para
 * simplificar o carregamento e o cálculo de deslocamento pelo jogo, este
 * utilitário permite rearranjar folhas de tiles 16x16 em uma grade mais
 * compacta de 16 colunas, facilitando a visualização e a edição manual em
 * programas gráficos.
 * </p>
 */
public class RearrangeTiles
{
	/** Quantidade de colunas desejada na grade bidimensional da imagem de saída. */
	static final int DEST_COLUMNS = 16;

	/** Dimensão fixa (largura e altura, em pixels) de cada tile processado (16x16). */
	static final int TILE_SIZE = 16;

	/**
	 * Lê um spritesheet de entrada composto por tiles de 16x16 pixels, remapeia
	 * sequencialmente cada tile da grade original para uma nova grade com
	 * {@link #DEST_COLUMNS} colunas e grava o resultado em formato PNG.
	 *
	 * @param args {@code args[0]} caminho da imagem de origem;
	 *             {@code args[1]} caminho do arquivo PNG de destino.
	 * @throws Exception se ocorrer erro na leitura dos argumentos ou na escrita da imagem.
	 */
	public static void main(String [] args)
		throws Exception
	{
		File inputFile = new File(args[0]);
		File outputFile = new File(args[1]);

		// Carrega a imagem de origem e calcula quantas colunas, linhas e tiles existem.
		Image srcImage = new ImageIcon(inputFile.toString()).getImage();
		int srcCols = srcImage.getWidth(null) / TILE_SIZE;
		int srcRows = srcImage.getHeight(null) / TILE_SIZE;
		int ntiles = srcRows * srcCols;

		// Calcula o número de linhas de destino (divisão com arredondamento para cima) e monta a imagem.
		int destCols = DEST_COLUMNS;
		int destRows = (ntiles + destCols-1) / destCols;
		BufferedImage buf = new BufferedImage(TILE_SIZE*DEST_COLUMNS,TILE_SIZE*destRows,BufferedImage.TYPE_INT_RGB);
		Graphics2D gr = buf.createGraphics();

		for (int i = 0; i < ntiles; i++) {

			// Converte o índice linear do tile em coordenadas (linha, coluna) na grade de origem.
			int srcRow = i / srcCols;
			int srcCol = i % srcCols;

			// Converte o mesmo índice linear em coordenadas (linha, coluna) na grade de destino.
			int destRow = i / destCols;
			int destCol = i % destCols;

			// Copia o bloco 16x16 da posição original para a nova posição na grade reorganizada.
			gr.drawImage(
				srcImage,
				destCol*TILE_SIZE, destRow*TILE_SIZE,
				(destCol+1)*TILE_SIZE,(destRow+1)*TILE_SIZE,
				srcCol*TILE_SIZE, srcRow*TILE_SIZE,
				(srcCol+1)*TILE_SIZE, (srcRow+1)*TILE_SIZE,
				null);
		}

		ImageIO.write(buf, "png", outputFile);
	}
}

package micropolisj.build_tool;

import micropolisj.engine.TileSpec;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.charset.Charset;
import java.util.*;
import javax.imageio.*;
import javax.swing.ImageIcon;

import static micropolisj.engine.TileSpec.generateTileNames;

/**
 * Ferramenta executada em tempo de build responsável por compor os
 * <em>spritesheets</em> de tiles ({@code tiles.png}) e seus respectivos arquivos
 * de índice ({@code tiles.idx}) utilizados pelo motor gráfico do MicropolisJ.
 * <p>
 * Durante o processo de compilação (configurado no {@code build.xml}), esta
 * classe lê o arquivo de receita {@code graphics/tiles.rc} — que descreve cada
 * tile, suas propriedades e uma ou mais camadas de imagens de origem no formato
 * {@code arquivo@offsetX,offsetY} — e empilha todos os tiles em uma única
 * imagem vertical ({@code tiles.png}) com largura {@code TILE_SIZE} e altura
 * {@code TILE_SIZE * ntiles}. Em paralelo, gera o índice textual
 * {@code tiles.idx}, mapeando o nome de cada tile à sua posição (índice
 * baseado em zero) dentro do spritesheet.
 * </p>
 * <p>
 * Para suportar diferentes níveis de zoom e a visão reduzida do minimapa, o
 * {@code build.xml} invoca {@code MakeTiles} múltiplas vezes alterando a
 * propriedade de sistema {@code -Dtile_size}:
 * </p>
 * <ul>
 *   <li><strong>3x3</strong> ({@code build/sm}): miniaturas usadas no mapa geral (minimapa);</li>
 *   <li><strong>8x8</strong> ({@code build/8x8}): visualização afastada;</li>
 *   <li><strong>16x16</strong> ({@code build/16x16}): resolução padrão de referência ({@link #STD_SIZE});</li>
 *   <li><strong>32x32</strong> ({@code build/32x32}): visualização aproximada em alta definição.</li>
 * </ul>
 * <p>
 * As imagens de origem podem ser vetoriais ({@code .svg}, rasterizadas sob
 * demanda via Inkscape para o diretório temporário {@code generated/}) ou
 * rasterizadas ({@code .png}), permitindo variações específicas por resolução
 * (sufixo {@code _LxL}) ou escalonamento proporcional a partir da base 16x16.
 * Esta classe pertence ao pacote {@code build_tool} e não é empacotada no JAR
 * final do jogo.
 * </p>
 */
public class MakeTiles
{
	/** Mapa auxiliar reservado para dados de tiles (atualmente não utilizado). */
	static HashMap<String,String> tileData = new HashMap<String,String>();

	/** Cache em memória das imagens de origem já carregadas, indexadas pelo nome base do arquivo. */
	static HashMap<String,SourceImage> loadedImages = new HashMap<String,SourceImage>();

	/** Codificação UTF-8 utilizada na leitura do arquivo de receita {@code tiles.rc}. */
	static final Charset UTF8 = Charset.forName("UTF-8");

	/** Quantidade inicial de tiles a ignorar antes de começar a composição (propriedade {@code skip_tiles}). */
	static int SKIP_TILES = 0;

	/** Quantidade máxima de tiles a gerar, ou {@code -1} para incluir todos (propriedade {@code tile_count}). */
	static int COUNT_TILES = -1;

	/** Tamanho padrão de referência (16x16 pixels) usado nos deslocamentos definidos em {@code tiles.rc}. */
	static final int STD_SIZE = 16;

	/** Largura e altura (em pixels) de cada tile no spritesheet de saída (propriedade {@code tile_size}). */
	static int TILE_SIZE = STD_SIZE;

	/**
	 * Ponto de entrada da ferramenta de geração de tiles.
	 * <p>
	 * Espera exatamente dois argumentos de linha de comando: o caminho para o
	 * arquivo de receita (como {@code graphics/tiles.rc}) e o diretório de saída
	 * onde serão gravados {@code tiles.png} e {@code tiles.idx}. Também aceita
	 * propriedades de sistema opcionais: {@code tile_size} (ex.: 3, 8, 16, 32),
	 * {@code skip_tiles} e {@code tile_count}.
	 * </p>
	 *
	 * @param args {@code args[0]} caminho do arquivo {@code tiles.rc};
	 *             {@code args[1]} diretório de destino dos arquivos gerados.
	 * @throws Exception se o número de argumentos for diferente de 2 ou se ocorrer
	 *                   erro de leitura, rasterização ou escrita de arquivos.
	 */
	public static void main(String [] args)
		throws Exception
	{
		if (args.length != 2) {
			throw new Exception("Wrong number of arguments");
		}

		// Lê propriedades de sistema opcionais que controlam resolução e recorte da faixa de tiles.
		if (System.getProperty("tile_size") != null) {
			TILE_SIZE = Integer.parseInt(System.getProperty("tile_size"));
		}
		if (System.getProperty("skip_tiles") != null) {
			SKIP_TILES = Integer.parseInt(System.getProperty("skip_tiles"));
		}
		if (System.getProperty("tile_count") != null) {
			COUNT_TILES = Integer.parseInt(System.getProperty("tile_count"));
		}

		File recipeFile = new File(args[0]);
		File outputDir = new File(args[1]);

		generateFromRecipe(recipeFile, outputDir);
	}

	/**
	 * Lê o arquivo de receita {@code tiles.rc}, compõe todos os tiles em uma
	 * tira vertical ({@code tiles.png}) na resolução {@link #TILE_SIZE} e grava
	 * o índice correspondente ({@code tiles.idx}) no diretório de saída.
	 *
	 * @param recipeFile arquivo de propriedades contendo a definição dos tiles ({@code tiles.rc}).
	 * @param outputDir  diretório onde {@code tiles.png} e {@code tiles.idx} serão criados.
	 * @throws IOException em caso de falha na leitura da receita, no carregamento das imagens
	 *                     ou na gravação dos arquivos de saída.
	 */
	static void generateFromRecipe(File recipeFile, File outputDir)
		throws IOException
	{
		Properties recipe = new Properties();
		recipe.load(
			new InputStreamReader(
				new FileInputStream(recipeFile),
				UTF8
			));

		// Obtém a lista ordenada de nomes de tiles e determina quantos serão compostos.
		String [] tileNames = generateTileNames(recipe);
		int ntiles = COUNT_TILES == -1 ? tileNames.length : COUNT_TILES;

		// Cria o buffer de saída como uma única coluna vertical de ntiles quadrados (TILE_SIZE x TILE_SIZE).
		BufferedImage buf = new BufferedImage(TILE_SIZE,TILE_SIZE*ntiles,BufferedImage.TYPE_INT_RGB);
		Graphics2D gr = buf.createGraphics();

		for (int i = 0; i < ntiles; i++) {
			int tileNumber = SKIP_TILES + i;
			if (!(tileNumber >= 0 && tileNumber < tileNames.length)) {
				continue;
			}

			String tileName = tileNames[tileNumber];
			String rawSpec = recipe.getProperty(tileName);
			assert rawSpec != null;

			// Interpreta a especificação completa do tile e resolve sua pilha de camadas visuais.
			TileSpec tileSpec = TileSpec.parse(tileNumber, tileName, rawSpec, recipe);
			FrameSpec ref = parseFrameSpec(tileSpec);
			if (ref == null) {
				// O tile está declarado na receita, mas não possui imagens associadas.
				continue;
			}

			// Desenha o tile na posição vertical correspondente ao seu índice no spritesheet.
			drawTo(ref, gr, 0, TILE_SIZE*i);
		}

		// Garante que o diretório de saída (e seus diretórios pais) exista antes da escrita.
		outputDir.mkdirs();

		// Grava o spritesheet composto contendo todos os tiles empilhados verticalmente.
		File outputFile = new File(outputDir, "tiles.png");
		System.out.println("Generating tiles array: "+outputFile);
		ImageIO.write(buf, "png", outputFile);

		// Grava o arquivo de índice que associa cada nome de tile ao seu deslocamento
		// (índice de linha) no spritesheet composto.
		File indexFile = new File(outputDir, "tiles.idx");
		System.out.println("Generating tiles index: "+indexFile);
		writeIndexFile(tileNames, indexFile);
	}

	/**
	 * Gera o arquivo textual {@code tiles.idx}, listando cada nome de tile
	 * seguido do seu índice numérico (posição vertical em unidades de tile no
	 * arquivo {@code tiles.png}).
	 * <p>
	 * Em tempo de execução, o motor de renderização do MicropolisJ lê esse índice
	 * para localizar rapidamente a coordenada Y ({@code indice * TILE_SIZE}) de
	 * qualquer tile dentro do spritesheet.
	 * </p>
	 *
	 * @param tileNames vetor ordenado com os nomes dos tiles extraídos de {@code tiles.rc}.
	 * @param indexFile arquivo de destino ({@code tiles.idx}) a ser gravado.
	 * @throws IOException se ocorrer erro ao criar ou escrever no arquivo de índice.
	 */
	static void writeIndexFile(String [] tileNames, File indexFile)
		throws IOException
	{
		PrintWriter out = new PrintWriter(
			new FileWriter(indexFile)
			);
		for (int i = 0; i < tileNames.length; i++) {
			out.printf("%s %d\n", tileNames[i], i);
		}
		out.close();
	}

	/**
	 * Desenha recursivamente uma pilha de camadas ({@link FrameSpec}) em uma
	 * célula {@code TILE_SIZE x TILE_SIZE} do spritesheet de destino.
	 * <p>
	 * Caso exista uma camada de fundo ({@code ref.background}), ela é desenhada
	 * primeiro (da camada mais baixa para a mais alta), permitindo compor
	 * elementos sobrepostos (por exemplo, construções ou animações sobre terreno).
	 * Os deslocamentos {@code offsetX} e {@code offsetY} — especificados na escala
	 * padrão de 16x16 ({@link #STD_SIZE}) — são reescalados proporcionalmente
	 * para o {@code basisSize} da imagem de origem.
	 * </p>
	 *
	 * @param ref   especificação da camada atual (e referência encadeada às camadas inferiores).
	 * @param gr    contexto gráfico {@link Graphics2D} do spritesheet de saída.
	 * @param destX coordenada X de destino (em pixels) no spritesheet.
	 * @param destY coordenada Y de destino (em pixels) no spritesheet.
	 * @throws IOException se ocorrer falha relacionada ao acesso da imagem.
	 */
	static void drawTo(FrameSpec ref, Graphics2D gr, int destX, int destY)
		throws IOException
	{
		if (ref.background != null) {
			drawTo(ref.background, gr, destX, destY);
		}

		SourceImage sourceImg = ref.image;

		// Copia o recorte proporcional da imagem de origem para o quadrado TILE_SIZE x TILE_SIZE de destino.
		gr.drawImage(
			sourceImg.image,
			destX, destY,
			destX+TILE_SIZE, destY+TILE_SIZE,
			ref.offsetX * sourceImg.basisSize / STD_SIZE,
			ref.offsetY * sourceImg.basisSize / STD_SIZE,
			(ref.offsetX + STD_SIZE) * sourceImg.basisSize / STD_SIZE,
			(ref.offsetY + STD_SIZE) * sourceImg.basisSize / STD_SIZE,
			null);
	}

	/**
	 * Encapsula uma imagem de origem já carregada em memória junto com o tamanho
	 * de referência de cada tile nessa imagem ({@code basisSize}).
	 * <p>
	 * Guardar {@code basisSize} permite converter corretamente as coordenadas de
	 * recorte definidas em {@code tiles.rc} (sempre baseadas em 16x16) tanto para
	 * fontes rasterizadas na resolução alvo ({@link #TILE_SIZE}) quanto para
	 * arquivos PNG genéricos na resolução padrão ({@link #STD_SIZE}).
	 * </p>
	 */
	static class SourceImage
	{
		/** Imagem carregada (rasterizada de SVG ou lida diretamente de PNG). */
		Image image;

		/** Dimensão base (em pixels) correspondente a um tile dentro desta imagem de origem. */
		int basisSize;

		/**
		 * Cria uma representação de imagem de origem com seu tamanho base de tile.
		 *
		 * @param image     objeto {@link Image} carregado.
		 * @param basisSize tamanho em pixels de um tile nesta imagem (ex.: 3, 8, 16 ou 32).
		 */
		SourceImage(Image image, int basisSize) {
			this.image = image;
			this.basisSize = basisSize;
		}
	}

	/**
	 * Representa uma camada gráfica de um tile na forma de lista encadeada.
	 * <p>
	 * Cada {@code FrameSpec} aponta para a camada imediatamente abaixo dele via
	 * {@link #background}, formando uma pilha que é desenhada de trás para frente
	 * em {@link #drawTo(FrameSpec, Graphics2D, int, int)}.
	 * </p>
	 */
	static class FrameSpec
	{
		/** Camada anterior (de fundo) a ser desenhada antes desta, ou {@code null} se for a base. */
		FrameSpec background;

		/** Imagem de origem contendo o sprite desta camada. */
		SourceImage image;

		/** Deslocamento horizontal (em pixels na escala 16x16) do recorte na imagem de origem. */
		int offsetX;

		/** Deslocamento vertical (em pixels na escala 16x16) do recorte na imagem de origem. */
		int offsetY;
	}

	/**
	 * Converte a lista de especificações de imagens de um {@link TileSpec} em uma
	 * pilha encadeada de objetos {@link FrameSpec}.
	 * <p>
	 * Cada entrada da lista segue o formato {@code nomeArquivo} ou
	 * {@code nomeArquivo@offsetX,offsetY}, onde {@code offsetX} e {@code offsetY}
	 * são expressos na escala padrão de 16x16 pixels.
	 * </p>
	 *
	 * @param spec especificação do tile obtida a partir de {@code tiles.rc}.
	 * @return a camada superior ({@link FrameSpec}) encadeada às camadas inferiores,
	 *         ou {@code null} caso o tile não possua imagens declaradas.
	 * @throws IOException se alguma imagem referenciada não puder ser localizada ou carregada.
	 */
	static FrameSpec parseFrameSpec(TileSpec spec)
		throws IOException
	{
		FrameSpec result = null;

		for (String layerStr : spec.getImages()) {

		FrameSpec rv = new FrameSpec();
		rv.background = result;
		result = rv;

		// Separa o nome do arquivo de imagem das coordenadas opcionais após '@'.
		String [] parts = layerStr.split("@", 2);
		rv.image = loadImage(parts[0]);

		if (parts.length >= 2) {
			String offsetInfo = parts[1];
			parts = offsetInfo.split(",");
			if (parts.length >= 1) {
				rv.offsetX = Integer.parseInt(parts[0]);
			}
			if (parts.length >= 2) {
				rv.offsetY = Integer.parseInt(parts[1]);
			}
		}// fim do bloco de coordenadas opcionais após '@' no especificador de imagem

		}// fim do laço por camada na especificação do tile

		return result;
	}

	/**
	 * Procura o executável do Inkscape nos diretórios padrão do sistema
	 * operacional (Linux e Windows) para rasterizar arquivos vetoriais SVG.
	 *
	 * @return referência {@link File} para o binário do Inkscape encontrado.
	 * @throws Error se o executável do Inkscape não for encontrado em nenhum caminho testado.
	 */
	static File findInkscape()
	{
		String exeName = "inkscape";
		if (System.getProperty("os.name").startsWith("Windows")) {
			exeName += ".exe";
		}

		File [] pathsToTry = {
			new File("/usr/bin"),
			new File("c:\\Program Files\\Inkscape"),
			new File("c:\\Program Files (x86)\\Inkscape")
			};
		for (File p : pathsToTry) {
			File f = new File(p, exeName);
			if (f.exists()) {
				return f;
			}
		}
		throw new Error("INKSCAPE not installed (or not found)");
	}

	/** Diretório intermediário usado para armazenar em cache os PNGs rasterizados a partir de SVGs. */
	static File stagingDir = new File("generated");

	/**
	 * Converte um arquivo vetorial SVG em uma imagem PNG rasterizada na
	 * resolução correspondente a {@link #TILE_SIZE}, utilizando o Inkscape.
	 * <p>
	 * A densidade de exportação é calculada proporcionalmente à base de 90 DPI
	 * (padrão clássico do Inkscape para 16x16): {@code TILE_SIZE * 90.0 / STD_SIZE}.
	 * Se o PNG já existir em {@link #stagingDir} com data de modificação mais
	 * recente que a do SVG, a rasterização é reaproveitada sem reexecutar o Inkscape.
	 * </p>
	 *
	 * @param fileName nome base do arquivo gráfico (sem extensão).
	 * @param svgFile  arquivo SVG de entrada.
	 * @return o arquivo PNG gerado (ou reutilizado do cache em {@link #stagingDir}).
	 * @throws IOException se ocorrer erro ao executar o processo externo do Inkscape.
	 */
	static File renderSvg(String fileName, File svgFile)
		throws IOException
	{
		File pngFile = new File(stagingDir, fileName+"_"+TILE_SIZE+"x"+TILE_SIZE+".png");
		if (pngFile.exists() &&
			pngFile.lastModified() > svgFile.lastModified())
		{
			// O arquivo PNG em cache já está atualizado em relação ao SVG de origem.
			return pngFile;
		}

		File inkscapeBin = findInkscape();

		System.out.println("Generating raster image: "+pngFile);
		if (pngFile.exists()) {
			pngFile.delete();
		}
		else {
			pngFile.getParentFile().mkdirs();
		}

		// Monta a linha de comando do Inkscape ajustando o DPI para a resolução alvo (3, 8, 16 ou 32).
		String [] cmdline = {
			inkscapeBin.toString(),
			"--export-dpi="+(TILE_SIZE*90.0/STD_SIZE),
			"--export-png="+pngFile.toString(),
			svgFile.toString()
			};
		Process p = Runtime.getRuntime().exec(cmdline);
		int exit_value;
		try {
			exit_value = p.waitFor();
		}
		catch (InterruptedException e) {
			throw new RuntimeException(e);
		}

		if (exit_value != 0) {
			throw new RuntimeException("Helper exit status: "+exit_value);
		}

		if (!pngFile.exists()) {
			throw new RuntimeException("File not found: "+pngFile);
		}

		return pngFile;
	}

	/**
	 * Retorna a {@link SourceImage} associada ao nome base informado, usando o
	 * cache em memória {@link #loadedImages} para evitar recarregamentos repetidos.
	 *
	 * @param fileName nome base do arquivo de imagem (sem extensão), conforme usado em {@code tiles.rc}.
	 * @return a imagem carregada com seu respectivo {@code basisSize}.
	 * @throws IOException se o arquivo de imagem não for encontrado ou não puder ser lido.
	 */
	static SourceImage loadImage(String fileName)
		throws IOException
	{
		if (!loadedImages.containsKey(fileName)) {
			loadedImages.put(fileName,
				loadImageReal(fileName));
		}

		return loadedImages.get(fileName);
	}

	/**
	 * Localiza e carrega do disco a melhor variante disponível para uma imagem de
	 * origem na resolução {@link #TILE_SIZE}, seguindo uma ordem de prioridade.
	 * <p>
	 * Ordem de busca aplicada:
	 * </p>
	 * <ol>
	 *   <li>{@code <fileName>_<TILE_SIZE>x<TILE_SIZE>.svg} (rasterizado via Inkscape com {@code basisSize = TILE_SIZE});</li>
	 *   <li>{@code <fileName>.svg} (rasterizado via Inkscape com {@code basisSize = TILE_SIZE});</li>
	 *   <li>{@code <fileName>_<TILE_SIZE>x<TILE_SIZE>.png} (PNG pré-renderizado específico da resolução, {@code basisSize = TILE_SIZE});</li>
	 *   <li>{@code <fileName>.png} (PNG genérico na escala padrão, {@code basisSize = STD_SIZE}, redimensionado ao desenhar).</li>
	 * </ol>
	 *
	 * @param fileName nome base do arquivo gráfico (sem extensão).
	 * @return instância de {@link SourceImage} pronta para recorte e composição.
	 * @throws IOException se nenhuma variante {@code .svg} ou {@code .png} existir para {@code fileName}.
	 */
	static SourceImage loadImageReal(String fileName)
		throws IOException
	{
		File svgFile, pngFile = null;

		// Prioridade 1 e 2: tenta localizar SVG específico da resolução ou SVG genérico.
		svgFile = new File(fileName+"_"+TILE_SIZE+"x"+TILE_SIZE+".svg");

		if (svgFile.exists()) {
			pngFile = renderSvg(fileName, svgFile);
		}
		else {
			svgFile = new File(fileName+".svg");
			if (svgFile.exists()) {
				pngFile = renderSvg(fileName, svgFile);
			}
		}

		if (pngFile != null && pngFile.exists()) {
			ImageIcon ii = new ImageIcon(pngFile.toString());
			return new SourceImage(
				ii.getImage(),
				TILE_SIZE);
		}

		// Prioridade 3: tenta localizar PNG específico para a resolução alvo (ex.: 3x3, 8x8, 16x16, 32x32).
		pngFile = new File(fileName+"_"+TILE_SIZE+"x"+TILE_SIZE+".png");
		if (pngFile.exists()) {
			ImageIcon ii = new ImageIcon(pngFile.toString());
			return new SourceImage(
				ii.getImage(),
				TILE_SIZE);
		}

		// Prioridade 4: usa PNG genérico na resolução padrão (16x16), deixando o escalonamento para drawTo().
		pngFile = new File(fileName+".png");
		if (pngFile.exists()) {
			ImageIcon ii = new ImageIcon(pngFile.toString());
			return new SourceImage(
				ii.getImage(),
				STD_SIZE);
		}

		throw new IOException("File not found: "+fileName+".{svg,png}");
	}
}

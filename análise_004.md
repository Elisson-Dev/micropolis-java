# Log de Tradução e Documentação Didática (PT-BR) — MicropolisJ

Registro completo do processo de tradução de comentários existentes e inclusão de documentação didática (Javadoc + comentários internos) em **português do Brasil** em todo o código-fonte Java do projeto, preparando a base como material de estudo.

---

## 1. Resumo e Métricas

| Métrica | Valor |
|---|---|
| **Arquivos Java documentados** | 62 / 62 (100%) |
| **Linhas antes da documentação** | 15.016 |
| **Linhas após documentação e revisão** | 21.424 (+6.408 linhas incluindo Javadoc/comentários e seletor de idioma) |
| **Arquivos com Javadoc** | 62 / 62 (0 pendentes, 0 erros de doclint) |
| **Codificação** | UTF-8 válido com acentuação PT-BR completa em todos os 62 arquivos |
| **Integridade do código** | Nenhuma linha de código executável alterada na revisão documental; cabeçalhos GPLv3 preservados |
| **Ajuste de build** | Adicionado `-encoding UTF-8` ao comando `javac` em `compile.sh` |
| **Compilação (`./compile.sh`)** | Sucesso (OpenJDK 25, 0 erros, `micropolisj.jar` gerado) |
| **Teste de fumaça (headless)** | `MapGenerator` + 64 ticks de `Micropolis.animate()` → `OK` (`120x100`, `cityTime=2`) |

### Distribuição por Pacote

| Pacote | Arquivos | Linhas Finais |
|---|---:|---:|
| `micropolisj` | 1 | 66 |
| `micropolisj.engine` | 44 | 13.572 |
| `micropolisj.gui` | 12 | 6.252 |
| `micropolisj.util` | 3 | 939 |
| `micropolisj.build_tool` | 2 | 595 |
| **Total** | **62** | **21.424** |

---

## 2. Log Detalhado por Bloco Documentado

### Bloco 1 — Motor Principal (`Micropolis.java` — 1 arquivo, 3.477 linhas)
- `src/micropolisj/engine/Micropolis.java` (3.477 linhas)
  - Javadoc completo da classe, da interface `Listener` (padrão **Observer** com `addListener`, `addMapListener`, `addEarthquakeListener` e métodos `fire*`) e das classes internas `History` e `FinancialHistory`.
  - Documentação dos mapas em múltiplas escalas: 1×1 (`map`, `powerMap`), 2×2 (`landValueMem`, `pollutionMem`, `crimeMem`, `popDensity`, `trfDensity`), 4×4 (`terrainMem`) e 8×8 (`rateOGMem`, `fireStMap`, `fireRate`, `policeMap`, `policeMapEffect`, `comRate`).
  - Operações bit a bit (`LOMASK`, `PWRBIT`, `ALLBITS`), ciclo de simulação em 16 fases (`simulate`), propagação de energia por pilha iterativa (`powerScan`), suavização de matrizes (`doSmooth`, `smoothTerrain`, `smoothFirePoliceMap`), válvulas RCI (`setValves`), finanças e orçamento (`generateBudget`), desastres e protocolo binário `.cty` (27.120 bytes + cabeçalho opcional de 128 bytes e ponto fixo 16.16).

### Bloco 2 — Janela Principal Swing (`MainWindow.java` — 1 arquivo, 2.426 linhas)
- `src/micropolisj/gui/MainWindow.java` (2.426 linhas)
  - Javadoc completo de `MainWindow` (`JFrame`, `Micropolis.Listener`, `EarthquakeListener`) e das classes internas `EarthquakeStepper` e `LanguageOption`.
  - Explicação da montagem de layout (`BorderLayout`/`GridBagLayout`), menus, toolbar, atalhos globais (`InputMap`/`ActionMap`), interação de mouse com ferramentas (`ToolStroke`), controle de estado sujo (`dirty1`/`dirty2`), loop principal na EDT (`javax.swing.Timer`), efeito de tremor em terremotos, áudio (`citySound`), orçamento, diálogos, centralização dos `ResourceBundle`s e troca de idioma em tempo de execução (*Opções → Idioma*).

### Bloco 3 — Simulação de Tiles, Terreno, Tráfego e Geração de Mapas (5 arquivos, 2.951 linhas)
- `src/micropolisj/engine/TileBehavior.java` (80 linhas) — Padrões **Template Method** (`processTile`) + **Strategy** (`apply`).
- `src/micropolisj/engine/MapScanner.java` (1.263 linhas) — Enum `MapScanner.B`, energia de zonas, construção (`zonePlop`), usinas (risco de *meltdown*), polícia/bombeiros, hospitais/igrejas, reparo periódico e crescimento/decaimento R/C/I.
- `src/micropolisj/engine/TerrainBehavior.java` (489 linhas) — Enum `TerrainBehavior.B`, fogo, enchentes, radiação, desgaste viário/ferroviário, pontes levadiças com `CHANNEL` e explosões.
- `src/micropolisj/engine/TrafficGen.java` (357 linhas) — Enum `ZoneType`, busca de rotas por passeio aleatório com pilha de retrocesso (`positions`), perímetro 3×3 e acúmulo em `trfDensity`.
- `src/micropolisj/engine/MapGenerator.java` (762 linhas) — Enum `CreateIsland`, geração procedural de ilhas, rios largos/estreitos, lagos, *autotiling* de margens por máscara de 4 bits e dispersão/suavização de florestas.

### Bloco 4 — Hierarquia de Sprites Móveis (9 arquivos, 1.513 linhas)
- `src/micropolisj/engine/SpriteKind.java` (63 linhas) — Enumeração de tipos de sprites (`TRA`, `COP`, `AIR`, `SHI`, `GOD`, `TOR`, `EXP`, `BUS`).
- `src/micropolisj/engine/Sprite.java` (338 linhas) — Classe abstrata base, coordenadas em `1/16` de tile, ciclo de vida (`frame == 0`), **Template Method** (`move` → `moveImpl`), rosa dos ventos (`Gdtab`), colisões e `destroyTile`.
- `src/micropolisj/engine/AirplaneSprite.java` (131 linhas) — Decolagem (quadros 9..11), voo (1..8) e colisões aéreas.
- `src/micropolisj/engine/ExplosionSprite.java` (105 linhas) — Animação de 6 quadros e propagação de fogo em "X".
- `src/micropolisj/engine/HelicopterSprite.java` (147 linhas) — Patrulha, alertas de trânsito e perseguição a monstros/tornados.
- `src/micropolisj/engine/MonsterSprite.java` (243 linhas) — Marcha até o pico de poluição, 16 quadros e destruição no caminho.
- `src/micropolisj/engine/ShipSprite.java` (217 linhas) — Navegação em canais/pontes (`BtClrTab`), desvio e naufrágio.
- `src/micropolisj/engine/TornadoSprite.java` (127 linhas) — Animação pendular, movimento errático e destruição.
- `src/micropolisj/engine/TrainSprite.java` (154 linhas) — Sincronismo de 4 ticks/tile, curvas e travessia subaquática.

### Bloco 5 — Subsistema de Ferramentas de Edição (10 arquivos, 2.078 linhas)
- `src/micropolisj/engine/MicropolisTool.java` (147 linhas) — Enum de ferramentas, custos e padrão **Factory Method** (`beginStroke`).
- `src/micropolisj/engine/ToolResult.java` (28 linhas) — Códigos de retorno transacionais (`SUCCESS`, `NONE`, `UH_OH`, `INSUFFICIENT_FUNDS`).
- `src/micropolisj/engine/ToolEffectIfc.java` (73 linhas) — Interface central do padrão **Command / Transaction**.
- `src/micropolisj/engine/ToolEffect.java` (172 linhas) — Leitura consistente (*read-your-own-writes*) e commit atômico (`apply()`).
- `src/micropolisj/engine/ToolPreview.java` (234 linhas) — Buffer expansível para pré-visualização na GUI e registro de alterações.
- `src/micropolisj/engine/TranslatedToolEffect.java` (78 linhas) — Padrão **Decorator / Adapter** de coordenadas locais `(dx, dy)`.
- `src/micropolisj/engine/ToolStroke.java` (513 linhas) — Fluxo `getPreview()`/`apply()`, zonas multi-tile, parque e reconexão automática por máscara de 4 bits (`fixZone`/`fixSingle`).
- `src/micropolisj/engine/Bulldozer.java` (167 linhas) — Demolição de tiles simples e zonas multi-tile (3×3, 4×4, 6×6) com geração de entulho.
- `src/micropolisj/engine/BuildingTool.java` (82 linhas) — Posicionamento único de prédios públicos (sem repetição em grade no arraste).
- `src/micropolisj/engine/RoadLikeTool.java` (574 linhas) — Construção linear bidirecional de estradas, trilhos e fios, incluindo pontes, túneis e cruzamentos.

### Bloco 6 — Tiles, Avaliação, Orçamento, Listeners e Objetos de Valor (19 arquivos, 3.553 linhas)
- `src/micropolisj/engine/TileConstants.java` (1.260 linhas) — IDs de tiles, máscaras de bits (`LOMASK`, `ALLBITS`, `PWRBIT`) e tabelas de auto-conexão.
- `src/micropolisj/engine/TileSpec.java` (672 linhas) — Arquitetura orientada a dados (`tiles.rc`), parser `Scanner`, herança de atributos e `BuildingInfo`.
- `src/micropolisj/engine/Tiles.java` (188 linhas) — Carregamento em duas passadas de `/tiles.rc` e vinculação de `owner`.
- `src/micropolisj/engine/CityEval.java` (443 linhas) — Valor patrimonial, classificação de porte, votação de problemas e pontuação/aprovação do prefeito.
- `src/micropolisj/engine/CityBudget.java` (63 linhas) — Caixa e contas *escrow*.
- `src/micropolisj/engine/BudgetNumbers.java` (64 linhas) — DTO de projeção orçamentária.
- `src/micropolisj/engine/CityDimension.java` (81 linhas) — Dimensões `(width, height)`.
- `src/micropolisj/engine/CityLocation.java` (88 linhas) — Coordenadas `(x, y)` no mapa.
- `src/micropolisj/engine/CityRect.java` (90 linhas) — Retângulo de área no mapa sem dependência de AWT.
- `src/micropolisj/engine/ZoneStatus.java` (59 linhas) — DTO da ferramenta de consulta de zona.
- `src/micropolisj/engine/GameLevel.java` (66 linhas) — Níveis de dificuldade (0..2) e fundos iniciais.
- `src/micropolisj/engine/CityProblem.java` (35 linhas) — Enum dos 7 problemas urbanos.
- `src/micropolisj/engine/Disaster.java` (29 linhas) — Enum dos 6 desastres invocáveis.
- `src/micropolisj/engine/MapState.java` (51 linhas) — Enum dos filtros e overlays do minimapa.
- `src/micropolisj/engine/MicropolisMessage.java` (146 linhas) — Mensagens e notificações da cidade.
- `src/micropolisj/engine/Sound.java` (78 linhas) — Mapeamento de efeitos sonoros `.wav`.
- `src/micropolisj/engine/Speed.java` (60 linhas) — Velocidades da simulação (`PAUSED` a `SUPER_FAST`).
- `src/micropolisj/engine/MapListener.java` (53 linhas) — Interface Observer de alterações do mapa/sprites.
- `src/micropolisj/engine/EarthquakeListener.java` (25 linhas) — Interface Observer de início de terremoto.

### Bloco 7 — Componentes da Interface Gráfica (`micropolisj.gui` — 11 arquivos, 3.826 linhas)
- `src/micropolisj/gui/MicropolisDrawingArea.java` (638 linhas) — Renderização do mapa (`paintComponent`, `clipRect`), `Scrollable`, `MapListener`, piscamento de falta de energia (`LIGHTNINGBOLT`), pan com botão do meio e tremor senoidal.
- `src/micropolisj/gui/OverlayMapView.java` (753 linhas) — Minimapa 3×3 px/tile, escalas de mapa de calor (`getCI`, `getCI_rog`), overlays 2×2/8×8 e sincronização bidirecional de viewport (`ConnectedView`).
- `src/micropolisj/gui/BudgetDialog.java` (518 linhas) — Diálogo interativo de orçamento com `JSpinner`/`JSlider` e histórico financeiro.
- `src/micropolisj/gui/GraphsPane.java` (446 linhas) — Gráficos históricos de 10 e 120 anos com `Graphics2D`/`Path2D.Double`.
- `src/micropolisj/gui/EvaluationPane.java` (377 linhas) — Painel de opinião pública, problemas e pontuação da cidade.
- `src/micropolisj/gui/NewCityDialog.java` (303 linhas) — Geração/navegação de prévias de mapa com duas pilhas (`previousMaps`/`nextMaps`) e escolha de dificuldade.
- `src/micropolisj/gui/NotificationPane.java` (243 linhas) — Recorte de 160×160 px sobre o local do evento, mensagens HTML e tabela de consulta de zona.
- `src/micropolisj/gui/DemandIndicator.java` (210 linhas) — Indicador gráfico de demanda R/C/I.
- `src/micropolisj/gui/TileImages.java` (207 linhas) — Padrão **Flyweight/Cache** de spritesheets e redimensionamento de sprites.
- `src/micropolisj/gui/MessagesPane.java` (71 linhas) — Log somente leitura de mensagens localizadas (`JTextPane`).
- `src/micropolisj/gui/ColorParser.java` (60 linhas) — Parser utilitário de cores `#RRGGBB` e `rgba(...)`.

### Bloco 8 — Entrypoint, Utilitários de Tradução e Ferramentas de Build (6 arquivos, 1.600 linhas)
- `src/micropolisj/Main.java` (66 linhas) — Inicialização segura da GUI Swing na Event Dispatch Thread (EDT) via `SwingUtilities.invokeLater`.
- `src/micropolisj/build_tool/MakeTiles.java` (513 linhas) — Composição em camadas de `tiles.png` e `tiles.idx` a partir de `graphics/tiles.rc` (3×3, 8×8, 16×16, 32×32).
- `src/micropolisj/build_tool/RearrangeTiles.java` (82 linhas) — Utilitário de reorganização de spritesheets 16×16 em grade de 16 colunas.
- `src/micropolisj/util/TranslationTool.java` (442 linhas) — Interface gráfica de tradução por `Locale` com teste em nova JVM (`-Dmicropolisj.ignore_language_pref=true`).
- `src/micropolisj/util/StringsModel.java` (449 linhas) — Modelo MVC (`AbstractTableModel`) para carregamento/salvamento de `.properties`.
- `src/micropolisj/util/TranslatedStringsTable.java` (48 linhas) — View `JTable` com editor de texto em linha para traduções.

---

## 3. Roteiro Sugerido de Estudo

1. **Entrada e Swing (EDT):** `Main.java` → `MainWindow.java`
2. **Motor e Padrão Observer:** `Micropolis.java`, `MapListener.java`, `EarthquakeListener.java`
3. **Tiles orientados a dados e máscaras de bits:** `TileConstants.java` → `TileSpec.java` → `Tiles.java`
4. **Simulação por Tile (Template Method + Strategy):** `TileBehavior.java`, `MapScanner.java`, `TerrainBehavior.java`, `TrafficGen.java`, `MapGenerator.java`
5. **Ferramentas Transacionais (Command + Decorator + Factory Method):** `MicropolisTool.java`, `ToolStroke.java`, `ToolEffect.java`, `ToolPreview.java`, `TranslatedToolEffect.java`
6. **Sprites Móveis e Renderização Swing:** `Sprite.java`, `MicropolisDrawingArea.java`, `OverlayMapView.java`, `TileImages.java`
7. **Pipeline de Assets e Internacionalização:** `MakeTiles.java`, `TranslationTool.java`, `StringsModel.java`

---

## 4. Revisão Geral de Documentação e Comentários

Em uma rodada posterior de revisão completa (sem alterar nenhuma linha de código executável):
- **Acentuação PT-BR em `Micropolis.java`:** restaurada a acentuação correta em todos os ~940 comentários/Javadocs do motor principal (antes o único arquivo sem acentos).
- **Correção de erro de doclint em `TileConstants.java`:** ajustados os cabeçalhos Javadoc `<h3>` para `<h2>` (eliminando o único erro do utilitário `javadoc`).
- **Comentários da troca dinâmica de idioma:** atualizados os Javadocs em `MainWindow.java` (incluindo `LanguageOption`, `makeMenu()` e `reloadOptions()`), `TranslationTool.java` (`-Dmicropolisj.ignore_language_pref=true`) e nos 7 painéis/diálogos Swing que mantêm referências de instância aos `ResourceBundle`s de `MainWindow`.
- **Documentação de pacotes e guias do projeto:** revisados e sincronizados `src/micropolisj/engine/package.html`, `src/micropolisj/gui/package.html` (corrigindo `funtionality` e `OverlapMapView`), `README`, `INSTALL`, `HACKING`, `FILE_FORMAT.txt` (corrigindo `commericial` e detalhando offsets/campos), `graphics/HACKING.txt`, `TODO` (`tfDensity` → `trfDensity`) e `análise_001.md`–`análise_004.md` (contagens, diagramas e referências de linha atualizadas).

---

## 5. Ampliação do Repositório — Ports em Python

Após a documentação integral da base Java, o repositório foi ampliado com dois ports derivados em **Python 3**, ambos sob a mesma licença **GNU GPLv3 + termos adicionais da Seção 7** (`COPYING` preservado na íntegra em todas as subárvores):

- **`micropolis-py-Tkinter/` (Python 3 + Tkinter):** 70 módulos `.py` em `src/` (15.959 linhas) + 8 testes automatizados em `tests/` validando equivalência determinística com o Java (`JavaRandom`, geração de mapas, 500 ticks de simulação e interoperabilidade `.cty`). Documentação em `micropolis-py-Tkinter/README.md`, `CONVERSION_GUIDE.md` e `README.orig.md`.
- **`micropolis-py_pygames/` (Python 3 + Pygame + Pillow):** 71 módulos `.py` em `src/` (14.665 linhas) com cabeçalho GPLv3 em 100% dos arquivos, motor headless desacoplado, GUI interativa em Pygame, `MakeTiles` com Pillow, `TranslationTool` em Pygame e documentação didática/UML dedicada em `micropolis-py_pygames/análise_001.md`–`análise_004.md`.
- **Consistência e conformidade:** `.gitignore` da raiz e dos ports sincronizados para ignorar ambientes virtuais (`.venv/`), caches Python e diretórios `build/`; `README` da raiz e `micropolis-py_pygames/README` alinhados com aviso explícito de versão modificada e reprodução integral dos termos adicionais da GPL Seção 7.

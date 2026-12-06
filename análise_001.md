# Análise Técnica — MicropolisJ

## 1. Visão Geral
- **Projeto:** MicropolisJ (port em Java do Micropolis clássico).
- **Tamanho:** **21.424 linhas** em **62 arquivos Java** (incluindo Javadoc e comentários didáticos em PT-BR; ~15.016 linhas antes da documentação), além de assets gráficos (`graphics/`, `resources/`), efeitos sonoros (`.wav`) e arquivos de internacionalização em 5 idiomas (`strings/`: `en`, `pt-BR`, `de`, `fr`, `sv`).
- **Stack:** Java puro + **Swing/AWT** para interface, `javax.sound` para áudio, script shell `compile.sh` para build em JDKs modernos e **Apache Ant** (`build.xml`, legado) para empacotamento em JAR.
- **Dependências externas:** nenhuma em tempo de execução (`extlib/` vazio).

---

## 2. Arquitetura e Organização

O projeto divide-se em 5 pacotes:

1. **`micropolisj`** (1 classe) — Ponto de entrada (`src/micropolisj/Main.java`), responsável por iniciar a interface Swing na Event Dispatch Thread (EDT).
2. **`micropolisj.engine`** (44 arquivos) — Núcleo da simulação, independente de Swing/AWT:
   - `src/micropolisj/engine/Micropolis.java`: motor principal, estado do mapa, mapas de densidade/overlay (2×2, 4×4, 8×8), finanças, desastres e serialização `.cty`.
   - `src/micropolisj/engine/MapScanner.java` e `src/micropolisj/engine/TerrainBehavior.java`: comportamento por tile a cada ciclo de simulação (herdam de `TileBehavior`).
   - `src/micropolisj/engine/ToolStroke.java`, `ToolEffect.java`, `ToolPreview.java` e `MicropolisTool.java`: sistema transacional de ferramentas (permite pré-visualizar custos e alterações antes da aplicação definitiva).
   - `src/micropolisj/engine/Sprite.java` e subclasses (`AirplaneSprite`, `MonsterSprite`, `TornadoSprite`, `ShipSprite`, `TrainSprite`, `HelicopterSprite`, `ExplosionSprite`): entidades móveis.
   - `src/micropolisj/engine/Tiles.java` e `TileSpec.java`: metadados orientados a dados carregados de `graphics/tiles.rc`.
   - `src/micropolisj/engine/CityEval.java`, `TrafficGen.java` e `MapGenerator.java`: avaliação da cidade, geração de tráfego e geração procedural de mapas.
3. **`micropolisj.gui`** (12 classes) — Interface Swing:
   - `src/micropolisj/gui/MainWindow.java`: janela principal, menus (incluindo troca de idioma em tempo de execução em *Opções → Idioma* com persistência via `Preferences`), barra de ferramentas, loop de simulação via `javax.swing.Timer` e reprodução de áudio.
   - `src/micropolisj/gui/MicropolisDrawingArea.java` e `OverlayMapView.java`: renderização do mapa principal (zoom 8×8, 16×16, 32×32) e minimapa com overlays.
   - Painéis e diálogos auxiliares: orçamento (`BudgetDialog`), criação de cidade (`NewCityDialog`), gráficos (`GraphsPane`), avaliação (`EvaluationPane`), demanda (`DemandIndicator`), mensagens (`MessagesPane`), notificações (`NotificationPane`), cache de imagens (`TileImages`) e parser de cores (`ColorParser`).
4. **`micropolisj.build_tool`** (2 classes) — Ferramentas de build:
   - `src/micropolisj/build_tool/MakeTiles.java`: gera os spritesheets `tiles.png` e índices `tiles.idx` a partir de `graphics/tiles.rc`.
   - `src/micropolisj/build_tool/RearrangeTiles.java`: utilitário auxiliar para manipulação de tiles.
5. **`micropolisj.util`** (3 classes) — Ferramenta gráfica integrada de localização (`TranslationTool.java`, `StringsModel.java`, `TranslatedStringsTable.java`).

---

## 3. Pontos Fortes
- **Desacoplamento Engine ↔ UI:** o pacote `engine` não importa Swing/AWT e notifica mudanças via listeners (`Micropolis.Listener`, `MapListener`, `EarthquakeListener`), facilitando testes headless ou novos front-ends.
- **Execução single-threaded previsível:** toda a simulação roda na EDT via `javax.swing.Timer` (`MainWindow.java:1887-1936`), evitando *race conditions* entre simulação e renderização.
- **Sistema transacional de ferramentas:** o uso de `ToolEffectIfc` / `ToolPreview` reutiliza a mesma lógica para pré-visualização de arraste e aplicação real no mapa.
- **Tiles orientados a dados:** propriedades de animação, energia, inflamabilidade e prédios multi-tile são declaradas em `graphics/tiles.rc` em vez de tabelas hardcoded espalhadas pelo código.
- **Compatibilidade com `.cty` clássico:** suporte ao formato binário original, incluindo detecção do cabeçalho opcional de 128 bytes (`Micropolis.java:2727-2738`).
- **Internacionalização dinâmica:** pacotes de strings centralizados em `MainWindow` (`strings`, `cityStrings`, `cityMessageStrings`, `statusStrings`) com troca de idioma em tempo de execução e suporte a português do Brasil (`strings/*_pt.properties`).

---

## 4. Bugs, Vazamentos de Recursos e Riscos Encontrados

1. **Vazamento de linhas de áudio (`Clip` nunca fechado)** — `src/micropolisj/gui/MainWindow.java:2257-2265`
   - Cada reprodução de som chama `AudioSystem.getClip()` e `AudioSystem.getAudioInputStream(afile)` sem nunca fechar o `Clip` ou o stream (ausência de `LineListener` para `LineEvent.Type.STOP`). Em sessões prolongadas, isso esgota os canais disponíveis no mixer de áudio.
2. **Vazamento de contextos `Graphics2D` sem `dispose()`**
   - `src/micropolisj/gui/TileImages.java:117-124` e `197-204`
   - `src/micropolisj/gui/OverlayMapView.java:179-182`
   - `src/micropolisj/build_tool/MakeTiles.java:136`
3. **Streams não fechados com segurança e leitura parcial ignorada**
   - `src/micropolisj/engine/Micropolis.java:2727-2829`: `load()` e `save()` não utilizam `try-finally` / `try-with-resources`; além disso, `fis.read(bbHeader)` (linha 2735) ignora o número de bytes efetivamente lidos.
   - `src/micropolisj/engine/Tiles.java:91-96` e `src/micropolisj/build_tool/MakeTiles.java:124-128` abrem `InputStreamReader` sem fechá-los explicitamente.
4. **Bug de sobrescrita em hospitais e igrejas** — `src/micropolisj/engine/MapScanner.java:454-468`
   - `makeHospital()` usa dois `if` sequenciais (com comentário `//FIXME- deveria ser 'else if'...`): se a cidade precisar de hospital e igreja simultaneamente, o hospital é criado e imediatamente sobrescrito pela igreja no mesmo tile.
5. **Bug latente em `ToolStroke.getBounds()`** — `src/micropolisj/engine/ToolStroke.java:175-217`
   - Ao arrastar para a esquerda (`xdest < xpos`, linha 215), `r.width` multiplica por `tool.getHeight()` em vez de `tool.getWidth()`. Atualmente não se manifesta apenas porque todas as ferramentas são quadradas.
6. **Hardcode de dimensões na serialização** — `src/micropolisj/engine/Micropolis.java:2668-2717`
   - Embora `Micropolis(int width, int height)` suporte dimensões customizadas, `loadMap()` e `writeMap()` usam fixamente `DEFAULT_WIDTH` (120) × `DEFAULT_HEIGHT` (100).
7. **Assertiva quebrável com saldo negativo** — `src/micropolisj/engine/Micropolis.java:2398`
   - `assert yumDuckets >= 0;` em `generateBudget()` pode falhar com `AssertionError` quando `-ea` está habilitado, pois `budget.totalFunds` pode ficar negativo (problema documentado em `TODO:4-8`).
8. **Estado derivado incompleto após carregar jogo salvo** — `src/micropolisj/engine/Micropolis.java:2776-2795`
   - No `load()`, apenas `checkPowerMap()` é chamado (sem atualizar o bit `PWRBIT` nos tiles imediatamente), deixando mapas de valor do terreno, poluição, crime, cobertura de polícia/bombeiros e avaliação desatualizados nos primeiros ticks (também registrado em `TODO:10-16`).

---

## 5. Qualidade Estrutural, Performance e Manutenibilidade
- **God Classes:** `Micropolis.java` (3.477 linhas) e `MainWindow.java` (2.426 linhas) concentram cerca de **28%** do projeto inteiro (incluindo documentação). Simulação, persistência `.cty`, orçamento, desastres, mensagens e propagação de energia poderiam ser separados em classes coesas.
- **Ausência de testes automatizados no núcleo Java:** não há diretório de testes JUnit na base Java (embora o `engine` seja headless e aceite um `PRNG` configurável). Em contrapartida, o port `micropolis-py-Tkinter/tests/` já fornece 8 testes automatizados (incluindo equivalência determinística com o Java) e `micropolis-py_pygames/` conta com verificação headless de simulação, `.cty` e renderização Pygame.
- **Varredura total em `animateTiles()`:** `Micropolis.java:2908-2924` itera sobre todos os 12.000 tiles a cada tick de animação, disparando `fireTileChanged()` individualmente para cada tile alterado em vez de rastrear apenas tiles animados ou agrupar regiões sujas.
- **Encapsulamento fraco e código morto:**
  - Campos internos expostos como `public` ou package-private mutáveis em `Micropolis`, `Sprite` (`Sprite.java:58-82`) e `CityEval`.
  - Variáveis e métodos não utilizados: `tilesList` e `checkTiles()` vazio em `Tiles.java:87,182`, `zoneBase` em `Micropolis.java:3158` e `clearMes()` vazio em `Micropolis.java:3395-3399`.

---

## 6. Build e Compatibilidade no Ambiente Atual
- `build.xml:75-84` (legado) define `source="1.6" target="1.6"`, incompatível com JDKs modernos (no ambiente atual há **OpenJDK 25**, que não aceita `-source 1.6`, além de o `ant` não estar instalado).
- `build.xml:36-40` utiliza `<native2ascii>` para converter arquivos `.utf8` em `.properties`. Desde o **Java 9**, `ResourceBundle` lê arquivos `.properties` em UTF-8 nativamente, tornando essa etapa desnecessária.
- Para contornar essas limitações em JDKs modernos sem alterar a estrutura legada, o repositório fornece o script `./compile.sh`, que compila com `javac -encoding UTF-8`, gera os spritesheets em modo headless (`MakeTiles`), copia os recursos e `.properties`/`.utf8` e empacota `micropolisj.jar`.

---

## 7. Ampliação do Repositório — Ports em Python (`micropolis-py-Tkinter/` e `micropolis-py_pygames/`)

Além da implementação Java/Swing na raiz, o repositório reúne dois ports derivados em **Python 3**, ambos preservando a hierarquia de pacotes (`src/micropolisj/{engine,gui,util,build_tool}`), os assets (`graphics/`, `resources/`, `strings/`), o formato binário `.cty` (27.120 bytes) e o licenciamento **GNU GPLv3 + termos adicionais da Seção 7** (`COPYING` idêntico byte-a-byte nas três árvores):

| Variante | Diretório | Código-fonte (`src/`) | Interface / Dependências | Build e Execução | Testes / Verificação | Documentação Específica |
|---|---|---:|---|---|---|---|
| **Java / Swing** | raiz (`/`) | 62 `.java` (21.424 linhas) | Swing/AWT, `javax.sound` (JDK 7+, sem deps externas) | `./compile.sh` e `java -jar micropolisj.jar` | Smoke test headless (`MapGenerator` + `animate()`) | `README`, `INSTALL`, `HACKING`, `análise_001.md`–`004.md` |
| **Python / Tkinter** | `micropolis-py-Tkinter/` | 70 `.py` (15.959 linhas) | Python 3.10+, Tkinter (stdlib) + Pillow (opcional/build) | `python3 micropolis-py-Tkinter/run.py` | 8 testes `unittest` em `tests/` (equivalência `JavaRandom`, mapa, 500 ticks e `.cty`) | `README.md`, `CONVERSION_GUIDE.md`, `README.orig.md` |
| **Python / Pygame** | `micropolis-py_pygames/` | 71 `.py` (14.665 linhas) | Python 3.10+, `pygame>=2.5.0`, `Pillow>=10.0.0` | `./micropolis-py_pygames/run.sh` (auto-venv + `./build.sh`) | `py_compile` (71/71), simulação headless, round-trip `.cty` e renderização Pygame `SDL_VIDEODRIVER=dummy` | `README`, `INSTALL`, `HACKING`, `análise_001.md`–`004.md` |

### Destaques da variante `micropolis-py_pygames/`
- **Cabeçalhos e licença:** todos os 71 arquivos `.py` preservam o cabeçalho de copyright (Jason Long / Electronic Arts Inc.) e referência à GNU GPLv3 + termos adicionais; `micropolis-py_pygames/COPYING` é cópia literal do `COPYING` da raiz e `micropolis-py_pygames/README` reproduz na íntegra os termos adicionais da GPL Seção 7.
- **Correções herdadas da análise Java:** elimina o vazamento de linhas de áudio (cache de `pygame.mixer.Sound`), fecha streams com gerenciadores `with`, corrige `ToolStroke.get_bounds()` para arraste negativo em X, protege `generate_budget()` contra saldo negativo e acelera `animate_tiles()` via `Tiles.get_anim_next_table()`.
- **Análise técnica dedicada:** detalhes arquiteturais, riscos residuais e diagramas UML da variante Pygame estão documentados em `micropolis-py_pygames/análise_001.md` até `análise_004.md`.

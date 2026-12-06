# Log de Documentação Didática (PT-BR), Métricas e Inventário — MicropolisCL (`micropolis-cl`)

Registro completo da arquitetura e do processo de **documentação didática em português do Brasil (PT-BR)** de todo o código-fonte Common Lisp (**SBCL + ASDF + SDL2**) do **MicropolisCL** em `micropolis-cl/`, preparando a base como material de estudo avançado de Common Lisp, CLOS, `sb-alien` FFI e simulação urbana determinística, sem alterar nenhuma linha de código executável.

---

## 1. Resumo e Métricas

| Métrica | Valor |
|---|---|
| **Arquivos Common Lisp documentados** | **37 / 37 (100%)** (`1` `.asd` + `29` `.lisp` em `src/` + `7` `.lisp` em `tests/`) |
| **Linhas em `src/` antes da documentação** | **9.014** (total Lisp+ASDF: `9.516`) |
| **Linhas em `src/` após documentação PT-BR** | **12.291** (`+3.277` linhas de docstrings e comentários didáticos) |
| **Linhas totais Lisp + ASDF (37 arquivos)** | **13.084** (`+3.568` linhas; `13.353` linhas em `40` arquivos incluindo oráculo Python e scripts shell) |
| **Codificação e idioma** | UTF-8 válido com acentuação PT-BR completa em todos os 37 arquivos Common Lisp |
| **Integridade do código** | Nenhuma linha ou expressão executável alterada; cabeçalhos GPLv3 preservados em 100% dos arquivos de `src/` e `.asd` |
| **Pacotes Common Lisp** | **6 pacotes** (`mp-engine`, `mp-sdl2`, `mp-assets`, `mp-gui`, `mp-util`, `micropolis-cl.tests`) — todos com `(:documentation ...)` |
| **Dependências externas de CL** | **0** (ANSI Common Lisp + SBCL `sb-alien` + `ASDF`/`UIOP`, sem Quicklisp) |
| **Compilação forçada SBCL (`:force t`)** | Sucesso (`SBCL 2.2.9.debian`, 0 erros, 0 avisos nos 29 arquivos de `src/`) |
| **Suíte de testes (`./run.sh --test`)** | **12 suítes `deftest` — 160 asserções aprovadas, 0 falhas** (`SDL_VIDEODRIVER=dummy`) |
| **Paridade Golden Master (`verify-parity.py`)** | **5 seeds `MapGenerator` + 6.000 ticks completos** → **27.120/27.120 bytes `.cty` idênticos** ao `micropolisj.jar` |

### Distribuição por Subsistema

| Subsistema / Categoria | Diretório / Arquivo | Arquivos | Antes | Depois | Delta |
|---|---|---:|---:|---:|---:|
| `micropolis-cl/engine` | `src/engine/*.lisp` | 19 | 5.723 | 8.067 | +2.344 |
| `micropolis-cl/assets` | `src/assets/*.lisp` | 3 | 833 | 1.231 | +398 |
| `micropolis-cl/gui` | `src/gui/*.lisp` | 6 | 2.131 | 2.581 | +450 |
| `micropolis-cl/util` | `src/util/*.lisp` | 1 | 327 | 412 | +85 |
| **Subtotal produção (`src/`)** | `src/**/*.lisp` | **29** | **9.014** | **12.291** | **+3.277** |
| `micropolis-cl/tests` | `tests/*.lisp` | 7 | 405 | 627 | +222 |
| Definição ASDF | `micropolis-cl.asd` | 1 | 97 | 166 | +69 |
| **Subtotal Common Lisp + ASDF** | `**/*.lisp`, `*.asd` | **37** | **9.516** | **13.084** | **+3.568** |
| Golden Master Oracle | `tests/golden-oracle/verify-parity.py` | 1 | 208 | 208 | 0 |
| Scripts de setup/execução | `setup.sh`, `run.sh` | 2 | 61 | 61 | 0 |
| **Total Geral** | `micropolis-cl/` | **40** | **9.785** | **13.353** | **+3.568** |

---

## 2. Inventário Detalhado por Bloco Documentado

### Bloco 1 — Definição de Sistema, Pacote Engine, PRNG e Tipos de Valor (4 arquivos, 1.017 linhas)
- `micropolis-cl.asd` (166 linhas) — Sistema agregador `micropolis-cl` e subsistemas `engine`, `assets`, `gui`, `util` e `tests` em ASDF 3 com `:serial t`, explicando organização em camadas e `:perform (asdf:test-op ...)`.
- `src/engine/package.lisp` (241 linhas) — Pacote `#:micropolis-cl.engine` (`#:mp-engine`) com `(:documentation ...)`, explicando símbolos não internados `#:`, fronteira de encapsulamento e convenções `+const+`/`*var*`/`-p`.
- `src/engine/java-prng.lisp` (175 linhas) — Struct `java-random` (LCG de 48 bits compatível com `java.util.Random`), `(unsigned-byte 48)` em `fixnum` 64-bit no SBCL, `declaim inline`, *fast path* de potências de 2 e checagem de overflow de 32/64 bits.
- `src/engine/types.lisp` (435 linhas) — Comparação didática `defstruct` vs `defclass`, construtores posicionais BOA, enumerações com keywords/alists, `ecase`, structs geométricas e DTOs financeiros/históricos.

### Bloco 2 — Metadados de Tiles e Estado da Cidade (4 arquivos, 1.907 linhas)
- `src/engine/tile-spec.lisp` (564 linhas) — Parser `.properties` UTF-8 (`\uXXXX` e continuações `\`), scanner léxico `%rc-scanner`, herança recursiva e carregamento em duas passadas de `graphics/tiles.rc` (960 tiles).
- `src/engine/tile-constants.lisp` (559 linhas) — Codificação de célula de 16 bits (`+lomask+`, `+pwrbit+` e bits sintetizados no `.cty`), tabelas de auto-conexão 4 bits (`N=1, E=2, S=4, W=8`), `neutralize-road` e predicados *inlined*.
- `src/engine/city-state.lisp` (484 linhas) — Classes CLOS `city` e `city-eval`, inicialização via `initialize-instance :after`, grades tipadas em 4 escalas (1×1, 2×2, 4×4 e 8×8), protocolo Observer por closures e `defgeneric check-power-map`.
- `src/engine/cty-io.lisp` (300 linhas) — Protocolo binário `.cty` big-endian de 27.120 bytes (históricos 6×240, seção `misc` com ponto fixo 16.16, mapa em ordem coluna-major X×Y, síntese/limpeza de bits legados e cabeçalho opcional de 128 bytes) com `ash`/`ldb`/`with-open-file`.

### Bloco 3 — Geração de Mapas e Subsistema Transacional de Ferramentas (2 arquivos, 1.355 linhas)
- `src/engine/map-generator.lisp` (478 linhas) — Struct `map-generator`, políticas de ilha (`:seldom`/`:always`/`:never`), carimbos `+br-matrix+` (9×9) e `+sr-matrix+` (6×6), escavação de rios/lagos e autotiling de margens (`+red-tab+`) e florestas (`+ted-tab+`).
- `src/engine/tools.lisp` (877 linhas) — Protocolo genérico CLOS `tool-*`, Command/Staging (`tool-preview`, `tool-effect`, `commit-tool-effect`), Decorator (`translated-tool-effect` + macro `with-translated-effect`), Factory Method (`begin-tool-stroke`), convergência bidirecional de `road-like-tool` e demolição em 2 passadas de `bulldozer-tool`.

### Bloco 4 — Energia, Scans Espaciais, Orçamento, Avaliação e Tráfego (5 arquivos, 1.637 linhas)
- `src/engine/power.lisp` (227 linhas) — DFS iterativa com pilha explícita (`power-scan`, limites 700/2000 + `:brownouts-report`) e transições `power-zone`/`shutdown-zone`/`kill-zone` preservando bits de status.
- `src/engine/scans.lisp` (484 linhas) — Grades multiescala, filtros de suavização 2D (`do-smooth`, `smooth-terrain`, `smooth-fire-police-map`), `pop-den-scan` + centro de massa, `ptl-scan`, `crime-scan`, `fire-analysis`, decaimento ROG/tráfego e gancho `redirect-helicopter-to-traffic`.
- `src/engine/budget.lisp` (410 linhas) — `jround` (`floor(x + 0.5d0)` vs `cl:round`), válvulas RCI (`set-valves`), censos 10/120 anos (documentando a peculiaridade histórica preservada em `com-max`), prioridade Estradas → Bombeiros → Polícia em `generate-budget` e contas *escrow*.
- `src/engine/evaluation.lisp` (283 linhas) — Valor patrimonial, porte urbano (0..5), votação estocástica de problemas (600 rodadas / 100 votos), pontuação suavizada (`0..1000`) e pesquisa de aprovação.
- `src/engine/traffic.lisp` (233 linhas) — Struct `traffic-gen`, busca no perímetro 3×3 (12 posições) e passeio aleatório com pilha de retrocesso (`+max-traffic-distance+` = 30).

### Bloco 5 — Sprites Móveis, Desastres, Comportamentos por Tile e Loop Principal (5 arquivos, 2.317 linhas)
- `src/engine/sprites.lisp` (864 linhas) — Coordenadas em sub-tiles `1/16`, padrão **Template Method** via `move-sprite :around`, rosa dos ventos (`+gd-tab+`), colisões, ciclo de vida (`frame == 0`), as 7 subclasses e a peculiaridade preservada em `generate-ship`.
- `src/engine/disasters.lisp` (237 linhas) — Tabelas de probabilidade por dificuldade (`+dis-chance+`, `+mltdwn-tab+`) e os 6 desastres invocáveis/aleatórios.
- `src/engine/behaviors-terrain.lisp` (294 linhas) — Padrão **Strategy** via *eql-specializers* em `process-tile` (`:fire`, `:flood`, `:radioactive`, `:road` com máquina de pontes levadiças, `:rail`, `:explosion`).
- `src/engine/behaviors-zones.lisp` (581 linhas) — Os 12 *eql-specializers* de zonas/prédios cívicos, sincronização de energia, `%zone-plop`, reparo periódico, crescimento/decaimento R/C/I e a peculiaridade preservada em `%make-hospital`.
- `src/engine/simulation.lisp` (341 linhas) — Máquina de 16 fases (`simulate-phase`), `animate`/`step-sim`/`budget-time-p`, `animate-tiles`, `query-zone-status` e alternadores de opções.

### Bloco 6 — Bindings FFI SDL2, Internacionalização e Compilador de Atlas (`src/assets/` — 3 arquivos, 1.231 linhas)
- `src/assets/sdl2-ffi.lisp` (726 linhas) — FFI zero-dependência com `sb-alien` (`load-shared-object`, `define-alien-type`, `define-alien-routine`, `with-alien`, `eval-when`), offsets da ABI Linux x86-64 em `SDL_Surface`/`SDL_Event`, conversão null-SAP → `NIL`, empacotamento `SDL_Color` e fallback de renderer em software.
- `src/assets/i18n.lisp` (348 linhas) — Resolução de caminhos via ASDF, 5 idiomas com fallback e overlay em `~/micropolis-translations/micropolisj/`, `parse-color` com `*read-eval* nil` e preferências em `prefs.sexp`.
- `src/assets/make-tiles.lisp` (157 linhas) — Composição em camadas com `SDL_UpperBlitScaled`, seleção de folha dedicada vs. base 16×16 e liberação determinística em `unwind-protect`.

### Bloco 7 — Interface Gráfica SDL2 (`src/gui/` — 6 arquivos, 2.581 linhas)
- `src/gui/package.lisp` (52 linhas) — Pacote `micropolis-cl.gui` (`mp-gui`) e sua fronteira `:use`/`:export`.
- `src/gui/resources.lisp` (237 linhas) — Padrão Flyweight/Cache (`gui-resources`), liberação determinística de texturas/fontes/chunks WAV e evicção do cache de texto acima de 800 entradas.
- `src/gui/ui-widgets.lisp` (176 linhas) — Widgets em modo imediato sobre SDL2 (`ui-rect`, bordas chanfradas 3D, botões, checkboxes, sliders, `strip-html-tags` e `wrap-text-lines`).
- `src/gui/map-views.lisp` (295 linhas) — Clipping/culling da viewport, piscamento `LIGHTNINGBOLT`, tremor senoidal, 3 camadas do mapa principal e minimapa 3×3 com os 14 `MapState` e mapas de calor 2×2/8×8.
- `src/gui/panels.lisp` (591 linhas) — Todos os painéis HUD (`demand`, `status`, `toolbar`, `messages`, `notification`/Query, `graphs` 10/120 anos, `evaluation`) e 4 diálogos modais (`budget`, `new-city`, `file`, `about`).
- `src/gui/main-window.lisp` (1.230 linhas) — Classe CLOS `app-state`, `*translation-tool-hook*`, layout reativo, closures Observer em `%attach-city`, menus declarativos, zoom centrado no cursor, máquina de eventos SDL2, timers cooperativos e `unwind-protect` em `run-micropolis`/`run-gui-smoke-test`.

### Bloco 8 — Ferramenta de Tradução, Suíte de Testes e Oráculo Golden Master (11 arquivos, 1.308 linhas)
- `src/util/translation-tool.lisp` (412 linhas) — Modelo `strings-model` (`string-row`, `locale-data`), escape `\uXXXX`, interface tabular SDL2 com `SDL_TEXTINPUT` e instalação do hook em `mp-gui:*translation-tool-hook*`.
- `tests/package.lisp` (89 linhas) — Mini-framework zero-dependency com macros `deftest`/`check` e variáveis dinâmicas `*tests*`/`*pass-count*`/`*fail-count*`/`*current-test*`.
- `tests/test-prng.lisp` (63), `test-tiles-and-cty.lisp` (147), `test-mapgen-and-tools.lisp` (108), `test-simulation.lisp` (96), `test-assets-i18n.lisp` (67) e `test-gui-and-util.lisp` (57) — Documentação didática dos 12 cenários automatizados (160 asserções).
- `tests/golden-oracle/verify-parity.py` (208 linhas) — Verificador Golden Master contra `micropolisj.jar`.
- `setup.sh` (32 linhas) e `run.sh` (29 linhas) — Scripts de preparo e execução CLI.

---

## 3. Mapeamento Java (`MicropolisJ`) → Common Lisp (`MicropolisCL`)

| Subsistemas Java (`../src/micropolisj/`) | Arquivos Java | Módulos Equivalentes em Common Lisp (`micropolis-cl/src/`) | Arquivos Lisp |
|---|---:|---|---:|
| `Micropolis.java` (motor monolítico) | 1 | `city-state.lisp`, `cty-io.lisp`, `power.lisp`, `scans.lisp`, `budget.lisp`, `disasters.lisp`, `simulation.lisp` | 7 |
| Enums, DTOs, Listeners e Geometria (`engine`) | 15 | `package.lisp`, `java-prng.lisp`, `types.lisp` *(Observer em `city-state.lisp`)* | 3 |
| `Tiles`, `TileSpec`, `TileConstants` | 3 | `tile-spec.lisp`, `tile-constants.lisp` | 2 |
| `CityEval`, `TrafficGen`, `MapGenerator` | 3 | `evaluation.lisp`, `traffic.lisp`, `map-generator.lisp` | 3 |
| `TileBehavior`, `MapScanner`, `TerrainBehavior` | 3 | `behaviors-terrain.lisp`, `behaviors-zones.lisp` | 2 |
| `Sprite` + 7 subclasses + `SpriteKind` | 9 | `sprites.lisp` *(metadados `+sprite-kinds+` em `types.lisp`)* | 1 |
| Subsistema de Ferramentas (`ToolStroke`, `ToolEffect*`, `Bulldozer`, etc.) | 10 | `tools.lisp` *(metadados `+tools+` em `types.lisp`)* | 1 |
| `build_tool` (`MakeTiles`, `RearrangeTiles`) | 2 | `assets/sdl2-ffi.lisp`, `assets/i18n.lisp`, `assets/make-tiles.lisp` | 3 |
| `Main` + `gui/*` (12 classes Swing, incl. `ColorParser`) | 13 | `gui/package.lisp`, `resources.lisp`, `ui-widgets.lisp`, `map-views.lisp`, `panels.lisp`, `main-window.lisp` | 6 |
| `util/*` (`TranslationTool`, `StringsModel`, `TranslatedStringsTable`) | 3 | `util/translation-tool.lisp` | 1 |
| **Total** | **62** | **Total `src/`** | **29** |

---

## 4. Roteiro Sugerido de Estudo

1. **Sistema ASDF e Entrada:** `micropolis-cl.asd` → `run.sh` → `src/gui/main-window.lisp` (`run-micropolis`)
2. **Estado, Observer e Determinismo:** `src/engine/java-prng.lisp` → `src/engine/types.lisp` → `src/engine/city-state.lisp`
3. **Tiles Orientados a Dados e Persistência `.cty`:** `src/engine/tile-spec.lisp` → `src/engine/tile-constants.lisp` → `src/engine/cty-io.lisp`
4. **Ferramentas Transacionais (CLOS + Macros):** `src/engine/tools.lisp`
5. **Simulação, Scans, Sprites e Estratégias `eql`:** `src/engine/simulation.lisp` → `power.lisp` → `scans.lisp` → `behaviors-terrain.lisp` → `behaviors-zones.lisp` → `sprites.lisp`
6. **FFI `sb-alien`, Assets e Renderização SDL2:** `src/assets/sdl2-ffi.lisp` → `i18n.lisp` → `make-tiles.lisp` → `src/gui/resources.lisp` → `map-views.lisp` → `panels.lisp`
7. **Verificação e Golden Master:** `tests/package.lisp` → `tests/test-simulation.lisp` → `tests/golden-oracle/verify-parity.py`

---

## 5. Revisão de Conformidade e Melhorias Técnicas Futuras

- **Conformidade GPLv3 + Seção 7:** `micropolis-cl/COPYING` permanece idêntico byte-a-byte ao `COPYING` da raiz, `micropolis-cl/README.md` documenta o porte derivado e os termos da Seção 7, e 100% dos 29 arquivos de `src/` + `micropolis-cl.asd` preservam o cabeçalho GPLv3 original.
- **Introspecção em REPL (SLIME/SLY/SBCL):** graças às docstrings nativas em `defpackage`, `defclass`, `defstruct`, `defgeneric`, `defmethod`, `defmacro`, `defun`, `defvar` e `defparameter`, todo o projeto pode ser explorado interativamente no REPL via `(describe ...)` e `(documentation ...)`.
- **Melhorias técnicas sugeridas para rodadas futuras (sem vínculo com esta passagem estritamente documental — ver `análise_001.md`):**
  1. Corrigir a chave de título em `draw-graphs-pane` (`src/gui/panels.lisp:291`, atualmente `"dismiss_graph"`).
  2. Proteger `yum-duckets` com `(max 0 ...)` em `generate-budget` (`src/engine/budget.lisp:295`).
  3. Restaurar `budget-saved-speed` ao fechar/despausar `BudgetDialog` (`src/gui/main-window.lisp:761-771`) e cobrir falhas parciais de inicialização SDL2 com `unwind-protect` desde `sdl-init`.
  4. Avaliar cache de textura-alvo (`SDL_TEXTUREACCESS_TARGET`) em `draw-overlay-map` (`src/gui/map-views.lisp:201-295`) para evitar redesenhar 12.000 tiles por frame no minimapa.

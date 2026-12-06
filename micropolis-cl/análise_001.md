# Análise Técnica — MicropolisCL (`micropolis-cl`)

## 1. Visão Geral
- **Projeto:** MicropolisCL `0.1.0` — port derivado em **Common Lisp (SBCL + ASDF + SDL2)** do **MicropolisJ 1.7** (simulador urbano Micropolis clássico).
- **Contexto no repositório:** integra o repositório principal ao lado da implementação **Java/Swing** na raiz (`../`), do port **Python/Tkinter** (`../micropolis-py-Tkinter/`) e do port **Python/Pygame** (`../micropolis-py_pygames/`), distribuído sob **GNU GPLv3 + termos adicionais da Seção 7** (`COPYING` idêntico byte-a-byte ao da raiz).
- **Tamanho:** **12.291 linhas** em **29 arquivos `.lisp`** de código-fonte (`src/`, incluindo docstrings e comentários didáticos em PT-BR; ~9.014 linhas antes da documentação), mais **627 linhas** em **7 arquivos `.lisp`** de testes (`tests/`), **166 linhas** na definição ASDF (`micropolis-cl.asd`), **208 linhas** no verificador Golden Master em Python (`tests/golden-oracle/verify-parity.py`) e **61 linhas** em scripts shell (`setup.sh`, `run.sh`) — totalizando **13.353 linhas** em **40 arquivos**. Reutiliza integralmente os assets da raiz (`../graphics/`, `../resources/`, `../strings/` em 5 idiomas: `en`, `pt-BR`, `de`, `fr`, `sv`).
- **Stack:** **SBCL** (verificado em `SBCL 2.2.9.debian`) + **ASDF/UIOP** (embutidos no SBCL) + bindings FFI diretos via **`sb-alien`** para **SDL2**, **SDL2_image**, **SDL2_ttf** e **SDL2_mixer**.
- **Dependências externas:** **zero dependências de bibliotecas Common Lisp** (não requer Quicklisp); exige apenas o compilador `sbcl` e as bibliotecas nativas de sistema `libSDL2`, `libSDL2_image`, `libSDL2_ttf` e `libSDL2_mixer`.

---

## 2. Arquitetura e Organização

O projeto é definido em `micropolis-cl.asd` por meio de **1 sistema agregador**, **4 subsistemas de produção** e **1 subsistema de testes**, com carregamento serial determinístico e grafo de dependências estritamente acíclico:

1. **`micropolis-cl/engine`** (`src/engine/`, pacote `micropolis-cl.engine` / `mp-engine` — **19 arquivos, 8.067 linhas**) — Núcleo da simulação em **ANSI Common Lisp puro (*headless*)**, sem nenhuma dependência de SDL2 ou FFI:
   - `package.lisp`, `java-prng.lisp` e `types.lisp`: exportações públicas, PRNG LCG de 48 bits compatível com `java.util.Random` (`java-random`) e tipos de valor/enumerações por keywords (`city-location`, `city-dimension`, `city-rect`, `zone-status`, `budget-numbers`, `city-budget`, `financial-history-entry`, `city-history`).
   - `tile-spec.lisp` e `tile-constants.lisp`: leitor de arquivos `.properties`, carregador em duas passadas de `graphics/tiles.rc` (`tile-spec`, `building-info`), constantes de tiles, máscaras de 16 bits (`+lomask+`, `+pwrbit+`, `+allbits+`) e predicados *inlined*.
   - `city-state.lisp` e `cty-io.lisp`: classe CLOS `city` (com matrizes tipadas em 4 escalas: 1×1, 2×2, 4×4 e 8×8), `city-eval`, protocolo Observer por closures (`add-city-listener`, `add-map-listener`, `add-earthquake-listener`) e serialização binária `.cty` big-endian de 27.120 bytes (+ detecção de cabeçalho legado de 128 bytes).
   - `map-generator.lisp` e `tools.lisp`: geração procedural determinística de mapas (`map-generator`) e subsistema transacional de ferramentas (`tool-preview`, `tool-effect`, `translated-tool-effect`, `tool-stroke`, `building-tool`, `road-like-tool`, `bulldozer-tool`).
   - `power.lisp`, `scans.lisp`, `budget.lisp`, `evaluation.lisp` e `traffic.lisp`: propagação elétrica DFS iterativa (`power-scan`), filtros 2D de poluição/valor do terreno/crime/incêndio/densidade populacional, válvulas RCI e orçamento anual, avaliação da cidade e gerador de tráfego (`traffic-gen`).
   - `sprites.lisp`, `disasters.lisp`, `behaviors-terrain.lisp`, `behaviors-zones.lisp` e `simulation.lisp`: hierarquia CLOS de sprites (`sprite` e 7 subclasses concretas), 6 desastres, 18 estratégias de comportamento por tile despachadas via *eql-specializers* em `process-tile` e o laço principal de 16 fases (`simulate-phase`, `step-sim`, `animate`).
2. **`micropolis-cl/assets`** (`src/assets/`, pacotes `micropolis-cl.sdl2` / `mp-sdl2` e `micropolis-cl.assets` / `mp-assets` — **3 arquivos, 1.231 linhas**):
   - `sdl2-ffi.lisp`: bindings `sb-alien` de zero dependência para `SDL2`, `SDL2_image`, `SDL2_ttf` e `SDL2_mixer`, com wrappers Lisp limpos e leitura de eventos.
   - `i18n.lisp`: carregamento de 4 bundles de tradução em 5 idiomas com fallback para inglês, overlay de edições do usuário em `~/micropolis-translations/micropolisj/`, formatação de moeda/datas, `parse-color` (`#RRGGBB` / `rgba(...)`) e preferências persistidas em `~/.config/micropolis-cl/prefs.sexp`.
   - `make-tiles.lisp`: compilador de spritesheets verticais `tiles.png` + `tiles.idx` nas resoluções `sm` (3×3), `8x8`, `16x16` e `32x32` via superfícies SDL2, gravados em `build-assets/`.
3. **`micropolis-cl/gui`** (`src/gui/`, pacote `micropolis-cl.gui` / `mp-gui` — **6 arquivos, 2.581 linhas**):
   - `package.lisp` e `resources.lisp`: gerenciador `gui-resources` (Flyweight/cache de atlas de tiles, sprites, ícones, fontes TTF, cache de texturas de texto com limite de 800 entradas e pool de `Mix_Chunk` em 16 canais).
   - `ui-widgets.lisp`: primitivas gráficas reutilizáveis em SDL2 (`ui-rect`, `draw-bevel-box`, `draw-button`, `draw-checkbox`, `draw-slider`, `strip-html-tags`, `wrap-text-lines`).
   - `map-views.lisp` e `panels.lisp`: renderizador do mapa principal (`draw-main-map` com zoom 8/16/32, piscamento de energia, terremoto senoidal, sprites, preview e cursor colorido), minimapa 3×3 (`draw-overlay-map` com todos os 14 `MapState`), indicador RCI, status, paleta de 16 ferramentas, mensagens, notificações/query, gráficos 10/120 anos, avaliação e 4 diálogos modais (`budget`, `new-city`, `file`, `about`).
   - `main-window.lisp`: classe `app-state`, laço principal de eventos/timers/renderização a ~60 FPS (`run-micropolis`), menus suspensos, troca dinâmica de idioma, controle de zoom/pan/arraste e smoke test offscreen (`run-gui-smoke-test`).
4. **`micropolis-cl/util`** (`src/util/`, pacote `micropolis-cl.util` / `mp-util` — **1 arquivo, 412 linhas**):
   - `translation-tool.lisp`: modelo `strings-model` (`string-row`, `locale-data`) e editor tabular interativo em SDL2 (`run-translation-tool` / `run-translation-tool-on-window`), integrado ao menu *Ajuda → Ferramenta de tradução* por meio da variável especial `*translation-tool-hook*`.
5. **`micropolis-cl/tests`** (`tests/`, pacote `micropolis-cl.tests` — **7 arquivos `.lisp`, 627 linhas** + `tests/golden-oracle/verify-parity.py`, **208 linhas**):
   - Harness leve próprio (`deftest`/`check`) cobrindo PRNG, `tiles.rc`, `.cty`, `map-generator`, ferramentas transacionais, crescimento urbano, desastres/sprites, i18n, `make-tiles`, `strings-model` e smoke tests offscreen SDL2, além do oráculo Golden Master que compara `micropolis-cl/engine` contra `micropolisj.jar`.

---

## 3. Pontos Fortes da Versão Common Lisp
- **Desacoplamento estrito `engine ↔ SDL2`:** `micropolis-cl/engine` usa somente ANSI Common Lisp (`:use #:cl`) e não referencia nenhuma biblioteca nativa ou gráfica. Toda notificação à UI ocorre via callbacks funcionais em `city-listeners`, `city-map-listeners` e `city-earthquake-listeners`.
- **Paridade bit-a-bit comprovada com o MicropolisJ:** o PRNG `java-random` (`src/engine/java-prng.lisp`) e a aritmética inteira/arredondamento (`truncate`, `jround`) reproduzem byte-a-byte os 27.120 bytes dos snapshots `.cty` produzidos pelo `micropolisj.jar` tanto em 5 seeds distintos de `MapGenerator` quanto após 6.000 ticks completos com zonas, sprites, desastres e avaliação.
- **Zero dependências de ecossistema Lisp:** roda diretamente em SBCL "puro" sem Quicklisp, reduzindo drasticamente o atrito de instalação e build (`./micropolis-cl/setup.sh` + `./micropolis-cl/run.sh`).
- **Modularização superior do motor:** em vez de concentrar ~3.477 linhas em uma única classe `Micropolis` como no Java, o motor foi decomposto em 19 arquivos temáticos e coesos (`city-state`, `cty-io`, `power`, `scans`, `budget`, `evaluation`, `disasters`, `simulation`, etc.).
- **Uso idiomático de CLOS e metaprogramação:**
  - `move-sprite :around` (`src/engine/sprites.lisp`) implementa *Template Method* de forma declarativa.
  - `process-tile` com *eql-specializers* (`behaviors-terrain.lisp`, `behaviors-zones.lisp`) elimina tabelas de lookup manuais e classes wrapper vazias para os 18 comportamentos de tile.
  - `with-translated-effect` (`src/engine/tools.lisp`) torna o padrão *Decorator* de coordenadas conciso e legível.
- **Eliminação de dependência circular `gui ↔ util`:** o uso de `*translation-tool-hook*` (`src/gui/main-window.lisp:96`, instalado em `src/util/translation-tool.lisp:410-412`) mantém o grafo ASDF acíclico (`util → gui → assets → engine`).
- **Validação automatizada robusta:** 12 suítes unitárias/smoke (160 asserções) executáveis sob `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy` somadas ao verificador Golden Master contra o JAR Java.

---

## 4. Correções Aplicadas na Migração (em relação ao MicropolisJ Java)

Vários defeitos apontados na análise da raiz (`../análise_001.md`) foram eliminados na arquitetura Common Lisp:

1. **Vazamento de linhas de áudio eliminado** (`src/gui/resources.lisp:125-156, 178-183`)
   - Os efeitos `.wav` são pré-carregados uma única vez em `res-sound-chunks` (`SDL2_mixer`, pool de 16 canais) e liberados com `mix-free-chunk` + `mix-close-audio` em `destroy-gui-resources`.
2. **Vazamento de superfícies/contextos gráficos eliminado** (`src/assets/make-tiles.lisp:104-136`, `src/gui/resources.lisp:68-79, 140-156, 185-212`)
   - Superfícies `SDL_Surface` temporárias são sempre liberadas em `unwind-protect`, texturas de texto são cacheadas com teto de 800 entradas e destruídas na evicção ou encerramento.
3. **Fechamento seguro de streams de arquivo** (`src/engine/cty-io.lisp:271-299`, `src/engine/tile-spec.lisp:122-168`, `src/assets/i18n.lisp:322, 333`, `src/util/translation-tool.lisp:212`)
   - Todas as leituras e gravações usam `with-open-file`, garantindo fechamento determinístico mesmo em caso de exceção.
4. **Remoção do acoplamento circular `gui ↔ util`** (`src/gui/main-window.lisp:96`, `src/util/translation-tool.lisp:410-412`)
   - Substituído por injeção tardia via `*translation-tool-hook*`.
5. **Remoção da assertiva quebrável `yumDuckets >= 0`** (`src/engine/budget.lisp:295`)
   - Evita interrupção abrupta por `AssertionError` caso o saldo fique negativo (embora exista risco aritmético residual descrito na Seção 5.1).

---

## 5. Bugs, Riscos e Pontos de Atenção

### 5.1 Riscos e Bugs Específicos da Implementação Common Lisp / SDL2

1. **Dependência forte de ABI Linux x86-64 / SBCL em `sdl2-ffi.lisp`** — `src/assets/sdl2-ffi.lisp:153, 328-329, 537-637`
   - Os offsets internos de `SDL_Surface` (`16`, `20`, `24`, `32`) e `SDL_Event` (`0`, `12`, `16`, `18`, `20`, `24`) são lidos diretamente com `sb-sys:sap-ref-*` assumindo layout de memória **Linux x86-64 little-endian**. Além disso, `TTF_RenderUTF8_Blended` (linhas 328-329) declara o parâmetro `SDL_Color` como `unsigned-int` por valor (funciona na ABI SysV x86-64, mas compromete portabilidade para ARM/macOS/Windows ou outros compiladores CL).
2. **Limpeza incompleta se a inicialização SDL2 falhar parcialmente** — `src/gui/main-window.lisp:1130-1155, 1187-1200` e `src/util/translation-tool.lisp:383-397`
   - Caso `sdl-create-renderer` ou `make-gui-resources` falhe após `sdl-create-window`, `sdl-init`, `img-init` ou `ttf-init`, o `error` é sinalizado antes do bloco `unwind-protect`, deixando janela/renderer/subsistemas sem liberação. Em `run-gui-smoke-test` (linhas 1187-1200), também não há verificação explícita de nulidade de `win`, `ren` e `res` antes de entrar no `unwind-protect`.
3. **Saldo negativo gera despesa negativa em `generate-budget`** — `src/engine/budget.lisp:295-332`
   - Se `(+ (city-budget-total-funds bg) tax-income)` resultar em `yum-duckets < 0`, o ramo `t` (linhas 322-330) atribui `road-funded = yum-duckets` (negativo), produzindo `operating-expenses < 0` e inflando `new-balance` em vez de limitar `yum-duckets` a `(max 0 ...)`.
4. **Chave i18n incorreta no título do `GraphsPane`** — `src/gui/panels.lisp:291`
   - A linha 291 renderiza `(gui-str "dismiss_graph" "Graphs")` como título do painel — reutilizando a mesma chave do botão de fechamento na linha 299 — fazendo com que o título mostre *"Fechar"*/*Dismiss* em vez de *"Gráficos"*.
5. **Restauração de velocidade incompleta no `BudgetDialog`** — `src/gui/main-window.lisp:310-320, 761-771`
   - `%open-budget-dialog` salva `budget-saved-speed` (linha 318), mas o slot não é utilizado ao fechar o diálogo nem ao desmarcar *Pause Game* (linha 762 sempre retorna para `:normal`, mesmo que a simulação estivesse em `:fast` ou `:super-fast`).
6. **`img-init` sem `img-quit` em `generate-tile-atlas`** — `src/assets/make-tiles.lisp:96`
   - Chama `(img-init +img-init-png+)` sem um `img-quit` pareado ao finalizar a geração de atlas.
7. **Limitação de navegação no `FileDialog`** — `src/gui/panels.lisp:547-554` e `src/gui/main-window.lisp:322-335`
   - Exibe apenas os primeiros 9 arquivos `.cty` do diretório corrente (`uiop:getcwd`), sem barra de rolagem ou mudança de pasta (caminhos arbitrários dependem de digitação manual no campo de texto).

### 5.2 Peculiaridades Clássicas Preservadas para Paridade Golden Master

Para manter paridade byte-a-byte (27.120/27.120 bytes) contra `micropolisj.jar`, as seguintes idiossincrasias históricas do motor original foram preservadas deliberadamente:

1. **Sobrescrita hospital → igreja** — `src/engine/behaviors-zones.lisp:317-325`: `%make-hospital` usa dois blocos `when` sequenciais; se `city-need-hospital > 0` e `city-need-church > 0`, a igreja sobrescreve o hospital recém-criado.
2. **Bug latente em `tool-stroke-bounds`** — `src/engine/tools.lisp:433`: no arraste para a esquerda (`xdest < xpos`), multiplica por `th` em vez de `tw` (inofensivo enquanto todas as 16 ferramentas forem quadradas).
3. **Bug histórico em `take-census`** — `src/engine/budget.lisp:201`: atribui `(aref h-res i)` a `com-max` quando `(aref h-com i) > com-max`.
4. **Orientação da borda oeste em `generate-ship`** — `src/engine/sprites.lisp:835`: usa `+ship-east-edge+` no caso `edge = 1` (comentado explicitamente na linha 834).
5. **Dimensões fixas `120 × 100` em `.cty` e estado derivado parcial após `load-city-stream`** — `src/engine/cty-io.lisp:222-269`: `%load-map` e `%write-map` fixam `+default-width+` × `+default-height+`, e `load-city-stream` reconstrói apenas `power-map` via `check-power-map` (sem recalcular imediatamente `PWRBIT`, valor do terreno, poluição, crime e avaliação).

---

## 6. Qualidade Estrutural, Performance e Manutenibilidade

- **Excelente granularidade no motor, concentração moderada na janela principal:** diferentemente do Java (onde `Micropolis.java` tem 3.477 linhas), o maior arquivo do `micropolis-cl/engine` é `tools.lisp` (877 linhas), seguido de `sprites.lisp` (864 linhas). Na camada GUI, `main-window.lisp` concentra **1.230 linhas** (~48% de `src/gui/`), reunindo `app-state`, layout, menus, eventos, timers, modais e smoke test — candidato natural a divisão futura (ex.: separar handlers de modais e menus).
- **Renderização imediata do minimapa a cada frame:** `draw-overlay-map` (`src/gui/map-views.lisp:201-295`) percorre todos os **12.000 tiles** (120×100) em todo frame (~60 FPS), emitindo milhares de chamadas `SDL_RenderCopy`/`SDL_RenderFillRect` por segundo mesmo quando o mapa está estático. Embora o renderizador acelerado por GPU absorva isso em hardware moderno, manter uma textura alvo incremental (`SDL_TEXTUREACCESS_TARGET`) atualizada pelos eventos `:tile-changed` / `:whole-map-changed` reduziria drasticamente o uso de CPU/GPU (especialmente sob renderização por software).
- **Varredura total em `animate-tiles`:** `src/engine/simulation.lisp:116-131` percorre os 12.000 tiles a cada tick de animação. Graças aos arrays tipados `(unsigned-byte 16)` do SBCL e ao `inline` de `get-tile-spec`, a execução é rápida (6.000 ticks no oráculo completam em poucos segundos), mas ainda pode ser acelerada com uma tabela compacta de `anim-next` ou lista de tiles animados.
- **Documentação didática em PT-BR (100% dos arquivos):** todos os 37 arquivos Common Lisp (`micropolis-cl.asd`, os 29 módulos em `src/` e os 7 arquivos em `tests/`) contam com cabeçalhos `;;;;` explicando arquitetura e idiomas Common Lisp/CLOS/SBCL, docstrings nativas em PT-BR e comentários internos sem alterar nenhuma linha de código executável (ver `análise_004.md`).

---

## 7. Build, Execução e Verificação no Ambiente Atual

- **Pré-requisitos e preparo:** `./micropolis-cl/setup.sh` valida a presença de `sbcl` e das 4 bibliotecas nativas SDL2 (`ldconfig -p`) e compila os 4 spritesheets (`sm`, `8x8`, `16x16`, `32x32`) em `micropolis-cl/build-assets/`.
- **Comandos principais:**
  - Jogo interativo: `./micropolis-cl/run.sh`
  - Ferramenta de tradução: `./micropolis-cl/run.sh --translate`
  - Recompilação dos spritesheets: `./micropolis-cl/run.sh --build-tiles`
  - Suíte unitária + smoke test offscreen SDL2: `./micropolis-cl/run.sh --test`
  - Verificador Golden Master vs `micropolisj.jar`: `python3 micropolis-cl/tests/golden-oracle/verify-parity.py`
- **Verificações executadas neste ambiente (`SBCL 2.2.9.debian`):**
  - `cmp -s COPYING micropolis-cl/COPYING` → **idêntico byte-a-byte**.
  - `./micropolis-cl/run.sh --test` → **12 suítes `deftest`, 160 asserções aprovadas, 0 falhas** (inclui renderização offscreen de 14 overlays, 3 zooms, painéis, 4 modais e `TranslationTool`).
  - `python3 micropolis-cl/tests/golden-oracle/verify-parity.py` → **PASS**:
    - 5 seeds de `MapGenerator` (`1`, `7`, `42`, `12345`, `999999`): **27.120/27.120 bytes idênticos** ao `micropolisj.jar`.
    - Simulação completa de 6.000 ticks (`time=187`, `funds=170354`, `pop=480`, `score=476`, `yes=45`, `no=55`, `sprites=3`): **27.120/27.120 bytes idênticos** ao `micropolisj.jar`.

### Comparativo entre Variantes no Repositório

| Variante | Diretório | Código-fonte (`src/`) | Interface / Dependências | Testes / Verificação | Documentação de Análise |
|---|---|---:|---|---|---|
| **Java / Swing** | raiz (`/`) | 62 `.java` (21.424 linhas) | Swing/AWT, `javax.sound` (sem deps externas) | Smoke test headless (`MapGenerator` + `animate()`) | `análise_001.md`–`004.md` |
| **Python / Tkinter** | `micropolis-py-Tkinter/` | 70 `.py` (15.959 linhas) | Python 3.10+, Tkinter + Pillow | 8 testes `unittest` (equivalência `JavaRandom`, 500 ticks, `.cty`) | `README.md`, `CONVERSION_GUIDE.md` |
| **Python / Pygame** | `micropolis-py_pygames/` | 71 `.py` (14.665 linhas) | Python 3.10+, `pygame>=2.5`, `Pillow>=10` | `py_compile`, 1.618 ticks, `.cty`, smoke Pygame `dummy` | `análise_001.md`–`004.md` |
| **Common Lisp / SDL2** | `micropolis-cl/` | 29 `.lisp` (12.291 linhas) | SBCL + ASDF + `sb-alien` (SDL2/image/ttf/mixer, zero Quicklisp) | 12 `deftest`s (160 checks) + Golden Master 6.000 ticks (27.120/27.120 B) | `análise_001.md`–`004.md` |

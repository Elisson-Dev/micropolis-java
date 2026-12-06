# Análise Técnica — MicropolisPy (`micropolis-py_pygames`)

## 1. Visão Geral
- **Projeto:** MicropolisPy `0.0.1` — port completo em **Python 3 + Pygame** do MicropolisJ / Micropolis clássico, preservando integralmente a hierarquia de pastas (`src/micropolisj/{engine,gui,util,build_tool}`, `graphics/`, `resources/`, `strings/`).
- **Contexto no repositório:** integra o repositório principal ao lado da implementação Java/Swing na raiz (`../`) e do port Python/Tkinter (`../micropolis-py-Tkinter/`), distribuído sob **GNU GPLv3 + termos adicionais da Seção 7** (`COPYING` idêntico ao da raiz e termos completos em `README`).
- **Tamanho:** **14.665 linhas** em **71 arquivos Python** (incluindo os 62 módulos convertidos 1-para-1 do Java, 3 módulos auxiliares Python — `properties_io.py`, `resources.py`, `ui_widgets.py` — mais `__init__.py` e `__main__.py`), acompanhados de assets gráficos (`graphics/`, `resources/`), efeitos sonoros (`.wav`) e arquivos de internacionalização em 5 idiomas (`strings/`: `en`, `pt-BR`, `de`, `fr`, `sv`).
- **Stack:** Python 3.12+ (compatível com 3.10+), **Pygame 2.6+** para interface gráfica, eventos, renderização 2D e áudio (`pygame.mixer.Sound`), **Pillow** (`PIL.Image`) para composição headless de spritesheets em `build_tool`, e scripts shell `build.sh` / `run.sh`.
- **Dependências externas:** `pygame>=2.5.0` e `Pillow>=10.0.0` (listadas em `requirements.txt`).

---

## 2. Arquitetura e Organização

A hierarquia original de 5 pacotes foi preservada sob `src/micropolisj/`:

1. **`micropolisj`** (3 arquivos: `main.py`, `__main__.py`, `__init__.py`) — Ponto de entrada da aplicação (`python -m micropolisj` ou `./run.sh`), responsável por instanciar `MainWindow` e executar o loop principal do Pygame.
2. **`micropolisj.engine`** (46 arquivos) — Núcleo de simulação urbana **totalmente desacoplado do Pygame**:
   - `src/micropolisj/engine/micropolis.py`: motor principal (`Micropolis`), matrizes em 4 escalas (1×1, 2×2, 4×4, 8×8), finanças, desastres, ciclo de 16 fases e serialização binária `.cty`.
   - `src/micropolisj/engine/map_scanner.py` e `src/micropolisj/engine/terrain_behavior.py`: estratégias de comportamento por tile herdando de `TileBehavior` (`tile_behavior.py`).
   - `src/micropolisj/engine/tool_stroke.py`, `tool_effect.py`, `tool_preview.py`, `translated_tool_effect.py`, `micropolis_tool.py`, `bulldozer.py`, `building_tool.py` e `road_like_tool.py`: arquitetura transacional de ferramentas.
   - `src/micropolisj/engine/sprite.py` e subclasses (`airplane_sprite.py`, `monster_sprite.py`, `tornado_sprite.py`, `ship_sprite.py`, `train_sprite.py`, `helicopter_sprite.py`, `explosion_sprite.py`): entidades móveis.
   - `src/micropolisj/engine/tiles.py`, `tile_spec.py`, `tile_constants.py` e `properties_io.py`: metadados orientados a dados carregados em duas passadas de `graphics/tiles.rc`.
   - `src/micropolisj/engine/city_eval.py`, `traffic_gen.py` e `map_generator.py`: avaliação anual da cidade, simulação de tráfego e geração procedural de terrenos.
3. **`micropolisj.gui`** (15 arquivos) — Interface gráfica em **Pygame**:
   - `src/micropolisj/gui/main_window.py`: janela principal Pygame, barra de menus suspensos (incluindo troca dinâmica de idioma em *Idioma* com persistência em `~/.config/micropolis-py/prefs.json`), barra de ferramentas lateral, loop de simulação sincronizado por `pygame.time.get_ticks()`, animação de terremotos e reprodução de áudio em cache via `pygame.mixer.Sound`.
   - `src/micropolisj/gui/micropolis_drawing_area.py` e `overlay_map_view.py`: renderização do mapa principal (zoom 8×8, 16×16, 32×32 com clipping de viewport) e minimapa 3×3 px/tile com buffer incremental e 14 modos de `MapState`.
   - Painéis, diálogos e utilitários: orçamento (`budget_dialog.py`), nova cidade (`new_city_dialog.py`), gráficos históricos (`graphs_pane.py`), avaliação (`evaluation_pane.py`), indicador de demanda RCI (`demand_indicator.py`), log de mensagens (`messages_pane.py`), notificações e consulta de zonas (`notification_pane.py`), cache Flyweight de texturas (`tile_images.py`), parser de cores (`color_parser.py`), gerenciamento de i18n/assets (`resources.py`) e widgets reutilizáveis + seletor de arquivos `.cty` (`ui_widgets.py`).
4. **`micropolisj.build_tool`** (3 arquivos) — Ferramentas de geração gráfica headless com Pillow:
   - `src/micropolisj/build_tool/make_tiles.py`: compõe `tiles.png` e `tiles.idx` nas resoluções `16x16`, `8x8`, `32x32` e `sm` (3×3) a partir de `graphics/tiles.rc`.
   - `src/micropolisj/build_tool/rearrange_tiles.py`: reorganiza spritesheets 16×16 em grade de 16 colunas.
5. **`micropolisj.util`** (4 arquivos) — Ferramenta gráfica em Pygame de tradução (`translation_tool.py`, `strings_model.py`, `translated_strings_table.py`).

---

## 3. Pontos Fortes da Versão Python/Pygame
- **Desacoplamento Engine ↔ Pygame:** o pacote `micropolisj.engine` não importa `pygame`, utilizando exclusivamente a biblioteca padrão do Python (`struct`, `random`, `pathlib`, `enum`, `abc`, `dataclasses`). Isso permite testes headless rápidos e determinísticos com `random.Random(seed)`.
- **Execução single-threaded determinística:** eventos, lógica de simulação (`Micropolis.animate()`) e renderização Pygame executam de forma ordenada no laço principal de `MainWindow.run()`, sem *race conditions*.
- **Sistema transacional de ferramentas:** `ToolEffectIfc` / `ToolPreview` / `ToolEffect` / `TranslatedToolEffect` reutilizam a mesma lógica tanto para pré-visualização em tempo real durante o arraste quanto para commit atômico.
- **Tiles orientados a dados:** `graphics/tiles.rc` continua sendo a fonte única de verdade para animações, condução elétrica, inflamabilidade e geometria de prédios multi-tile.
- **Compatibilidade binária `.cty` preservada:** leitura e gravação big-endian via `struct` (27.120 bytes + detecção automática de cabeçalho extra de 128 bytes), intercambiável com o MicropolisJ e o formato binário clássico `.cty`.
- **Internacionalização dinâmica completa:** suporte aos 5 idiomas (`en`, `pt-BR`, `de`, `fr`, `sv`) lendo diretamente `.properties` e `.utf8` em UTF-8 com decodificação de escapes `\uXXXX` e troca imediata sem reiniciar a aplicação.

---

## 4. Correções Aplicadas na Migração (em relação ao MicropolisJ Java)

Vários problemas apontados na análise original da versão Java foram corrigidos durante a conversão para Python/Pygame:

1. **Vazamento de linhas de áudio eliminado** (`src/micropolisj/gui/main_window.py`)
   - Em vez de abrir novos streams/clips a cada som, `MainWindow.city_sound()` carrega cada `.wav` uma única vez em `self._sound_cache` usando `pygame.mixer.Sound`.
2. **Vazamento de contextos gráficos eliminado** (`tile_images.py`, `overlay_map_view.py`, `make_tiles.py`)
   - Superfícies Pygame (`pygame.Surface`) e imagens Pillow (`PIL.Image`) são gerenciadas automaticamente com `with Image.open(...)` e cache Flyweight.
3. **Fechamento seguro de arquivos e leitura exata** (`micropolis.py`, `properties_io.py`)
   - Toda leitura/gravação de `.cty` e `.properties` utiliza gerenciadores de contexto `with` e `Micropolis._read_exact()` verifica o número exato de bytes lidos (incluindo o cabeçalho opcional de 128 bytes).
4. **Bug latente em `ToolStroke.get_bounds()` corrigido** (`src/micropolisj/engine/tool_stroke.py`)
   - Ao arrastar para a esquerda (`xdest < xpos`), a largura agora multiplica corretamente por `tool.get_width()` em vez de `tool.get_height()`.
5. **Proteção contra saldo negativo em `generate_budget()`** (`src/micropolisj/engine/micropolis.py`)
   - `yum_duckets` usa `max(0, self.budget.total_funds + b.tax_income)`, evitando falhas de `AssertionError` caso o saldo fique negativo.
6. **Preservação correta de `PWRBIT` no `POWER_OVERLAY` e em animações** (`overlay_map_view.py`, `micropolis.py`)
   - `OverlayMapView` consulta `engine.get_tile_raw(x, y)` para distinguir zonas energizadas (vermelho) de zonas sem energia (azul claro), e `set_tile_raw()` evita conflitos com asserções de `LOMASK` em `animate_tiles()`, `power_zone()` e `shutdown_zone()`.
7. **Otimização de `animate_tiles()`** (`tiles.py`, `micropolis.py`)
   - Uma tabela compacta `Tiles.get_anim_next_table()` (`{tile_id: next_tile_id}`) acelera significativamente a varredura de animações (~1,98 s para 1.618 ticks completos de cidade 120×100 em Python puro).

---

## 5. Riscos Residuais e Pontos de Atenção
1. **Sobrescrita em `make_hospital()`** — `src/micropolisj/engine/map_scanner.py`: o comportamento histórico de dois `if` sequenciais para hospital e igreja foi mantido para paridade com o simulador clássico.
2. **Dimensões fixas na serialização `.cty`** — `src/micropolisj/engine/micropolis.py`: `_load_map()` e `_write_map()` preservam o layout clássico de `120 × 100` tiles por exigência do formato binário `.cty`.
3. **Estado derivado após `load()`** — `src/micropolisj/engine/micropolis.py`: assim como no original, `load()` reconstrói imediatamente `power_map` via `check_power_map()`; mapas derivados (poluição, valor do terreno, crime e avaliação) convergem nos primeiros ciclos de simulação.
4. **Concentração em `Micropolis` e `MainWindow`:** embora mais enxutas em Python (`2.008` e `1.222` linhas, respectivamente), continuam sendo as duas maiores classes do projeto e candidatas naturais a futuras extrações em módulos menores.

---

## 6. Build, Execução e Verificação no Ambiente Atual
- **Geração de spritesheets:** `./build.sh` executa `micropolisj.build_tool.make_tiles` com Pillow (100% headless) e gera `build/{16x16,8x8,32x32,sm}/tiles.{png,idx}` + `build/tiles.rc`.
- **Execução do jogo:** `./run.sh` (ou `PYTHONPATH=src python3 -m micropolisj`).
- **Ferramenta de tradução:** `PYTHONPATH=src python3 -m micropolisj.util.translation_tool`.
- **Verificação realizada:** compilação sintática (`py_compile`) em 71/71 arquivos, simulação de crescimento urbano real com 1.618+ ticks (`pop=880`, `score=636`), round-trip binário `.cty` de 27.120 bytes (+ teste de cabeçalho 128 B) e renderização headless em Pygame (`SDL_VIDEODRIVER=dummy`) de todos os painéis, diálogos, 3 zooms, 14 modos de `MapState`, 5 idiomas e `TranslationTool`.

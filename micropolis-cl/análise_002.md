# Diagrama UML de Classes, Structs e Módulos — MicropolisCL (`micropolis-cl`)

Mapeamento completo dos **29 arquivos `.lisp` de produção** (distribuídos nos 4 subsistemas ASDF e 5 pacotes Common Lisp: `micropolis-cl.engine`, `micropolis-cl.sdl2`, `micropolis-cl.assets`, `micropolis-cl.gui`, `micropolis-cl.util`) e suas **classes CLOS (`defclass`)**, **estruturas (`defstruct`)**, **protocolos genéricos (`defgeneric`)** e **módulos funcionais**, organizado em visão macro e **4 diagramas UML (`classDiagram`)** por subsistema.

> **Convenção Mermaid:** em diagramas `classDiagram`, os hífens típicos de identificadores Common Lisp (`tool-stroke`, `city-eval`, `app-state`) são grafados com sublinhado (`tool_stroke`, `city_eval`, `app_state`) nos nomes de classes para garantir compatibilidade universal entre renderizadores Mermaid.

---

## Visão Macro — Dependências entre Sistemas ASDF e Pacotes Lisp

```mermaid
flowchart TD
    Root["micropolis-cl (sistema ASDF agregador)"]
    Engine["micropolis-cl/engine (pacote mp-engine, 19 arquivos, ANSI CL puro)"]
    Assets["micropolis-cl/assets (pacotes mp-sdl2 e mp-assets, 3 arquivos)"]
    GUI["micropolis-cl/gui (pacote mp-gui, 6 arquivos, SDL2)"]
    Util["micropolis-cl/util (pacote mp-util, 1 arquivo, TranslationTool)"]
    Tests["micropolis-cl/tests (pacote micropolis-cl.tests, 7 arquivos e Oracle)"]

    Root --> Engine
    Root --> Assets
    Root --> GUI
    Root --> Util

    Assets --> Engine
    GUI --> Engine
    GUI --> Assets
    Util --> Engine
    Util --> Assets
    Util --> GUI
    GUI -. "*translation-tool-hook*" .-> Util

    Tests --> Engine
    Tests --> Assets
    Tests --> GUI
    Tests --> Util
```

> **Observação arquitetural:** o grafo de compilação ASDF é **estritamente acíclico**. O núcleo `micropolis-cl/engine` não possui nenhuma dependência externa nem de SDL2. A invocação de `TranslationTool` a partir do menu *Ajuda* em `main-window.lisp` ocorre via injeção tardia da variável especial `*translation-tool-hook*` (definida em `mp-gui` e preenchida em `mp-util`), eliminando o acoplamento circular presente na versão Java.

---

## Diagrama 1 — Núcleo do Motor, Estado da Cidade, Tiles, Persistência e DTOs (`micropolis-cl.engine`)

```mermaid
classDiagram
    class city {
        <<defclass>>
        +java_random prng
        +fixnum width
        +fixnum height
        +u16_grid map_grid
        +bit_grid power_map
        +i32_grid land_value_mem
        +i32_grid pollution_mem
        +i32_grid crime_mem
        +i32_grid pop_density
        +i32_grid trf_density
        +i32_grid terrain_mem
        +i32_grid rate_og_mem
        +i32_grid fire_st_map
        +i32_grid fire_rate
        +i32_grid police_map
        +i32_grid police_map_effect
        +i32_grid com_rate
        +city_budget budget
        +city_eval evaluation
        +city_history history
        +list financial_history
        +keyword sim_speed
        +fixnum city_time
        +fixnum game_level
        +list sprites
        +list power_plants
        +list listeners
        +list map_listeners
        +list earthquake_listeners
        +animate(city)
        +step_sim(city)
        +simulate_phase(city, mod16)
        +check_power_map(city)
        +query_zone_status(city, x, y) zone_status
    }

    class city_eval {
        <<defclass>>
        +fixnum city_yes
        +fixnum city_no
        +fixnum city_ass_value
        +fixnum city_class
        +fixnum city_pop
        +fixnum delta_city_pop
        +fixnum city_score
        +fixnum delta_city_score
        +hash_table problem_votes
        +list problem_order
    }

    class java_random {
        <<defstruct>>
        +u48 seed
        +jrand_set_seed(rng, seed)
        +jrand_next(rng, bits)
        +jrand_next_int(rng, bound)
        +jrand_next_long(rng)
        +jrand_next_double(rng)
        +jrand_next_boolean(rng)
    }

    class city_budget {
        <<defstruct>>
        +fixnum total_funds
        +fixnum tax_fund
        +fixnum road_fund_escrow
        +fixnum fire_fund_escrow
        +fixnum police_fund_escrow
    }

    class budget_numbers {
        <<defstruct>>
        +fixnum tax_rate
        +fixnum tax_income
        +fixnum operating_expenses
        +fixnum previous_balance
        +fixnum new_balance
        +double road_percent
        +double fire_percent
        +double police_percent
    }

    class financial_history_entry {
        <<defstruct>>
        +fixnum city_time
        +fixnum total_funds
        +fixnum tax_income
        +fixnum operating_expenses
    }

    class city_history {
        <<defstruct>>
        +fixnum city_time
        +i32_vec240 res
        +i32_vec240 com
        +i32_vec240 ind
        +i32_vec240 money
        +i32_vec240 pollution
        +i32_vec240 crime
        +fixnum res_max
        +fixnum com_max
        +fixnum ind_max
    }

    class zone_status {
        <<defstruct>>
        +fixnum building
        +fixnum pop_density
        +fixnum land_value
        +fixnum crime_level
        +fixnum pollution
        +fixnum growth_rate
    }

    class city_location {
        <<defstruct>>
        +fixnum x
        +fixnum y
    }

    class city_dimension {
        <<defstruct>>
        +fixnum width
        +fixnum height
    }

    class city_rect {
        <<defstruct>>
        +fixnum x
        +fixnum y
        +fixnum width
        +fixnum height
    }

    class tile_spec {
        <<defstruct>>
        +fixnum tile_number
        +string name
        +tile_spec anim_next
        +tile_spec on_power
        +tile_spec on_shutdown
        +boolean can_bulldoze
        +boolean can_burn
        +boolean can_conduct
        +boolean over_water
        +boolean zone
        +tile_spec owner
        +fixnum owner_offset_x
        +fixnum owner_offset_y
        +building_info building_info
        +keyword behavior
        +hash_table attributes
        +list images
    }

    class building_info {
        <<defstruct>>
        +fixnum width
        +fixnum height
        +s16_vec members
    }

    class tile_spec_repo {
        <<module>>
        +vector tiles
        +hash_table tiles_by_name
        +read_properties_file(path)
        +load_tiles_rc(path)
        +get_tile_spec(tile_number)
        +find_tile_spec(name)
    }

    class tile_constants {
        <<module>>
        +int dirt_to_last_tile
        +int masks_pwrbit_lomask
        +array road_rail_wire_tables
        +tile_zone_center_p(t)
        +tile_conductive_p(t)
        +tile_combustible_p(t)
        +neutralize_road(t)
    }

    class cty_io {
        <<module>>
        +load_city_stream(city, stream)
        +load_city_file(city, path)
        +save_city_stream(city, stream)
        +save_city_file(city, path)
    }

    class budget_and_eval {
        <<module>>
        +set_valves(city)
        +take_census(city)
        +take_census_2(city)
        +generate_budget(city) budget_numbers
        +collect_tax_partial(city)
        +collect_tax(city)
        +run_city_evaluation(city)
    }

    class keyword_enums {
        <<enumeration>>
        +speeds_5
        +map_states_14
        +disasters_6
        +sounds_14
        +sprite_kinds_8
        +tools_16
        +tool_results_4
        +city_problems_7
        +micropolis_messages_45
    }

    city *-- "1" java_random
    city *-- "1" city_budget
    city *-- "1" city_eval
    city *-- "1" city_history
    city *-- "0..*" financial_history_entry
    city ..> zone_status : consulta
    city ..> city_location
    city ..> keyword_enums
    city ..> tile_constants
    city ..> tile_spec_repo

    tile_spec_repo o-- "0..*" tile_spec
    tile_spec *-- "0..1" building_info
    tile_spec --> "0..1" tile_spec : owner / anim-next / on-power
    tile_spec ..> city_dimension
    tile_constants ..> tile_spec_repo
    cty_io --> city : serializa/carrega
    cty_io ..> tile_constants
    budget_and_eval --> city
    budget_and_eval --> city_eval
    budget_and_eval ..> budget_numbers : gera
```

---

## Diagrama 2 — Entidades Móveis (`sprite`), Estratégias por Tile (`process-tile`), Scans, Tráfego, Desastres e Geração de Mapas

```mermaid
classDiagram
    class city {
        <<defclass>>
    }

    class sprite {
        <<defclass>>
        +city city
        +keyword kind
        +fixnum x
        +fixnum y
        +fixnum last_x
        +fixnum last_y
        +fixnum offx
        +fixnum offy
        +fixnum width
        +fixnum height
        +fixnum frame
        +fixnum dir
        +move_sprite_around(sprite)
        +sprite_visible_p(sprite)
        +explode_sprite(sprite)
        +sprite_destroy_tile(sprite, x, y)
    }

    class airplane_sprite {
        <<defclass>>
        +fixnum dest_x
        +fixnum dest_y
        +move_sprite(s)
    }

    class helicopter_sprite {
        <<defclass>>
        +fixnum count
        +fixnum dest_x
        +fixnum dest_y
        +fixnum orig_x
        +fixnum orig_y
        +move_sprite(s)
        +redirect_helicopter_to_traffic(city, x, y)
    }

    class ship_sprite {
        <<defclass>>
        +fixnum new_dir
        +fixnum count
        +fixnum sound_count
        +move_sprite(s)
    }

    class train_sprite {
        <<defclass>>
        +move_sprite(s)
    }

    class monster_sprite {
        <<defclass>>
        +fixnum count
        +fixnum sound_count
        +fixnum dest_x
        +fixnum dest_y
        +fixnum orig_x
        +fixnum orig_y
        +fixnum step
        +boolean flag
        +move_sprite(s)
    }

    class tornado_sprite {
        <<defclass>>
        +boolean flag
        +fixnum count
        +move_sprite(s)
    }

    class explosion_sprite {
        <<defclass>>
        +move_sprite(s)
    }

    class process_tile_protocol {
        <<defgeneric>>
        +process_tile(behavior, city, x, y, tile)
    }

    class behaviors_terrain {
        <<module>>
        +process_fire()
        +process_flood()
        +process_radioactive()
        +process_road_and_bridges()
        +process_rail()
        +process_explosion()
    }

    class behaviors_zones {
        <<module>>
        +process_residential()
        +process_hospital_church()
        +process_commercial()
        +process_industrial()
        +process_coal_and_nuclear()
        +process_fire_and_police()
        +process_stadium_empty_full()
        +process_airport_and_seaport()
    }

    class traffic_gen {
        <<defstruct>>
        +city city
        +fixnum map_x
        +fixnum map_y
        +keyword source_zone
        +fixnum last_dir
        +list positions
        +make_traffic(tg) fixnum
        +traffic_find_perimeter_road(tg) boolean
    }

    class map_generator {
        <<defstruct>>
        +city city
        +java_random prng
        +keyword create_island
        +fixnum tree_level
        +fixnum curve_level
        +fixnum lake_level
        +generate_map(mg, seed)
        +generate_some_city(city, seed)
        +generate_new_city(city)
    }

    class power_and_scans {
        <<module>>
        +power_scan(city)
        +check_power_map(city)
        +power_zone(city, x, y, size)
        +shutdown_zone(city, x, y, size)
        +kill_zone(city, x, y, tile)
        +ptl_scan(city)
        +crime_scan(city)
        +pop_den_scan(city)
        +fire_analysis(city)
        +add_traffic(city, x, y, amount)
    }

    class disasters_mod {
        <<module>>
        +do_disasters(city)
        +do_meltdown(city, x, y)
        +make_meltdown(city)
        +make_earthquake(city)
        +set_fire(city)
        +make_fire(city)
        +make_monster(city)
        +make_tornado(city)
        +make_flood(city)
    }

    class simulation_loop {
        <<module>>
        +simulate_phase(city, mod16)
        +step_sim(city)
        +animate(city)
        +map_scan(city, x0, x1)
        +animate_tiles(city)
        +do_messages(city)
    }

    city *-- "0..*" sprite : city-sprites
    sprite <|-- airplane_sprite
    sprite <|-- helicopter_sprite
    sprite <|-- ship_sprite
    sprite <|-- train_sprite
    sprite <|-- monster_sprite
    sprite <|-- tornado_sprite
    sprite <|-- explosion_sprite

    helicopter_sprite ..> monster_sprite : rastreia
    helicopter_sprite ..> tornado_sprite : rastreia

    process_tile_protocol <|.. behaviors_terrain : 6 métodos eql
    process_tile_protocol <|.. behaviors_zones : 12 métodos eql

    behaviors_zones ..> traffic_gen : usa
    behaviors_zones ..> power_and_scans : energia/kill-zone
    behaviors_zones ..> sprite : gera avião/navio/helicóptero
    behaviors_terrain ..> sprite : gera trem / consulta navio
    traffic_gen --> city
    traffic_gen ..> power_and_scans : add-traffic
    power_and_scans ..> helicopter_sprite : redirect-helicopter-to-traffic
    disasters_mod --> city
    disasters_mod ..> sprite : instancia desastres
    map_generator --> city
    simulation_loop --> city
    simulation_loop ..> process_tile_protocol
    simulation_loop ..> power_and_scans
    simulation_loop ..> disasters_mod
    simulation_loop ..> sprite : move-objects
```

---

## Diagrama 3 — Subsistema Transacional de Ferramentas (`src/engine/tools.lisp`)

Padrões aplicados: **Factory Method** (`begin-tool-stroke`), **Command / Staging Transaction** (`tool-stroke` + `tool-effect` + `tool-preview`), **Decorator de Coordenadas** (`translated-tool-effect` + macro `with-translated-effect`) e **Protocolo Polimórfico CLOS** (`tool-get-tile`, `tool-set-tile`, `tool-spend`, `tool-make-sound`, `tool-set-result`).

```mermaid
classDiagram
    class city {
        <<defclass>>
    }

    class city_rect {
        <<defstruct>>
    }

    class sound_info {
        <<defstruct>>
        +fixnum x
        +fixnum y
        +keyword sound
    }

    class tool_effect_protocol {
        <<defgeneric protocol>>
        +tool_get_tile(eff, dx, dy)
        +tool_set_tile(eff, dx, dy, val)
        +tool_spend(eff, amount)
        +tool_make_sound(eff, dx, dy, sound)
        +tool_set_result(eff, result)
    }

    class tool_preview {
        <<defclass>>
        +fixnum offset_x
        +fixnum offset_y
        +fixnum width
        +fixnum height
        +s16_grid tiles
        +fixnum cost
        +keyword result
        +list sounds
        +tool_preview_bounds(pv) city_rect
    }

    class tool_effect {
        <<defclass>>
        +city city
        +tool_preview preview
        +fixnum origin_x
        +fixnum origin_y
        +commit_tool_effect(eff) keyword
    }

    class translated_tool_effect {
        <<defclass>>
        +object base
        +fixnum dx
        +fixnum dy
    }

    class tool_stroke {
        <<defclass>>
        +city city
        +keyword tool
        +fixnum xpos
        +fixnum ypos
        +fixnum xdest
        +fixnum ydest
        +boolean in_preview
        +begin_tool_stroke(city, tool, x, y)$
        +drag_tool_to(s, x, y)
        +tool_stroke_bounds(s) city_rect
        +get_tool_preview(s) tool_preview
        +apply_tool_stroke(s) keyword
        +apply_tool_area(s, eff)
        +apply_tool_1(s, eff)
    }

    class building_tool {
        <<defclass>>
        +drag_tool_to(s, x, y)
        +apply_tool_1(s, eff)
    }

    class road_like_tool {
        <<defclass>>
        +tool_stroke_bounds(s) city_rect
        +apply_tool_area(s, eff)
    }

    class bulldozer_tool {
        <<defclass>>
        +apply_tool_area(s, eff)
    }

    tool_effect_protocol <|.. tool_preview
    tool_effect_protocol <|.. tool_effect
    tool_effect_protocol <|.. translated_tool_effect

    tool_preview *-- "0..*" sound_info
    tool_effect *-- "1" tool_preview
    tool_effect --> city
    translated_tool_effect o-- "1" tool_effect_protocol : decora

    tool_stroke <|-- building_tool
    tool_stroke <|-- road_like_tool
    tool_stroke <|-- bulldozer_tool

    tool_stroke --> city
    tool_stroke ..> city_rect
    tool_stroke ..> tool_effect : instancia
    tool_stroke ..> translated_tool_effect : with-translated-effect
    tool_stroke ..> tool_preview : retorna
```

---

## Diagrama 4 — Assets/FFI (`mp-sdl2`, `mp-assets`), Interface Gráfica (`mp-gui`) e Utilitários (`mp-util`)

```mermaid
classDiagram
    class sdl2_ffi {
        <<module>>
        +ensure_sdl2_libraries_loaded()
        +sdl_init()
        +sdl_quit()
        +sdl_create_window()
        +sdl_create_renderer()
        +sdl_render_copy()
        +img_load()
        +img_save_png()
        +ttf_open_font()
        +ttf_render_utf8_blended()
        +mix_open_audio()
        +mix_load_wav()
        +mix_play_channel()
        +sdl_poll_event()
    }

    class i18n_and_prefs {
        <<module>>
        +list supported_languages
        +string current_language
        +load_language(code)
        +gui_str(key)
        +city_str(key)
        +city_msg_str(key)
        +status_str(key)
        +format_funds(amount)
        +format_game_date(city_time)
        +parse_color(str)
        +load_preferences()
        +save_preferences()
    }

    class make_tiles {
        <<module>>
        +generate_tile_atlas(size, out_dir)
        +build_all_tile_atlases()
        +ensure_tile_atlases_built()
    }

    class cached_tex {
        <<defstruct>>
        +sap texture
        +fixnum w
        +fixnum h
    }

    class gui_resources {
        <<defclass>>
        +sap renderer
        +hash_table tile_atlases
        +hash_table sprite_textures
        +hash_table icon_textures
        +hash_table fonts
        +hash_table text_cache
        +hash_table sound_chunks
        +boolean audio_ready
        +make_gui_resources(ren)
        +destroy_gui_resources(res)
        +play_city_sound(res, sound)
        +draw_text(res, text, x, y)
        +measure_text(res, text)
    }

    class ui_rect {
        <<defstruct>>
        +fixnum x
        +fixnum y
        +fixnum w
        +fixnum h
    }

    class ui_widgets {
        <<module>>
        +point_in_rect_p()
        +draw_bevel_box()
        +draw_button()
        +draw_checkbox()
        +draw_slider()
        +wrap_text_lines()
    }

    class map_views {
        <<module>>
        +draw_main_map(res, city)
        +draw_overlay_map(res, city)
        +get_shake_modifier(step, row)
    }

    class panels_and_modals {
        <<module>>
        +draw_demand_indicator()
        +draw_status_box()
        +draw_toolbar()
        +draw_messages_pane()
        +draw_notification_pane()
        +draw_graphs_pane()
        +draw_evaluation_pane()
        +draw_budget_dialog()
        +draw_new_city_dialog()
        +draw_file_dialog()
        +draw_about_dialog()
    }

    class app_state {
        <<defclass>>
        +sap window
        +sap renderer
        +gui_resources res
        +city city
        +fixnum tile_size
        +fixnum scroll_x
        +fixnum scroll_y
        +keyword map_state
        +keyword current_tool
        +tool_stroke active_stroke
        +tool_preview active_preview
        +keyword modal
        +city nc_preview_city
        +list nc_prev_stack
        +list nc_next_stack
        +run_micropolis()$
        +run_gui_smoke_test()$
        +render_app(app)
    }

    class strings_model {
        <<defclass>>
        +pathname working_dir
        +vector rows
        +list locales
        +make_strings_model()
        +strings_model_add_locale(m, code)
        +strings_model_get_value(m, idx, code)
        +strings_model_set_value(m, idx, code, val)
        +strings_model_save(m)
    }

    class string_row {
        <<defstruct>>
        +string bundle
        +string key
    }

    class locale_data {
        <<defstruct>>
        +string code
        +hash_table tables
        +boolean dirty
    }

    class translation_tool_ui {
        <<module>>
        +run_translation_tool()
        +run_translation_tool_on_window(win, ren, res)
    }

    class city {
        <<defclass>>
    }
    class tile_spec {
        <<defstruct>>
    }

    make_tiles ..> sdl2_ffi : surfaces/PNG
    make_tiles ..> tile_spec : lê tiles.rc
    make_tiles ..> i18n_and_prefs : caminhos

    gui_resources *-- "0..*" cached_tex
    gui_resources ..> sdl2_ffi : texturas/fontes/áudio
    gui_resources ..> make_tiles : ensure-tile-atlases-built
    gui_resources ..> i18n_and_prefs : caminhos

    ui_widgets ..> sdl2_ffi
    ui_widgets ..> gui_resources
    ui_widgets ..> ui_rect

    map_views --> gui_resources
    map_views --> city
    map_views ..> sdl2_ffi
    map_views ..> i18n_and_prefs : parse-color/gui-str

    panels_and_modals --> gui_resources
    panels_and_modals --> city
    panels_and_modals ..> ui_widgets
    panels_and_modals ..> map_views : preview em modais/notif
    panels_and_modals ..> i18n_and_prefs

    app_state *-- "1" gui_resources
    app_state --> "1" city : city ativa
    app_state --> "0..1" city : nc-preview-city
    app_state ..> map_views
    app_state ..> panels_and_modals
    app_state ..> ui_widgets
    app_state ..> sdl2_ffi
    app_state ..> i18n_and_prefs
    app_state ..> translation_tool_ui : via *translation-tool-hook*

    strings_model *-- "0..*" string_row
    strings_model *-- "1..*" locale_data
    translation_tool_ui *-- "1" strings_model
    translation_tool_ui ..> gui_resources
    translation_tool_ui ..> ui_widgets
    translation_tool_ui ..> sdl2_ffi
    translation_tool_ui ..> i18n_and_prefs
```

---

## Resumo dos Padrões de Projeto e Idiomas Common Lisp Identificados

| Padrão | Realização em MicropolisCL | Onde aparece | Papel |
|---|---|---|---|
| **Observer** | Closures em listas (`add-city-listener`, `add-map-listener`, `add-earthquake-listener`) | `src/engine/city-state.lisp`, `src/gui/main-window.lisp` | Desacopla o motor ANSI CL puro da interface SDL2 |
| **Template Method** | Qualificador CLOS `:around` sobre `defgeneric move-sprite` | `src/engine/sprites.lisp` | Atualiza `last-x`/`last-y`, executa movimento da subclasse e dispara `:sprite-moved` |
| **Strategy / Dispatch por Dados** | *eql-specializers* CLOS em `defgeneric process-tile` | `src/engine/behaviors-terrain.lisp`, `behaviors-zones.lisp` | Despacha 18 comportamentos diretamente a partir do keyword lido de `tiles.rc` |
| **Factory Method** | Função `begin-tool-stroke` despachando por keyword de ferramenta | `src/engine/tools.lisp` | Instancia `bulldozer-tool`, `road-like-tool`, `building-tool` ou `tool-stroke` |
| **Command / Transaction** | Protocolo genérico `tool-*` + `tool-effect` + `tool-preview` + `commit-tool-effect` | `src/engine/tools.lisp` | Staging com *read-your-own-writes*, preview em tempo real e commit atômico com validação de fundos/limites |
| **Decorator** | `translated-tool-effect` + macro `with-translated-effect` | `src/engine/tools.lisp` | Translação relativa `(dx, dy)` para construção e demolição multi-tile |
| **Flyweight / Cache** | `gui-resources` (`tile-atlases`, `sprite-textures`, `icon-textures`, `text-cache`, `sound-chunks`) e `*tiles*` | `src/gui/resources.lisp`, `src/engine/tile-spec.lisp` | Reutiliza texturas SDL2, chunks de áudio, fontes TTF e metadados `tile-spec` |
| **Dependency Inversion / Hook** | Variável especial `*translation-tool-hook*` | `src/gui/main-window.lisp`, `src/util/translation-tool.lisp` | Permite ao menu *Ajuda* abrir `TranslationTool` sem criar ciclo ASDF entre `gui` e `util` |
| **RAII / Deterministic Cleanup** | `unwind-protect` + `with-open-file` | `cty-io.lisp`, `make-tiles.lisp`, `resources.lisp`, `main-window.lisp`, `translation-tool.lisp` | Garante liberação determinística de ponteiros C (SDL2) e descritores de arquivo |

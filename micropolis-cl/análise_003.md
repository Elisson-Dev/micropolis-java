# Diagrama Mermaid Unificado de Tipos e Módulos — MicropolisCL (`micropolis-cl`)

Diagrama `classDiagram` único reunindo todas as **classes CLOS (`defclass`)**, **estruturas (`defstruct`)**, **protocolos genéricos (`defgeneric`)** e **módulos funcionais** dos **29 arquivos `.lisp` de produção** e da **suíte de testes** do **MicropolisCL**, agrupados por pacote Common Lisp (`namespace`).

> **Convenção Mermaid:** hífens Lisp (`tool-stroke`, `city-eval`, `app-state`) são normalizados para sublinhados (`tool_stroke`, `city_eval`, `app_state`) nos identificadores do diagrama.

```mermaid
classDiagram
    namespace micropolis_cl_engine {
        class city {
            <<defclass>>
        }
        class city_eval {
            <<defclass>>
        }
        class java_random {
            <<defstruct>>
        }
        class city_location {
            <<defstruct>>
        }
        class city_dimension {
            <<defstruct>>
        }
        class city_rect {
            <<defstruct>>
        }
        class zone_status {
            <<defstruct>>
        }
        class city_budget {
            <<defstruct>>
        }
        class budget_numbers {
            <<defstruct>>
        }
        class financial_history_entry {
            <<defstruct>>
        }
        class city_history {
            <<defstruct>>
        }
        class keyword_enums {
            <<enumeration>>
        }
        class tile_spec {
            <<defstruct>>
        }
        class building_info {
            <<defstruct>>
        }
        class tile_spec_repo {
            <<module>>
        }
        class tile_constants {
            <<module>>
        }
        class cty_io {
            <<module>>
        }
        class map_generator {
            <<defstruct>>
        }
        class traffic_gen {
            <<defstruct>>
        }
        class power_module {
            <<module>>
        }
        class scans_module {
            <<module>>
        }
        class budget_module {
            <<module>>
        }
        class evaluation_module {
            <<module>>
        }
        class disasters_module {
            <<module>>
        }
        class simulation_module {
            <<module>>
        }
        class process_tile {
            <<defgeneric>>
        }
        class behaviors_terrain {
            <<module>>
        }
        class behaviors_zones {
            <<module>>
        }
        class sprite {
            <<defclass>>
        }
        class airplane_sprite {
            <<defclass>>
        }
        class helicopter_sprite {
            <<defclass>>
        }
        class ship_sprite {
            <<defclass>>
        }
        class train_sprite {
            <<defclass>>
        }
        class monster_sprite {
            <<defclass>>
        }
        class tornado_sprite {
            <<defclass>>
        }
        class explosion_sprite {
            <<defclass>>
        }
        class sound_info {
            <<defstruct>>
        }
        class tool_effect_protocol {
            <<defgeneric>>
        }
        class tool_preview {
            <<defclass>>
        }
        class tool_effect {
            <<defclass>>
        }
        class translated_tool_effect {
            <<defclass>>
        }
        class tool_stroke {
            <<defclass>>
        }
        class building_tool {
            <<defclass>>
        }
        class road_like_tool {
            <<defclass>>
        }
        class bulldozer_tool {
            <<defclass>>
        }
    }

    namespace micropolis_cl_sdl2 {
        class sdl2_ffi {
            <<module>>
        }
    }

    namespace micropolis_cl_assets {
        class i18n_and_prefs {
            <<module>>
        }
        class make_tiles {
            <<module>>
        }
    }

    namespace micropolis_cl_gui {
        class cached_tex {
            <<defstruct>>
        }
        class gui_resources {
            <<defclass>>
        }
        class ui_rect {
            <<defstruct>>
        }
        class ui_widgets {
            <<module>>
        }
        class map_views {
            <<module>>
        }
        class panels_and_modals {
            <<module>>
        }
        class app_state {
            <<defclass>>
        }
    }

    namespace micropolis_cl_util {
        class string_row {
            <<defstruct>>
        }
        class locale_data {
            <<defstruct>>
        }
        class strings_model {
            <<defclass>>
        }
        class translation_tool_ui {
            <<module>>
        }
    }

    namespace micropolis_cl_tests {
        class test_suite {
            <<module>>
        }
    }

    %% Núcleo Engine
    city *-- java_random
    city *-- city_budget
    city *-- city_eval
    city *-- city_history
    city *-- financial_history_entry
    city *-- sprite
    city ..> city_location
    city ..> zone_status
    city ..> keyword_enums
    city ..> tile_constants
    city ..> tile_spec_repo

    tile_spec_repo o-- tile_spec
    tile_spec *-- building_info
    tile_spec --> tile_spec : owner / anim-next
    tile_spec ..> city_dimension
    tile_constants ..> tile_spec_repo

    cty_io --> city
    cty_io ..> tile_constants
    cty_io ..> power_module : check-power-map
    map_generator --> city
    map_generator *-- java_random
    traffic_gen --> city
    traffic_gen ..> scans_module : add-traffic

    power_module --> city
    scans_module --> city
    scans_module ..> helicopter_sprite : redirect-helicopter-to-traffic
    budget_module --> city
    budget_module ..> budget_numbers
    evaluation_module --> city
    evaluation_module --> city_eval
    disasters_module --> city
    disasters_module ..> sprite

    simulation_module --> city
    simulation_module ..> process_tile
    simulation_module ..> power_module
    simulation_module ..> scans_module
    simulation_module ..> budget_module
    simulation_module ..> evaluation_module
    simulation_module ..> disasters_module
    simulation_module ..> sprite

    %% Sprites
    sprite <|-- airplane_sprite
    sprite <|-- helicopter_sprite
    sprite <|-- ship_sprite
    sprite <|-- train_sprite
    sprite <|-- monster_sprite
    sprite <|-- tornado_sprite
    sprite <|-- explosion_sprite
    helicopter_sprite ..> monster_sprite
    helicopter_sprite ..> tornado_sprite

    %% Tile Behaviors (CLOS eql-specializers)
    process_tile <|.. behaviors_terrain
    process_tile <|.. behaviors_zones
    behaviors_terrain ..> sprite
    behaviors_zones ..> traffic_gen
    behaviors_zones ..> power_module
    behaviors_zones ..> sprite

    %% Ferramentas Transacionais
    tool_effect_protocol <|.. tool_preview
    tool_effect_protocol <|.. tool_effect
    tool_effect_protocol <|.. translated_tool_effect
    tool_preview *-- sound_info
    tool_effect *-- tool_preview
    tool_effect --> city
    translated_tool_effect o-- tool_effect_protocol
    tool_stroke <|-- building_tool
    tool_stroke <|-- road_like_tool
    tool_stroke <|-- bulldozer_tool
    tool_stroke --> city
    tool_stroke ..> city_rect
    tool_stroke ..> tool_effect
    tool_stroke ..> translated_tool_effect
    tool_stroke ..> tool_preview

    %% Assets & FFI
    i18n_and_prefs ..> tile_spec_repo : read-properties-file
    make_tiles ..> sdl2_ffi
    make_tiles ..> tile_spec_repo
    make_tiles ..> i18n_and_prefs

    %% GUI SDL2
    gui_resources *-- cached_tex
    gui_resources ..> sdl2_ffi
    gui_resources ..> make_tiles
    gui_resources ..> i18n_and_prefs
    ui_widgets ..> sdl2_ffi
    ui_widgets ..> gui_resources
    ui_widgets ..> ui_rect
    map_views --> gui_resources
    map_views --> city
    map_views ..> sdl2_ffi
    map_views ..> i18n_and_prefs
    panels_and_modals --> gui_resources
    panels_and_modals --> city
    panels_and_modals ..> ui_widgets
    panels_and_modals ..> map_views
    panels_and_modals ..> budget_module
    panels_and_modals ..> i18n_and_prefs
    app_state *-- gui_resources
    app_state --> city
    app_state --> tool_stroke
    app_state --> tool_preview
    app_state ..> map_views
    app_state ..> panels_and_modals
    app_state ..> ui_widgets
    app_state ..> cty_io
    app_state ..> map_generator
    app_state ..> disasters_module
    app_state ..> simulation_module
    app_state ..> sdl2_ffi
    app_state ..> i18n_and_prefs
    app_state ..> translation_tool_ui : *translation-tool-hook*

    %% Util (TranslationTool)
    strings_model *-- string_row
    strings_model *-- locale_data
    strings_model ..> tile_spec_repo : read-properties-file
    strings_model ..> i18n_and_prefs
    translation_tool_ui *-- strings_model
    translation_tool_ui ..> gui_resources
    translation_tool_ui ..> ui_widgets
    translation_tool_ui ..> sdl2_ffi

    %% Tests & Golden Oracle
    test_suite ..> city
    test_suite ..> make_tiles
    test_suite ..> app_state
    test_suite ..> translation_tool_ui
```

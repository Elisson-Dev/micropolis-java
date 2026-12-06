# Diagrama UML de Classes — MicropolisPy (`micropolis-py_pygames`)

Mapeamento completo dos **65 módulos funcionais** (71 arquivos `.py` incluindo `__init__.py` e `__main__.py`) e principais tipos internos do **MicropolisPy**, organizado em visão macro de pacotes e **4 diagramas UML (`classDiagram`)** por subsistema.

---

## Visão Macro — Dependências entre Pacotes

```mermaid
flowchart TD
    Main["micropolisj (main.py, __main__.py)"]
    GUI["micropolisj.gui (14 módulos Pygame)"]
    Engine["micropolisj.engine (45 módulos headless)"]
    Util["micropolisj.util (3 módulos MVC Pygame)"]
    Build["micropolisj.build_tool (2 módulos Pillow)"]

    Main --> GUI
    GUI --> Engine
    GUI --> Build
    GUI -. subprocess .-> Util
    Util --> Engine
    Util --> GUI
    Build --> Engine
```

> **Observação arquitetural:** o núcleo `micropolisj.engine` não importa `pygame` nem depende de `gui`, `util` ou `build_tool`. A camada `gui` pode invocar `MakeTiles` sob demanda caso `build/*/tiles.png` ainda não tenha sido gerado, e abre `TranslationTool` em processo separado.

---

## Diagrama 1 — Núcleo do Motor, Eventos, Tiles e Objetos de Valor (`micropolisj.engine`)

```mermaid
classDiagram
    class Micropolis {
        +list~list~int~~ map
        +list~list~bool~~ power_map
        +CityBudget budget
        +CityEval evaluation
        +History history
        +list~FinancialHistory~ financial_history
        +Speed sim_speed
        +int city_time
        +int game_level
        +animate()
        +step()
        +simulate(mod16)
        +generate_budget() BudgetNumbers
        +query_zone_status(x, y) ZoneStatus
        +load(path)
        +save(path)
        +add_listener(Listener)
        +add_map_listener(MapListener)
        +add_earthquake_listener(EarthquakeListener)
    }

    class Micropolis_Listener {
        <<ABC>>
        +city_message(MicropolisMessage, CityLocation)
        +city_sound(Sound, CityLocation)
        +census_changed()
        +demand_changed()
        +evaluation_changed()
        +funds_changed()
        +options_changed()
    }

    class MapListener {
        <<ABC>>
        +map_overlay_data_changed(MapState)
        +sprite_moved(Sprite)
        +tile_changed(x, y)
        +whole_map_changed()
    }

    class EarthquakeListener {
        <<ABC>>
        +earthquake_started()
    }

    class Micropolis_History {
        +int city_time
        +list~int~ res
        +list~int~ com
        +list~int~ ind
        +list~int~ money
        +list~int~ crime
        +list~int~ pollution
    }

    class Micropolis_FinancialHistory {
        +int city_time
        +int total_funds
        +int tax_income
        +int operating_expenses
    }

    class CityBudget {
        +int total_funds
        +int tax_fund
        +int road_fund_escrow
        +int fire_fund_escrow
        +int police_fund_escrow
    }

    class BudgetNumbers {
        +int tax_rate
        +int tax_income
        +int operating_expenses
        +int previous_balance
        +int new_balance
        +float road_percent
        +float fire_percent
        +float police_percent
    }

    class CityEval {
        +int city_score
        +int city_class
        +int city_pop
        +int city_yes
        +int city_no
        +list~CityProblem~ problem_order
        +dict~CityProblem,int~ problem_votes
        +city_evaluation()
    }

    class Tiles {
        <<utility>>
        +load(tile_name) TileSpec
        +get(tile_number) TileSpec
        +get_anim_next_table() dict
    }

    class TileSpec {
        +int tile_number
        +str name
        +TileSpec owner
        +int owner_offset_x
        +int owner_offset_y
        +parse(tile_number, tile_name, in_str, tiles_rc) TileSpec
        +get_building_info() BuildingInfo
        +get_building_size() CityDimension
        +get_pollution_value() int
        +get_population() int
    }

    class TileSpec_BuildingInfo {
        +int width
        +int height
        +list~int~ members
    }

    class TileConstants {
        <<constants>>
        +is_zone_center(tile) bool
        +is_conductive(tile) bool
        +is_combustible(tile) bool
        +get_zone_size_for(tile) CityDimension
    }

    class PropertiesIO {
        <<module>>
        +load_properties(path) dict
        +save_properties(path, props)
        +get_project_root() Path
    }

    class CityLocation {
        +int x
        +int y
    }

    class CityDimension {
        +int width
        +int height
    }

    class CityRect {
        +int x
        +int y
        +int width
        +int height
    }

    class ZoneStatus {
        +int building
        +int pop_density
        +int land_value
        +int crime_level
        +int pollution
        +int growth_rate
    }

    class GameLevel {
        <<constants>>
        +MIN_LEVEL
        +MAX_LEVEL
        +is_valid(lev) bool
        +get_starting_funds(lev) int
    }

    class Speed {
        <<Enum>>
        PAUSED
        SLOW
        NORMAL
        FAST
        SUPER_FAST
    }

    class MapState {
        <<Enum>>
        ALL
        RESIDENTIAL
        COMMERCIAL
        INDUSTRIAL
        TRANSPORT
        POPDEN_OVERLAY
        GROWTHRATE_OVERLAY
        LANDVALUE_OVERLAY
        CRIME_OVERLAY
        POLLUTE_OVERLAY
        TRAFFIC_OVERLAY
        POWER_OVERLAY
        FIRE_OVERLAY
        POLICE_OVERLAY
    }

    class CityProblem {
        <<Enum>>
        CRIME
        POLLUTION
        HOUSING
        TAXES
        TRAFFIC
        UNEMPLOYMENT
        FIRE
    }

    class Disaster {
        <<Enum>>
        MONSTER
        FIRE
        FLOOD
        MELTDOWN
        TORNADO
        EARTHQUAKE
    }

    class Sound {
        <<Enum>>
        +get_audio_file() Path
    }

    class MicropolisMessage {
        <<Enum>>
        +bool use_notification_pane
    }

    Micropolis *-- "1" CityBudget
    Micropolis *-- "1" CityEval
    Micropolis *-- "1" Micropolis_History
    Micropolis *-- "0..*" Micropolis_FinancialHistory
    Micropolis o-- "0..*" Micropolis_Listener
    Micropolis o-- "0..*" MapListener
    Micropolis o-- "0..*" EarthquakeListener
    Micropolis --> Speed
    Micropolis ..> BudgetNumbers : gera
    Micropolis ..> ZoneStatus : consulta
    Micropolis ..> CityLocation
    Micropolis ..> CityDimension
    Micropolis ..> GameLevel
    Micropolis ..> MapState
    Micropolis ..> Sound
    Micropolis ..> MicropolisMessage
    Micropolis ..> Disaster
    Micropolis ..> Tiles
    Micropolis ..> TileConstants

    CityEval --> CityProblem
    Tiles o-- "0..*" TileSpec
    Tiles ..> PropertiesIO : lê tiles.rc
    TileSpec *-- "0..1" TileSpec_BuildingInfo
    TileSpec --> "0..1" TileSpec : owner / anim_next / on_power
    TileSpec ..> CityDimension
    TileConstants ..> Tiles
    TileConstants ..> TileSpec
    TileConstants ..> CityDimension
```

---

## Diagrama 2 — Entidades Móveis (`Sprite`), Simulação por Tile (`TileBehavior`), Tráfego e Geração de Mapas

```mermaid
classDiagram
    class Micropolis

    class Sprite {
        <<ABC>>
        +Micropolis city
        +SpriteKind kind
        +int x
        +int y
        +int frame
        +int width
        +int height
        +move()
        +move_impl()*
        +is_visible() bool
        +explode_sprite()
    }

    class SpriteKind {
        <<Enum>>
        TRA
        COP
        AIR
        SHI
        GOD
        TOR
        EXP
        BUS
    }

    class AirplaneSprite {
        +move_impl()
    }
    class HelicopterSprite {
        +move_impl()
    }
    class ShipSprite {
        +move_impl()
    }
    class TrainSprite {
        +move_impl()
    }
    class MonsterSprite {
        +move_impl()
    }
    class TornadoSprite {
        +move_impl()
    }
    class ExplosionSprite {
        +move_impl()
    }

    class TileBehavior {
        <<ABC>>
        +Micropolis city
        +int xpos
        +int ypos
        +int tile
        +process_tile(x, y)
        +apply()*
    }

    class MapScanner {
        +B behavior
        +TrafficGen traffic
        +apply()
    }

    class MapScanner_B {
        <<Enum>>
        RESIDENTIAL
        HOSPITAL_CHURCH
        COMMERCIAL
        INDUSTRIAL
        COAL
        NUCLEAR
        FIRESTATION
        POLICESTATION
        STADIUM_EMPTY
        STADIUM_FULL
        AIRPORT
        SEAPORT
    }

    class TerrainBehavior {
        +B behavior
        +apply()
    }

    class TerrainBehavior_B {
        <<Enum>>
        FIRE
        FLOOD
        RADIOACTIVE
        ROAD
        RAIL
        EXPLOSION
    }

    class TrafficGen {
        +Micropolis city
        +int map_x
        +int map_y
        +ZoneType source_zone
        +make_traffic() int
        +find_perimeter_road() bool
    }

    class MapGenerator {
        +Micropolis engine
        +generate_new_city()
        +generate_some_city(seed)
    }

    Micropolis *-- "0..*" Sprite : sprites
    Micropolis *-- "0..*" TileBehavior : tile_behaviors
    Sprite --> SpriteKind
    Sprite <|-- AirplaneSprite
    Sprite <|-- HelicopterSprite
    Sprite <|-- ShipSprite
    Sprite <|-- TrainSprite
    Sprite <|-- MonsterSprite
    Sprite <|-- TornadoSprite
    Sprite <|-- ExplosionSprite

    TileBehavior <|-- MapScanner
    TileBehavior <|-- TerrainBehavior
    MapScanner --> MapScanner_B
    MapScanner *-- "1" TrafficGen
    TerrainBehavior --> TerrainBehavior_B
    TerrainBehavior ..> Sprite
    TrafficGen --> Micropolis
    MapGenerator --> Micropolis
```

---

## Diagrama 3 — Subsistema de Ferramentas (`ToolStroke` + `ToolEffectIfc`)

Padrões aplicados: **Factory Method** (`MicropolisTool.begin_stroke`), **Command / Transaction** (`ToolStroke` + `ToolEffect`) e **Decorator / Adapter de Coordenadas** (`TranslatedToolEffect`).

```mermaid
classDiagram
    class Micropolis

    class MicropolisTool {
        <<Enum>>
        BULLDOZER
        WIRE
        ROADS
        RAIL
        RESIDENTIAL
        COMMERCIAL
        INDUSTRIAL
        FIRE
        POLICE
        STADIUM
        PARK
        SEAPORT
        POWERPLANT
        NUCLEAR
        AIRPORT
        QUERY
        +get_width() int
        +get_height() int
        +get_tool_cost() int
        +begin_stroke(engine, x, y) ToolStroke
        +apply(engine, x, y) ToolResult
    }

    class ToolStroke {
        +Micropolis city
        +MicropolisTool tool
        +int xpos
        +int ypos
        +int xdest
        +int ydest
        +get_preview() ToolPreview
        +apply() ToolResult
        +drag_to(x, y)
        +get_bounds() CityRect
        +apply_area(ToolEffectIfc)
    }

    class Bulldozer {
        +apply_area(ToolEffectIfc)
        +apply1(ToolEffectIfc) bool
    }

    class RoadLikeTool {
        +apply_area(ToolEffectIfc)
        +apply1(ToolEffectIfc) bool
    }

    class BuildingTool {
        +apply_area(ToolEffectIfc)
        +apply1(ToolEffectIfc) bool
    }

    class ToolEffectIfc {
        <<ABC>>
        +get_tile(dx, dy) int
        +set_tile(dx, dy, tile_value)
        +make_sound(dx, dy, Sound)
        +spend(amount)
        +tool_result(ToolResult)
    }

    class ToolEffect {
        +Micropolis city
        +ToolPreview preview
        +apply() ToolResult
    }

    class ToolPreview {
        +int offset_x
        +int offset_y
        +int cost
        +ToolResult tool_result_val
        +get_bounds() CityRect
        +get_tile(dx, dy) int
    }

    class TranslatedToolEffect {
        +ToolEffectIfc base
        +int dx
        +int dy
    }

    class ToolResult {
        <<Enum>>
        SUCCESS
        NONE
        UH_OH
        INSUFFICIENT_FUNDS
    }

    MicropolisTool ..> ToolStroke : cria
    MicropolisTool ..> Bulldozer : cria
    MicropolisTool ..> RoadLikeTool : cria
    MicropolisTool ..> BuildingTool : cria
    MicropolisTool ..> ToolResult

    ToolStroke <|-- Bulldozer
    ToolStroke <|-- RoadLikeTool
    ToolStroke <|-- BuildingTool

    ToolStroke --> Micropolis
    ToolStroke --> MicropolisTool
    ToolStroke ..> ToolEffect : usa
    ToolStroke ..> TranslatedToolEffect : usa
    ToolStroke ..> ToolPreview : retorna
    ToolStroke ..> ToolResult : retorna

    ToolEffectIfc <|.. ToolEffect
    ToolEffectIfc <|.. ToolPreview
    ToolEffectIfc <|.. TranslatedToolEffect

    ToolEffect *-- "1" ToolPreview
    ToolEffect --> Micropolis
    TranslatedToolEffect o-- "1" ToolEffectIfc : decora
```

---

## Diagrama 4 — Interface Gráfica Pygame (`micropolisj.gui`), Entrypoint, `util` e `build_tool`

```mermaid
classDiagram
    class Main {
        <<module>>
        +main(argv)$
        +create_and_show_gui()$
    }

    class MainWindow {
        +Micropolis engine
        +MicropolisDrawingArea drawing_area
        +OverlayMapView map_view
        +DemandIndicator demand_ind
        +MessagesPane messages_pane
        +NotificationPane notification_pane
        +EvaluationPane evaluation_pane
        +GraphsPane graphs_pane
        +MicropolisTool current_tool
        +ToolStroke tool_stroke
        +run(show_welcome)
        +handle_event(event)
        +update(now_ms)
        +render()
        +set_engine(Micropolis)
        +set_language(lang_code)
    }

    class LocalizationManager {
        +ResourceBundle gui
        +ResourceBundle city
        +ResourceBundle messages
        +ResourceBundle status
        +apply_saved_language()
        +apply_language(lang_code)
        +format_funds(funds) str
        +format_game_date(city_time) str
    }

    class PygameFileDialog {
        +handle_event(event) bool
        +draw(surface)
    }

    class MicropolisDrawingArea {
        +Micropolis engine
        +TileImages tile_images
        +ToolCursor tool_cursor
        +ToolPreview tool_preview
        +select_tile_size(size)
        +set_engine(Micropolis)
        +draw(surface, viewport_rect)
    }

    class OverlayMapView {
        +Micropolis engine
        +MapState map_state
        +list~MicropolisDrawingArea~ views
        +set_engine(Micropolis)
        +set_map_state(MapState)
        +connect_view(MicropolisDrawingArea)
        +draw(surface, pos)
    }

    class DemandIndicator {
        +Micropolis engine
        +set_engine(Micropolis)
        +draw(surface, pos)
    }

    class EvaluationPane {
        +Micropolis engine
        +set_engine(Micropolis)
        +draw(surface, rect)
    }

    class GraphsPane {
        +Micropolis engine
        +set_engine(Micropolis)
        +draw(surface, rect)
    }

    class MessagesPane {
        +append_city_message(MicropolisMessage)
        +draw(surface, rect)
    }

    class NotificationPane {
        +show_message(Micropolis, MicropolisMessage, x, y)
        +show_zone_status(Micropolis, x, y, ZoneStatus)
        +draw(surface, rect)
    }

    class BudgetDialog {
        +Micropolis engine
        +handle_event(event) bool
        +draw(surface)
    }

    class NewCityDialog {
        +Micropolis engine
        +OverlayMapView map_pane
        +handle_event(event) bool
        +draw(surface)
    }

    class TileImages {
        <<flyweight>>
        +get_instance(size)$ TileImages
        +get_tile_image(cell) Surface
        +get_sprite_image(SpriteKind, frame) Surface
    }

    class ColorParser {
        <<utility>>
        +parse_color(color_str)$ RGBA
    }

    class TranslationTool {
        +StringsModel model
        +TranslatedStringsTable table
        +run()
    }

    class StringsModel {
        +get_value_at(row, col) str
        +get_row_count() int
        +get_column_count() int
        +save()
    }

    class TranslatedStringsTable {
        +handle_event(event) bool
        +draw(surface, rect)
    }

    class MakeTiles {
        +generate_from_recipe(recipe_file, output_dir)
    }

    class RearrangeTiles {
        +rearrange(input_file, output_file)$
    }

    class Micropolis_Listener {
        <<ABC>>
    }
    class MapListener {
        <<ABC>>
    }
    class EarthquakeListener {
        <<ABC>>
    }
    class Micropolis
    class MapGenerator
    class TileSpec

    Main ..> MainWindow : inicia

    Micropolis_Listener <|.. MainWindow
    EarthquakeListener <|.. MainWindow
    Micropolis_Listener <|.. DemandIndicator
    Micropolis_Listener <|.. EvaluationPane
    Micropolis_Listener <|.. GraphsPane
    MapListener <|.. MicropolisDrawingArea
    MapListener <|.. OverlayMapView

    MainWindow --> Micropolis
    MainWindow ..> LocalizationManager : i18n
    MainWindow *-- "1" MicropolisDrawingArea
    MainWindow *-- "1" OverlayMapView
    MainWindow *-- "1" DemandIndicator
    MainWindow *-- "1" MessagesPane
    MainWindow *-- "1" NotificationPane
    MainWindow *-- "1" EvaluationPane
    MainWindow *-- "1" GraphsPane
    MainWindow ..> BudgetDialog : abre
    MainWindow ..> NewCityDialog : abre
    MainWindow ..> PygameFileDialog : abre
    MainWindow ..> TranslationTool : lança processo

    MicropolisDrawingArea --> Micropolis
    MicropolisDrawingArea --> TileImages
    MicropolisDrawingArea ..> ColorParser
    OverlayMapView --> Micropolis
    OverlayMapView --> MicropolisDrawingArea : sincroniza viewport
    DemandIndicator --> Micropolis
    EvaluationPane --> Micropolis
    GraphsPane --> Micropolis
    GraphsPane ..> ColorParser
    NotificationPane --> Micropolis
    NotificationPane *-- "1" MicropolisDrawingArea
    NotificationPane ..> ColorParser
    BudgetDialog --> Micropolis
    NewCityDialog --> Micropolis
    NewCityDialog *-- "1" OverlayMapView
    NewCityDialog ..> MapGenerator : gera preview

    TranslationTool *-- "1" StringsModel
    TranslationTool *-- "1" TranslatedStringsTable
    MakeTiles ..> TileSpec : lê tiles.rc
```

---

## Resumo dos Padrões de Projeto Identificados

| Padrão | Onde aparece | Papel |
|---|---|---|
| **Observer** | `Micropolis.Listener`, `MapListener`, `EarthquakeListener` | Desacopla a simulação headless das views Pygame |
| **Template Method + Strategy** | `Sprite` (`move` → `move_impl`) e `TileBehavior` (`process_tile` → `apply`) | Polimorfismo de entidades móveis e regras por tile |
| **Factory Method** | `MicropolisTool.begin_stroke(...)` | Instancia `Bulldozer`, `RoadLikeTool`, `BuildingTool` ou `ToolStroke` |
| **Command / Transaction** | `ToolStroke` + `ToolEffect` + `ToolPreview` | Preview de arraste e commit atômico com validação de custo |
| **Decorator** | `TranslatedToolEffect` envolvendo `ToolEffectIfc` | Translação relativa de coordenadas `(dx, dy)` para ferramentas multi-tile |
| **Flyweight / Cache** | `TileImages.get_instance(size)`, `Tiles`, `_sound_cache` | Reutiliza superfícies Pygame, `TileSpec` e `pygame.mixer.Sound` em memória |

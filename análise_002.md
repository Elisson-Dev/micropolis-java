# Diagrama UML de Classes — MicropolisJ

Mapeamento completo dos **62 arquivos/tipos de topo** do projeto **MicropolisJ** (implementação Java/Swing na raiz) mais **7 tipos internos relevantes** (**69 tipos** no total), organizado em visão macro de pacotes e **4 diagramas UML (`classDiagram`)** por subsistema.

> **Ports em Python neste repositório:** para os diagramas UML correspondentes da variante **Python/Pygame**, consulte `micropolis-py_pygames/análise_002.md`; para as convenções de mapeamento Java → Python da variante **Python/Tkinter**, consulte `micropolis-py-Tkinter/CONVERSION_GUIDE.md`.

---

## Visão Macro — Dependências entre Pacotes

```mermaid
flowchart TD
    Main["micropolisj (1 classe: Main)"]
    GUI["micropolisj.gui (12 classes)"]
    Engine["micropolisj.engine (44 tipos)"]
    Util["micropolisj.util (3 classes)"]
    Build["micropolisj.build_tool (2 classes)"]

    Main --> GUI
    GUI --> Engine
    GUI --> Util
    Util --> Main
    Util --> Engine
    Build --> Engine
```

> **Observação arquitetural:** o núcleo `micropolisj.engine` não possui dependências de saída para `gui`, `util` ou `build_tool`. Há um acoplamento circular leve entre `micropolisj.gui` (`MainWindow` abre `TranslationTool`) e `micropolisj.util` (`TranslationTool` referencia `Main` e `Micropolis`).

---

## Diagrama 1 — Núcleo do Motor, Eventos, Tiles e Objetos de Valor (`micropolisj.engine`)

```mermaid
classDiagram
    class Micropolis {
        -char[][] map
        -boolean[][] powerMap
        +CityBudget budget
        +CityEval evaluation
        +History history
        +List~FinancialHistory~ financialHistory
        +Speed simSpeed
        +int cityTime
        +int gameLevel
        +animate()
        +step()
        +simulate(int mod16)
        +generateBudget() BudgetNumbers
        +queryZoneStatus(int x, int y) ZoneStatus
        +load(File)
        +save(File)
        +addListener(Listener)
        +addMapListener(MapListener)
        +addEarthquakeListener(EarthquakeListener)
    }

    class Micropolis_Listener {
        <<interface>>
        +cityMessage(MicropolisMessage, CityLocation)
        +citySound(Sound, CityLocation)
        +censusChanged()
        +demandChanged()
        +evaluationChanged()
        +fundsChanged()
        +optionsChanged()
    }

    class MapListener {
        <<interface>>
        +mapOverlayDataChanged(MapState)
        +spriteMoved(Sprite)
        +tileChanged(int x, int y)
        +wholeMapChanged()
    }

    class EarthquakeListener {
        <<interface>>
        +earthquakeStarted()
    }

    class Micropolis_History {
        +int cityTime
        +int[] res
        +int[] com
        +int[] ind
        +int[] money
        +int[] crime
        +int[] pollution
    }

    class Micropolis_FinancialHistory {
        +int cityTime
        +int totalFunds
        +int taxIncome
        +int operatingExpenses
    }

    class CityBudget {
        +int totalFunds
        +int taxFund
        +int roadFundEscrow
        +int fireFundEscrow
        +int policeFundEscrow
    }

    class BudgetNumbers {
        +int taxRate
        +int taxIncome
        +int operatingExpenses
        +int previousBalance
        +int newBalance
        +double roadPercent
        +double firePercent
        +double policePercent
    }

    class CityEval {
        +int cityScore
        +int cityClass
        +int cityPop
        +int cityYes
        +int cityNo
        +CityProblem[] problemOrder
        +EnumMap~CityProblem,Integer~ problemVotes
        ~cityEvaluation()
    }

    class Tiles {
        <<utility>>
        +load(String) TileSpec
        +get(int) TileSpec
    }

    class TileSpec {
        +int tileNumber
        +String name
        +TileSpec owner
        +int ownerOffsetX
        +int ownerOffsetY
        +parse(int, String, String, Properties) TileSpec
        +getBuildingInfo() BuildingInfo
        +getBuildingSize() CityDimension
        +getPollutionValue() int
        +getPopulation() int
    }

    class TileSpec_BuildingInfo {
        ~int width
        ~int height
        ~short[] members
    }

    class TileConstants {
        <<constants>>
        +isZoneCenter(int) boolean
        +isConductive(int) boolean
        +isCombustible(int) boolean
        +getZoneSizeFor(int) CityDimension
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
        +int popDensity
        +int landValue
        +int crimeLevel
        +int pollution
        +int growthRate
    }

    class GameLevel {
        <<constants>>
        +MIN_LEVEL
        +MAX_LEVEL
        +isValid(int) boolean
        +getStartingFunds(int) int
    }

    class Speed {
        <<enumeration>>
        PAUSED
        SLOW
        NORMAL
        FAST
        SUPER_FAST
    }

    class MapState {
        <<enumeration>>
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
        <<enumeration>>
        CRIME
        POLLUTION
        HOUSING
        TAXES
        TRAFFIC
        UNEMPLOYMENT
        FIRE
    }

    class Disaster {
        <<enumeration>>
        MONSTER
        FIRE
        FLOOD
        MELTDOWN
        TORNADO
        EARTHQUAKE
    }

    class Sound {
        <<enumeration>>
        +getAudioFile() URL
    }

    class MicropolisMessage {
        <<enumeration>>
        +boolean useNotificationPane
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
    TileSpec *-- "0..1" TileSpec_BuildingInfo
    TileSpec --> "0..1" TileSpec : owner / animNext / onPower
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
        <<abstract>>
        #Micropolis city
        +SpriteKind kind
        +int x
        +int y
        +int frame
        +int width
        +int height
        +move()
        #moveImpl()*
        +isVisible() boolean
        ~explodeSprite()
    }

    class SpriteKind {
        <<enumeration>>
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
        #moveImpl()
    }
    class HelicopterSprite {
        #moveImpl()
    }
    class ShipSprite {
        #moveImpl()
    }
    class TrainSprite {
        #moveImpl()
    }
    class MonsterSprite {
        #moveImpl()
    }
    class TornadoSprite {
        #moveImpl()
    }
    class ExplosionSprite {
        #moveImpl()
    }

    class TileBehavior {
        <<abstract>>
        #Micropolis city
        #int xpos
        #int ypos
        #int tile
        +processTile(int x, int y)
        +apply()*
    }

    class MapScanner {
        ~B behavior
        ~TrafficGen traffic
        +apply()
    }

    class MapScanner_B {
        <<enumeration>>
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
        ~B behavior
        +apply()
    }

    class TerrainBehavior_B {
        <<enumeration>>
        FIRE
        FLOOD
        RADIOACTIVE
        ROAD
        RAIL
        EXPLOSION
    }

    class TrafficGen {
        ~Micropolis city
        ~int mapX
        ~int mapY
        ~ZoneType sourceZone
        ~makeTraffic() int
        ~findPerimeterRoad() boolean
    }

    class MapGenerator {
        ~Micropolis engine
        +generateNewCity()
        +generateSomeCity(long seed)
    }

    Micropolis *-- "0..*" Sprite : sprites
    Micropolis *-- "0..*" TileBehavior : tileBehaviors
    Sprite --> SpriteKind
    Sprite <|-- AirplaneSprite
    Sprite <|-- HelicopterSprite
    Sprite <|-- ShipSprite
    Sprite <|-- TrainSprite
    Sprite <|-- MonsterSprite
    Sprite <|-- TornadoSprite
    Sprite <|-- ExplosionSprite

    HelicopterSprite ..> MonsterSprite : monitora
    HelicopterSprite ..> TornadoSprite : monitora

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

Padrões aplicados: **Factory Method** (`MicropolisTool.beginStroke`), **Command / Transaction** (`ToolStroke` + `ToolEffect`) e **Decorator / Adapter de Coordenadas** (`TranslatedToolEffect`).

```mermaid
classDiagram
    class Micropolis

    class MicropolisTool {
        <<enumeration>>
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
        +getWidth() int
        +getHeight() int
        +getToolCost() int
        +beginStroke(Micropolis, int, int) ToolStroke
        +apply(Micropolis, int, int) ToolResult
    }

    class ToolStroke {
        ~Micropolis city
        ~MicropolisTool tool
        ~int xpos
        ~int ypos
        ~int xdest
        ~int ydest
        +getPreview() ToolPreview
        +apply() ToolResult
        +dragTo(int x, int y)
        +getBounds() CityRect
        #applyArea(ToolEffectIfc)
    }

    class Bulldozer {
        #applyArea(ToolEffectIfc)
        ~apply1(ToolEffectIfc) boolean
    }

    class RoadLikeTool {
        #applyArea(ToolEffectIfc)
        ~apply1(ToolEffectIfc) boolean
    }

    class BuildingTool {
        #applyArea(ToolEffectIfc)
        ~apply1(ToolEffectIfc) boolean
    }

    class ToolEffectIfc {
        <<interface>>
        +getTile(int dx, int dy) int
        +setTile(int dx, int dy, int tileValue)
        +makeSound(int dx, int dy, Sound)
        +spend(int amount)
        +toolResult(ToolResult)
    }

    class ToolEffect {
        ~Micropolis city
        ~ToolPreview preview
        ~apply() ToolResult
    }

    class ToolPreview {
        +int offsetX
        +int offsetY
        +int cost
        +ToolResult toolResult
        +getBounds() CityRect
        +getTile(int dx, int dy) int
    }

    class TranslatedToolEffect {
        ~ToolEffectIfc base
        ~int dx
        ~int dy
    }

    class ToolResult {
        <<enumeration>>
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

## Diagrama 4 — Interface Gráfica (`micropolisj.gui`), Entrypoint, `util` e `build_tool`

```mermaid
classDiagram
    class Main {
        +main(String[] args)$
        ~createAndShowGUI()$
    }

    class MainWindow {
        ~Micropolis engine
        ~MicropolisDrawingArea drawingArea
        ~OverlayMapView mapView
        ~DemandIndicator demandInd
        ~MessagesPane messagesPane
        ~NotificationPane notificationPane
        ~EvaluationPane evaluationPane
        ~GraphsPane graphsPane
        ~MicropolisTool currentTool
        ~ToolStroke toolStroke
        ~Timer simTimer
        ~Timer shakeTimer
        ~ResourceBundle strings$
        ~ResourceBundle cityStrings$
        ~ResourceBundle cityMessageStrings$
        ~ResourceBundle statusStrings$
        ~Map~String,JMenuItem~ languageMenuItems
        +setEngine(Micropolis)
        ~applySavedLanguage()$
        ~applyLanguage(String)$
        -onLanguageClicked(String)
        ~updateTitle()
    }

    class MainWindow_LanguageOption {
        ~String code
        ~String displayName
    }

    class MicropolisDrawingArea {
        ~Micropolis m
        ~TileImages tileImages
        ~ToolCursor toolCursor
        ~ToolPreview toolPreview
        +selectTileSize(int)
        +setEngine(Micropolis)
        +paintComponent(Graphics)
    }

    class OverlayMapView {
        ~Micropolis engine
        ~MapState mapState
        ~List~ConnectedView~ views
        +setEngine(Micropolis)
        +setMapState(MapState)
        +connectView(MicropolisDrawingArea, JScrollPane)
    }

    class DemandIndicator {
        ~Micropolis engine
        +setEngine(Micropolis)
    }

    class EvaluationPane {
        ~Micropolis engine
        +setEngine(Micropolis)
    }

    class GraphsPane {
        ~Micropolis engine
        ~GraphArea graphArea
        +setEngine(Micropolis)
    }

    class MessagesPane {
        +appendCityMessage(MicropolisMessage)
    }

    class NotificationPane {
        +showMessage(Micropolis, MicropolisMessage, int, int)
        +showZoneStatus(Micropolis, int, int, ZoneStatus)
    }

    class BudgetDialog {
        ~Micropolis engine
    }

    class NewCityDialog {
        ~Micropolis engine
        ~OverlayMapView mapPane
    }

    class TileImages {
        <<flyweight>>
        +getInstance(int size)$ TileImages
        +getTileImage(int cell) Image
        +getSpriteImage(SpriteKind, int) Image
    }

    class ColorParser {
        <<utility>>
        +parseColor(String)$ Color
    }

    class TranslationTool {
        +main(String[] args)$
    }

    class StringsModel {
        +getValueAt(int, int) Object
        +getRowCount() int
        +getColumnCount() int
    }

    class TranslatedStringsTable

    class MakeTiles {
        +main(String[] args)$
        ~generateFromRecipe(File, File)$
    }

    class RearrangeTiles {
        +main(String[] args)$
    }

    class Micropolis_Listener {
        <<interface>>
    }
    class MapListener {
        <<interface>>
    }
    class EarthquakeListener {
        <<interface>>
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
    MainWindow *-- "0..*" MainWindow_LanguageOption : SUPPORTED_LANGUAGES
    MainWindow *-- "1" MicropolisDrawingArea
    MainWindow *-- "1" OverlayMapView
    MainWindow *-- "1" DemandIndicator
    MainWindow *-- "1" MessagesPane
    MainWindow *-- "1" NotificationPane
    MainWindow *-- "1" EvaluationPane
    MainWindow *-- "1" GraphsPane
    MainWindow ..> BudgetDialog : abre
    MainWindow ..> NewCityDialog : abre
    MainWindow ..> TranslationTool : abre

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
    NotificationPane ..> ColorParser
    BudgetDialog --> Micropolis
    NewCityDialog --> Micropolis
    NewCityDialog *-- "1" OverlayMapView
    NewCityDialog ..> MapGenerator : gera preview

    TranslationTool *-- "1" StringsModel
    TranslationTool *-- "1" TranslatedStringsTable
    TranslationTool ..> Main : relança
    TranslationTool ..> Micropolis

    MakeTiles ..> TileSpec : lê tiles.rc
```

---

## Resumo dos Padrões de Projeto Identificados

| Padrão | Onde aparece | Papel |
|---|---|---|
| **Observer** | `Micropolis.Listener`, `MapListener`, `EarthquakeListener` | Desacopla a simulação das views Swing |
| **Template Method + Strategy** | `Sprite` (`move` → `moveImpl`) e `TileBehavior` (`processTile` → `apply`) | Polimorfismo de entidades móveis e regras por tile |
| **Factory Method** | `MicropolisTool.beginStroke(...)` | Instancia `Bulldozer`, `RoadLikeTool`, `BuildingTool` ou `ToolStroke` |
| **Command / Transaction** | `ToolStroke` + `ToolEffect` + `ToolPreview` | Preview de arraste e commit atômico com validação de custo |
| **Decorator** | `TranslatedToolEffect` envolvendo `ToolEffectIfc` | Translação relativa de coordenadas `(dx, dy)` para ferramentas multi-tile |
| **Flyweight / Cache** | `TileImages.getInstance(size)` e `Tiles` | Reutiliza spritesheets e `TileSpec` em memória |

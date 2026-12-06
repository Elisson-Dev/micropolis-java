# Diagrama Mermaid Unificado de Classes — MicropolisPy (`micropolis-py_pygames`)

Diagrama `classDiagram` único reunindo todos os **65 módulos funcionais** (mais a classe abstrata interna `Micropolis.Listener` e helpers do Pygame), agrupados por pacote (`namespace`) preservando exatamente a hierarquia original do projeto.

```mermaid
classDiagram
    namespace micropolisj {
        class Main
    }

    namespace micropolisj_engine {
        class Micropolis
        class Micropolis_Listener {
            <<ABC>>
        }
        class MapListener {
            <<ABC>>
        }
        class EarthquakeListener {
            <<ABC>>
        }
        class CityBudget
        class BudgetNumbers
        class CityEval
        class CityLocation
        class CityDimension
        class CityRect
        class ZoneStatus
        class GameLevel
        class TileConstants
        class Tiles
        class TileSpec
        class PropertiesIO
        class MapGenerator
        class TrafficGen
        class Speed {
            <<Enum>>
        }
        class MapState {
            <<Enum>>
        }
        class CityProblem {
            <<Enum>>
        }
        class Disaster {
            <<Enum>>
        }
        class Sound {
            <<Enum>>
        }
        class MicropolisMessage {
            <<Enum>>
        }
        class SpriteKind {
            <<Enum>>
        }
        class Sprite {
            <<ABC>>
        }
        class AirplaneSprite
        class HelicopterSprite
        class ShipSprite
        class TrainSprite
        class MonsterSprite
        class TornadoSprite
        class ExplosionSprite
        class TileBehavior {
            <<ABC>>
        }
        class MapScanner
        class TerrainBehavior
        class MicropolisTool {
            <<Enum>>
        }
        class ToolResult {
            <<Enum>>
        }
        class ToolStroke
        class Bulldozer
        class RoadLikeTool
        class BuildingTool
        class ToolEffectIfc {
            <<ABC>>
        }
        class ToolEffect
        class ToolPreview
        class TranslatedToolEffect
    }

    namespace micropolisj_gui {
        class MainWindow
        class MicropolisDrawingArea
        class OverlayMapView
        class DemandIndicator
        class EvaluationPane
        class GraphsPane
        class MessagesPane
        class NotificationPane
        class BudgetDialog
        class NewCityDialog
        class TileImages
        class ColorParser
        class LocalizationManager
        class PygameFileDialog
    }

    namespace micropolisj_util {
        class TranslationTool
        class StringsModel
        class TranslatedStringsTable
    }

    namespace micropolisj_build_tool {
        class MakeTiles
        class RearrangeTiles
    }

    %% Entrypoint
    Main ..> MainWindow : inicia

    %% Núcleo Engine
    Micropolis *-- CityBudget
    Micropolis *-- CityEval
    Micropolis *-- Sprite
    Micropolis *-- TileBehavior
    Micropolis o-- Micropolis_Listener
    Micropolis o-- MapListener
    Micropolis o-- EarthquakeListener
    Micropolis --> Speed
    Micropolis ..> BudgetNumbers
    Micropolis ..> ZoneStatus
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
    Tiles o-- TileSpec
    Tiles ..> PropertiesIO
    TileSpec --> TileSpec : owner / anim_next
    TileSpec ..> CityDimension
    TileConstants ..> Tiles
    MapGenerator --> Micropolis
    TrafficGen --> Micropolis

    %% Sprites
    Sprite --> SpriteKind
    Sprite <|-- AirplaneSprite
    Sprite <|-- HelicopterSprite
    Sprite <|-- ShipSprite
    Sprite <|-- TrainSprite
    Sprite <|-- MonsterSprite
    Sprite <|-- TornadoSprite
    Sprite <|-- ExplosionSprite

    %% Tile Behaviors
    TileBehavior <|-- MapScanner
    TileBehavior <|-- TerrainBehavior
    MapScanner *-- TrafficGen
    TerrainBehavior ..> Sprite

    %% Ferramentas
    MicropolisTool ..> ToolStroke
    MicropolisTool ..> Bulldozer
    MicropolisTool ..> RoadLikeTool
    MicropolisTool ..> BuildingTool
    MicropolisTool ..> ToolResult
    ToolStroke <|-- Bulldozer
    ToolStroke <|-- RoadLikeTool
    ToolStroke <|-- BuildingTool
    ToolStroke --> Micropolis
    ToolStroke --> MicropolisTool
    ToolStroke ..> CityRect
    ToolStroke ..> ToolEffect
    ToolStroke ..> TranslatedToolEffect
    ToolStroke ..> ToolPreview
    ToolEffectIfc <|.. ToolEffect
    ToolEffectIfc <|.. ToolPreview
    ToolEffectIfc <|.. TranslatedToolEffect
    ToolEffect *-- ToolPreview
    ToolEffect --> Micropolis
    TranslatedToolEffect o-- ToolEffectIfc

    %% GUI Pygame & Listeners
    Micropolis_Listener <|.. MainWindow
    EarthquakeListener <|.. MainWindow
    Micropolis_Listener <|.. DemandIndicator
    Micropolis_Listener <|.. EvaluationPane
    Micropolis_Listener <|.. GraphsPane
    MapListener <|.. MicropolisDrawingArea
    MapListener <|.. OverlayMapView

    MainWindow --> Micropolis
    MainWindow *-- MicropolisDrawingArea
    MainWindow *-- OverlayMapView
    MainWindow *-- DemandIndicator
    MainWindow *-- MessagesPane
    MainWindow *-- NotificationPane
    MainWindow *-- EvaluationPane
    MainWindow *-- GraphsPane
    MainWindow ..> BudgetDialog
    MainWindow ..> NewCityDialog
    MainWindow ..> PygameFileDialog
    MainWindow ..> LocalizationManager
    MainWindow ..> TranslationTool
    MainWindow --> MicropolisTool
    MainWindow --> ToolStroke

    MicropolisDrawingArea --> Micropolis
    MicropolisDrawingArea --> TileImages
    MicropolisDrawingArea --> ToolPreview
    MicropolisDrawingArea ..> ColorParser
    OverlayMapView --> Micropolis
    OverlayMapView --> MicropolisDrawingArea
    OverlayMapView --> MapState
    DemandIndicator --> Micropolis
    EvaluationPane --> Micropolis
    GraphsPane --> Micropolis
    GraphsPane ..> ColorParser
    NotificationPane --> Micropolis
    NotificationPane *-- MicropolisDrawingArea
    NotificationPane ..> ColorParser
    BudgetDialog --> Micropolis
    NewCityDialog --> Micropolis
    NewCityDialog *-- OverlayMapView
    NewCityDialog ..> MapGenerator
    TileImages ..> SpriteKind
    TileImages ..> MakeTiles
    LocalizationManager ..> PropertiesIO

    %% Util & Build Tool
    TranslationTool *-- StringsModel
    TranslationTool *-- TranslatedStringsTable
    StringsModel ..> PropertiesIO
    MakeTiles ..> TileSpec
    MakeTiles ..> PropertiesIO
```

# Diagrama Mermaid Unificado de Classes — MicropolisJ

Diagrama `classDiagram` único com todos os **62 arquivos/tipos de topo** da implementação Java/Swing na raiz mais a interface interna `Micropolis.Listener` (**63 tipos** ao todo), agrupados por pacote (`namespace`).

> **Port Python/Pygame:** o diagrama unificado correspondente para os módulos Python/Pygame encontra-se em `micropolis-py_pygames/análise_003.md`.

```mermaid
classDiagram
    namespace micropolisj {
        class Main
    }

    namespace micropolisj_engine {
        class Micropolis
        class Micropolis_Listener {
            <<interface>>
        }
        class MapListener {
            <<interface>>
        }
        class EarthquakeListener {
            <<interface>>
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
        class MapGenerator
        class TrafficGen
        class Speed {
            <<enumeration>>
        }
        class MapState {
            <<enumeration>>
        }
        class CityProblem {
            <<enumeration>>
        }
        class Disaster {
            <<enumeration>>
        }
        class Sound {
            <<enumeration>>
        }
        class MicropolisMessage {
            <<enumeration>>
        }
        class SpriteKind {
            <<enumeration>>
        }
        class Sprite {
            <<abstract>>
        }
        class AirplaneSprite
        class HelicopterSprite
        class ShipSprite
        class TrainSprite
        class MonsterSprite
        class TornadoSprite
        class ExplosionSprite
        class TileBehavior {
            <<abstract>>
        }
        class MapScanner
        class TerrainBehavior
        class MicropolisTool {
            <<enumeration>>
        }
        class ToolResult {
            <<enumeration>>
        }
        class ToolStroke
        class Bulldozer
        class RoadLikeTool
        class BuildingTool
        class ToolEffectIfc {
            <<interface>>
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
    TileSpec --> TileSpec : owner / animNext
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
    HelicopterSprite ..> MonsterSprite
    HelicopterSprite ..> TornadoSprite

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

    %% GUI & Listeners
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
    NotificationPane ..> ColorParser
    BudgetDialog --> Micropolis
    NewCityDialog --> Micropolis
    NewCityDialog *-- OverlayMapView
    NewCityDialog ..> MapGenerator
    TileImages ..> SpriteKind

    %% Util & Build Tool
    TranslationTool *-- StringsModel
    TranslationTool *-- TranslatedStringsTable
    TranslationTool ..> Main
    TranslationTool ..> Micropolis
    MakeTiles ..> TileSpec
```

# MicropolisPy

Conversão do **MicropolisJ** (Java/Swing) para **Python 3**, preservando a
hierarquia de pastas e a organização em pacotes do projeto original.

```
micropolis-py/
├── src/micropolisj/
│   ├── main.py                  # Main.java
│   ├── engine/                  # motor da simulação (headless)
│   ├── gui/                     # interface Tkinter (equivalente ao Swing)
│   ├── util/                    # ferramenta de tradução
│   ├── build_tool/              # geração de tiles.png / tiles.idx
│   └── resources.py             # resolução de assets
├── graphics/                    # tiles.rc e sprites originais + spritesheets gerados
├── resources/                   # ícones, gráficos e sons
├── strings/                     # internacionalização (en, pt-BR, de, fr, sv)
├── tests/                       # testes de estrutura, fumaça e equivalência Java
├── run.py                       # atalho para executar sem instalar
└── pyproject.toml
```

## Requisitos

- Python 3.10 ou superior
- Tkinter (normalmente incluído na instalação do Python)
- Pillow (opcional, recomendado para a GUI e obrigatório para `MakeTiles`):
  `pip install Pillow`

O motor (`src/micropolisj/engine`) não depende de Tkinter nem de Pillow e pode
rodar em ambientes headless.

## Executar

Sem instalar:

```bash
python3 run.py
# ou
PYTHONPATH=src python3 -m micropolisj
```

Ou instalando em modo editável:

```bash
python3 -m pip install -e .
micropolis-py
```

## Testes

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

A suíte inclui testes de equivalência com o MicropolisJ original:

- sequência do `JavaRandom` (LCG de 48 bits) idêntica à de `java.util.Random`;
- hashes de mapas gerados por `MapGenerator` idênticos aos do Java para várias
  sementes;
- simulação de 500 ticks com mapa, população e finanças idênticos aos do Java;
- gravação/leitura `.cty` com 27.120 bytes;
- interoperabilidade de arquivos `.cty`: uma cidade salva pelo Python é lida
  pelo MicropolisJ original com o mesmo mapa/finanças, e vice-versa.

A GUI Tkinter também foi exercitada com o motor real: janela principal, novo
jogo, minimapa, todos os overlays, zooms 8/16/32, orçamento, avaliação,
gráficos, troca de idioma e desastres.

## Conversão

- `Main.java` → `src/micropolisj/main.py`
- `micropolisj.engine` (44 arquivos) → `src/micropolisj/engine/*.py`
- `micropolisj.gui` (12 arquivos) → `src/micropolisj/gui/*.py`
- `micropolisj.util` (3 arquivos) → `src/micropolisj/util/*.py`
- `micropolisj.build_tool` (2 arquivos) → `src/micropolisj/build_tool/*.py`

As convenções usadas na conversão estão em `CONVERSION_GUIDE.md`.
A GUI Java/Swing foi substituída por Tkinter; o motor mantém os nomes de
classes, campos, métodos e enums do Java para facilitar a comparação.

### Spritesheets

Os spritesheets já estão gerados em `graphics/8x8`, `graphics/16x16`,
`graphics/32x32` e `graphics/sm`. Para regenerá-los:

```bash
PYTHONPATH=src python3 -m micropolisj.build_tool.make_tiles --tile-size 16 graphics/tiles.rc graphics/16x16
PYTHONPATH=src python3 -m micropolisj.build_tool.make_tiles --tile-size 8  graphics/tiles.rc graphics/8x8
PYTHONPATH=src python3 -m micropolisj.build_tool.make_tiles --tile-size 32 graphics/tiles.rc graphics/32x32
PYTHONPATH=src python3 -m micropolisj.build_tool.make_tiles --tile-size 3  graphics/tiles.rc graphics/sm
```

## Licença

GPLv3 com os termos adicionais do MicropolisJ. Consulte `COPYING` e o
`README.orig.md` do projeto Java original.

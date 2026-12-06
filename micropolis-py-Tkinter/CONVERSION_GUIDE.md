# Guia de conversão Java → Python

Este diretório contém a conversão do MicropolisJ (Java) para Python 3.
A hierarquia de pastas do projeto Java é preservada:

```
src/micropolisj/engine/*.java   →  src/micropolisj/engine/*.py
src/micropolisj/gui/*.java      →  src/micropolisj/gui/*.py
src/micropolisj/util/*.java     →  src/micropolisj/util/*.py
src/micropolisj/build_tool/*.java → src/micropolisj/build_tool/*.py
src/micropolisj/Main.java       →  src/micropolisj/main.py
```

## Convenções obrigatórias

1. **Python 3.10+**, somente biblioteca padrão no motor. A GUI usa `tkinter`
   (stdlib) e, opcionalmente, `Pillow` para compor sprites.
2. **Preserve nomes Java** de classes, campos, métodos, constantes e enums
   (`camelCase`, `UPPER_CASE`). Isso permite comparar lado a lado com o código
   original. Apenas os **nomes dos arquivos/módulos** ficam em `snake_case`.
3. Um arquivo Python por classe/arquivo Java. Exemplos:
   - `CityLocation.java` → `city_location.py` (classe `CityLocation`)
   - `MicropolisTool.java` → `micropolis_tool.py` (enum `MicropolisTool`)
   - `MainWindow.java` → `main_window.py` (classe `MainWindow`)
4. Imports absolutos a partir do pacote:
   ```python
   from micropolisj.engine.city_location import CityLocation
   ```
   Use `TYPE_CHECKING` para dependências circulares (ex.: ferramentas que só
   precisam de `Micropolis` para anotação de tipo).
5. `char` do Java representa um tile de 16 bits → use `int` em Python.
   Ao gravar em `map`, mascare com `& 0xFFFF` quando necessário.
6. Arrays Java `T[][]` → listas de listas, mantendo a ordem de índice
   `arr[y][x]`. Matrizes de tamanho fixo devem ser criadas com
   `[[0] * largura for _ in range(altura)]` (nunca `[[0] * w] * h`).
7. `null` → `None`; `equals` → `__eq__`; `hashCode` → `__hash__`;
   `toString` → `__str__`/`__repr__`.
8. `java.util.Random` → `JavaRandom` de `micropolisj.engine.rng`
   (mesmos métodos `nextInt`, `nextLong`, `nextBoolean`, `nextDouble`).
9. **Divisão inteira:** Java trunca em direção a zero; Python `//` arredonda
   para baixo. Para valores que podem ser negativos use `int(a / b)`.
   O mesmo cuidado vale para `%`.
10. Coleções Java → `list`, `dict`, `set`. `EnumMap` → `dict`.
11. Interfaces/listeners → classes ABC (`map_listener.py`,
    `earthquake_listener.py`) ou classes base com métodos vazios.
12. Exceções: `IOException` → `OSError`; `RuntimeException` → `RuntimeError`;
    `IllegalArgumentException` → `ValueError`.
13. Não copie o Javadoc inteiro; traduza a documentação essencial para
    docstrings curtas em português.
14. Não altere arquivos de outros lotes. Se precisar de uma alteração num
    arquivo compartilhado, registre no relatório final.

## Recursos

- `graphics/tiles.rc`: receita dos tiles.
- `resources/*.png`: ícones e imagens da GUI.
- `resources/sounds/*.wav`: áudio.
- `strings/*.properties`: internacionalização.
- `micropolisj.resources` centraliza a resolução de caminhos.

## GUI

A GUI Java/Swing foi convertida para `tkinter`:
- `MainWindow` → `tk.Tk` com menus, barra de ferramentas e timers.
- `MicropolisDrawingArea` → `tk.Canvas`.
- Diálogos → `tk.Toplevel`.
- Reprodução de áudio pode ser simplificada (ou silenciosa) caso o ambiente
  não tenha mixer; o importante é não quebrar a simulação.

## Validação

Cada lote deve rodar:

```bash
cd micropolis-py
PYTHONPATH=src python3 -m compileall -q src/micropolisj/<pacote>
```

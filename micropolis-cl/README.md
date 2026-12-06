# MicropolisCL

Porte derivado em **Common Lisp (SBCL + ASDF + SDL2)** do **MicropolisJ 1.7** (simulador urbano Micropolis em Java).

## Arquitetura

- **Zero dependências externas de Common Lisp** (não requer Quicklisp):
  - `micropolis-cl/engine`: 100% ANSI Common Lisp puro (*headless*), com paridade **byte-a-byte (27.120 bytes `.cty`)** validada contra `micropolisj.jar` via LCG 48-bit compatível com `java.util.Random`.
  - `micropolis-cl/assets`: bindings diretos `sb-alien` para `libSDL2`, `libSDL2_image`, `libSDL2_ttf` e `libSDL2_mixer`, compilador de spritesheets `make-tiles.lisp` (`3x3`, `8x8`, `16x16`, `32x32`) e carregador i18n para os 5 idiomas de `strings/` (`en`, `pt-BR`, `de`, `fr`, `sv`).
  - `micropolis-cl/gui`: interface desktop interativa em SDL2 (mapa com zoom 8/16/32, pan, piscamento de energia, terremoto senoidal, sprites, preview transacional e cursor colorido, minimapa 3×3 com todas as 14 camadas/overlays, indicador RCI, gráficos 10/120 anos, avaliação, notificações/query, orçamento, novo mapa, salvar/carregar `.cty` e áudio WAV em pool).
  - `micropolis-cl/util`: ferramenta interativa `TranslationTool` em SDL2 (acessível pelo menu *Ajuda → Ferramenta de tradução* ou `--translate`).

## Pré-requisitos (Linux Mint / Ubuntu / Debian)

```bash
sudo apt-get update && sudo apt-get install -y \
  sbcl libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev libsdl2-mixer-dev
```

## Como Executar

```bash
# Iniciar o jogo (interface SDL2)
./micropolis-cl/run.sh

# Abrir a ferramenta de tradução (TranslationTool)
./micropolis-cl/run.sh --translate

# Recompilar manualmente os spritesheets de tiles (sm, 8x8, 16x16, 32x32)
./micropolis-cl/run.sh --build-tiles

# Executar todos os testes unitários + smoke test offscreen de GUI/TranslationTool
./micropolis-cl/run.sh --test

# Verificar paridade byte-a-byte (Golden Master) contra micropolisj.jar
python3 micropolis-cl/tests/golden-oracle/verify-parity.py
```

## Licença e Créditos (GNU GPLv3 + Seção 7)

MicropolisCL é uma versão modificada/derivada de MicropolisJ.
- Copyright (C) 2013 Jason Long (MicropolisJ)
- Portions Copyright (C) 1989-2007 Electronic Arts Inc.

Distribuído sob a **GNU General Public License v3** (veja [COPYING](COPYING)) com os mesmos termos adicionais da Seção 7 do MicropolisJ: nenhum direito sobre a marca *SimCity* ou qualquer marca da Electronic Arts Inc. é concedido.

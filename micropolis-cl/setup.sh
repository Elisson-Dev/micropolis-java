#!/usr/bin/env bash
set -euo pipefail

# Verifica dependências nativas (SBCL + SDL2) e pré-compila os spritesheets de tiles do MicropolisCL.
# Zero dependências externas de Common Lisp (não requer Quicklisp).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v sbcl >/dev/null 2>&1; then
    echo "ERRO: 'sbcl' não encontrado no PATH."
    echo "Instale as dependências do sistema primeiro:"
    echo "  sudo apt-get update && sudo apt-get install -y sbcl libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev libsdl2-mixer-dev"
    exit 1
fi

MISSING=0
for lib in libSDL2-2.0.so.0 libSDL2_image-2.0.so.0 libSDL2_ttf-2.0.so.0 libSDL2_mixer-2.0.so.0; do
    if ! ldconfig -p 2>/dev/null | grep -q "$lib"; then
        echo "ERRO: biblioteca nativa ausente: $lib"
        MISSING=1
    fi
done

if [[ "$MISSING" -ne 0 ]]; then
    echo "Instale as bibliotecas SDL2 primeiro:"
    echo "  sudo apt-get update && sudo apt-get install -y libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev libsdl2-mixer-dev"
    exit 1
fi

echo "==> Compilando spritesheets de tiles (sm, 8x8, 16x16, 32x32)..."
"$SCRIPT_DIR/run.sh" --build-tiles
echo "==> MicropolisCL pronto! Execute: $SCRIPT_DIR/run.sh"

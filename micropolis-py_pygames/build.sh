#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

BUILD_DIR="$SCRIPT_DIR/build"
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_BIN="$VENV_DIR/bin/python"

if [[ "${1:-}" == "clean" ]]; then
    echo "Limpando artefatos de build..."
    rm -rf "$BUILD_DIR"
    echo "Limpeza concluída."
    exit 0
fi

if [[ "${1:-}" == "distclean" ]]; then
    echo "Limpando artefatos de build e ambiente virtual (.venv)..."
    rm -rf "$BUILD_DIR" "$VENV_DIR"
    echo "Limpeza completa concluída."
    exit 0
fi

# Cria automaticamente o .venv e instala dependências de requirements.txt se necessário
if [[ ! -x "$PYTHON_BIN" ]]; then
    echo "==> Criando ambiente virtual em $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
fi

if ! "$PYTHON_BIN" -c "import pygame, PIL" >/dev/null 2>&1; then
    echo "==> Instalando dependências de requirements.txt no ambiente virtual..."
    "$VENV_DIR/bin/pip" install --upgrade pip
    "$VENV_DIR/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"
fi

export PYTHONPATH="$SCRIPT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

echo "==> Preparando diretório de build..."
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"

echo "==> Gerando spritesheets de tiles (16x16, 8x8, 32x32, 3x3)..."
"$PYTHON_BIN" -m micropolisj.build_tool.make_tiles graphics/tiles.rc "$BUILD_DIR/16x16" --tile-size 16
"$PYTHON_BIN" -m micropolisj.build_tool.make_tiles graphics/tiles.rc "$BUILD_DIR/8x8" --tile-size 8
"$PYTHON_BIN" -m micropolisj.build_tool.make_tiles graphics/tiles.rc "$BUILD_DIR/32x32" --tile-size 32
"$PYTHON_BIN" -m micropolisj.build_tool.make_tiles graphics/tiles.rc "$BUILD_DIR/sm" --tile-size 3

cp graphics/tiles.rc "$BUILD_DIR/tiles.rc"

echo "==> Spritesheets gerados com sucesso em $BUILD_DIR!"

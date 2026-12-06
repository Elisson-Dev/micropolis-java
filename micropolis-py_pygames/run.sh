#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_BIN="$VENV_DIR/bin/python"

# Cria automaticamente o .venv e baixa pacotes de requirements.txt se ausentes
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

if [[ ! -f "$SCRIPT_DIR/build/16x16/tiles.png" ]]; then
    "$SCRIPT_DIR/build.sh"
fi

exec "$PYTHON_BIN" -m micropolisj "$@"

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

BUILD_DIR="$SCRIPT_DIR/build"
JAR_FILE="$SCRIPT_DIR/micropolisj.jar"
VERSION="1.7"

if [[ "${1:-}" == "clean" ]]; then
    echo "Limpando artefatos de build..."
    rm -rf "$BUILD_DIR" "$JAR_FILE"
    echo "Limpeza concluída."
    exit 0
fi

echo "==> Preparando diretório de build..."
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/micropolisj"

echo "==> Copiando recursos e arquivos de idioma..."
cp -r resources/. "$BUILD_DIR/"
find "$BUILD_DIR" \( -name '*.xcf' -o -name 'Thumbs.db' \) -delete

cp strings/*.properties "$BUILD_DIR/micropolisj/"
for f in strings/*.utf8; do
    base="$(basename "$f" .utf8)"
    cp "$f" "$BUILD_DIR/micropolisj/${base}.properties"
done

echo "==> Compilando fontes Java com javac..."
SOURCES_FILE="$(mktemp)"
trap 'rm -f "$SOURCES_FILE"' EXIT
find src -name '*.java' | sort > "$SOURCES_FILE"
javac -encoding UTF-8 -g -d "$BUILD_DIR" "@$SOURCES_FILE"

echo "==> Gerando spritesheets de tiles..."
(
    cd graphics
    java -Djava.awt.headless=true -cp "$BUILD_DIR" micropolisj.build_tool.MakeTiles tiles.rc "$BUILD_DIR/16x16"
    java -Djava.awt.headless=true -Dtile_size=8  -cp "$BUILD_DIR" micropolisj.build_tool.MakeTiles tiles.rc "$BUILD_DIR/8x8"
    java -Djava.awt.headless=true -Dtile_size=32 -cp "$BUILD_DIR" micropolisj.build_tool.MakeTiles tiles.rc "$BUILD_DIR/32x32"
    java -Djava.awt.headless=true -Dtile_size=3  -cp "$BUILD_DIR" micropolisj.build_tool.MakeTiles tiles.rc "$BUILD_DIR/sm"
)
cp graphics/tiles.rc "$BUILD_DIR/"

echo "==> Empacotando $JAR_FILE..."
rm -rf "$BUILD_DIR/micropolisj/build_tool"

MANIFEST_FILE="$(mktemp)"
trap 'rm -f "$SOURCES_FILE" "$MANIFEST_FILE"' EXIT
cat > "$MANIFEST_FILE" <<EOF
Manifest-Version: 1.0
Main-Class: micropolisj.Main
Implementation-Version: $VERSION
EOF

jar cfm "$JAR_FILE" "$MANIFEST_FILE" -C "$BUILD_DIR" .

echo "==> Compilação concluída com sucesso!"
echo "Execute com: java -jar micropolisj.jar"

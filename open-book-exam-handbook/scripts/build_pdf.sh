#!/bin/bash
# Build an A4 printable handbook PDF from Markdown.
# usage: build_pdf.sh <input.md> <output.pdf> "<running title>"
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "usage: $0 <input.md> <output.pdf> <running-title>" >&2
  exit 2
fi

IN="$1"
OUT="$2"
TITLE="$3"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

if [ ! -f "$IN" ]; then
  echo "input not found: $IN" >&2
  exit 1
fi

IN_DIR="$(cd "$(dirname "$IN")" && pwd)"
IN_ABS="$IN_DIR/$(basename "$IN")"
OUT_DIR="$(dirname "$OUT")"
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
OUT_ABS="$OUT_DIR/$(basename "$OUT")"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

TITLE_ESC="${TITLE//\\/\\\\}"
TITLE_ESC="${TITLE_ESC//&/\\&}"
TITLE_ESC="${TITLE_ESC//_/\\_}"
TITLE_ESC="${TITLE_ESC//%/\\%}"
TITLE_ESC="${TITLE_ESC//#/\\#}"
sed "s|__HANDBOOK_TITLE__|$TITLE_ESC|g" "$ROOT/assets/header.tex" > "$TMP_DIR/header.tex"

# Run from the Markdown directory so relative image paths (ppt_figs/...) resolve.
cd "$IN_DIR"
pandoc "$IN_ABS" -o "$OUT_ABS" \
  --pdf-engine=xelatex --toc --toc-depth=2 \
  --lua-filter="$ROOT/assets/marks.lua" \
  -H "$TMP_DIR/header.tex" \
  -V lang=zh-CN -V colorlinks=false \
  --syntax-highlighting=none \
  -f markdown+pipe_tables+raw_tex+tex_math_dollars+footnotes+smart

echo "built: $OUT_ABS"

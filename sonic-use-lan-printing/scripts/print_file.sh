#!/usr/bin/env bash
set -euo pipefail

PRINTER="${PRINTER:-Brother_T725DW}"
TITLE="${TITLE:-OpenClaw print}"
COPIES="${COPIES:-1}"

usage() {
  cat <<'EOF'
Usage:
  PRINTER=Brother_T725DW COPIES=1 TITLE='My job' ./print_file.sh <file>

Notes:
- Requires CUPS (lp/lpstat) installed.
- This script does NOT handle credentials.
EOF
}

if [[ ${1:-} == "-h" || ${1:-} == "--help" || $# -lt 1 ]]; then
  usage
  exit 0
fi

FILE="$1"
if [[ ! -f "$FILE" ]]; then
  echo "File not found: $FILE" >&2
  exit 2
fi

echo "[print] printer=$PRINTER copies=$COPIES title=$TITLE file=$FILE"

FILE_TO_PRINT="$FILE"
[[ $COPIES =~ ^[1-9][0-9]*$ && $# == 1 ]] || exit 2
[[ $FILE != -* ]] || FILE="./$FILE"
[[ ${EXAM_MODE:-auto} =~ ^(auto|off)$ && ${PRINT_ALL:-0} =~ ^[01]$ ]] || exit 2
if [[ ${EXAM_MODE:-auto} == auto && ${PRINT_ALL:-0} == 0 && ${FILE,,} == *.pdf ]]; then
  OUT_PREP="$(mktemp --suffix=.pdf)"
  trap 'rm -f -- "$OUT_PREP"' EXIT
  bash "$(dirname "$0")/prepare_pdf_for_print.sh" "$FILE" "$OUT_PREP"
  [[ -s "$OUT_PREP" ]] || exit 3
  FILE_TO_PRINT="$OUT_PREP"
fi
lp -d "$PRINTER" -n "$COPIES" -t "$TITLE" "$FILE_TO_PRINT"
lpstat -o "$PRINTER" || echo "已提交，队列查询失败，勿重复提交" >&2

#!/usr/bin/env bash
# 퍼플렉시티·KL 측정용 WikiText-2 테스트 세트를 data/ppl/ 에 받는다 (2026-12-07 사용자 승인).
# 출처: llama.cpp scripts/get-wikitext-2.sh 와 같은 공개 파일.
# 이미 data/ppl/wikitext-2-raw/wiki.test.raw 가 있으면 받지 않는다.
# 받은 뒤 크기·줄 수·sha256 을 results/ppl/wikitext2_test.sha256.txt 에 적는다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
URL="https://huggingface.co/datasets/ggml-org/ci/resolve/main/wikitext-2-raw-v1.zip"
DEST="$ROOT/data/ppl"
FILE="$DEST/wikitext-2-raw/wiki.test.raw"
OUT="$ROOT/results/ppl/wikitext2_test.sha256.txt"

mkdir -p "$DEST" "$ROOT/results/ppl"
if [ -f "$FILE" ]; then
  echo "이미 있음: $FILE (다운로드 건너뜀)"
else
  ZIP="$DEST/wikitext-2-raw-v1.zip"
  curl -fL --retry 3 -A "curl" -o "$ZIP" "$URL"
  sha256sum "$ZIP"
  if command -v unzip >/dev/null; then
    unzip -o -q "$ZIP" -d "$DEST"
  else
    python3 -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$ZIP" "$DEST"
  fi
  rm -f -- "$ZIP"
fi
[ -f "$FILE" ] || { echo "실패: $FILE 없음" >&2; exit 1; }

{
  echo "file=data/ppl/wikitext-2-raw/wiki.test.raw"
  echo "source=$URL"
  echo "recorded_at=$(date -u '+%FT%TZ')"
  echo "bytes=$(stat -c %s "$FILE")"
  echo "lines=$(wc -l < "$FILE")"
  echo "sha256=$(sha256sum "$FILE" | cut -d' ' -f1)"
} > "$OUT"
cat "$OUT"

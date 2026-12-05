#!/usr/bin/env bash
# Unsloth 양자화본 하나(본체 + N-gram 테이블)를 models/ 로 받는다.
# 사용: scripts/10_download_gguf.sh UD-Q4_K_XL
# 받은 뒤 sha256 을 results/model_hashes.tsv 에 기록한다 (저장소가 공개한 값과 비교는 scripts/11_verify_hashes.py).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
QUANT="${1:?usage: 10_download_gguf.sh <양자화본 폴더 이름, 예: UD-Q4_K_XL>}"
REPO="${REPO:-unsloth/Qwen4-35B-A3B-GGUF}"
DEST="$ROOT/models/${REPO##*/}"
HF_BIN="${HF_BIN:-$HOME/.venvs/hf/bin/hf}"

mkdir -p "$DEST" "$ROOT/logs"
echo "[$(date '+%F %T')] 받기 시작: $REPO $QUANT -> $DEST"
"$HF_BIN" download "$REPO" --include "$QUANT/*" --local-dir "$DEST"
echo "[$(date '+%F %T')] 받기 끝"
ls -l "$DEST/$QUANT"

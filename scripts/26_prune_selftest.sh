#!/usr/bin/env bash
# 25_prune_gguf.py 자기 검증: 공개 선택 목록(anik-jha REAP50)으로 UD-Q4_K_XL 을 잘라 공개본과 바이트 비교한다.
# 산출물은 models/pruned/_selftest/ (확인 뒤 지워도 된다). 로그는 logs/prune_selftest_<시각>.log
set -euo pipefail
ROOT=/home/data/qwen4-compression
cd "$ROOT"
TS=$(date +%Y%m%d_%H%M%S)
LOG="$ROOT/logs/prune_selftest_${TS}.log"
SRC=models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
SEL=research/sources/anik-jha_REAP128/selections/qwen4-reap50.json
PUB=models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf
OUT=models/pruned/_selftest/selftest_REAP50_UD-Q4_K_XL.gguf
{
  echo "# $(date '+%F %T') prune selftest"
  .venv/bin/python -I scripts/25_prune_gguf.py --src "$SRC" --sel "$SEL" --out "$OUT" --drop-mtp \
      --kept-json models/pruned/_selftest/kept_experts.json --compare "$PUB"
  echo "## 파일 전체 sha256"
  sha256sum "$OUT"
  grep "Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf" results/model_hashes.tsv || true
  cmp "$OUT" "$PUB" && echo "cmp: 파일 전체 바이트 일치" || echo "cmp: 다름"
  echo "# 끝 $(date '+%F %T')"
} 2>&1 | tee "$LOG"

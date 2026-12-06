#!/usr/bin/env bash
# 2단계(양자화만) 측정용 공개 양자화본 5개를 높은 비트부터 차례로 받고,
# 다 받은 뒤 해시를 계산해 공개값과 대조한다 (results/model_hashes.tsv 에 기록).
# 승인된 범위: unsloth/Qwen4-35B-A3B-GGUF 의 Q8_0, UD-Q6_K_XL, UD-Q5_K_XL, UD-Q3_K_XL, UD-Q2_K_XL (2026-12-06).
#
# 사용 (tmux 안에서):
#   tmux new-session -d -s q4dl_stage2 "scripts/12_download_stage2.sh"
# 로그: logs/download_stage2.log (전체), logs/download_<양자화본>.log (개별)
#
# 해시 계산은 CPU·디스크를 쓰므로 측정(q4m_ tmux 세션 또는 llama-server)이 돌고 있으면 끝날 때까지 기다린다.
# 받기가 실패하면 그 자리에서 멈춘다(재시도하지 않음). 해시 불일치는 나머지도 계산한 뒤 실패로 끝낸다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
QUANTS=(Q8_0 UD-Q6_K_XL UD-Q5_K_XL UD-Q3_K_XL UD-Q2_K_XL)
LOG="$ROOT/logs/download_stage2.log"
mkdir -p "$ROOT/logs"
exec > >(tee -a "$LOG") 2>&1

ts() { date '+%F %T'; }
echo "[$(ts)] 2단계 받기 시작: ${QUANTS[*]}"
df -h "$ROOT" | tail -1

for q in "${QUANTS[@]}"; do
  echo "[$(ts)] === $q 받기 ==="
  if ! scripts/10_download_gguf.sh "$q" 2>&1 | tee -a "$ROOT/logs/download_$q.log"; then
    echo "[$(ts)] STAGE2_FAIL: $q 받기 실패. 멈춘다."
    exit 1
  fi
  echo "[$(ts)] DOWNLOADED: $q"
done
echo "[$(ts)] ALL_DOWNLOADED"

measuring() {
  tmux ls 2>/dev/null | grep -q '^q4m_' && return 0
  pgrep -x llama-server >/dev/null && return 0
  return 1
}

fail=0
for q in "${QUANTS[@]}"; do
  while measuring; do
    echo "[$(ts)] 측정 중이라 해시 계산을 미룬다 (5분 뒤 다시 확인)"
    sleep 300
  done
  echo "[$(ts)] === $q 해시 계산 ==="
  if .venv/bin/python scripts/11_verify_hashes.py "models/Qwen4-35B-A3B-GGUF/$q"; then
    echo "[$(ts)] HASH_OK: $q"
  else
    echo "[$(ts)] HASH_MISMATCH: $q"
    fail=1
  fi
done

if [ "$fail" = 0 ]; then
  echo "[$(ts)] STAGE2_DONE: 5개 모두 받고 해시가 공개값과 일치"
else
  echo "[$(ts)] STAGE2_FAIL: 해시 불일치가 있다 (위 HASH_MISMATCH 줄)"
  exit 1
fi

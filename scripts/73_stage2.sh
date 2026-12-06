#!/usr/bin/env bash
# 2단계(양자화만 적용): 다운로드와 해시 확인이 끝나기를 기다렸다가, 정해 둔 순서대로 6개 구성을 측정한다.
# 접속이 끊겨도 돌도록 tmux 안에서 실행한다. 세션 이름은 q4m_ 으로 시작하지 않게 한다
# (12_download_stage2.sh 가 q4m_ 세션이 있으면 해시 계산을 미루므로 서로 기다리게 된다).
#
#   tmux new -d -s q4s2_chain 'scripts/73_stage2.sh 2>&1 | tee -a logs/stage2_pipeline.log'
#
# 순서는 EVAL_CRITERIA.md 7장 계열 A (높은 비트부터). 고정 설정과 측정 방법은 71_measure.sh 그대로다.
# 합격 여부와 관계없이 6개를 모두 잰다 (업무지시서 2단계: 90% 아래로 내려간 뒤에도 한 단계 더 측정.
# 어느 구성까지가 확증 판정인지는 측정 뒤 EVAL_CRITERIA.md 2.5 에 따라 정한다).
# 멈추는 경우: 다운로드나 해시 확인 실패, 측정 실패(71_measure.sh 가 0 이 아닌 값으로 끝남). 다시 시도하지 않는다.
# 측정이 끝날 때마다 유지율 계산(58_retention.py) 결과를 results/retention/<실행 ID>.json 에 남긴다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
QUANTS=(Q8_0 UD-Q6_K_XL UD-Q5_K_XL UD-Q4_K_XL UD-Q3_K_XL UD-Q2_K_XL)
DL_LOG=logs/download_stage2.log
say() { echo "[$(date '+%F %T')] $*"; }

say "== 2단계 대기: 다운로드와 해시 확인 ($DL_LOG)"
until grep -q "STAGE2_DONE" "$DL_LOG" 2>/dev/null; do
  if grep -q "STAGE2_FAIL" "$DL_LOG" 2>/dev/null; then say "다운로드 또는 해시 확인 실패 → 중단"; grep "STAGE2_FAIL\|HASH_MISMATCH" "$DL_LOG"; exit 1; fi
  if ! tmux has-session -t q4dl_stage2 2>/dev/null; then say "다운로드 세션이 끝났는데 완료 표시가 없음 → 중단"; exit 1; fi
  sleep 120
done
say "다운로드와 해시 확인 끝"

for q in "${QUANTS[@]}"; do
  model="models/Qwen4-35B-A3B-GGUF/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf"
  id="quant_$q"
  say "== 측정 시작: $id"
  NOTE="양자화만 적용: $q (unsloth 공개 파일 그대로)" scripts/71_measure.sh "$id" "$model" 1; rc=$?
  if [ $rc -ne 0 ]; then say "측정 실패: $id (종료 코드 $rc) → 2단계 중단, 다음 구성으로 넘어가지 않음"; exit $rc; fi
  mkdir -p results/retention
  .venv/bin/python scripts/58_retention.py --config "$id" --out "results/retention/$id.json" || say "유지율 계산 실패: $id"
  git add results/retention 2>/dev/null && git commit -q -m "유지율 계산: $id

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q
done
say "== 2단계 측정 끝 (6개). 검증(q4-verify)과 보고는 지휘가 한다"

#!/usr/bin/env bash
# 2단계 후속 작업 (2026-12-07 사용자 승인: A, D 먼저, 이어서 B). tmux 안에서 실행한다:
#   tmux new -d -s q4s2b_chain 'scripts/77_stage2_followup.sh 2>&1 | tee -a logs/stage2b_pipeline.log'
# (세션 이름을 q4m_ 로 시작하지 않는다. 다운로드 스크립트의 해시 확인이 q4m_ 세션이 없어지기를 기다린다.)
#
# A. 최종 답 후보 UD-Q2_K_XL 을 한 번 더 재서 첫 실행과 대조 (EVAL_CRITERIA.md 2.4, 3장)
# D. 대조 측정: BF16 을 배치 크기만 바꿔(512) 저장된 BF16 로짓과 비교 (계산 경로가 달라질 때의 KL 발산 바닥값)
# B. 더 작은 공개 양자화본을 큰 것부터 잰다. 판정 순서(EVAL_CRITERIA.md 7장)에 없던 구성이라 "참고(확증 아님)"다.
#    유지율 점추정이 처음 0.90 아래로 내려간 구성 다음 하나까지 재고 멈춘다 (업무지시서 7장 2단계).
#    다운로드와 해시 확인(logs/download_stage2b.log 의 STAGE2B_DONE)을 기다린 뒤 시작한다.
# 어느 측정이든 0 이 아닌 값으로 끝나면 뒤를 돌리지 않는다. 검증과 판정은 지휘가 한다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
D=models/Qwen4-35B-A3B-GGUF
DL_LOG=logs/download_stage2b.log
B_QUANTS=(UD-IQ2_M UD-IQ2_S UD-IQ2_XS UD-IQ2_XXS UD-IQ1_M UD-IQ1_S)
say() { echo "[$(date '+%F %T')] $*"; }
commit() { git add results/retention results/ppl logs 2>/dev/null; git commit -q -m "$1

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q && say "커밋·푸시: $1"; }
scripts/90_monitor.sh >/dev/null 2>&1 || true

# ---- A
A1=quant_UD-Q2_K_XL; A2=quant_UD-Q2_K_XL_run2
if [ ! -e "results/raw/$A2" ]; then
  say "== A. 최종 답 후보 재측정: $A2"
  NOTE="최종 답 후보 재측정: UD-Q2_K_XL (EVAL_CRITERIA 2.4, 첫 실행 $A1 과 대조)" \
    scripts/71_measure.sh "$A2" "$D/UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf" 1 || { say "A 실패 → 중단"; exit 1; }
  say "== 두 실행 대조: $A1 / $A2"
  .venv/bin/python scripts/56_compare_runs.py "$A1" "$A2" | grep -v '^{'; rc=${PIPESTATUS[0]}
  .venv/bin/python scripts/58_retention.py --config "$A2" --out "results/retention/$A2.json"
  .venv/bin/python scripts/58_retention.py --config "$A1" "$A2" --out "results/retention/$A1+$A2.json"
  commit "최종 답 후보 재측정: $A2, 두 실행 대조와 유지율"
  [ "$rc" -eq 0 ] || { say "두 실행 사이에 유의한 차이(종료 코드 $rc) → 중단하고 보고"; exit 5; }
fi

# ---- D
if [ ! -e results/ppl/BF16_b512.json ]; then
  say "== D. 대조 측정: BF16, 배치 512"
  BATCH=512 scripts/75_perplexity.sh quant BF16 "$D/BF16/Qwen4-35B-A3B-BF16-00001-of-00003.gguf" || { say "D 실패 → 중단"; exit 1; }
  commit "퍼플렉시티 대조 측정: BF16 배치 512"
fi

# ---- B
say "== B. 대기: 다운로드와 해시 확인 ($DL_LOG)"
until grep -q "STAGE2B_DONE" "$DL_LOG" 2>/dev/null; do
  grep -q "STAGE2B_FAIL" "$DL_LOG" 2>/dev/null && { say "다운로드 실패 표시 → 중단"; exit 1; }
  sleep 30
done
below=0
for q in "${B_QUANTS[@]}"; do
  id="quant_$q"
  [ -e "results/raw/$id" ] && { say "이미 있음: $id → 건너뜀"; continue; }
  say "== B. 측정 시작: $id"
  NOTE="양자화만 적용: $q (unsloth 공개 파일 그대로). 판정 순서 밖의 구성, 참고(확증 아님)" \
    scripts/71_measure.sh "$id" "$D/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf" 1 || { say "$id 실패 → 뒤 구성은 돌리지 않음"; exit 1; }
  .venv/bin/python scripts/58_retention.py --config "$id" --out "results/retention/$id.json"
  commit "유지율 계산: $id"
  met=$(.venv/bin/python -c "import json;print(int(json.load(open('results/retention/$id.json'))['primary']['point_criterion_met']))")
  if [ "$below" -eq 1 ]; then say "90% 아래로 내려간 구성 다음 하나($q)까지 쟀음 → B 끝"; break; fi
  [ "$met" -eq 0 ] && { below=1; say "$q: 유지율 점추정이 0.90 아래 → 한 단계 아래 구성 하나를 더 잰다"; }
done
say "== 2단계 후속 작업 끝. 검증(q4-verify)과 보고는 지휘가 한다"

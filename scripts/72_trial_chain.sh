#!/usr/bin/env bash
# 가지치기 조합의 작은 시험(LIMIT=50, 벤치마크당 앞 50문항)을 차례로 돌린다. 선별용이고 합격 판정에 쓰지 않는다.
#
#   tmux new -d -s q4m_trial_chain 'scripts/72_trial_chain.sh P_Q2_K192 P_Q2_K160 … 2>&1 | tee -a logs/trial_chain.log'
#
# 구성마다 scripts/71_measure.sh 를 한 번 부른다 (실행 ID = <구성>_trial50, 고정 설정 그대로).
# 한 구성이 실패하면 뒤 구성은 돌리지 않고 끝낸다 (다시 시도하지 않음).
# 끝난 구성마다 scripts/58_retention.py --limit 50 --level 0.95 결과를 results/trial50/<구성>.json 에 남긴다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
say() { echo "[$(date '+%F %T')] $*"; }
mkdir -p results/trial50
for C in "$@"; do
  D="models/pruned/$C"; ID="${C}_trial50"
  [ -e "results/raw/$ID" ] && { say "이미 있음: $ID → 건너뜀"; continue; }
  say "== 작은 시험 $ID"
  LIMIT=50 PLE="$D/Qwen4-35B-A3B-engram-IQ4_NL.gguf" \
    NOTE="${NOTE:-작은 시험(200문항): $C (바탕 양자화본에서 전문가를 줄인 조합, 선택 목록은 models/pruned/$C/provenance.json)}" \
    scripts/71_measure.sh "$ID" "$D/$C.gguf" 1 2>&1 | tee -a "logs/${ID}_pipeline.log"
  rc=${PIPESTATUS[0]}
  if [ "$rc" -ne 0 ] || [ ! -f "results/raw/$ID/scores.json" ]; then
    say "실패: $ID (종료 코드 $rc) → 뒤 구성은 돌리지 않음"; exit 1
  fi
  .venv/bin/python scripts/58_retention.py --config "$ID" --limit 50 --level 0.95 --out "results/trial50/$C.json" \
    > "results/trial50/$C.txt" 2>&1 || say "유지율 계산 실패: $ID (측정은 끝남)"
  say "끝: $ID"
done
say "== 차례 끝"

#!/usr/bin/env bash
# 1단계 기준선: 먼저 시작한 scripts/70_baseline.sh 에서 다운로드가 끝나면 이어받아 측정한다.
#
#   tmux new -d -s q4base2 'scripts/70b_baseline_handover.sh 2>&1 | tee -a logs/baseline_pipeline.log'
#
# 이유: 70_baseline.sh 는 서버 하나로 2회를 잰다. 같은 서버에서 이어서 재면 두 번째 응답이 달라지는 것을
# 다운로드 도중에 확인했다. 실행 중인 스크립트는 고칠 수 없어, 다운로드가 끝나는 시점에 그 세션을 닫고
# 실행마다 서버를 새로 띄우는 scripts/71_measure.sh 로 넘긴다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
QUANT=BF16
DIR="models/Qwen4-35B-A3B-GGUF/$QUANT"
say() { echo "[$(date '+%F %T')] $*"; }

say "(인계) 다운로드가 끝나기를 기다림"
until grep -qE "다운로드 끝. 해시 확인|다운로드 3회 실패" logs/baseline_pipeline.log; do
  tmux has-session -t q4base 2>/dev/null || { say "(인계) q4base 세션이 다운로드 도중 사라짐 → 중단"; exit 1; }
  sleep 5
done
grep -q "다운로드 3회 실패" logs/baseline_pipeline.log && { say "(인계) 다운로드 실패 → 중단"; exit 1; }
tmux kill-session -t q4base 2>/dev/null
pkill -f "scripts/70_baseline.sh" 2>/dev/null; pkill -f "scripts/11_verify_hashes.py" 2>/dev/null
scripts/40_serve.sh stop >/dev/null 2>&1
say "(인계) 이전 파이프라인을 닫음. 해시 확인"
.venv/bin/python scripts/11_verify_hashes.py "$DIR" || { say "해시 불일치 → 중단"; exit 1; }
MODEL="$(ls "$DIR"/*-00001-of-*.gguf | head -1)"
exec scripts/71_measure.sh "baseline_$QUANT" "$MODEL" 2

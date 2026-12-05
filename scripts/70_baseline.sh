#!/usr/bin/env bash
# 1단계: 기준선(BF16) 측정. 접속이 끊겨도 돌도록 tmux 안에서 실행한다.
#
#   tmux new -d -s q4base 'scripts/70_baseline.sh 2>&1 | tee -a logs/baseline_pipeline.log'
#
# 순서: BF16 다운로드(끊기면 이어받기) → 해시 확인 → 서버 구동 → 평가 문항 전체 1회 → 같은 설정으로 1회 더 → 커밋·푸시
# 고정 설정: 추론 off, 동시 4 (2026-12-05 승인), 나머지는 40_serve.sh / 50_run_eval.sh 기본값.
# 멈추는 경우 (업무지시서 9장): 서버가 올라가지 않음(메모리 부족 등), GPU 90°C 이상이 1분 지속, 평가 실패.
#   이때는 설정을 바꿔 다시 시도하지 않고 로그를 올린 뒤 끝낸다. 8비트로 넘어가는 것은 승인 후에 한다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
QUANT="${QUANT:-BF16}"
DIR="models/Qwen4-35B-A3B-GGUF/$QUANT"
MODEL="$(awk -F'\t' -v q="$QUANT/" 'index($4,q)==1 {print $4}' results/unsloth_gguf_files.tsv | sort | head -1)"
MODEL="models/Qwen4-35B-A3B-GGUF/$MODEL"      # 나뉜 파일의 첫 조각. 나머지는 llama.cpp 가 이어서 읽는다
THINK=off; NP=4
TEMP_LIMIT="${TEMP_LIMIT:-90}"
say() { echo "[$(date '+%F %T')] $*"; }

publish() {
  git add -A results logs scripts env_check.md 2>/dev/null
  git commit -q -m "$1

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q && say "커밋·푸시: $1"
}
stop_all() { scripts/40_serve.sh stop >/dev/null 2>&1; [ -n "${GUARD:-}" ] && kill "$GUARD" 2>/dev/null; }

say "== 1단계 기준선: $QUANT (추론 $THINK, 동시 $NP)"
say "다운로드 시작 (이미 받은 부분은 이어받음)"
OK=0
for try in 1 2 3; do
  if scripts/10_download_gguf.sh "$QUANT" >> "logs/download_$QUANT.log" 2>&1; then OK=1; break; fi
  say "다운로드 실패 ($try/3). 60초 뒤 이어받기"; sleep 60
done
[ $OK -eq 1 ] || { say "다운로드 3회 실패 → 중단"; publish "1단계: $QUANT 다운로드 실패 (로그)"; exit 1; }
say "다운로드 끝. 해시 확인"
.venv/bin/python scripts/11_verify_hashes.py "$DIR" || { say "해시 불일치 → 중단"; publish "1단계: $QUANT 해시 불일치로 중단"; exit 1; }
publish "1단계: $QUANT 다운로드, 해시 확인"

say "서버 구동: $MODEL"
scripts/40_serve.sh stop >/dev/null 2>&1
if ! THINK="$THINK" NP="$NP" scripts/40_serve.sh start "baseline_${QUANT}" "$MODEL"; then
  say "서버 구동 실패 → 중단 (다시 시도하지 않음)"
  free -m; dmesg 2>/dev/null | grep -i -E "out of memory|oom" | tail -5
  stop_all; publish "1단계: $QUANT 서버 구동 실패 (로그)"; exit 1
fi

# 온도 감시: 90°C 이상이 12회(약 1분) 이어지면 평가와 서버를 멈춘다
( n=0; while sleep 5; do
    t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader 2>/dev/null | head -1)
    if [ "${t:-0}" -ge "$TEMP_LIMIT" ] 2>/dev/null; then n=$((n+1)); else n=0; fi
    if [ $n -ge 12 ]; then echo "[$(date '+%F %T')] GPU ${t}°C 가 1분 지속 → 중단"; touch logs/run/overheat
      pkill -f "lm_eval" ; scripts/40_serve.sh stop >/dev/null 2>&1; exit; fi
  done ) &
GUARD=$!
rm -f logs/run/overheat

FAIL=0
for i in 1 2; do
  name="baseline_${QUANT}_run$i"
  say "== 평가 $name (문항 전체)"
  NP="$NP" scripts/50_run_eval.sh "$name" > "logs/eval_$name.log" 2>&1; rc=$?
  tr '\r' '\n' < "logs/eval_$name.log" | grep -E "exact_match|pass@1|소요"
  if [ $rc -ne 0 ] || [ -f logs/run/overheat ]; then say "평가 실패: $name (exit $rc)"; FAIL=1; break; fi
  publish "1단계: 기준선 $QUANT 평가 ${i}회차 결과"
done
stop_all
[ $FAIL -eq 0 ] || publish "1단계: 기준선 $QUANT 평가 실패 (로그 포함)"
say "끝 (FAIL=$FAIL)"

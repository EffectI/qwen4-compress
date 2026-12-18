#!/usr/bin/env bash
# 가지치기 선별용 KL 발산 측정 한 번 (기준: 가지치기 전 UD-Q4_K_XL). 판정에는 쓰지 않는 선별 지표다.
#
#   scripts/78_kld_run.sh base  <en|ko> <이름> <모델.gguf> [표 파일]   기준 로짓 저장 (data/ppl/screen_base_UD-Q4_K_XL_<언어>.kld)
#   scripts/78_kld_run.sh quant <en|ko> <이름> <모델.gguf> [표 파일]   저장한 기준 로짓과 비교
#
# 모든 실행에 같은 인자: -c 512 -b 2048 --chunks 580 --seed 1234 -ngl 999 -fa on -ot per_layer_token_embd=CPU
#   (75_perplexity.sh 와 같은 컨텍스트·배치. 영어는 wiki.test.raw 전체가 580 조각이라 --chunks 580 이 전체와 같다)
#   en: data/ppl/wikitext-2-raw/wiki.test.raw, ko: calib/data/ko_web_heldout.txt 앞 580 조각 (통계에 쓰지 않은 대조용 글)
#   표 파일: 단일 파일 가지치기본은 N-gram 테이블을 --ple 로 지정한다. 조각 2개짜리 원본은 둘째 조각을 자동으로 읽는다.
# 남기는 것: logs/ppl_screen/<언어>_<이름>.log, logs/ppl_screen/<언어>_<이름>_mem.csv, results/ppl_screen/<언어>/<이름>.json
# 멈추는 경우 (다시 시도하지 않음): 도구가 0 이 아닌 값으로 끝남, GPU 90°C 이상 60초 연속, 서버·다른 측정이 돌고 있음,
#   결과가 이미 있음, 출력 해석 실패 (79_kld_parse.py).
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
BIN=tools/llama.cpp/build/bin/llama-perplexity
MODE="${1:?base|quant}"; LANG_="${2:?en|ko}"; NAME="${3:?이름}"; MODEL="${4:?모델}"; PLE="${5:-}"
case "$LANG_" in
  en) TEXT=data/ppl/wikitext-2-raw/wiki.test.raw ;;
  ko) TEXT=calib/data/ko_web_heldout.txt ;;
  *) echo "언어는 en|ko" >&2; exit 2 ;;
esac
CHUNKS=580; CTX=512; BATCH=2048; SEED=1234
BASE_FILE=data/ppl/screen_base_UD-Q4_K_XL_${LANG_}.kld
OUTJ=results/ppl_screen/$LANG_/$NAME.json
LOG=logs/ppl_screen/${LANG_}_$NAME.log
MEM=logs/ppl_screen/${LANG_}_${NAME}_mem.csv
say() { echo "[$(date '+%F %T')] $*"; }

[ -f "$MODEL" ] || { say "모델 없음: $MODEL"; exit 1; }
[ -z "$PLE" ] || [ -f "$PLE" ] || { say "표 파일 없음: $PLE"; exit 1; }
[ -e "$OUTJ" ] && { say "이미 있는 결과: $OUTJ → 중단"; exit 1; }
pgrep -f "llama.cpp/build/bin/llama-(server|perplexity)|llama-moe-stats" >/dev/null && { say "서버나 다른 측정이 돌고 있음 → 중단"; exit 1; }
tmux ls -F '#S' 2>/dev/null | grep -q '^q4m_' && { say "측정 세션(q4m_)이 있음 → 중단"; exit 1; }
if [ "$MODE" = base ]; then
  [ -e "$BASE_FILE" ] && { say "기준 로짓이 이미 있음: $BASE_FILE → 중단"; exit 1; }
else
  [ -f "$BASE_FILE" ] || { say "기준 로짓 없음: $BASE_FILE"; exit 1; }
fi
mkdir -p "$(dirname "$OUTJ")" logs/ppl_screen
ARGS=(-m "$MODEL" -f "$TEXT" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c $CTX -b $BATCH --chunks $CHUNKS --seed $SEED)
[ -n "$PLE" ] && ARGS+=(--ple "$PLE")
if [ "$MODE" = base ]; then ARGS+=(--kl-divergence-base "$BASE_FILE"); else ARGS+=(--kl-divergence-base "$BASE_FILE" --kl-divergence); fi
[ -e "$LOG" ] && mv "$LOG" "$LOG.$(date +%Y%m%d_%H%M%S).prev"
{ echo "# $(date '+%F %T') $NAME ($MODE, $LANG_)"; echo "# $BIN ${ARGS[*]}"; } > "$LOG"
say "KL $MODE $LANG_ $NAME"
t0=$(date +%s)
"$BIN" "${ARGS[@]}" >> "$LOG" 2>&1 &
pid=$!
OH=logs/ppl_screen/.overheat_$$; rm -f "$OH"
( echo "time,used_mib,available_mib,rss_mib,gpu_temp_c" > "$MEM"; n=0
  while kill -0 $pid 2>/dev/null; do
    read -r used avail < <(free -m | awk '/^Mem|^메모리/ {print $3, $7}')
    rss=$(awk '/VmRSS/ {printf "%d", $2/1024}' /proc/$pid/status 2>/dev/null)
    t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader 2>/dev/null | head -1)
    echo "$(date +%T),$used,$avail,$rss,$t" >> "$MEM"
    if [ "${t:-0}" -ge 90 ] 2>/dev/null; then n=$((n+1)); else n=0; fi
    if [ $n -ge 12 ]; then echo "[$(date '+%F %T')] GPU ${t}°C 60초 연속 → 중단" | tee -a "$LOG"; touch "$OH"; kill $pid; break; fi
    sleep 5
  done ) &
guard=$!
wait $pid; rc=$?
wait $guard 2>/dev/null
secs=$(( $(date +%s) - t0 ))
if [ $rc -ne 0 ] || [ -f "$OH" ]; then
  say "실패: $LANG_/$NAME (종료 코드 $rc, ${secs}초). 로그 끝:"; tail -8 "$LOG" | cut -c1-240
  rm -f "$OH"
  [ "$MODE" = base ] && [ -e "$BASE_FILE" ] && mv "$BASE_FILE" "$BASE_FILE.failed"
  exit 1
fi
.venv/bin/python -I scripts/79_kld_parse.py "$MODE" "$LANG_" "$NAME" "$MODEL" "$PLE" "$TEXT" "$LOG" "$MEM" "$secs" "$BASE_FILE" "$OUTJ" || {
  say "출력 해석 실패: $LOG"
  [ "$MODE" = base ] && [ -e "$BASE_FILE" ] && mv "$BASE_FILE" "$BASE_FILE.failed"
  exit 1; }
say "끝: $LANG_/$NAME (${secs}초)"

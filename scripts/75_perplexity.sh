#!/usr/bin/env bash
# 보조 지표: WikiText-2 테스트 세트의 퍼플렉시티와, 원본(BF16) 대비 KL 발산을 잰다.
# 판정에는 쓰지 않는다 (업무지시서 6장 "보조 지표", EVAL_CRITERIA.md 9장).
#
#   scripts/75_perplexity.sh base  <이름> <본체 첫 조각.gguf>   기준 로짓을 저장한다 (원본 BF16 으로 한 번)
#   scripts/75_perplexity.sh quant <이름> <본체 첫 조각.gguf>   저장된 기준 로짓과 비교한다
#   scripts/75_perplexity.sh all                                  BF16 기준 → 양자화 6개를 순서대로
#
# 접속이 끊겨도 돌도록 tmux 안에서 실행한다:
#   tmux new -d -s q4ppl 'scripts/75_perplexity.sh all 2>&1 | tee -a logs/ppl_pipeline.log'
#
# 모든 구성에 같은 값을 쓴다. 바뀌는 것은 모델 파일뿐이다.
#   글: data/ppl/wikitext-2-raw/wiki.test.raw 전체 (조각 수를 줄이지 않는다. CHUNKS 는 동작 시험용)
#   컨텍스트 512, 배치 2048 (llama-perplexity 기본값), 시드 1234, -ngl 999 -fa on -ot per_layer_token_embd=CPU (서버와 같음)
# 남기는 것: logs/ppl_<이름>.log (도구 출력 원문), results/ppl/<이름>.json (원문에서 옮긴 통계와 실행 조건)
# 멈추는 경우 (다시 시도하지 않는다): 도구가 0 이 아닌 값으로 끝남(메모리 부족 포함), GPU 90°C 이상 60초 연속,
#   서버나 측정(q4m_ 세션)이 돌고 있음, 결과 파일이 이미 있음.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
BIN=tools/llama.cpp/build/bin/llama-perplexity
TEXT=data/ppl/wikitext-2-raw/wiki.test.raw
BASE_DIR="${BASE_DIR:-data/ppl}"                 # 기준 로짓 파일(수십 GB). git 에 올리지 않는다
OUT="${OUT:-results/ppl}"
CHUNKS="${CHUNKS:-}"                             # 비우면 전체
TAG="${CHUNKS:+_chunks$CHUNKS}"
BASE_FILE="$BASE_DIR/base_BF16${TAG}.kld"
CTX=512; BATCH="${BATCH:-2048}"; SEED=1234       # BATCH 를 바꾸는 것은 대조 측정용 (계산 경로만 바꿔 원본끼리 비교)
NAME_TAG="${TAG}$([ "$BATCH" = 2048 ] || echo "_b$BATCH")"
TEMP_LIMIT=90; TEMP_SAMPLES=12
say() { echo "[$(date '+%F %T')] $*"; }

run_one() {   # run_one base|quant <이름> <모델>
  local mode="$1" name="$2${NAME_TAG}" model="$3"
  local log="logs/ppl_${name}.log" json="$OUT/${name}.json"
  [ -x "$BIN" ] || { say "도구 없음: $BIN"; return 1; }
  [ -f "$TEXT" ] || { say "글 없음: $TEXT"; return 1; }
  [ -f "$model" ] || { say "모델 없음: $model"; return 1; }
  [ -e "$json" ] && { say "이미 있는 결과: $json → 중단"; return 1; }
  pgrep -f "llama.cpp/build/bin/llama-(server|perplexity)" >/dev/null && { say "서버나 다른 퍼플렉시티 측정이 돌고 있음 → 중단"; return 1; }
  tmux ls -F '#S' 2>/dev/null | grep -q '^q4m_' && { say "측정 세션(q4m_)이 있음 → 중단"; return 1; }
  [ "$mode" = base ] && [ "$BATCH" != 2048 ] && { say "기준 로짓은 기본 배치(2048)로만 만든다"; return 1; }
  if [ "$mode" = base ]; then
    [ -e "$BASE_FILE" ] && { say "기준 로짓이 이미 있음: $BASE_FILE → 중단"; return 1; }
  else
    [ -f "$BASE_FILE" ] || { say "기준 로짓 없음: $BASE_FILE (먼저 base 를 실행)"; return 1; }
    [ -f "$OUT/BF16${TAG}.json" ] || [ -n "$TAG" ] || { say "기준 결과 없음: $OUT/BF16.json (기준 로짓이 검사를 통과하지 못했음)"; return 1; }
  fi
  mkdir -p "$OUT" "$BASE_DIR" logs/run
  local args=(-m "$model" -f "$TEXT" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c "$CTX" -b "$BATCH" --seed "$SEED")
  [ -n "$CHUNKS" ] && args+=(--chunks "$CHUNKS")
  if [ "$mode" = base ]; then args+=(--kl-divergence-base "$BASE_FILE"); else args+=(--kl-divergence-base "$BASE_FILE" --kl-divergence); fi
  say "== 퍼플렉시티 $mode: $name"
  [ -e "$log" ] && mv "$log" "$log.$(date +%Y%m%d_%H%M%S).prev"      # 앞 실패의 로그를 지우지 않는다
  { echo "# $(date '+%F %T') $name ($mode)"; echo "# $BIN ${args[*]}"; } > "$log"
  local mem="logs/ppl_mem_${name}.csv" t0; t0=$(date +%s)
  rm -f logs/run/overheat
  "$BIN" "${args[@]}" >> "$log" 2>&1 &
  local pid=$!
  ( echo "time,used_mib,available_mib,rss_mib,gpu_temp_c" > "$mem"; n=0
    while kill -0 $pid 2>/dev/null; do
      read -r used avail < <(free -m | awk '/^Mem|^메모리/ {print $3, $7}')
      rss=$(awk '/VmRSS/ {printf "%d", $2/1024}' /proc/$pid/status 2>/dev/null)
      t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader 2>/dev/null | head -1)
      echo "$(date +%T),$used,$avail,$rss,$t" >> "$mem"
      if [ "${t:-0}" -ge "$TEMP_LIMIT" ] 2>/dev/null; then n=$((n+1)); else n=0; fi
      if [ $n -ge $TEMP_SAMPLES ]; then echo "[$(date '+%F %T')] GPU ${t}°C 가 60초 연속 → 중단"; touch logs/run/overheat; kill $pid; break; fi
      sleep 5
    done ) &
  local guard=$!
  wait $pid; local rc=$?
  wait $guard 2>/dev/null
  local secs=$(( $(date +%s) - t0 ))
  if [ $rc -ne 0 ] || [ -f logs/run/overheat ]; then
    say "실패: $name (종료 코드 $rc, ${secs}초). 로그 끝:"; tail -5 "$log" | cut -c1-200
    [ "$mode" = base ] && [ -e "$BASE_FILE" ] && mv "$BASE_FILE" "$BASE_FILE.failed"
    return 1
  fi
  .venv/bin/python scripts/76_ppl_parse.py "$mode" "$name" "$model" "$log" "$mem" "$secs" "$BASE_FILE" "$json" || {
    say "출력 해석 실패: $log"
    [ "$mode" = base ] && [ -e "$BASE_FILE" ] && mv "$BASE_FILE" "$BASE_FILE.failed"
    return 1; }
  say "끝: $name (${secs}초)"
}

case "${1:-}" in
  base|quant) run_one "$1" "${2:?이름}" "${3:?모델}" ;;
  all)
    [ -z "${CHUNKS}" ] && [ "$BATCH" = 2048 ] && [ "$BASE_DIR" = data/ppl ] && [ "$OUT" = results/ppl ] || { say "all 은 CHUNKS/BASE_DIR/OUT 을 바꾼 채로 돌리지 않는다"; exit 2; }
    scripts/90_monitor.sh >/dev/null 2>&1 || true      # Spark 화면에 진행 상황 창
    D=models/Qwen4-35B-A3B-GGUF
    run_one base BF16 "$D/BF16/Qwen4-35B-A3B-BF16-00001-of-00003.gguf" || { say "기준 로짓 저장 실패 → 전체 중단"; exit 1; }
    for q in Q8_0 UD-Q6_K_XL UD-Q5_K_XL UD-Q4_K_XL UD-Q3_K_XL UD-Q2_K_XL; do
      run_one quant "$q" "$D/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf" || { say "$q 실패 → 뒤 구성은 돌리지 않음"; exit 1; }
    done
    say "== 퍼플렉시티 측정 끝 (기준 1 + 양자화 6). 검증과 보고는 지휘가 한다" ;;
  *) sed -n '2,20p' "$0"; exit 2 ;;
esac

#!/usr/bin/env bash
# 언어 가설 3단계(사용량): 언어 30개의 전문가 사용량 측정 (LANG_PROTOCOL.md 9장) (2026-12-24).
# 표본: calib/lang_step3/samples.json (scripts/87a_lang_step3_samples.py). 언어마다 글 묶음 10개, 묶음이 통계 단위(LABEL)다.
# 모델·조각·배치 설정은 기존 통계(scripts/24_expert_usage.sh)와 같다. 언어 10개씩 세 번에 나눠 돌리고, 끝난 회차는 건너뛴다.
# 원본 출력은 calib/data/ (Git 제외), 분석에 쓰는 값만 results/lang/step3_counts.npz 로 줄여 남긴다.
#   tmux new -d -s q4p_lang3 'scripts/87b_lang_step3_run.sh > logs/lang_step3_run.out 2>&1'
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
D=calib/data/lang_step3
MODEL=$ROOT/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
BIN=$ROOT/tools/moe-stats/bin/llama-moe-stats
CHUNK=2048; UB=512

[ -f calib/lang_step3/samples.json ] || { echo "표본이 없다. scripts/87a_lang_step3_samples.py 를 먼저 돌린다" >&2; exit 1; }
[ ! -e results/lang/step3_counts.npz ] || { echo "이미 잰 결과가 있다. 덮어쓰지 않는다" >&2; exit 1; }
if pgrep -f '(^|/)llama-server( |$)' >/dev/null || tmux ls 2>/dev/null | grep -q '^q4m_'; then
  echo "다른 llama-server 또는 측정 세션이 있다. 시작하지 않음" >&2; exit 1
fi
mapfile -t LANGS < <(python3 -I -c 'import json; print("\n".join(json.load(open("calib/lang_step3/samples.json"))["order"]))')
[ "${#LANGS[@]}" -eq 30 ] || { echo "언어 수가 30이 아니다" >&2; exit 1; }

TS=$(date +%Y%m%d_%H%M%S)
TEMP="$ROOT/logs/expert_usage_lang_step3_${TS}_temp.csv"
( hot=0; echo "time,gpu_temp_c,mem_used_gb,mem_avail_gb" > "$TEMP"
  while sleep 5; do
    t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>/dev/null | head -1) || t=""
    read -r u a < <(free -g | awk '/^Mem|^메모리/{print $3, $7}') || true
    echo "$(date +%T),${t:-없음},$u,$a" >> "$TEMP"
    if [ "${t:-0}" -ge 90 ] 2>/dev/null; then hot=$((hot+1)); else hot=0; fi
    if [ $hot -ge 12 ]; then echo "GPU 90°C 이상 60초: 중단" >> "$TEMP"; pkill -f "$BIN"; break; fi
  done ) &
MON=$!
trap 'kill $MON 2>/dev/null || true' EXIT

for b in 0 1 2; do
  OUTJ=$D/raw_$b.json
  if [ -f "$OUTJ" ]; then echo "회차 $b 있음, 건너뜀"; continue; fi
  INS=()
  for l in "${LANGS[@]:$((b*10)):10}"; do for k in 0 1 2 3 4 5 6 7 8 9; do
    [ -f "$D/${l}_$k.jsonl" ] || { echo "입력이 없다: ${l}_$k" >&2; exit 1; }
    INS+=(--ms-input "${l}_$k:jsonl:$D/${l}_$k.jsonl")
  done; done
  LOG="$ROOT/logs/expert_usage_lang_step3_${TS}_b$b.log"
  { echo "# $(date '+%F %T') lang_step3 회차 $b: ${LANGS[*]:$((b*10)):10}"; echo "# model $MODEL"; echo "# $BIN, 입력 $(( ${#INS[@]} / 2 ))개, --ms-chunk $CHUNK"; } > "$LOG"
  echo "[$(date '+%F %T')] 회차 $b 시작"
  rc=0
  /usr/bin/time -v "$BIN" "${INS[@]}" --ms-out "$OUTJ.part" --ms-chunk "$CHUNK" \
    -m "$MODEL" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c "$CHUNK" -b "$CHUNK" -ub "$UB" >> "$LOG" 2>&1 || rc=$?
  echo "끝: $(date '+%F %T') rc=$rc" >> "$LOG"
  [ $rc -eq 0 ] || { echo "실패: 회차 $b rc=$rc ($LOG)" >&2; exit 1; }
  mv -- "$OUTJ.part" "$OUTJ"; sha256sum "$OUTJ" >> "$LOG"
  echo "[$(date '+%F %T')] 회차 $b 끝"
done
.venv/bin/python -I scripts/87c_lang_step3_analyze.py --pack $D/raw_0.json $D/raw_1.json $D/raw_2.json
echo "[$(date '+%F %T')] 끝"

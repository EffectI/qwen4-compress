#!/usr/bin/env bash
# 언어 가설 1단계의 전문가 사용량 측정 (LANG_PROTOCOL.md 3장) (2026-12-24).
# 표본: calib/lang_step1/samples.json (scripts/86_lang_step1_samples.py). 글 하나가 묶음(LABEL) 하나라서 글마다 통계가 따로 나온다.
# 모델·도구·인자는 재표집 통계(scripts/29t_resample_stats.sh의 ids_run)와 같다. 원본 출력은 calib/data/ (Git 제외),
# 분석에 쓰는 값만 results/lang/step1_counts.npz 로 줄여 남긴다 (scripts/86c_lang_step1_analyze.py --pack).
#   tmux new -d -s q4p_lang1 'scripts/86b_lang_step1_run.sh'
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
D=calib/data/lang_step1; OUTJ=$D/raw_stats.json
MODEL=$ROOT/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
BIN=$ROOT/tools/moe-stats/bin/llama-moe-stats-ids
CHUNK=2048; UB=512

[ -f calib/lang_step1/samples.json ] || { echo "표본이 없다. scripts/86_lang_step1_samples.py 를 먼저 돌린다" >&2; exit 1; }
[ ! -e results/lang/step1_counts.npz ] || { echo "이미 잰 결과가 있다. 덮어쓰지 않는다" >&2; exit 1; }
if pgrep -f '(^|/)llama-server( |$)' >/dev/null || tmux ls 2>/dev/null | grep -q '^q4m_'; then
  echo "다른 llama-server 또는 측정 세션이 있다. 시작하지 않음" >&2; exit 1
fi
INS=()
for g in KW KN EW; do
  for f in "$D/${g}"_[0-9][0-9][0-9].jsonl; do b=$(basename "$f" .jsonl); INS+=(--ms-input "$b:ids:$f"); done
done
TS=$(date +%Y%m%d_%H%M%S)
LOG="$ROOT/logs/expert_usage_lang_step1_${TS}.log"; TEMP="$ROOT/logs/expert_usage_lang_step1_${TS}_temp.csv"
( hot=0; echo "time,gpu_temp_c,mem_used_gb,mem_avail_gb" > "$TEMP"
  while sleep 5; do
    t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | head -1)
    read -r u a < <(free -g | awk '/^Mem|^메모리/{print $3, $7}')
    echo "$(date +%T),$t,$u,$a" >> "$TEMP"
    if [ "${t:-0}" -ge 90 ]; then hot=$((hot+1)); else hot=0; fi
    if [ $hot -ge 12 ]; then echo "GPU 90°C 이상 60초: 중단" >> "$LOG"; pkill -f "$BIN"; break; fi
  done ) &
MON=$!
trap 'kill $MON 2>/dev/null || true' EXIT
{ echo "# $(date '+%F %T') lang_step1"; echo "# model $MODEL"; echo "# $BIN, 입력 $(( ${#INS[@]} / 2 ))개 ($D), --ms-chunk $CHUNK"; } > "$LOG"
rc=0
/usr/bin/time -v "$BIN" "${INS[@]}" --ms-out "$OUTJ" --ms-chunk "$CHUNK" \
  -m "$MODEL" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c "$CHUNK" -b "$CHUNK" -ub "$UB" >> "$LOG" 2>&1 || rc=$?
echo "끝: $(date '+%F %T') rc=$rc" >> "$LOG"
[ $rc -eq 0 ] || { echo "실패 rc=$rc ($LOG)" >&2; exit 1; }
sha256sum "$OUTJ" >> "$LOG"
.venv/bin/python -I scripts/86c_lang_step1_analyze.py --pack "$OUTJ" 2>&1 | tee -a "$LOG"
echo "로그: $LOG"

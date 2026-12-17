#!/usr/bin/env bash
# 층별·전문가별 라우팅 통계 수집 (llama-moe-stats, scripts/23_build_moe_stats.sh 로 빌드).
# 평가 문항(data/eval/, results/eval_items.json)은 넣지 않는다. 입력은 보정용 텍스트만.
#
# 사용: scripts/24_expert_usage.sh <이름> <출력 JSON> <최대 토큰/입력> <LABEL:txt|jsonl:PATH> [<LABEL:...> ...]
#   예: scripts/24_expert_usage.sh wikitext2_train results/expert_usage/wikitext2_train_UD-Q4_K_XL.json 1048576 \
#         wikitext2_train:txt:data/ppl/wikitext-2-raw/wiki.train.raw
#   모델: MODEL (기본 UD-Q4_K_XL 첫 조각, 둘째 조각은 자동), CHUNK (기본 2048), UB (기본 512)
# 30분 넘게 걸릴 수 있으므로 tmux(q4p_…) 안에서 실행한다. 다른 llama-server 나 측정(q4m_) 세션이 있으면 시작하지 않는다.
set -euo pipefail
ROOT=/home/data/qwen4-compression
cd "$ROOT"
NAME="${1:?이름}"; OUTJ="${2:?출력 JSON}"; MAXTOK="${3:?최대 토큰}"; shift 3
[ $# -ge 1 ] || { echo "입력이 없다" >&2; exit 1; }
MODEL="${MODEL:-$ROOT/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf}"
CHUNK="${CHUNK:-2048}"; UB="${UB:-512}"
BIN="$ROOT/tools/moe-stats/bin/llama-moe-stats"

if pgrep -f '(^|/)llama-server( |$)' >/dev/null || tmux ls 2>/dev/null | grep -q '^q4m_'; then
  echo "다른 llama-server 또는 측정 세션이 있다. 시작하지 않음" >&2; exit 1
fi
INS=()
for x in "$@"; do
  case "$x" in *data/eval/*|*eval_items*) echo "평가 문항 경로는 입력으로 쓸 수 없다: $x" >&2; exit 1;; esac
  INS+=(--ms-input "$x")
done

TS=$(date +%Y%m%d_%H%M%S)
LOG="$ROOT/logs/expert_usage_${NAME}_${TS}.log"
TEMP="$ROOT/logs/expert_usage_${NAME}_${TS}_temp.csv"
mkdir -p "$(dirname "$OUTJ")"
# GPU 온도·메모리 5초 간격 기록 (90°C 이상 60초 연속이면 중단)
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

{ echo "# $(date '+%F %T') $NAME"; echo "# model $MODEL"; echo "# $BIN ${INS[*]} --ms-max-tokens $MAXTOK --ms-chunk $CHUNK"; } > "$LOG"
/usr/bin/time -v "$BIN" "${INS[@]}" --ms-out "$OUTJ" --ms-max-tokens "$MAXTOK" --ms-chunk "$CHUNK" \
  -m "$MODEL" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c "$CHUNK" -b "$CHUNK" -ub "$UB" >> "$LOG" 2>&1
echo "끝: $(date '+%F %T') rc=$?" >> "$LOG"
sha256sum "$OUTJ" >> "$LOG"

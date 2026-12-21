#!/usr/bin/env bash
# 논문 재표집 R1~R3 의 전문가 사용 통계 (PAPER_PROTOCOL.md 3장) (2026-12-21). 표본 정의: calib/resample/R<i>.json (scripts/29s_resample_samples.py)
# 모델(UD-Q4_K_XL)·조각 길이(2048)·llama.cpp 인자는 원래 통계(scripts/24_expert_usage.sh)와 같다.
#   채팅 꼴 qc, mc : 원래 도구 llama-moe-stats 그대로 (scripts/24_expert_usage.sh 호출), jsonl 입력 = 표본 문서의 원래 줄
#   일반 글 e, k, c : 원래 도구는 파일 앞에서부터만 조각을 자르므로 섞어 고른 2048토큰 조각을 넣을 수 없다. 그래서 원본에 토큰 ID
#                     입력(ids) 하나만 더한 llama-moe-stats-ids 를 쓴다 (scripts/moe_stats/moe_stats_ids.patch). 같은 토큰 열에서 원래 도구의
#                     txt 입력과 결과가 비트 단위로 같음을 확인함 (scripts/29v_ids_equiv_test.sh, logs/paper_ids_equiv/result.txt).
#   --ms-max-tokens 262144. 출력: results/expert_usage/resample/R<i>_{txt,chat}_UD-Q4_K_XL.json, 로그 logs/expert_usage_paper_R*
#   tmux new -d -s q4p_paper_rstats 'scripts/29t_resample_stats.sh'
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
OUTD=results/expert_usage/resample; mkdir -p $OUTD
D=calib/data/resample
MODEL=$ROOT/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
BIN=$ROOT/tools/moe-stats/bin/llama-moe-stats-ids
CHUNK=2048; UB=512; MAXTOK=262144

ids_run() {   # scripts/24_expert_usage.sh 와 같은 감시·기록, 바이너리만 llama-moe-stats-ids
  local NAME=$1 OUTJ=$2; shift 2
  if pgrep -f '(^|/)llama-server( |$)' >/dev/null || tmux ls 2>/dev/null | grep -q '^q4m_'; then
    echo "다른 llama-server 또는 측정 세션이 있다. 시작하지 않음" >&2; exit 1
  fi
  local INS=() x
  for x in "$@"; do
    case "$x" in *data/eval/*|*eval_items*) echo "평가 문항 경로는 입력으로 쓸 수 없다: $x" >&2; exit 1;; esac
    INS+=(--ms-input "$x")
  done
  local TS; TS=$(date +%Y%m%d_%H%M%S)
  local LOG="$ROOT/logs/expert_usage_${NAME}_${TS}.log" TEMP="$ROOT/logs/expert_usage_${NAME}_${TS}_temp.csv"
  ( hot=0; echo "time,gpu_temp_c,mem_used_gb,mem_avail_gb" > "$TEMP"
    while sleep 5; do
      t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | head -1)
      read -r u a < <(free -g | awk '/^Mem|^메모리/{print $3, $7}')
      echo "$(date +%T),$t,$u,$a" >> "$TEMP"
      if [ "${t:-0}" -ge 90 ]; then hot=$((hot+1)); else hot=0; fi
      if [ $hot -ge 12 ]; then echo "GPU 90°C 이상 60초: 중단" >> "$LOG"; pkill -f "$BIN"; break; fi
    done ) &
  local MON=$!
  { echo "# $(date '+%F %T') $NAME"; echo "# model $MODEL"; echo "# $BIN ${INS[*]} --ms-max-tokens $MAXTOK --ms-chunk $CHUNK"; } > "$LOG"
  local rc=0
  /usr/bin/time -v "$BIN" "${INS[@]}" --ms-out "$OUTJ" --ms-max-tokens "$MAXTOK" --ms-chunk "$CHUNK" \
    -m "$MODEL" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c "$CHUNK" -b "$CHUNK" -ub "$UB" >> "$LOG" 2>&1 || rc=$?
  kill $MON 2>/dev/null || true
  echo "끝: $(date '+%F %T') rc=$rc" >> "$LOG"
  [ $rc -eq 0 ] || { echo "실패: $NAME rc=$rc ($LOG)"; exit 1; }
  sha256sum "$OUTJ" >> "$LOG"
}

for i in 1 2 3; do
  if [ -f $OUTD/R${i}_chat_UD-Q4_K_XL.json ]; then echo "R$i chat 있음, 건너뜀"; else
    echo "[$(date '+%F %T')] R$i chat (qc, mc) 시작"
    scripts/24_expert_usage.sh paper_R${i}_chat $OUTD/R${i}_chat_UD-Q4_K_XL.json $MAXTOK \
      qc:jsonl:$D/R${i}_qc.jsonl mc:jsonl:$D/R${i}_mc.jsonl
  fi
  if [ -f $OUTD/R${i}_txt_UD-Q4_K_XL.json ]; then echo "R$i txt 있음, 건너뜀"; else
    echo "[$(date '+%F %T')] R$i txt (e, k, c) 시작"
    ids_run paper_R${i}_txt $OUTD/R${i}_txt_UD-Q4_K_XL.json e:ids:$D/R${i}_e.ids.jsonl k:ids:$D/R${i}_k.ids.jsonl c:ids:$D/R${i}_c.ids.jsonl
  fi
done
.venv/bin/python -I scripts/29w_check_resample_stats.py
echo "[$(date '+%F %T')] 끝"

#!/usr/bin/env bash
# 진행 상황 한 화면 요약 (읽기 전용). 계속 보려면: watch -n 1 scripts/status.sh
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
echo "=== Qwen4 압축 실험 진행 상황   $(date '+%F %T')"
echo
echo "[파이프라인]  $(tmux has-session -t q4pilot 2>/dev/null && echo '실행 중 (tmux q4pilot)' || echo '실행 중 아님')"
grep -E '^\[20' logs/pilot_pipeline.log 2>/dev/null | tail -8
echo
echo "[다운로드]"
if pgrep -f "hf download unsloth" >/dev/null; then
  TOTAL=36238492448   # UD-Q4_K_XL 본체 + 테이블 (results/unsloth_gguf_files.tsv)
  NOW=$(find models -type f \( -name '*.gguf' -o -name '*.incomplete' \) -printf '%s\n' 2>/dev/null | awk '{s+=$1} END {printf "%d", s}')
  T=$(date +%s.%N); PREV_FILE="${TMPDIR:-/tmp}/q4_status_prev"
  SPEED=0; [ -f "$PREV_FILE" ] && read -r PT PB < "$PREV_FILE" && SPEED=$(awk -v n="$NOW" -v b="$PB" -v t="$T" -v p="$PT" 'BEGIN {d=t-p; print (d>0.2 && d<120) ? (n-b)/d : 0}')
  # 속도는 약 30초 구간 평균 (조각을 모아 쓰는 방식이라 순간값은 들쭉날쭉함)
  if [ ! -f "$PREV_FILE" ] || awk -v t="$T" -v p="${PT:-0}" 'BEGIN {exit !(t-p > 30)}'; then echo "$T $NOW" > "$PREV_FILE"; fi
  awk -v n="$NOW" -v tot="$TOTAL" -v s="$SPEED" 'BEGIN {
    pct=n/tot*100; w=50; f=int(pct/100*w); bar=""; for(i=0;i<w;i++) bar=bar (i<f?"#":".");
    printf "  [%s] %5.1f%%\n  %.2f / %.2f GB", bar, pct, n/1e9, tot/1e9;
    if (s>0) printf "   %.1f MB/s   남은 시간 약 %d분", s/1e6, (tot-n)/s/60; printf "\n" }'
else
  echo "  받는 중인 파일 없음   (models/ $(du -sh models 2>/dev/null | cut -f1))"
fi
echo
echo "[서버]"
if [ -f logs/run/server.pid ] && kill -0 "$(cat logs/run/server.pid)" 2>/dev/null; then
  echo "  구성: $(cat logs/run/name 2>/dev/null || echo '로딩 중')"
else
  echo "  꺼져 있음"
fi
E_LOG="$(ls -t logs/eval_*.log 2>/dev/null | head -1)"
if [ -n "$E_LOG" ]; then
  echo
  echo "[평가]  $E_LOG"
  tr '\r' '\n' < "$E_LOG" | grep -E "Requesting API|%\||exact_match|pass@1|소요" | tail -4 | cut -c1-110
fi
echo
echo "[끝난 조건]  $(ls results/raw 2>/dev/null | tr '\n' ' ')"
echo
echo "[장비]"
free -h | awk '/^Mem|^메모리/ {print "  메모리 사용 "$3" / "$2"   가용 "$7}'
nvidia-smi --query-gpu=temperature.gpu,utilization.gpu,power.draw --format=csv,noheader | awk -F', ' '{print "  GPU 온도 "$1"°C   사용률 "$2"   전력 "$3}'

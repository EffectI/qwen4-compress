#!/usr/bin/env bash
# 생성 점검 구성 여러 개를 차례로: 서버 기동(40_serve.sh, 고정 설정) → 29i_gen_probe.py run → 서버 내림 (2026-12-19).
#
#   scripts/29j_gen_probe.sh <구성 이름>:<본체.gguf>[:<테이블.gguf>] ...
#   예: scripts/29j_gen_probe.sh base_UD-Q2_K_XL:models/Qwen4-35B-A3B-GGUF/UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf \
#         P_Q2_K224:models/pruned/P_Q2_K224/P_Q2_K224.gguf:models/pruned/P_Q2_K224/Qwen4-35B-A3B-engram-IQ4_NL.gguf
#
# 서버 설정은 측정과 같다: THINK=off NP=4 (40_serve.sh 기본 CTX=32768/슬롯, seed 1234, temp 0).
# 결과가 이미 있는 구성은 건너뛴다. 서버 기동이나 점검이 실패하면 뒤 구성은 돌리지 않는다(다시 시도하지 않음).
# 다른 llama-server·측정(q4m_)·통계 작업이 있으면 시작하지 않는다. 로그: logs/gen_probe/<구성>.log
# PROBE_SET=n 이면 보충 프롬프트(29i_gen_probe.py 머리말)로, 결과 results/gen_probe/<구성>__n.jsonl, 로그 <구성>__n.log
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
say() { echo "[$(date '+%F %T')] $*"; }
mkdir -p logs/gen_probe results/gen_probe
if tmux ls 2>/dev/null | grep -q '^q4m_' || pgrep -f 'llama.cpp/build/bin/llama-(server|perplexity)|llama-moe-stats' >/dev/null; then
  say "측정·서버·통계 작업이 돌고 있어 시작하지 않는다"; exit 1
fi
env | grep -q '^LLAMA_ARG_' && { say "LLAMA_ARG_ 변수가 환경에 있음 → 중단"; exit 1; }
trap 'scripts/40_serve.sh stop >/dev/null 2>&1' EXIT
# 큰 파일을 쓴 직후 GPU 초기화 실패(2026-12-17) 대비: 쓰기 버퍼(Dirty+Writeback)가 512MB 아래로 내려갈 때까지 기다린다(최대 10분).
# 캐시 비우기·sync 같은 시스템 조작은 하지 않는다. 값만 기록한다.
for i in $(seq 120); do
  dw=$(awk '/^(Dirty|Writeback):/ {s+=$2} END {print s}' /proc/meminfo)
  [ "$dw" -lt 524288 ] && break; sleep 5
done
say "Dirty+Writeback ${dw} kB, $(grep MemAvailable /proc/meminfo)"
for spec in "$@"; do
  IFS=: read -r C BODY TABLE <<< "$spec"
  SFX=""; [ "${PROBE_SET:-}" = n ] && SFX="__n"
  [ -f "results/gen_probe/$C$SFX.jsonl" ] && { say "$C$SFX: 결과 있음, 건너뜀"; continue; }
  LOG=logs/gen_probe/$C$SFX.log
  say "== $C ($BODY ${TABLE:-})" | tee -a "$LOG"
  free -m | head -2 >> "$LOG"
  if ! THINK=off NP=4 scripts/40_serve.sh start "probe_$C" "$BODY" ${TABLE:+"$TABLE"} >> "$LOG" 2>&1; then
    say "서버 기동 실패: $C → 중단 ($LOG)"; tail -20 "$LOG"; exit 1
  fi
  slog=$(cat logs/run/server_log)
  grep -E "n_slots = |n_ctx_slot" "$slog" | head -3 >> "$LOG"
  # 서버가 실제로 렌더링하는 채팅 꼴 (보정 글 채팅 꼴과 대조용)
  echo "apply-template: $(curl -s -m 10 http://127.0.0.1:8090/apply-template -H 'Content-Type: application/json' \
      -d '{"messages":[{"role":"user","content":"Q?"}]}')" >> "$LOG"
  if ! .venv/bin/python -I scripts/29i_gen_probe.py run "$C" >> "$LOG" 2>&1; then
    say "점검 실패: $C → 중단 ($LOG)"; tail -20 "$LOG"; exit 1
  fi
  pid=$(cat logs/run/server.pid); grep -E 'VmHWM' "/proc/$pid/status" >> "$LOG" 2>/dev/null
  echo "server_log $slog" >> "$LOG"
  scripts/40_serve.sh stop >> "$LOG" 2>&1
  say "끝: $C"; tail -4 "$LOG" | head -1
done
say "== 차례 끝"

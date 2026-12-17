#!/usr/bin/env bash
# 3단계 대안(REAP128_UD-Q4_K_XL) 서버 기동 시험. 평가는 하지 않는다.
# 40_serve.sh 로 고정 설정(NP=4, THINK=off)으로 띄우고, 메모리·GPU 사용량, /props, 짧은 요청 하나의 응답을 남긴 뒤 반드시 내린다.
#
#   scripts/18_smoke_stage3.sh <구성 이름>
#   LOG_VERBOSITY=5 scripts/18_smoke_stage3.sh smoke_REAP128_v
#     LOG_VERBOSITY 를 주면 llama-server 로그 단계만 올린다 (env LLAMA_ARG_LOG_VERBOSITY, 추론 설정은 그대로).
#     기본 단계(3)에서는 --ple 테이블 읽기와 텐서 배치가 로그에 찍히지 않아, 그것을 확인하려고 쓴다.
# 2026-12-17 실행: smoke_REAP128 (기본 로그 단계, 수동 명령으로 같은 순서를 실행), smoke_REAP128_v (LOG_VERBOSITY=5)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
NAME="${1:?구성 이름}"
D="$ROOT/models/pruned/REAP128_UD-Q4_K_XL"
BODY="$D/Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf"
TABLE="$D/Qwen4-35B-A3B-engram-IQ4_NL.gguf"
OUT="$ROOT/logs/${NAME}_smoke.txt"

if tmux ls 2>/dev/null | grep -q '^q4m_' || pgrep -f '(^|/)llama-server( |$)' >/dev/null; then
  echo "측정 또는 서버가 돌고 있어 시작하지 않는다" >&2; exit 1
fi
trap 'scripts/40_serve.sh stop' EXIT
{
  echo "# $(date '+%F %T') $NAME LOG_VERBOSITY=${LOG_VERBOSITY:-기본}"
  echo "## 기동 전 free -m"; free -m | head -2
} > "$OUT"
if [ -n "${LOG_VERBOSITY:-}" ]; then export LLAMA_ARG_LOG_VERBOSITY="$LOG_VERBOSITY"; fi
NP=4 THINK=off scripts/40_serve.sh start "$NAME" "$BODY" "$TABLE" >> "$OUT" 2>&1 || { echo "기동 실패" >> "$OUT"; exit 1; }
sleep 10
P=$(cat logs/run/server.pid)
{
  echo "## 기동 뒤 free -m"; free -m | head -2
  echo "## 서버 RSS"; grep -E 'VmRSS|VmHWM' "/proc/$P/status"
  echo "## GPU 프로세스 메모리"; nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader
  echo "## /props"; curl -s -m 5 http://127.0.0.1:8090/props | .venv/bin/python -c \
    'import sys,json;d=json.load(sys.stdin);print({k:d.get(k) for k in ["model_path","total_slots","build_info"]})'
  echo "## 요청"; curl -s -m 120 http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' \
    -d '{"messages":[{"role":"user","content":"2+3은?"}],"max_tokens":64}'; echo
  echo "## 요청 뒤 free -m"; free -m | head -2
  grep VmRSS "/proc/$P/status"
} >> "$OUT" 2>&1
echo "결과: $OUT, 서버 로그: $(cat logs/run/server_log)"

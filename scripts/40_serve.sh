#!/usr/bin/env bash
# llama-server 로 모델 하나를 띄우거나 내린다. 온도·메모리 로그를 5초 간격으로 함께 남긴다.
#
#   scripts/40_serve.sh start <구성 이름> <본체.gguf> [N-gram 테이블.gguf]
#   scripts/40_serve.sh stop
#
# 모든 구성에 같은 값을 쓴다 (업무지시서 4장 4번). 바꿀 수 있는 것은 모델 파일뿐이다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/tools/llama.cpp/build/bin/llama-server"
PORT="${PORT:-8090}"          # 8000(vLLM), 8080(챗봇), 4000(게이트웨이)과 겹치지 않는 포트
CTX="${CTX:-32768}"           # 슬롯(동시 요청) 하나의 컨텍스트
NP="${NP:-1}"                 # 동시 요청 수
SEED="${SEED:-1234}"
THINK="${THINK:-off}"         # 추론(thinking): on | off
RUN="$ROOT/logs/run"; mkdir -p "$RUN"

stop() {
  for f in server temp mem; do
    [ -f "$RUN/$f.pid" ] && kill "$(cat "$RUN/$f.pid")" 2>/dev/null || true
    rm -f "$RUN/$f.pid"
  done
  # 서버가 메모리를 돌려줄 때까지 대기
  for _ in $(seq 30); do pgrep -f "$BIN" >/dev/null || break; sleep 1; done
  echo "stopped"
}

case "${1:-}" in
  stop) stop ;;
  start)
    NAME="${2:?구성 이름}"; MODEL="${3:?본체 gguf}"; PLE="${4:-}"
    [ -f "$MODEL" ] || { echo "모델 없음: $MODEL" >&2; exit 1; }
    pgrep -f "$BIN" >/dev/null && { echo "이미 서버가 떠 있음. 먼저 stop" >&2; exit 1; }
    TS="$(date +%Y%m%d_%H%M%S)"
    LOG="$ROOT/logs/server_${NAME}_${TS}.log"
    ARGS=(-m "$MODEL" -ngl 999 -fa on --jinja
          -c $((CTX * NP)) -np "$NP"
          -ot per_layer_token_embd=CPU
          --reasoning "$THINK"
          --seed "$SEED" --temp 0
          --host 127.0.0.1 --port "$PORT" --metrics)
    [ -n "$PLE" ] && ARGS+=(--ple "$PLE")
    { echo "# $(date '+%F %T') $NAME"; echo "# $BIN ${ARGS[*]}"; } > "$LOG"
    nohup "$BIN" "${ARGS[@]}" >> "$LOG" 2>&1 &
    echo $! > "$RUN/server.pid"
    SPID=$!

    # GPU 온도 (5초 간격)
    nohup nvidia-smi --query-gpu=timestamp,temperature.gpu,utilization.gpu,power.draw \
      --format=csv -l 5 > "$ROOT/logs/temp_${NAME}_${TS}.csv" 2>/dev/null &
    echo $! > "$RUN/temp.pid"
    # 메모리 (5초 간격): 시스템 사용량(free 의 used, MiB), 가용(MiB), 서버 프로세스 RSS(MiB)
    nohup bash -c "echo 'time,used_mib,available_mib,server_rss_mib'; while kill -0 $SPID 2>/dev/null; do
        read -r used avail < <(free -m | awk '/^Mem|^메모리/ {print \$3, \$7}')
        rss=\$(awk '/VmRSS/ {printf \"%d\", \$2/1024}' /proc/$SPID/status 2>/dev/null)
        echo \"\$(date +%T),\$used,\$avail,\$rss\"; sleep 5; done" \
      > "$ROOT/logs/mem_${NAME}_${TS}.csv" 2>/dev/null &
    echo $! > "$RUN/mem.pid"

    echo -n "로딩 대기"
    until curl -sf -m 2 "http://127.0.0.1:$PORT/health" >/dev/null; do
      kill -0 "$SPID" 2>/dev/null || { echo; echo "서버가 종료됨. 로그: $LOG" >&2; tail -20 "$LOG" >&2; stop >/dev/null; exit 1; }
      echo -n .; sleep 3
    done
    echo " 준비됨"
    echo "$NAME" > "$RUN/name"; echo "$TS" > "$RUN/ts"; echo "$LOG" > "$RUN/server_log"
    echo "로그: $LOG"
    ;;
  *) sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac

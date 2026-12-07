#!/usr/bin/env bash
# Spark 화면(데스크톱)에 진행 상황 터미널을 띄운다. 읽기 전용이고 측정에는 관여하지 않는다.
#
#   scripts/90_monitor.sh          tmux 세션 monitor_q4 를 만들고(이미 있으면 그대로), 데스크톱에 터미널 창을 띄워 붙인다
#   scripts/90_monitor.sh stop     세션을 닫는다 (창도 닫힌다)
#
# 위 칸: scripts/status.sh 를 2초마다 갱신. 아래 칸: 가장 최근 파이프라인 로그를 따라 읽는다.
# 원격에서 보려면: tmux attach -t monitor_q4
# 세션 이름을 q4 로 시작하지 않게 한 이유: status.sh 와 다운로드 스크립트가 q4* 세션을 "작업 중"으로 본다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
S=monitor_q4
if [ "${1:-}" = stop ]; then tmux kill-session -t "$S" 2>/dev/null; echo "닫음"; exit 0; fi

if ! tmux has-session -t "$S" 2>/dev/null; then
  tmux new-session -d -s "$S" -x 160 -y 50 "watch -n 2 -t scripts/status.sh"
  tmux split-window -t "$S" -v -l 14 \
    "while true; do f=\$(ls -t logs/*_pipeline.log logs/download_stage*.log logs/ppl_*.log 2>/dev/null | head -1); echo \"== \$f\"; timeout 300 tail -n 12 -F \"\$f\" 2>/dev/null | tr '\r' '\n' | cut -c1-200; done"
  tmux select-pane -t "$S".0
fi

# 데스크톱 세션(X11)이 있으면 그 화면에 창을 띄운다. 이미 붙어 있는 창이 있으면 또 띄우지 않는다.
if [ "$(tmux list-clients -t "$S" 2>/dev/null | wc -l)" -gt 0 ]; then echo "이미 창이 붙어 있음 ($S)"; exit 0; fi
U=$(id -u)
DISP=$(ls /tmp/.X11-unix 2>/dev/null | sed -n 's/^X/:/p' | tail -1)
XAUTH=$(ls /run/user/$U/gdm/Xauthority "$HOME/.Xauthority" 2>/dev/null | head -1)
if [ -n "$DISP" ] && command -v gnome-terminal >/dev/null; then
  DISPLAY="$DISP" XAUTHORITY="$XAUTH" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$U/bus" \
    gnome-terminal --title "Qwen4 진행 상황" --geometry 160x50 -- tmux attach -t "$S" \
    && echo "데스크톱($DISP)에 터미널을 띄움" || echo "터미널을 띄우지 못함. tmux attach -t $S 로 볼 수 있음"
else
  echo "데스크톱 세션 없음. tmux attach -t $S 로 볼 수 있음"
fi

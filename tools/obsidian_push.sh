#!/usr/bin/env bash
# obsidian_out/ 의 새 노트(.md)를 Google Drive 안 옵시디언 볼트로 올린다.
# - 마지막 업로드 이후 새로 생긴 .md 가 없으면 네트워크 접속 없이 바로 끝난다.
# - 볼트에 이미 있는 노트는 덮어쓰지 않는다(--ignore-existing). 삭제도 하지 않는다.
# - 실패해도 종료 코드 0 을 돌려 git push 를 막지 않는다.
set -u
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
SRC="$ROOT/obsidian_out"
DEST='gdrive:DriveSyncFiles(Obsidian)/pyo'    # rclone 리모트 이름:볼트 경로
STATE="$ROOT/.git"; [ -d "$STATE" ] || STATE="$ROOT"
STAMP="$STATE/obsidian_push.stamp"
LOG="$STATE/obsidian_push.log"

[ -d "$SRC" ] || exit 0
if [ -f "$STAMP" ] && [ -z "$(find "$SRC" -name '*.md' -newer "$STAMP" -print -quit)" ]; then
  exit 0
fi
if ! command -v rclone >/dev/null 2>&1; then
  echo "옵시디언: rclone 이 설치되어 있지 않아 건너뜀" >&2
  exit 0
fi

touch "$STAMP.new"
echo "$(date '+%F %T') 업로드 시작" >> "$LOG"
if rclone copy "$SRC" "$DEST" --include '*.md' --ignore-existing -v >> "$LOG" 2>&1; then
  mv "$STAMP.new" "$STAMP"
  echo "옵시디언: 새 노트를 볼트에 올림"
else
  rm -f "$STAMP.new"
  echo "옵시디언: 업로드 실패 (로그: $LOG)" >&2
fi
exit 0

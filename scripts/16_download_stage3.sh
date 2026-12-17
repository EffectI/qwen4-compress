#!/usr/bin/env bash
# 3단계 대안: 공개된 가지치기본(층당 전문가 128개, 4비트 GGUF)과 Unsloth N-gram 테이블을 curl 로 받고,
# 측정이 없을 때 sha256 을 공개값과 대조한다.
# 승인된 범위 (지휘 지시, 2026-12-16 사용자 승인). 이 목록 밖의 파일은 받지 않는다.
#   anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF @ 6a2056d3cc1dee2f8c9c43be7d8b9d5fb217b9f2
#     Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf (본체)
#     README.md, MANIFEST.sha256, LICENSE, eval/provenance.json, eval/dflash.json, selections/qwen4-reap50.json
#   unsloth/Qwen4-35B-A3B-GGUF @ 85a51187d937d87d799be9a10fa30732ee31432c
#     engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file → Qwen4-35B-A3B-engram-IQ4_NL.gguf 로 저장 (바이트는 그대로)
#       (55_run_record.py 가 본체 폴더의 *.gguf 를 모두 모델 파일로 기록하므로 확장자를 .gguf 로 둔다)
#     engram/README.md, engram/set_split.py (참고용 보관만, 실행하지 않는다)
# 속도 제한 없음 (2026-12-16 사용자 해제).
# 측정(llama-server / llama-perplexity / q4m_ tmux 세션)이 돌고 가용 메모리가 20GB 아래면 받기를 멈추고 기다린다.
# 네트워크 오류: 30초 뒤 이어받기. 같은 파일에서 크기가 늘지 않은 실패가 3번 연속이면 STAGE3_FAIL 로 멈춘다.
#
# 사용 (tmux 안에서):
#   tmux new-session -d -s q4dl_stage3 "scripts/16_download_stage3.sh"
# 로그: logs/download_stage3.log (표시 줄: DOWNLOADED, ALL_DOWNLOADED, HASH_OK, HASH_MISMATCH, STAGE3_DONE, STAGE3_FAIL)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

A_REPO=anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF
A_REV=6a2056d3cc1dee2f8c9c43be7d8b9d5fb217b9f2
A_TSV="$ROOT/results/anikjha_gguf_files.tsv"
U_REPO=unsloth/Qwen4-35B-A3B-GGUF
U_REV=85a51187d937d87d799be9a10fa30732ee31432c
U_TSV="$ROOT/results/unsloth_gguf_files.tsv"
DEST="$ROOT/models/pruned/REAP128_UD-Q4_K_XL"
A_SRC="$DEST/source/anik-jha_Qwen4-35B-A3B-16GB-DFlash-GGUF"
U_SRC="$DEST/source/unsloth_Qwen4-35B-A3B-GGUF"
GIT_COPY="$ROOT/research/sources/anik-jha_REAP128"
MIN_AVAIL_GB=20
LOG="$ROOT/logs/download_stage3.log"

# 받을 파일: 저장소 | 커밋 | 공개 목록 | 저장소 안 경로 | 저장 경로
FILES=(
  "$A_REPO|$A_REV|$A_TSV|README.md|$A_SRC/README.md"
  "$A_REPO|$A_REV|$A_TSV|MANIFEST.sha256|$A_SRC/MANIFEST.sha256"
  "$A_REPO|$A_REV|$A_TSV|LICENSE|$A_SRC/LICENSE"
  "$A_REPO|$A_REV|$A_TSV|eval/provenance.json|$A_SRC/eval/provenance.json"
  "$A_REPO|$A_REV|$A_TSV|eval/dflash.json|$A_SRC/eval/dflash.json"
  "$A_REPO|$A_REV|$A_TSV|selections/qwen4-reap50.json|$A_SRC/selections/qwen4-reap50.json"
  "$U_REPO|$U_REV|$U_TSV|engram/README.md|$U_SRC/engram/README.md"
  "$U_REPO|$U_REV|$U_TSV|engram/set_split.py|$U_SRC/engram/set_split.py"
  "$A_REPO|$A_REV|$A_TSV|Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf|$DEST/Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf"
  "$U_REPO|$U_REV|$U_TSV|engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file|$DEST/Qwen4-35B-A3B-engram-IQ4_NL.gguf"
)

ts() { date '+%F %T'; }
mkdir -p "$ROOT/logs"
exec >> "$LOG" 2>&1

measuring() {
  tmux ls 2>/dev/null | grep -q '^q4m_' && return 0
  pgrep -f '(^|/)llama-server( |$)' >/dev/null && return 0
  pgrep -f '(^|/)llama-perplexity( |$)' >/dev/null && return 0
  return 1
}
avail_gb() { awk '/^MemAvailable:/ {printf "%d", $2/1048576}' /proc/meminfo; }
must_pause() { measuring && [ "$(avail_gb)" -lt "$MIN_AVAIL_GB" ]; }
fsize() { stat -c %s "$1" 2>/dev/null || echo 0; }
pub() { awk -F'\t' -v f="$2" -v c="$3" '!/^#/ && $4==f {print $c}' "$1"; }  # $1 목록, $2 경로, c=2 크기
fail() { echo "[$(ts)] STAGE3_FAIL: $*"; exit 1; }

echo "[$(ts)] 3단계 대안 받기 시작 (출처 $A_REPO@$A_REV, $U_REPO@$U_REV)"
df -h "$ROOT" | tail -1

# 공개 목록의 커밋이 고정한 커밋과 같은지 확인
grep -q "commit=$A_REV" "$A_TSV" || fail "$A_TSV 의 커밋이 $A_REV 가 아니다"
grep -q "commit=$U_REV" "$U_TSV" || fail "$U_TSV 의 커밋이 $U_REV 가 아니다"

total_need=0
for e in "${FILES[@]}"; do
  IFS='|' read -r repo rev tsv rel out <<< "$e"
  size=$(pub "$tsv" "$rel" 2)
  [ -n "$size" ] || fail "$repo 공개 목록에 $rel 이 없다"
  [ -f "$out" ] && [ "$(fsize "$out")" = "$size" ] && continue
  total_need=$((total_need + size - $(fsize "$out.part")))
done
mkdir -p "$DEST"
free_b=$(df -B1 --output=avail "$DEST" | tail -1 | tr -d ' ')
echo "[$(ts)] 받을 파일 ${#FILES[@]}개, 남은 바이트 $total_need, 디스크 여유 $free_b"
[ "$free_b" -gt $((total_need + 50 * 1024 * 1024 * 1024)) ] || fail "디스크 여유 부족 (필요 $total_need + 50GB 여유)"

download() {  # $1 저장소 $2 커밋 $3 저장소 안 경로 $4 저장 경로 $5 공개 크기
  local repo=$1 rev=$2 rel=$3 out=$4 size=$5 part="$4.part" nofail=0 last_size url
  url="https://huggingface.co/$repo/resolve/$rev/$rel"
  mkdir -p "$(dirname "$out")"
  if [ -f "$out" ] && [ "$(fsize "$out")" = "$size" ]; then echo "[$(ts)] $rel: 이미 받음"; return 0; fi
  echo "[$(ts)] === $repo/$rel 받기 ($size 바이트) → $out ==="
  last_size=$(fsize "$part")
  local t_start; t_start=$(date +%s); local b_start=$last_size
  while :; do
    local cur; cur=$(fsize "$part")
    if [ "$cur" = "$size" ]; then
      mv "$part" "$out"
      local dt=$(( $(date +%s) - t_start )); [ "$dt" -lt 1 ] && dt=1
      echo "[$(ts)] $rel: 크기 일치 ($size), 이름 바꿈. 걸린 시간 ${dt}초, 평균 $(( (size - b_start) / dt / 1048576 )) MiB/s"
      return 0
    fi
    [ "$cur" -gt "$size" ] && { echo "[$(ts)] $rel: .part 크기($cur)가 공개 크기($size)보다 크다"; return 1; }

    if must_pause; then
      echo "[$(ts)] 측정 중이고 가용 메모리 $(avail_gb)GB < ${MIN_AVAIL_GB}GB → 받기를 멈추고 기다린다"
      while must_pause; do sleep 30; done
      echo "[$(ts)] 받기 다시 시작 (가용 메모리 $(avail_gb)GB)"
    fi

    echo "[$(ts)] curl 시작: 제한 없음, 이어받기 위치 $cur"
    curl -sS -L --fail -C - -A curl --speed-limit 1024 --speed-time 300 -o "$part" "$url" &
    local pid=$! paused=0 tick=0 prevb=$cur
    while kill -0 "$pid" 2>/dev/null; do
      sleep 5; tick=$((tick + 5))
      if must_pause; then paused=1; kill "$pid" 2>/dev/null; break; fi
      if [ $((tick % 60)) = 0 ]; then
        local b; b=$(fsize "$part")
        echo "[$(ts)] 진행 $rel: $b / $size 바이트 ($((b * 100 / size))%), $(( (b - prevb) / 60 / 1048576 )) MiB/s"
        prevb=$b
      fi
    done
    wait "$pid"; local rc=$?
    cur=$(fsize "$part")
    if [ "$paused" = 1 ]; then echo "[$(ts)] 측정·메모리 조건으로 curl 을 멈춤 ($cur 바이트)"; continue; fi
    if [ "$cur" = "$size" ]; then continue; fi
    if [ "$cur" -gt "$last_size" ]; then nofail=0; else nofail=$((nofail + 1)); fi
    last_size=$cur
    echo "[$(ts)] curl 실패 rc=$rc ($cur 바이트, 진전 없는 연속 실패 $nofail/3)"
    [ "$nofail" -ge 3 ] && return 1
    sleep 30
  done
}

for e in "${FILES[@]}"; do
  IFS='|' read -r repo rev tsv rel out <<< "$e"
  download "$repo" "$rev" "$rel" "$out" "$(pub "$tsv" "$rel" 2)" || fail "$rel 받기 실패 (위 curl 오류 줄)"
  echo "[$(ts)] DOWNLOADED: $rel"
done
echo "[$(ts)] ALL_DOWNLOADED"

# 작은 파일 일부를 Git 에 남도록 복사
mkdir -p "$GIT_COPY/eval" "$GIT_COPY/selections"
cp "$A_SRC/selections/qwen4-reap50.json" "$GIT_COPY/selections/"
cp "$A_SRC/eval/provenance.json" "$GIT_COPY/eval/"
cp "$A_SRC/MANIFEST.sha256" "$A_SRC/README.md" "$GIT_COPY/"
echo "[$(ts)] 작은 파일 복사: $GIT_COPY"

# ---- 해시 확인 (측정이 없을 때만: 30초 간격 두 번 연속 측정 없음) ----
wait_idle() {
  local ok=0 said=0
  while [ "$ok" -lt 2 ]; do
    if measuring; then
      ok=0; [ "$said" = 0 ] && { echo "[$(ts)] 측정 중이라 해시 계산을 미룬다 (30초마다 확인)"; said=1; }
    else ok=$((ok + 1)); fi
    [ "$ok" -lt 2 ] && sleep 30
  done
}
wait_idle
echo "[$(ts)] === 해시 계산 ==="
if .venv/bin/python scripts/11_verify_hashes.py "$DEST" --published "$A_TSV" --published "$U_TSV" \
     --alias "Qwen4-35B-A3B-engram-IQ4_NL.gguf=engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file"; then
  echo "[$(ts)] HASH_OK: REAP128_UD-Q4_K_XL"
  echo "[$(ts)] STAGE3_DONE: 받기와 해시 대조 모두 끝남 (공개값과 일치)"
else
  echo "[$(ts)] HASH_MISMATCH: REAP128_UD-Q4_K_XL"
  fail "해시 불일치가 있다 (위 줄). 파일은 그대로 둔다"
fi

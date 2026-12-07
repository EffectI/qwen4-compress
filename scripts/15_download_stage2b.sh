#!/usr/bin/env bash
# 2단계 후속 측정(B)용 더 작은 공개 양자화본 6개를 curl 로 받고, 측정이 없을 때 해시를 공개값과 대조한다.
# 승인된 범위 (2026-12-07 사용자 승인 "A, D 먼저 진행하고 B 진행해"):
#   unsloth/Qwen4-35B-A3B-GGUF 커밋 85a51187d937d87d799be9a10fa30732ee31432c 의
#   UD-IQ2_M, UD-IQ2_S, UD-IQ2_XS, UD-IQ2_XXS, UD-IQ1_M, UD-IQ1_S 의 첫 조각(-00001-of-00002.gguf)만.
#   두 번째 조각은 공개 sha256 이 이미 받아 확인한 UD-Q2_K_XL 의 두 번째 조각과 같으면 하드링크로 만든다
#   (다르면 그 구성만 두 번째 조각도 받는다).
#
# 속도 제한 (사용자 지시): 한국 시간 평일(월~금) 09:00~18:00 에는 --limit-rate 8M, 그 밖과 주말은 제한 없음.
#   ALWAYS_LIMIT=1 을 주면 시간대와 관계없이 항상 8M 로 제한한다.
#   curl 한 번에 속도가 고정되므로 다음 전환 시각까지 --max-time 으로 끊고 그 시간대 설정으로 이어받는다.
# 측정(llama-server / llama-perplexity / q4m_ tmux 세션)이 돌고 가용 메모리가 20GB 아래면 받기를 멈추고 기다린다.
# 네트워크 오류: 30초 뒤 이어받기. 같은 파일에서 크기가 늘지 않은 실패가 3번 연속이면 STAGE2B_FAIL 로 멈춘다.
#
# 사용 (tmux 안에서):
#   tmux new-session -d -s q4dl_stage2b "scripts/15_download_stage2b.sh"
#   scripts/15_download_stage2b.sh --selftest     시간대 판단 함수 시험 (받지 않음)
# 로그: logs/download_stage2b.log (표시 줄: DOWNLOADED, ALL_DOWNLOADED, HASH_OK, HASH_MISMATCH, STAGE2B_DONE, STAGE2B_FAIL)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

REPO=unsloth/Qwen4-35B-A3B-GGUF
REV=85a51187d937d87d799be9a10fa30732ee31432c
BASE_URL="https://huggingface.co/$REPO/resolve/$REV"
DEST="$ROOT/models/Qwen4-35B-A3B-GGUF"
TSV="$ROOT/results/unsloth_gguf_files.tsv"
HASHES="$ROOT/results/model_hashes.tsv"
QUANTS=(UD-IQ2_M UD-IQ2_S UD-IQ2_XS UD-IQ2_XXS UD-IQ1_M UD-IQ1_S)
REF_SECOND="UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00002-of-00002.gguf"
RATE=8M
MIN_AVAIL_GB=20
LOG="$ROOT/logs/download_stage2b.log"

ts() { date '+%F %T'; }

# ---- 시간대 판단 (인자: epoch 초) ----
is_limited() {  # 한국 시간 평일 09:00~18:00 이면 0(참)
  local e=$1 dow hm
  [ "${ALWAYS_LIMIT:-0}" = 1 ] && return 0      # 시간대와 관계없이 항상 제한 (2026-12-07 사용자 요청)
  dow=$(TZ=Asia/Seoul date -d "@$e" +%u)
  hm=$((10#$(TZ=Asia/Seoul date -d "@$e" +%H%M)))
  [ "$dow" -le 5 ] && [ "$hm" -ge 900 ] && [ "$hm" -lt 1800 ]
}
next_switch() {  # 상태(제한/무제한)가 바뀌는 다음 시각의 epoch
  local e=$1 cur d day t c
  if is_limited "$e"; then cur=1; else cur=0; fi
  for d in 0 1 2 3 4 5 6 7 8; do
    day=$(TZ=Asia/Seoul date -d "@$((e + d * 86400))" +%F)
    for t in 09:00 18:00; do
      c=$(TZ=Asia/Seoul date -d "$day $t" +%s)
      [ "$c" -gt "$e" ] || continue
      if is_limited "$c"; then [ "$cur" = 1 ] && continue; else [ "$cur" = 0 ] && continue; fi
      echo "$c"; return 0
    done
  done
  echo $((e + 86400))
}

if [ "${1:-}" = --selftest ]; then
  for s in "2026-12-07 08:59:59" "2026-12-07 09:00:00" "2026-12-07 17:59:59" "2026-12-07 18:00:00" \
           "2026-12-07 20:40:00" "2026-12-11 18:00:00" "2026-12-11 20:00:00" "2026-12-12 10:00:00" \
           "2026-12-13 23:59:59" "2026-12-14 09:00:00"; do
    e=$(TZ=Asia/Seoul date -d "$s" +%s)
    if is_limited "$e"; then z=제한; else z=무제한; fi
    n=$(next_switch "$e")
    printf 'KST %s (%s) -> %s, 다음 전환 KST %s (UTC %s)\n' "$s" "$(TZ=Asia/Seoul date -d "@$e" +%a)" "$z" \
      "$(TZ=Asia/Seoul date -d "@$n" '+%F %a %T')" "$(TZ=UTC date -d "@$n" '+%F %a %T')"
  done
  exit 0
fi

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
pub() { awk -F'\t' -v f="$1" -v c="$2" '!/^#/ && $4==f {print $c}' "$TSV"; }  # c=2 크기, c=3 sha256

fail() { echo "[$(ts)] STAGE2B_FAIL: $*"; exit 1; }

echo "[$(ts)] 2단계 후속(B) 받기 시작: ${QUANTS[*]} (출처 $REPO@$REV)"
df -h "$ROOT" | tail -1

# ---- 두 번째 조각: 공개 sha256 대조 후 하드링크 ----
ref_sha=$(pub "$REF_SECOND" 3); ref_size=$(pub "$REF_SECOND" 2)
ref_rec=$(awk -F'\t' -v f="$REF_SECOND" '$1==f' "$HASHES")
ref_ok=0
if [ -n "$ref_sha" ] && [ "$ref_rec" = "$REF_SECOND	$ref_size	$ref_sha	yes" ] && [ "$(fsize "$DEST/$REF_SECOND")" = "$ref_size" ]; then
  ref_ok=1
  echo "[$(ts)] 기준 두 번째 조각 $REF_SECOND: 공개 sha256 $ref_sha, model_hashes.tsv 일치 기록 있음"
else
  echo "[$(ts)] 기준 두 번째 조각의 일치 기록을 찾지 못함 → 하드링크하지 않고 두 번째 조각도 받는다"
fi

ORDERED=()  # 구성 순서대로 첫 조각, 필요하면 그 뒤에 두 번째 조각
for q in "${QUANTS[@]}"; do
  first="$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf"
  second="$q/Qwen4-35B-A3B-$q-00002-of-00002.gguf"
  [ -n "$(pub "$first" 3)" ] || fail "$first 가 공개 목록에 없다"
  mkdir -p "$DEST/$q"
  ORDERED+=("$first")
  s_sha=$(pub "$second" 3); s_size=$(pub "$second" 2)
  if [ "$ref_ok" = 1 ] && [ "$s_sha" = "$ref_sha" ] && [ "$s_size" = "$ref_size" ]; then
    if [ -e "$DEST/$second" ]; then
      if [ "$DEST/$second" -ef "$DEST/$REF_SECOND" ]; then
        echo "[$(ts)] $second: 이미 하드링크됨"
      else
        echo "[$(ts)] $second: 하드링크가 아닌 파일이 이미 있음 → 그대로 두고 해시 확인에 맡긴다"
      fi
    else
      ln "$DEST/$REF_SECOND" "$DEST/$second" || fail "$second 하드링크 실패"
      echo "[$(ts)] $second: sha256 이 기준과 같아 하드링크 (inode $(stat -c %i "$DEST/$second"))"
    fi
  else
    echo "[$(ts)] $second: sha256 이 기준과 다르다(${s_sha:-없음}) → 받는다"
    ORDERED+=("$second")
  fi
done

total_need=0
for f in "${ORDERED[@]}"; do total_need=$((total_need + $(pub "$f" 2) - $(fsize "$DEST/$f.part"))); done
free_b=$(df -B1 --output=avail "$DEST" | tail -1 | tr -d ' ')
echo "[$(ts)] 받을 파일 ${#ORDERED[@]}개, 남은 바이트 $total_need, 디스크 여유 $free_b"
[ "$free_b" -gt $((total_need + 50 * 1024 * 1024 * 1024)) ] || fail "디스크 여유 부족 (필요 $total_need + 50GB 여유)"

# ---- 받기 ----
download() {  # $1 = 저장소 안 경로
  local rel=$1 out="$DEST/$1" part="$DEST/$1.part" size nofail=0 last_size
  size=$(pub "$rel" 2)
  if [ -f "$out" ] && [ "$(fsize "$out")" = "$size" ]; then echo "[$(ts)] $rel: 이미 받음"; return 0; fi
  echo "[$(ts)] === $rel 받기 ($size 바이트) ==="
  last_size=$(fsize "$part")
  while :; do
    local cur; cur=$(fsize "$part")
    if [ "$cur" = "$size" ]; then mv "$part" "$out"; echo "[$(ts)] $rel: 크기 일치 ($size), 이름 바꿈"; return 0; fi
    [ "$cur" -gt "$size" ] && { echo "[$(ts)] $rel: .part 크기($cur)가 공개 크기($size)보다 크다"; return 1; }

    if must_pause; then
      echo "[$(ts)] 측정 중이고 가용 메모리 $(avail_gb)GB < ${MIN_AVAIL_GB}GB → 받기를 멈추고 기다린다"
      while must_pause; do sleep 30; done
      echo "[$(ts)] 받기 다시 시작 (가용 메모리 $(avail_gb)GB)"
    fi

    local now sw maxt rate_args zone
    now=$(date +%s); sw=$(next_switch "$now"); maxt=$((sw - now)); [ "$maxt" -lt 1 ] && maxt=1
    if is_limited "$now"; then rate_args=(--limit-rate "$RATE"); zone="제한 $RATE/s"; else rate_args=(); zone="제한 없음"; fi
    echo "[$(ts)] curl 시작: $zone, 다음 전환 $(TZ=Asia/Seoul date -d "@$sw" '+%F %a %H:%M KST') (최대 ${maxt}초), 이어받기 위치 $cur"
    curl -sS -L --fail -C - -A curl "${rate_args[@]}" --max-time "$maxt" \
         --speed-limit 1024 --speed-time 300 -o "$part" "$BASE_URL/$rel" &
    local pid=$! t0 prev paused=0 tick=0 prevb
    prevb=$cur; t0=$(date +%s)
    while kill -0 "$pid" 2>/dev/null; do
      sleep 5; tick=$((tick + 5))
      if must_pause; then paused=1; kill "$pid" 2>/dev/null; break; fi
      if [ $((tick % 60)) = 0 ]; then
        local b; b=$(fsize "$part")
        echo "[$(ts)] 진행 $rel: $b / $size 바이트 ($((b * 100 / size))%), $(( (b - prevb) / 60 / 1048576 )) MB/s, $zone"
        prevb=$b
      fi
    done
    wait "$pid"; local rc=$?
    now=$(date +%s); cur=$(fsize "$part")
    if [ "$paused" = 1 ]; then echo "[$(ts)] 측정·메모리 조건으로 curl 을 멈춤 ($cur 바이트)"; continue; fi
    if [ "$cur" = "$size" ]; then continue; fi
    if [ "$rc" = 28 ] && [ "$now" -ge $((sw - 5)) ]; then
      echo "[$(ts)] 시간대 전환 시각 도달 → 새 시간대 설정으로 이어받는다 ($cur 바이트)"; continue
    fi
    if [ "$cur" -gt "$last_size" ]; then nofail=0; else nofail=$((nofail + 1)); fi
    last_size=$cur
    echo "[$(ts)] curl 실패 rc=$rc ($cur 바이트, 진전 없는 연속 실패 $nofail/3)"
    [ "$nofail" -ge 3 ] && return 1
    sleep 30
  done
}

for f in "${ORDERED[@]}"; do
  download "$f" || fail "$f 받기 실패 (위 curl 오류 줄)"
  q=${f%%/*}
  # 그 구성에 받을 파일이 더 남아 있지 않으면 구성 단위 완료 표시
  more=0; for g in "${ORDERED[@]}"; do case "$g" in "$q"/*) [ -f "$DEST/$g" ] || more=1;; esac; done
  [ "$more" = 0 ] && echo "[$(ts)] DOWNLOADED: $q"
done
echo "[$(ts)] ALL_DOWNLOADED"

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
bad=0
for q in "${QUANTS[@]}"; do
  wait_idle
  echo "[$(ts)] === $q 해시 계산 ==="
  if .venv/bin/python scripts/11_verify_hashes.py "models/Qwen4-35B-A3B-GGUF/$q"; then
    echo "[$(ts)] HASH_OK: $q"
  else
    echo "[$(ts)] HASH_MISMATCH: $q"; bad=1
  fi
done
if [ "$bad" = 0 ]; then
  echo "[$(ts)] STAGE2B_DONE: ${QUANTS[*]} 받기와 해시 대조 모두 끝남 (공개값과 일치)"
else
  fail "해시 불일치가 있다 (위 HASH_MISMATCH 줄). 파일은 그대로 둔다"
fi

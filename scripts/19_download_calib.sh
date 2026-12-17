#!/usr/bin/env bash
# 가지치기 보정(전문가 사용 통계)용 한국어 웹 텍스트를 받는다 (2026-12-17 사용자 승인).
# 승인 범위: HuggingFaceFW/fineweb-2 의 kor_Hang test 분할(data/kor_Hang/test/, 약 54MB, odc-by) 만.
# 저장소 커밋을 고정해 받고, 파일별 크기·sha256 을 공개값(LFS oid)과 대조해 calib/sources.tsv 에 적는다.
# 합계가 200MB 를 넘으면 받지 않고 멈춘다.
# 사용: scripts/19_download_calib.sh [커밋 해시]   (생략하면 아래 고정값)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="HuggingFaceFW/fineweb-2"
REV="${1:-af9c13333eb981300149d5ca60a8e9d659b276b9}"   # 2026-12-17 조회한 main 의 커밋
SUBDIR="data/kor_Hang/test"
DEST="$ROOT/calib/data/fineweb2_kor_Hang_test"
SOURCES="$ROOT/calib/sources.tsv"
MAX_BYTES=200000000

mkdir -p "$DEST" "$ROOT/calib"
LIST="$(mktemp)"
trap 'rm -f -- "$LIST"' EXIT

# 1) 고정 커밋에서 파일 목록·크기·sha256 조회 (메타데이터만)
curl -fsS -A curl "https://huggingface.co/api/datasets/$REPO/tree/$REV/$SUBDIR" \
  | python3 -I -c '
import json, sys
for e in json.load(sys.stdin):
    if e.get("type") != "file":
        continue
    lfs = e.get("lfs") or {}
    print(e["path"], e["size"], lfs.get("oid", ""), sep="\t")
' > "$LIST"

echo "== 파일 목록 (rev=$REV)"
cat "$LIST"
TOTAL=$(awk -F'\t' '{s+=$2} END{print s+0}' "$LIST")
echo "합계: $TOTAL bytes"
[ -s "$LIST" ] || { echo "실패: 파일 목록이 비었음" >&2; exit 1; }
if [ "$TOTAL" -gt "$MAX_BYTES" ]; then
  echo "중단: 합계 $TOTAL bytes 가 한도 $MAX_BYTES 를 넘음 (승인 범위와 크게 다름)" >&2
  exit 2
fi
AVAIL=$(df -B1 --output=avail "$DEST" | tail -1)
[ "$AVAIL" -gt $((TOTAL * 4)) ] || { echo "중단: 디스크 여유 부족 ($AVAIL bytes)" >&2; exit 3; }

# 2) 받기와 대조
START=$(date +%s)
printf 'repo\trevision\tpath\tlocal_path\tbytes\tsha256\tsha256_published\tmatch\tlicense\tdownloaded_at\n' > "$SOURCES"
while IFS=$'\t' read -r path size oid; do
  name="$(basename "$path")"
  out="$DEST/$name"
  if [ -f "$out" ] && [ "$(stat -c %s "$out")" = "$size" ]; then
    echo "이미 있음: $out"
  else
    curl -fL --retry 3 -A curl -o "$out.part" "https://huggingface.co/datasets/$REPO/resolve/$REV/$path"
    mv -- "$out.part" "$out"
  fi
  got_size=$(stat -c %s "$out")
  got_sha=$(sha256sum "$out" | cut -d' ' -f1)
  match=no
  [ "$got_sha" = "$oid" ] && [ "$got_size" = "$size" ] && match=yes
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$REPO" "$REV" "$path" \
    "calib/data/fineweb2_kor_Hang_test/$name" "$got_size" "$got_sha" "$oid" "$match" "odc-by" \
    "$(date -u '+%FT%TZ')" >> "$SOURCES"
  echo "$name size=$got_size sha256=$got_sha match=$match"
  [ "$match" = yes ] || { echo "중단: 해시·크기 불일치 $name" >&2; exit 4; }
done < "$LIST"
echo "걸린 시간: $(( $(date +%s) - START )) 초"
cat "$SOURCES"

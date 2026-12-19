#!/usr/bin/env bash
# 가지치기 보정(전문가 사용 통계)용 수학·코드 글을 받는다 (2026-12-19 사용자 승인).
# 승인 범위 (이 밖의 파일은 받지 않는다):
#   microsoft/orca-math-word-problems-200k : data/train-00000-of-00001.parquet        (약 84.2MB, mit)
#   google-research-datasets/mbpp          : full/*.parquet, sanitized/*.parquet       (약 0.4MB, cc-by-4.0)
#   code-search-net/code_search_net        : python/test-00000-of-00001.parquet        (약 28.7MB, other)
# 저장소 커밋을 고정해 받고, 파일별 크기·sha256 을 공개값(LFS oid)과 대조한다.
# 예상 크기와 20% 넘게 다르거나 gated 이면 받지 않고 멈춘다.
# 기록은 calib/downloads_20261219.tsv (calib/sources.tsv 는 건드리지 않는다).
# 방식은 scripts/19_download_calib.sh 와 같다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_TSV="$ROOT/calib/downloads_20261219.tsv"

# repo  revision(2026-12-19 조회한 main 의 커밋)  하위 폴더  파일 이름 패턴  짧은 이름  예상 합계 bytes  라이선스(카드)
SPECS=$(cat <<'EOF'
microsoft/orca-math-word-problems-200k	29255d1770cc4eac66e5e7fa378cba542c026350	data	^data/train-00000-of-00001\.parquet$	orca_math	84200000	mit
google-research-datasets/mbpp	4bb6404fdc6cacfda99d4ac4205087b89d32030c	full	^full/[^/]+\.parquet$	mbpp	200000	cc-by-4.0
google-research-datasets/mbpp	4bb6404fdc6cacfda99d4ac4205087b89d32030c	sanitized	^sanitized/[^/]+\.parquet$	mbpp	115000	cc-by-4.0
code-search-net/code_search_net	bd0cf261e357a3eb5c8fba490d23ec1a1cd59555	python	^python/test-00000-of-00001\.parquet$	codesearchnet_python	28700000	other (카드: 예제별 원 저장소 라이선스를 따름)
EOF
)

LIST="$(mktemp)"
trap 'rm -f -- "$LIST"' EXIT

# 1) gated 확인, 고정 커밋에서 파일 목록·크기·sha256 조회 (메타데이터만)
while IFS=$'\t' read -r repo rev sub pat short expect lic; do
  gated=$(curl -fsS -A curl "https://huggingface.co/api/datasets/$repo" \
    | python3 -I -c 'import json,sys; d=json.load(sys.stdin); print(d.get("gated"))')
  [ "$gated" = "False" ] || { echo "중단: $repo gated=$gated" >&2; exit 5; }
  curl -fsS -A curl "https://huggingface.co/api/datasets/$repo/tree/$rev/$sub" \
    | python3 -I -c '
import json, re, sys
repo, rev, pat, short, expect, lic = sys.argv[1:]
rows = [e for e in json.load(sys.stdin) if e.get("type") == "file" and re.search(pat, e["path"])]
total = sum(e["size"] for e in rows)
if not rows or abs(total - int(expect)) > 0.2 * int(expect):
    sys.exit(f"중단: {repo} {pat} 합계 {total} bytes 가 예상 {expect} 와 20% 넘게 다름")
for e in rows:
    print(repo, rev, e["path"], e["size"], (e.get("lfs") or {}).get("oid", ""), short, lic, sep="\t")
' "$repo" "$rev" "$pat" "$short" "$expect" "$lic" >> "$LIST"
done <<< "$SPECS"

echo "== 받을 파일"
cat "$LIST"
TOTAL=$(awk -F'\t' '{s+=$4} END{print s+0}' "$LIST")
echo "합계: $TOTAL bytes"
AVAIL=$(df -B1 --output=avail "$ROOT/calib" | tail -1)
[ "$AVAIL" -gt $((TOTAL * 4)) ] || { echo "중단: 디스크 여유 부족 ($AVAIL bytes)" >&2; exit 3; }

# 2) 받기와 대조
START=$(date +%s)
printf 'repo\trevision\tpath\tlocal_path\tbytes\tsha256\tsha256_published\tmatch\tlicense\tdownloaded_at\n' > "$OUT_TSV"
while IFS=$'\t' read -r repo rev path size oid short lic; do
  rel="calib/data/$short/$path"
  out="$ROOT/$rel"
  mkdir -p "$(dirname "$out")"
  if [ -f "$out" ] && [ "$(stat -c %s "$out")" = "$size" ]; then
    echo "이미 있음: $out"
  else
    curl -fL --retry 3 -A curl -o "$out.part" "https://huggingface.co/datasets/$repo/resolve/$rev/$path"
    mv -- "$out.part" "$out"
  fi
  got_size=$(stat -c %s "$out")
  got_sha=$(sha256sum "$out" | cut -d' ' -f1)
  match=no
  [ "$got_sha" = "$oid" ] && [ "$got_size" = "$size" ] && match=yes
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$repo" "$rev" "$path" "$rel" \
    "$got_size" "$got_sha" "$oid" "$match" "$lic" "$(date -u '+%FT%TZ')" >> "$OUT_TSV"
  echo "$rel size=$got_size sha256=$got_sha match=$match"
  [ "$match" = yes ] || { echo "중단: 해시·크기 불일치 $rel" >&2; exit 4; }
done < "$LIST"
echo "걸린 시간: $(( $(date +%s) - START )) 초"
cat "$OUT_TSV"

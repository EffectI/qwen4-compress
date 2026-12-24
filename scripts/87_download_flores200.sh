#!/usr/bin/env bash
# 언어 가설 3단계 앞부분(같은 문장의 여러 언어 번역)용 FLORES-200 을 받는다 (2026-12-24 사용자 승인).
# 승인 범위 (이 밖의 파일은 받지 않는다):
#   https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz   (25,585,843 bytes, last-modified 2022-07-14, CC BY-SA 4.0)
# 서버가 알린 크기나 받은 크기가 25,585,843 이 아니면 멈춘다. 이미 받은 파일이 있으면 다시 받지 않는다.
# 공개 sha256 을 찾지 못해 크기로 대조하고, ETag 도 다시 계산해 견준다. 받은 파일의 sha256 과 서버의 ETag 를 기록에 남긴다.
# 풀기 전에 목록을 검사한다. 절대 경로, '..', 링크, 장치 파일, 중복 이름이 있으면 풀지 않고 멈춘다.
# 받은 파일 안의 스크립트는 실행하지 않는다. 내용 확인은 scripts/87_check_flores200.py.
# 기록은 calib/downloads_20261224.tsv, 같은 줄을 calib/sources.tsv 끝에 더한다 (기존 줄은 고치지 않는다).
# 방식은 scripts/19b_download_calib_code_math.sh 와 같다.
#   scripts/87_download_flores200.sh 2>&1 | tee logs/87_download_flores200.log
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
URL="https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz"
REPO="dl.fbaipublicfiles.com/nllb"
NAME="flores200_dataset.tar.gz"
EXPECT=25585843
LIC="cc-by-sa-4.0 (작업 지시에 적힌 값, 받은 파일 안에는 라이선스 문구가 없음)"
REL="calib/data/flores200/$NAME"
DEST="$ROOT/calib/data/flores200"
OUT="$ROOT/$REL"
OUT_TSV="$ROOT/calib/downloads_20261224.tsv"
SOURCES="$ROOT/calib/sources.tsv"
HEADER='repo\trevision\tpath\tlocal_path\tbytes\tsha256\tsha256_published\tmatch\tlicense\tdownloaded_at\n'
MAX_UNPACKED=1000000000   # 푼 크기 합계의 상한 (압축 폭탄 방지)

# 1) 서버가 알리는 크기·수정일·ETag 확인 (헤더만)
HDR="$(curl -fsSI -A curl "$URL" | tr -d '\r')"
field() { awk -v k="$1:" 'tolower($1)==k {sub(/^[^:]*:[ ]*/, ""); print; exit}' <<< "$HDR"; }
SRV_SIZE="$(field content-length)"; ETAG="$(field etag | tr -d '"')"; LASTMOD="$(field last-modified)"
echo "== 서버: size=$SRV_SIZE etag=$ETAG last-modified=$LASTMOD"
[ "$SRV_SIZE" = "$EXPECT" ] || { echo "중단: 서버의 크기 $SRV_SIZE 가 승인된 크기 $EXPECT 와 다름" >&2; exit 5; }

AVAIL=$(df -B1 --output=avail "$ROOT/calib" | tail -1)
[ "$AVAIL" -gt $((EXPECT * 40)) ] || { echo "중단: 디스크 여유 부족 ($AVAIL bytes)" >&2; exit 3; }

# 2) 받기와 크기 대조
START=$(date +%s)
mkdir -p "$DEST"
if [ -f "$OUT" ] && [ "$(stat -c %s "$OUT")" = "$EXPECT" ]; then
  echo "이미 있음: $OUT"
else
  [ ! -e "$OUT" ] || { echo "중단: 크기가 다른 파일이 이미 있음 $OUT" >&2; exit 4; }
  curl -fL --retry 3 -A curl -o "$OUT.part" "$URL"
  got=$(stat -c %s "$OUT.part")
  [ "$got" = "$EXPECT" ] || { echo "중단: 받은 크기 $got 가 $EXPECT 와 다름 ($OUT.part)" >&2; exit 4; }
  mv -- "$OUT.part" "$OUT"
fi
SIZE=$(stat -c %s "$OUT")
SHA=$(sha256sum "$OUT" | cut -d' ' -f1)
echo "$REL size=$SIZE sha256=$SHA match=크기만 일치"

# ETag 는 8MiB 조각마다 낸 MD5 를 이어 붙여 다시 낸 MD5 와 같다 (2026-12-24 확인).
# 맞지 않아도 서버가 조각 크기를 바꿔 다시 올린 것일 수 있어 멈추지 않고 알리기만 한다.
python3 -I - "$OUT" "$ETAG" <<'PY'
import hashlib, sys
raw = open(sys.argv[1], "rb").read()
parts = [raw[i:i + (8 << 20)] for i in range(0, len(raw), 8 << 20)]
tag = hashlib.md5(b"".join(hashlib.md5(p).digest() for p in parts)).hexdigest() + f"-{len(parts)}"
print(f"ETag 대조 (8MiB 조각): 계산 {tag}, 서버 {sys.argv[2]}, {'일치' if tag == sys.argv[2] else '불일치'}")
PY

# 3) 기록. 이미 적힌 파일이면 다시 적지 않고 해시만 대조한다
LINE="$(printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s' "$REPO" "last-modified $LASTMOD; etag $ETAG" "$NAME" "$REL" \
  "$SIZE" "$SHA" "공개값 없음" "크기만 일치" "$LIC" "$(date -u '+%FT%TZ')")"
[ -f "$OUT_TSV" ] || printf "$HEADER" > "$OUT_TSV"
[ -z "$(tail -c 1 "$SOURCES")" ] || { echo "중단: $SOURCES 끝에 줄바꿈이 없음" >&2; exit 6; }
for f in "$OUT_TSV" "$SOURCES"; do
  old="$(awk -F'\t' -v p="$REL" '$4==p {print $6; exit}' "$f")"
  if [ -z "$old" ]; then
    # 두 파일에 같은 줄이 남도록, 먼저 적힌 줄이 있으면 그 줄을 쓴다
    prev="$(awk -F'\t' -v p="$REL" '$4==p {print; exit}' "$OUT_TSV")"
    printf '%s\n' "${prev:-$LINE}" >> "$f"
  elif [ "$old" != "$SHA" ]; then
    echo "중단: $f 에 적힌 sha256($old)과 다름" >&2; exit 4
  else
    echo "이미 기록됨: $f"
  fi
done

# 4) 목록 검사 뒤 풀기. 검사와 풀기를 같은 도구(python tarfile)로 한다
python3 -I - "$OUT" "$DEST" "$MAX_UNPACKED" <<'PY'
import collections, os, sys, tarfile
src, dest, cap = sys.argv[1], os.path.realpath(sys.argv[2]), int(sys.argv[3])
with tarfile.open(src, "r:gz") as t:
    ms = t.getmembers()
    bad, seen = [], set()
    for m in ms:
        parts = m.name.split("/")
        norm = os.path.normpath(m.name)
        why = []
        if m.name.startswith("/") or "\\" in m.name or "\0" in m.name:
            why.append("절대 경로 또는 이상한 문자")
        if ".." in parts:
            why.append("..")
        if m.issym() or m.islnk():
            why.append(f"링크 -> {m.linkname}")
        elif not (m.isreg() or m.isdir()):
            why.append(f"일반 파일·폴더가 아님 (type {m.type!r})")
        if norm in seen:
            why.append("중복 이름")
        if not os.path.realpath(os.path.join(dest, norm)).startswith(dest + os.sep) and norm != ".":
            why.append("대상 폴더 밖")
        seen.add(norm)
        if why:
            bad.append((m.name, why))
    total = sum(m.size for m in ms if m.isreg())
    tops = collections.Counter(os.path.normpath(m.name).split("/")[0] for m in ms)
    dirs = collections.Counter(os.path.dirname(os.path.normpath(m.name)) for m in ms if m.isreg())
    execs = [m.name for m in ms if m.isreg() and m.mode & 0o111]
    print(f"== 목록: 항목 {len(ms)} (파일 {sum(m.isreg() for m in ms)}, 폴더 {sum(m.isdir() for m in ms)}), 푼 크기 {total} bytes")
    print("   맨 위 이름:", dict(tops))
    print("   폴더별 파일 수:", dict(dirs))
    print("   실행 권한이 있는 파일:", len(execs), execs[:5])
    if bad:
        for b in bad[:20]:
            print("   위험:", *b)
        sys.exit(f"중단: 풀지 않음. 위험한 항목 {len(bad)}개")
    if total > cap:
        sys.exit(f"중단: 풀지 않음. 푼 크기 {total} 가 상한 {cap} 을 넘음")
    clash = [n for n in tops if n == os.path.basename(src)]
    if clash:
        sys.exit(f"중단: 받은 파일과 이름이 겹침 {clash}")
    have = [n for n in tops if os.path.lexists(os.path.join(dest, n))]
    if have:
        # 이미 푼 것이 있으면 덮어쓰지 않고 크기만 대조한다
        diff = [m.name for m in ms if m.isreg() and not (
            os.path.isfile(os.path.join(dest, m.name)) and os.path.getsize(os.path.join(dest, m.name)) == m.size)]
        print(f"이미 풀려 있음: {have}, 크기가 다르거나 없는 파일 {len(diff)}개 {diff[:5]}")
        sys.exit(1 if diff else 0)
    t.extractall(dest, members=ms, filter="data")
    print("풀었음:", ", ".join(os.path.join(dest, n) for n in tops))
PY
echo "걸린 시간: $(( $(date +%s) - START )) 초"
cat "$OUT_TSV"

#!/usr/bin/env bash
# 기존 빌드 폴더(tools/llama.cpp/build)에서 llama-perplexity 타깃만 빌드한다 (2026-12-07 사용자 승인).
# 소스 커밋 변경·pull·cmake 재구성은 하지 않는다.
# 빌드 전후 build/bin/llama-server 와 build/bin/lib*.so* 의 sha256·수정 시각을 적어 비교한다.
# 로그: logs/build_perplexity_<시각>.log, 해시: logs/build_perplexity_<시각>_{before,after}.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/tools/llama.cpp"
BIN="$SRC/build/bin"
EXPECT=a105b192467c08611c1a00aec4f322bb947275ee
export PATH="/usr/local/cuda/bin:$PATH"
TS="$(date '+%Y%m%d_%H%M%S')"
LOG="$ROOT/logs/build_perplexity_$TS.log"

HEAD="$(git -C "$SRC" rev-parse HEAD)"
[ "$HEAD" = "$EXPECT" ] || { echo "커밋 불일치: $HEAD (기대 $EXPECT)" >&2; exit 1; }

snap() {  # 기존 바이너리 해시와 수정 시각
  (cd "$BIN" && for f in llama-server lib*.so*; do
     [ -e "$f" ] || continue
     if [ -L "$f" ]; then echo "$f -> $(readlink "$f")"
     else echo "$(sha256sum "$f" | cut -d' ' -f1) $(stat -c '%y' "$f") $f"; fi
   done)
}
snap > "$ROOT/logs/build_perplexity_${TS}_before.txt"

START=$(date +%s)
cmake --build "$SRC/build" --config Release --target llama-perplexity -j "$(nproc)" 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
END=$(date +%s)
echo "exit=$RC elapsed_s=$((END-START))" | tee -a "$LOG"

snap > "$ROOT/logs/build_perplexity_${TS}_after.txt"
# 새로 생긴 파일(libllama-perplexity-impl.so 등)은 비교에서 뺀다: 빌드 전에 있던 파일만 대조
if diff "$ROOT/logs/build_perplexity_${TS}_before.txt" \
        <(grep -v 'perplexity' "$ROOT/logs/build_perplexity_${TS}_after.txt"); then
  echo "기존 바이너리 변화 없음" | tee -a "$LOG"
else
  echo "경고: 기존 바이너리가 바뀌었다 (위 diff)" | tee -a "$LOG"
fi
exit "$RC"

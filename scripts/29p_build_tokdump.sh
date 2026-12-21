#!/usr/bin/env bash
# llama-tokdump 빌드 (scripts/moe_stats/tokdump.cpp). scripts/23_build_moe_stats.sh 와 같은 컴파일 정의·라이브러리 (2026-12-21).
# llama.cpp 소스와 측정용 빌드는 고치지 않는다 (전후 상태를 logs/ 에 남겨 대조). 결과: tools/moe-stats/bin/llama-tokdump
set -euo pipefail
ROOT=/home/data/qwen4-compression
LC=$ROOT/tools/llama.cpp
OUT=$ROOT/tools/moe-stats/bin
TS=$(date +%Y%m%d_%H%M%S)
snap() { (cd "$LC" && git rev-parse HEAD && git status --porcelain && sha256sum build/bin/*); }
snap > "$ROOT/logs/tokdump_build_${TS}_llama_before.txt"
g++ -std=c++17 -O3 -DNDEBUG -fPIC \
  -DGGML_BACKEND_SHARED -DGGML_SHARED -DGGML_USE_CPU -DGGML_USE_CUDA -DLLAMA_SHARED -DLLAMA_SUBPROCESS \
  -I"$LC/common" -I"$LC/vendor" -I"$LC/include" -I"$LC/ggml/include" \
  "$ROOT/scripts/moe_stats/tokdump.cpp" -o "$OUT/llama-tokdump" \
  -L"$LC/build/bin" -Wl,-rpath,"$LC/build/bin" -lllama-common -lllama -lggml -lggml-base -lpthread \
  2>&1 | tee "$ROOT/logs/tokdump_build_${TS}.log"
snap > "$ROOT/logs/tokdump_build_${TS}_llama_after.txt"
diff -q "$ROOT/logs/tokdump_build_${TS}_llama_before.txt" "$ROOT/logs/tokdump_build_${TS}_llama_after.txt" && echo "측정용 빌드 변화 없음"
sha256sum "$OUT/llama-tokdump" "$OUT/llama-moe-stats"

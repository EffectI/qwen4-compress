#!/usr/bin/env bash
# llama-moe-stats 빌드 (scripts/moe_stats/moe_stats.cpp).
# llama.cpp 소스는 고치지 않는다. 측정용 빌드(tools/llama.cpp/build)의 헤더와 공유 라이브러리를 읽기만 하고,
# 결과 바이너리는 tools/moe-stats/bin/ 에 따로 둔다. 컴파일 정의는 llama-common 타깃(build/common/.../flags.make)과 같게 맞춘다.
# 빌드 전후로 tools/llama.cpp 의 git status 와 build/bin sha256 을 logs/ 에 남겨 측정용 빌드가 그대로인지 대조한다.
set -euo pipefail
ROOT=/home/data/qwen4-compression
LC=$ROOT/tools/llama.cpp
OUT=$ROOT/tools/moe-stats/bin
TS=$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT" "$ROOT/logs"

snap() { (cd "$LC" && git rev-parse HEAD && git status --porcelain && sha256sum build/bin/*); }
snap > "$ROOT/logs/moe_stats_build_${TS}_llama_before.txt"

g++ -std=c++17 -O3 -DNDEBUG -fPIC \
  -DGGML_BACKEND_SHARED -DGGML_SHARED -DGGML_USE_CPU -DGGML_USE_CUDA -DLLAMA_SHARED -DLLAMA_SUBPROCESS \
  -I"$LC/common" -I"$LC/vendor" -I"$LC/include" -I"$LC/ggml/include" \
  "$ROOT/scripts/moe_stats/moe_stats.cpp" -o "$OUT/llama-moe-stats" \
  -L"$LC/build/bin" -Wl,-rpath,"$LC/build/bin" -lllama-common -lllama -lggml -lggml-base -lpthread \
  2>&1 | tee "$ROOT/logs/moe_stats_build_${TS}.log"

snap > "$ROOT/logs/moe_stats_build_${TS}_llama_after.txt"
if diff -q "$ROOT/logs/moe_stats_build_${TS}_llama_before.txt" "$ROOT/logs/moe_stats_build_${TS}_llama_after.txt"; then
  echo "측정용 빌드 변화 없음"
else
  echo "경고: 측정용 빌드 상태가 달라졌다"; exit 1
fi
sha256sum "$OUT/llama-moe-stats"

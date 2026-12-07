#!/usr/bin/env bash
# 2번기(spark2)에서 실행: 1번기에서 보낸 tools/llama.cpp(커밋 a105b1924)로 llama-quantize 만 빌드한다.
# 소스를 받거나 커밋을 바꾸지 않는다. cmake 캐시가 맞지 않을 때만 1번기와 같은 옵션으로 다시 configure 한다.
# 사용(1번기에서): scripts/13_send_to_spark2.sh build   또는 2번기에서 직접: bash scripts/14_spark2_build_quantize.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/tools/llama.cpp"
export PATH="/usr/local/cuda/bin:$PATH"
FLAGS=(-DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF)

echo "commit=$(git -C "$SRC" rev-parse HEAD)"
if ! cmake --build "$SRC/build" --config Release -j 20 --target llama-quantize; then
  echo "== 캐시로 빌드 실패: 같은 옵션으로 다시 configure 후 1회 재시도"
  cmake -S "$SRC" -B "$SRC/build" "${FLAGS[@]}"
  cmake --build "$SRC/build" --config Release -j 20 --target llama-quantize
fi
ls -la "$SRC/build/bin/llama-quantize"

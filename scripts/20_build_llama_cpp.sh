#!/usr/bin/env bash
# llama.cpp 를 tools/llama.cpp 에 받아 CUDA 로 빌드한다. 커밋을 results/llama_cpp_commit.txt 에 기록한다.
# 사용: scripts/20_build_llama_cpp.sh [커밋 또는 브랜치, 기본 master]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REF="${1:-master}"
SRC="$ROOT/tools/llama.cpp"
export PATH="/usr/local/cuda/bin:$PATH"

mkdir -p "$ROOT/tools" "$ROOT/results"
if [ ! -d "$SRC/.git" ]; then
  git clone https://github.com/ggml-org/llama.cpp "$SRC"
fi
git -C "$SRC" fetch --tags origin
git -C "$SRC" checkout "$REF"
[ "$REF" = master ] && git -C "$SRC" pull --ff-only origin master

cmake -S "$SRC" -B "$SRC/build" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF
cmake --build "$SRC/build" --config Release -j "$(nproc)" --target llama-server llama-cli

{
  echo "commit=$(git -C "$SRC" rev-parse HEAD)"
  echo "commit_date=$(git -C "$SRC" log -1 --format=%cI)"
  echo "describe=$(git -C "$SRC" describe --tags --always)"
  echo "built_at=$(date -u '+%FT%TZ')"
  echo "cmake_flags=-DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF"
  "$SRC/build/bin/llama-server" --version 2>&1 | sed 's/^/version: /'
} > "$ROOT/results/llama_cpp_commit.txt"
cat "$ROOT/results/llama_cpp_commit.txt"

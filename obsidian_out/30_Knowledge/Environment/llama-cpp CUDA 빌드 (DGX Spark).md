---
subject: llama-cpp CUDA 빌드 (DGX Spark)
category: Environment
type: 환경
tags:
  - 지식/환경
  - llama_cpp
created: 2026-12-06
link: https://github.com/ggml-org/llama.cpp
project: "[[Qwen4_compression]]"
---

# llama-cpp CUDA 빌드 (DGX Spark)

## 1. 빌드 명령 (`scripts/20_build_llama_cpp.sh`)
```
export PATH="/usr/local/cuda/bin:$PATH"
git clone https://github.com/ggml-org/llama.cpp tools/llama.cpp
cmake -S tools/llama.cpp -B tools/llama.cpp/build -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF
cmake --build tools/llama.cpp/build --config Release -j "$(nproc)" --target llama-server llama-cli
```

## 2. 결과
- `master` 커밋 `a105b192467c08611c1a00aec4f322bb947275ee` (b13004), 2026-12-05 빌드. GNU 13.3.0, Linux aarch64.
- 빌드된 `llama-server`에 `--ple` 옵션이 있고, Qwen4-35B-A3B GGUF(4비트, BF16)가 올라간다.
- 커밋과 빌드 옵션은 `results/llama_cpp_commit.txt`에 남겼다. 실행마다 `run.json`에도 커밋이 들어간다.

## 3. 확인하지 못한 것
- 분산 실행(RPC) 빌드. 이 빌드는 RPC 옵션을 켜지 않았고, 2대 구성은 시험하지 않았다.

관련: [[llama-server]], [[DGX Spark 장비 환경]]

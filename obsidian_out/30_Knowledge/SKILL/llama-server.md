---
subject: llama-server
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - llama_cpp
created: 2026-12-06
link: https://github.com/ggml-org/llama.cpp
project: "[[Qwen4_compression]]"
---

# llama-server

## 1. 이 프로젝트에서 쓴 실행 인자 (`scripts/40_serve.sh`)
```
llama-server -m <본체.gguf> -ngl 999 -fa on --jinja -c 131072 -np 4 \
  -ot per_layer_token_embd=CPU --reasoning off --seed 1234 --temp 0 \
  --host 127.0.0.1 --port 8090 --metrics
```
- `-c`는 전체 컨텍스트다. `-np 4`면 슬롯 4개로 나뉜다. 서버 로그 `n_slots = 4, n_ctx_slot = 32768`로 확인한다.
- `--reasoning off`로 추론(thinking)을 끈다. `--ple <파일>`로 N-gram 테이블 파일을 따로 줄 수 있다.
- 준비 여부는 `curl http://127.0.0.1:8090/health`로 본다. OpenAI 호환 주소는 `/v1/chat/completions`.

## 2. 측정으로 확인한 것 (UD-Q4_K_XL, 벤치마크당 10문항, `results/raw/pilot_A`~`pilot_D`)
- 동시 1: 202초(두 번 모두). 동시 4: 91초. 추론 on·동시 1: 612초.
- 추론 on에서는 KMMLU 10문항 중 3문항이 출력 상한 4,096토큰을 다 쓰고 빈 응답이 됐다.
- BF16은 슬롯당 14.6~14.9 tok/s (`baseline_BF16_run1`, `_run2`).

## 3. 배운 점
- 같은 서버로 이어서 재면 응답이 달라진다. 실행마다 서버를 새로 띄운다. [[Issue_같은 서버 재측정 시 응답 달라짐]]
- temperature 0, 시드 고정이어도 동시 4에서는 실행마다 응답 원문이 달라진다. 기준선 두 실행에서 MMLU-Pro 300문항 중 295문항의 원문이 달랐다 (`EVAL_CRITERIA.md` 2.4).

관련: [[llama-cpp CUDA 빌드 (DGX Spark)]], [[lm-evaluation-harness]]

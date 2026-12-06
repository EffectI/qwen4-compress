---
subject: Unsloth Dynamic GGUF 양자화본
category: Quantization
up: "[[_Quantization MOC]]"
type: 방법론
tags:
  - 지식/방법론
  - AI/모델압축
status: 진행중
created: 2026-12-06
updated: 2026-12-06
link: https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
project: "[[Qwen4_compression]]"
---

# Unsloth Dynamic GGUF 양자화본

## 1. 개요
- 정의: Unsloth가 공개한 Qwen4-35B-A3B의 GGUF 양자화본. 직접 양자화하지 않고 받은 파일을 그대로 잰다.
- 목적: 비트 수를 내려 가며 원본(BF16) 대비 평균 정확도 90%를 유지하는 가장 작은 파일을 찾는다.

## 2. 이 프로젝트에서 적용한 방법
- 설정: 저장소 커밋 `85a51187`. 양자화본마다 파일이 2개다(본체 + N-gram 테이블). 크기(본체 + 테이블, GB):
  BF16 71.85 + 40.96, Q8_0 38.23 + 21.76, UD-Q6_K_XL 30.45 + 21.76, UD-Q5_K_XL 27.84 + 15.36, UD-Q4_K_XL 24.72 + 11.52, UD-Q3_K_XL 19.36 + 11.52, UD-Q2_K_XL 16.16 + 11.52.
- 3비트 이하도 테이블은 4비트(IQ4_NL, 11.52GB)다. 본체 비트만 내려간다.
- 판정 순서(측정 전 고정): Q8_0 → Q6 → Q5 → Q4 → Q3 → Q2 (`EVAL_CRITERIA.md` 7장).
- 실행 ID / 파일 경로: `baseline_BF16_run1`, `baseline_BF16_run2`, `models/Qwen4-35B-A3B-GGUF/`, 전체 목록 `results/unsloth_gguf_files.tsv`.

## 3. 결과
- 기준선 BF16 (전체 1,064문항, 채점 v3): run1 평균 0.8495, run2 평균 0.8564.
  run2 벤치마크별: MMLU-Pro 0.7967, GSM8K 0.9600, KMMLU 0.7300, HumanEval 0.9390.
- 측정값(원본 대비 %): 양자화본의 전체 측정값은 아직 없다. 2026-12-06 현재 2단계 파일을 받는 중이다.
- 확인하지 못한 것: 각 양자화본의 유지율, 최대 메모리, 속도.

## 4. 배운 점
- 테이블 크기가 고정이라 낮은 비트로 갈수록 파일이 비트 수만큼 줄지 않는다(UD-Q2_K_XL 27.68GB 중 테이블 11.52GB).
- BF16(112.81GB)도 Spark 1대에 올라갔다. [[DGX Spark 장비 환경]]

관련: [[llama-server]], [[Hugging Face CLI (hf download)]]

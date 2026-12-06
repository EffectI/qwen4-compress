---
created: 2026-12-06
type: issue_log
component:
  - HumanEval 채점 스크립트
hardware:
  - DGX Spark
error_msg: "NameError: name 'encode_cyclic' is not defined"
status: solved
solution_summary: 채점 프로그램 앞에 문항 prompt를 항상 붙임 (openai/human-eval의 check_program과 같은 구성)
---

# HumanEval 보조 함수 누락 채점 오류

## 1. 증상
- 기준선 BF16 두 실행에서 HumanEval/38, /50이 `NameError`(`encode_cyclic`, `encode_shift`)로 오답 처리됐다.
- 검증 에이전트가 실패 문항의 오류 메시지와 응답 원문을 대조해 찾았다 (`results/verify/baseline_BF16_run1.md`).

## 2. 원인
- `scripts/score_humaneval.py`의 `build_program`이, 응답에 대상 함수 정의가 있으면 문항 prompt를 붙이지 않았다. prompt에만 있는 보조 함수가 빠졌다.

## 3. 해결 방법
- 프로그램을 `prompt + 응답 코드 + test + check(entry_point)`로 만든다. 응답이 함수를 다시 정의하면 뒤의 정의가 앞의 것을 덮어쓴다.
- 저장된 응답을 다시 채점했다. 38·50번이 통과했고, 실패 문항에 NameError는 0건이다.
- HumanEval 점수: run1 0.9390 → 0.9512, run2 0.9268 → 0.9390.

## 4. 배운 점
- 채점기는 공식 구현의 프로그램 구성을 그대로 따른다. 새로 쓰거나 고친 평가 스크립트는 검증을 거친 뒤에 쓴다.

관련: [[HumanEval 격리 채점 (Docker)]]

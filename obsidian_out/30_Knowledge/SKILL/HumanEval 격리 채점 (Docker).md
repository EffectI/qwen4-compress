---
subject: HumanEval 격리 채점 (Docker)
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - 평가
  - Docker
created: 2026-12-06
link: https://github.com/openai/human-eval
project: "[[Qwen4_compression]]"
---

# HumanEval 격리 채점 (Docker)

모델이 만든 코드를 호스트에서 바로 실행하지 않으려고 만든 채점기다 (`scripts/score_humaneval.py`).

## 1. 동작
- 호스트는 응답에서 마지막 코드 블록을 뽑아 채점 프로그램을 만들고, 컨테이너에 표준입력으로 넘긴다.
- 컨테이너는 `--network none`, 읽기 전용, 권한 없음, 비루트 사용자, 메모리·프로세스 수 제한으로 띄운다. 이미지는 장비에 있던 `spark-llm-sandbox:latest`.
- 컨테이너 안에서 문항마다 별도 프로세스로 실행하고 통과 여부만 돌려준다.

## 2. 공식 구현과 맞춘 것
- 프로그램 구성: `prompt + 응답 코드 + test + check(entry_point)` (openai/human-eval `execution.py`의 `check_program`).
- 문항당 제한 시간 3.0초 (openai/human-eval `evaluation.py`의 기본값).

## 3. 확인한 것
- 기준선 BF16 두 실행의 164문항을 다시 채점해 결과가 같았다. 점수 0.9512(run1), 0.9390(run2) (`results/verify/baseline_BF16_run1.md`, `_run2.md`).
- 실패 문항은 모두 모델 코드의 논리 오류였고 시간 초과는 0건이었다.

## 4. 배운 점
- 문항 원문(prompt)은 항상 앞에 붙여야 한다. [[Issue_HumanEval 보조 함수 누락 채점 오류]]

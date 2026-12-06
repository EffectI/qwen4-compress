---
subject: Qwen4 압축 실험 기술 스택
category: Environment
up: "[[_Environment MOC]]"
type: 정리
tags:
  - 지식/환경
  - AI/모델압축
created: 2026-12-06
project: "[[Qwen4_compression]]"
---

# Qwen4 압축 실험 기술 스택

이 프로젝트에서 무엇을 어떤 역할로 썼는지 한눈에 보는 표다.

| 역할 | 쓴 것 | 한 줄 설명 |
|---|---|---|
| 장비 | DGX Spark 1대 | 메모리 약 128GB를 CPU와 GPU가 함께 쓰는 소형 AI 장비. [[DGX Spark 장비 환경]] |
| 압축 대상 | Qwen4-35B-A3B | 원본 크기 약 113GB. 이 모델을 얼마나 줄일 수 있는지 찾는다 |
| 모델 파일 | GGUF 양자화본 | 누군가 미리 줄여서 공개한 모델 파일을 받아서 쓴다. [[Unsloth Dynamic GGUF 양자화본]] |
| 모델 실행 | llama.cpp | 모델을 메모리에 올리고 질문을 받는 프로그램. [[llama-server]] |
| 평가 도구 | lm-evaluation-harness | 시험 문제를 모델에 보내고 답을 모으는 도구. [[lm-evaluation-harness]] |
| 시험 문제 | 벤치마크 4종, 1,064문제 | MMLU-Pro(영어 객관식 지식), GSM8K(수학 문장제), KMMLU(한국어 객관식), HumanEval(파이썬 코드 작성) |
| 코드 채점 | Docker 격리 실행 | 모델이 짠 코드를 안전한 상자 안에서 돌려 본다. [[HumanEval 격리 채점 (Docker)]] |
| 합격 판정 | 통계 검정 | 점수 차이가 우연인지 가린다. [[_Evaluation MOC]] |
| 오래 걸리는 작업 | tmux | 노트북을 닫아도 작업이 계속 돌게 한다. [[tmux 장시간 작업]] |
| 작업 분담 | Claude Code 에이전트 7개 | 지휘 1개가 일을 나눠 주고 결과를 검증한다. [[Claude Code 서브에이전트 오케스트레이션]] |
| 가지치기 (예정) | REAP | 모델 안의 덜 중요한 부분을 잘라 내는 기법. [[REAP 전문가 가지치기]] |

## 목표
원본 점수의 90% 이상을 유지하면서 가장 작은 모델 구성을 찾는다.

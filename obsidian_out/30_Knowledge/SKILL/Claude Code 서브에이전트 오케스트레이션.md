---
subject: Claude Code 서브에이전트 오케스트레이션
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - Claude_Code
created: 2026-12-06
project: "[[Qwen4_compression]]"
---

# Claude Code 서브에이전트 오케스트레이션

## 1. 구성
- 주 세션이 지휘(Fable), 작업 에이전트 6개(Opus): `q4-research`, `q4-assets`, `q4-measure`, `q4-prune`, `q4-verify`, `q4-report`.
- 정의는 `.claude/agents/<이름>.md`. 머리말에 `name`, `description`, `tools`, `model: opus`를 적는다. 지휘 규칙은 `CLAUDE.md`.
- 이 폴더에서 연 세션이면 정의와 규칙이 자동으로 읽힌다. 지휘 모델은 파일로 강제되지 않는다.

## 2. 규칙으로 정한 것
- 제한은 `tools`로 건다. 검증·측정 에이전트에는 파일 편집 도구를 주지 않았다. Bash가 있으면 쓰기를 도구만으로 막을 수 없어 지시문과 덮어쓰기 금지 장치를 함께 둔다.
- 작업 에이전트는 지휘의 대화를 보지 못한다. 지시마다 목표, 끝난 기준, 실행 ID, 경로, 고정 설정, 승인 범위를 적는다.
- 사용자 승인은 지휘만 받는다. GPU를 쓰는 측정과 가지치기는 동시에 돌리지 않는다.
- 측정 → 검증(`results/verify/<실행 ID>.md`) → 보고 순서. 검증을 통과한 실행만 보고서에 넣는다.

## 3. 실제로 얻은 것
- 검증 에이전트가 기준선 응답 원문을 대조해 채점 결함을 찾았다. [[Issue_HumanEval 보조 함수 누락 채점 오류]], [[Issue_MMLU-Pro 굵은 글씨 정답 추출 실패]]
- 조사 에이전트가 기법 19개(`research/techniques.md`)와 판정 기준의 근거 문서(`research/eval_criteria_sources.md`)를 정리했다.

## 4. 배운 점
- 에이전트는 대화 세션 안에서 돈다. 세션이 끊기면 멈춘다. 오래 걸리는 측정은 tmux에 건다. [[tmux 장시간 작업]]

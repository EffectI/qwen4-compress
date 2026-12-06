---
subject: tmux 장시간 작업
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - tmux
created: 2026-12-06
project: "[[Qwen4_compression]]"
---

# tmux 장시간 작업

노트북을 닫거나 SSH가 끊겨도 다운로드와 측정이 계속 돌게 하려고 썼다.

## 1. 쓰는 법
- 세션에 붙기: `tmux attach -t <세션 이름>`. 빠져나오기: `Ctrl-b` 뒤 `d`. 작업은 계속 돈다.
- `Ctrl-c`를 누르면 안에서 도는 파이프라인이 중단된다.
- 화면 위로 올려 보기: `Ctrl-b` 뒤 `[`, 방향키·PageUp, `q`로 종료.
- 세션 목록: `tmux ls`. 파이프라인이 끝나면 세션이 사라진다.
- 붙지 않고 보려면 로그를 본다: `tail -f logs/<파이프라인>.log`. 이건 `Ctrl-c`로 꺼도 작업에 영향이 없다.

## 2. 이 프로젝트에서 쓴 세션
- `q4pilot`(10문항 시험), `q4base`·`q4base2`(BF16 다운로드와 기준선 2회), `q4dl_stage2`(양자화본 다운로드), `q4s2_chain`(2단계 측정).
- 파이프라인 스크립트가 단계마다 결과를 커밋·푸시하게 해서, GitHub 커밋으로도 진행을 알 수 있다 (`scripts/70_baseline.sh`, `scripts/73_stage2.sh`).

## 3. 확인한 것
- 기준선 2회 측정(약 3시간 20분)은 대화 세션이 끊긴 상태에서 끝까지 돌았다 (`baseline_BF16_run1`, `_run2`).
- 한 화면 요약은 `watch -n 5 scripts/status.sh`.

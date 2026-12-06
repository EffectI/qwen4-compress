---
subject: REAP 전문가 가지치기
category: Pruning
up: "[[_Pruning MOC]]"
type: 방법론
tags:
  - 지식/방법론
  - AI/모델압축
status: 진행중
created: 2026-12-06
updated: 2026-12-06
link: https://arxiv.org/abs/2510.13999
project: "[[Qwen4_compression]]"
---

# REAP 전문가 가지치기

## 1. 개요
- 정의: MoE 모델에서 전문가 j의 점수를 "j가 선택된 토큰에서의 (게이트 값 × 전문가 출력 L2 노름) 평균"으로 매기고, 점수가 낮은 전문가를 층마다 같은 비율로 지운다. 학습 없이 보정 데이터만 쓴다.
- 목적: Qwen4-35B-A3B(층당 전문가 256개, 토큰당 8개)의 전문가 수를 줄인다.
- 출처: Lasby 외, "REAP the Experts" (arXiv 2510.13999), 코드 https://github.com/CerebrasResearch/reap

## 2. 이 프로젝트에서 적용한 방법
- 설정: 아직 실행하지 않았다(3단계, 승인 전). 계획은 남긴 전문가 224 → 192 → 128 순서다.
- 실행 ID / 파일 경로: 없음. 조사 기록은 `research/techniques.md`의 E2 항목.

## 3. 결과
- 측정값(원본 대비 %): 없음.
- 확인하지 못한 것: Qwen4에서 도는지, 보정에 드는 메모리와 시간.

## 4. 배운 점 (조사 에이전트가 논문과 저장소를 읽고 적은 것, `research/techniques.md`)
- 논문의 보정 설정: 110B 이하 모델은 1,024샘플을 2,048토큰으로 묶는다.
- 논문 부록 표 A8: 보정 데이터에 따라 결과가 크게 달라진다. Qwen3-30B를 50% 지우고 C4로 보정하면 코드 생성 점수가 0.814에서 0.329로 떨어졌다.
- REAP 저장소 `src/reap/model_util.py`의 `MODEL_ATTRS`에 `qwen4_moe`가 없다. 그대로는 돌지 않는다.
- 평가 문항은 보정에 쓰지 않는다. 보정 문항 ID는 `calib/items.json`에 남기기로 했다 (`CLAUDE.md`).

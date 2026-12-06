---
aliases:
  - Qwen4 압축 실험
type: project
tags:
  - project
  - AI/모델압축
status: 진행중
created: 2026-12-05
repo: https://github.com/EffectI/qwen4-compress
---

# Qwen4_compression

## 1. 개요
- 목표: Qwen4-35B-A3B를 양자화와 전문가 가지치기로 압축하고, 벤치마크 평균이 원본(BF16)의 90% 이상인 가장 작은 구성을 찾는다.
- 업무지시서: https://claude.ai/artifact/5TZrr4HFYN6gUto2k5DwZF
- 저장소: https://github.com/EffectI/qwen4-compress (규칙 `CLAUDE.md`, 판정 기준 `EVAL_CRITERIA.md`, 실행 장부 `results/ledger.csv`)
- 장비: DGX Spark 1대. 전체 구성은 [[Qwen4 압축 실험 기술 스택]]
- 단계: 0 환경 점검과 평가 파이프라인 검증 → 1 기준선 → 2 양자화본 측정 → 3 가지치기 → 4 가지치기와 양자화 조합 → 5 최종 보고. 단계마다 승인 후 진행한다.
- 진행 상황은 아래 프로젝트 로그의 최신 노트를 본다.

## 2. 프로젝트 로그
```dataview
TABLE created AS "날짜"
FROM "20_Projects/Qwen4_compression/00_Management"
SORT file.name DESC
LIMIT 15
```

## 3. 오류와 해결
```dataview
TABLE status AS "상태", component AS "대상", solution_summary AS "해결"
FROM "20_Projects/Qwen4_compression/90_Troubleshooting"
SORT status ASC, file.name ASC
```

## 4. 이 프로젝트의 지식 노트
```dataview
TABLE category AS "분류", type AS "종류", created AS "작성일"
FROM "30_Knowledge"
WHERE contains(project, this.file.link)
SORT category ASC, file.name ASC
```

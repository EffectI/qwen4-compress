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
- 목표: Qwen4-35B-A3B 모델을 압축해서, 원본 점수의 90% 이상을 유지하는 가장 작은 구성을 찾는다.
- 압축 방법: 양자화(숫자의 정밀도를 줄임)와 전문가 가지치기(덜 중요한 부분을 지움), 그리고 둘의 조합.
- 점수: 벤치마크 4종(영어 지식, 수학, 한국어, 코드) 1,064문제의 평균.
- 장비: DGX Spark 1대. 쓴 도구는 [[Qwen4 압축 실험 기술 스택]]
- 업무지시서: https://claude.ai/artifact/5TZrr4HFYN6gUto2k5DwZF
- 저장소: https://github.com/EffectI/qwen4-compress

## 2. 단계
| 단계 | 내용 |
|---|---|
| 0 | 장비 점검, 평가 방식 시험 |
| 1 | 원본 모델 점수 측정 (기준선) |
| 2 | 양자화본을 비트별로 측정 |
| 3 | 가지치기 |
| 4 | 가지치기와 양자화 조합 |
| 5 | 최종 보고 |
- 지금 어디까지 왔는지는 아래 프로젝트 로그의 맨 위 노트를 본다.

## 3. 프로젝트 로그
```dataview
TABLE created AS "날짜"
FROM "20_Projects/Qwen4_compression/00_Management"
SORT file.name DESC
LIMIT 15
```

## 4. 오류와 해결
```dataview
TABLE status AS "상태", solution_summary AS "해결"
FROM "20_Projects/Qwen4_compression/90_Troubleshooting"
SORT file.name ASC
```

## 5. 이 프로젝트의 지식 노트
```dataview
TABLE category AS "분류", created AS "작성일"
FROM "30_Knowledge"
WHERE contains(project, this.file.link)
SORT category ASC, file.name ASC
```

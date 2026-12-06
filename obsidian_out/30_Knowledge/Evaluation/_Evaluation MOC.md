---
aliases:
  - Evaluation
  - 평가 방법
tags:
  - MOC
  - AI/LLM
created: 2026-12-06
---
## 1. 개요 (Overview)
- 모델 평가 결과를 판정하는 방법과 그 근거를 모은다: 합격 판정, 신뢰구간, 두 실행의 대조, 여러 구성을 판정할 때의 오류 통제, 실패 문항 처리.

## 2. 노트 목록 (Notes)
```dataview
TABLE type AS "종류", created AS "작성일", project AS "프로젝트"
FROM "30_Knowledge/Evaluation"
WHERE file.name != this.file.name
SORT file.name ASC
```

## 3. 최근 수정 (Recently Updated)
```dataview
TABLE file.mtime AS "마지막 수정일"
FROM "30_Knowledge/Evaluation"
WHERE file.name != this.file.name
SORT file.mtime DESC
LIMIT 5
```

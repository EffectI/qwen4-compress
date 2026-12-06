---
aliases:
  - Environment
  - 환경 설정
tags:
  - MOC
created: 2026-12-06
---
## 1. 개요 (Overview)
- 장비, 운영체제, 빌드, 개발 환경 설정에 관한 노트를 모은다.

## 2. 노트 목록 (Notes)
```dataview
TABLE type AS "종류", default(created, date) AS "작성일", project AS "프로젝트"
FROM "30_Knowledge/Environment"
WHERE file.name != this.file.name
SORT file.name ASC
```

## 3. 최근 수정 (Recently Updated)
```dataview
TABLE file.mtime AS "마지막 수정일"
FROM "30_Knowledge/Environment"
WHERE file.name != this.file.name
SORT file.mtime DESC
LIMIT 5
```

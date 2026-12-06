---
subject: McNemar 정확 검정과 Holm 보정
category: Evaluation
type: 방법론
tags:
  - 지식/방법론
  - 평가/통계
created: 2026-12-06
link: https://web.engr.oregonstate.edu/~tgd/publications/dietterich-approximate-statistical-tests-nc1998.pdf
project: "[[Qwen4_compression]]"
---

# McNemar 정확 검정과 Holm 보정

## 1. 개요
- 정의: 같은 구성을 두 번 잰 결과가 체계적으로 다른지 검정한다(재현성 확인).
- 구현: `scripts/56_compare_runs.py <실행 ID 1> <실행 ID 2>`, 규칙은 `EVAL_CRITERIA.md` 3장.

## 2. 규칙
- 벤치마크마다 두 실행 가운데 한쪽만 맞힌 문항 수 b, c를 센다. 귀무가설은 "두 실행의 정답률이 같다".
- p값은 정확 검정으로 구한다: b+c개가 확률 0.5의 이항분포를 따른다고 보고 양측.
- 벤치마크 4개를 검정하므로 Holm 절차로 보정한다. 전체 유의수준 양측 0.05.
- 하나라도 기각되면 측정을 멈추고 보고한다. 기각되지 않으면 두 실행의 문항 평균을 쓴다.

## 3. 근거 문서
- Dietterich, *Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms* (Neural Computation 1998): 한 번만 실행할 수 있을 때 McNemar 검정이 1종 오류가 받아들일 만한 유일한 검정이다.
- NIST Dataplot Reference Manual "McNemar Test": b+c ≤ 20이면 이항분포로 판정한다. 이 실험은 모든 경우에 정확 검정을 쓴다.
- FDA, *Multiple Endpoints in Clinical Trials* (2022) 부록 2: Holm 절차.

## 4. 결과 (기준선 BF16 두 실행, 채점 v3)
| 벤치마크 | 한쪽만 정답 (b / c) | 정확 p |
|---|---|---|
| MMLU-Pro | 12 / 21 | 0.163 |
| GSM8K | 6 / 5 | 1.000 |
| KMMLU | 13 / 17 | 0.585 |
| HumanEval | 3 / 1 | 0.625 |
- 기각 없음. 출처: `results/verify/baseline_BF16_run1.md`.

## 5. 한계
- 정답률 차이만 본다. 응답이 얼마나 자주 뒤바뀌는지는 검정하지 않는다.
- "기각되지 않음"은 두 실행이 같다는 증명이 아니다 (ICH E9 3.3.2).
- McNemar(1947), Holm(1979) 원 논문은 확인하지 못해 인용하지 않았다.

관련: [[Issue_같은 서버 재측정 시 응답 달라짐]]

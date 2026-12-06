---
created: 2026-12-06
type: issue_log
component:
  - 정답 추출 (scripts/57_score.py)
  - lm-evaluation-harness
hardware:
  - DGX Spark
error_msg: "오류 메시지 없음. The answer is **(E)**. 형태의 정답이 추출 실패로 오답 처리됨"
status: solved
solution_summary: 추출 전에 응답에서 ** 를 지움 (MMLU-Pro 출제 측 evaluate_from_api.py와 같은 처리)
---

# MMLU-Pro 굵은 글씨 정답 추출 실패

## 1. 증상
- lm-evaluation-harness 0.4.13 공식 필터의 정규식 `answer is \(?([ABCDEFGHIJ])\)?`를 그대로 썼다(채점 v2).
- 모델이 `The answer is **(E)**.`처럼 답을 굵게 쓰면 `**` 때문에 일치하지 않아 오답이 됐다. 기준선에서 정답 6건(run1 2건, run2 4건)이 오답 처리됐다.

## 2. 그 전의 결함 (채점 v1)
- 직접 만든 정규식이 대소문자를 무시하고 글자 뒤 경계를 보지 않아, 풀이 중간 문장의 단어 첫 글자를 답으로 잡았다. run1에서 답 없이 잘린 응답 1문항이 정답 처리됐다.

## 3. 해결 방법 (채점 v3)
- 추출 전에 `response.replace('**', '')`를 적용한다. 출제 측 TIGER-AI-Lab/MMLU-Pro `evaluate_from_api.py` 236행에 같은 줄이 있다.
- 다시 채점한 평균: run1 0.8495, run2 0.8564. `**`를 지우지 않았을 때의 점수도 민감도 분석으로 함께 낸다.
- 검증에서 추출값이 바뀐 문항(실행당 5건)을 원문과 대조했고, 모두 모델의 최종 답과 같았다 (`results/verify/baseline_BF16_run2.md`).

## 4. 배운 점
- 공식 추출식도 프롬프트 형식(0-shot 채팅)이 다르면 빗나간다. 모델을 바꿀 때마다 기준선 응답 원문과 추출값을 대조한다.
- 경위: `EVAL_CRITERIA.md` 4.3

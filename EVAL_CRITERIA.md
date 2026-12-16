# 평가·판정 기준

- 확정: 2026-12-06. 압축 구성의 전체 문항 측정을 하나도 하지 않은 시점에 정했다(이 파일의 첫 커밋 시각이 기록이다).
- 이 파일의 해시는 실행마다 `run.json`에 남는다. 확정 뒤에 고치면 고친 날짜와 이유를 맨 아래 "변경 기록"에 적고, 고치기 전에 잰 구성의 판정은 "확증"으로 쓰지 않는다 (ICH E9 5.1: "Only results from analyses envisaged in the protocol (including amendments) can be regarded as confirmatory.").
- 원칙: 모든 기준은 (가) 업무지시서, (나) 공개된 지침·논문·공식 구현, (다) 통계학의 관례적 유의수준 가운데 하나에 근거한다. 근거를 찾지 못해 이 실험에서 정한 것은 6장에 따로 모아 적는다.
- 인용 원문과 읽은 범위는 `research/eval_criteria_sources.md`에 있다. 아래 "확인" 칸의 뜻: **직접** = 지휘가 원문 PDF·코드에서 문장을 대조함, **조사** = 조사 에이전트가 쪽 이미지로 읽었고 지휘는 원문 파일을 받지 못함(FDA 문서), **경유** = 웹 요약 도구로 읽음.

## 1. 무엇을 판정하는가

| 항목 | 정한 것 | 근거 |
|---|---|---|
| 합격선 | 유지율 0.90 | 업무지시서 1장 "벤치마크 평균 점수가 기준선의 90% 이상". 측정 전에 정해져 있던 값이다. 통계 문헌에서 나온 값이 아니다 |
| 유지율 R | 구성의 벤치마크 4개 평균 정확도 ÷ 기준선의 벤치마크 4개 평균 정확도. 벤치마크 비중은 같다 | 업무지시서 1장 예시("기준선 평균 80점이면 72점 이상"), 6장 "점수 ÷ 기준선 점수" |
| 문항 | MMLU-Pro 300, GSM8K 300, KMMLU 300, HumanEval 164. `results/eval_items.json` 고정 | 업무지시서 6장 |
| 기준선 | BF16 두 실행(`baseline_BF16_run1`, `_run2`). 문항 점수는 두 실행 정오의 평균(0, 0.5, 1) | 2.4 |
| 개별 벤치마크 표시 | 벤치마크별 유지율이 0.80 아래면 표시 | 업무지시서 1장 |

## 2. 90% 판정

### 2.1 두 가지 결과를 모두 보고한다

1. **지시서 기준**: 점추정 R ≥ 0.90이면 "충족". 업무지시서 1장의 문구 그대로다.
2. **확증 판정**: 신뢰구간으로 판정한다(2.2). 점추정만으로는 문항 표본과 실행마다의 흔들림 때문에 생긴 우연을 구분할 수 없으므로, 통계적으로 뒷받침되는 결론은 이쪽이다.

최종 답도 둘 다 적는다: 지시서 기준을 충족한 구성 중 최대 메모리가 가장 작은 것, 확증 판정이 합격인 구성 중 최대 메모리가 가장 작은 것 (업무지시서 7장 5단계 "메모리 사용량이 가장 작은 것").

### 2.2 확증 판정 규칙 (비열등성 판정)

| 결과 | 조건 |
|---|---|
| 합격 | R의 신뢰구간 하한 > 0.90 |
| 불합격 | R의 신뢰구간 상한 < 0.90 |
| 판정 불가 | 신뢰구간이 0.90을 포함 |

귀무가설은 "R ≤ 0.90"(압축 구성이 합격선 이하), 유의수준은 단측 0.025다.

| 근거 | 원문 | 확인 |
|---|---|---|
| FDA, *Non-Inferiority Clinical Trials to Establish Effectiveness* (2016) III.A | "comparing the upper bound of the two-sided confidence interval for C-T with the NI margin, M, which is specified in advance. If the upper bound is less than M, non-inferiority of T relative to C is established." | 조사 |
| 같은 문서 III.C | "Use of this interval [95% two-sided] corresponds to a one-sided test size (alpha level) of 0.025" | 조사 |
| ICH E10 (2000) 1.5.1.1 | "If the confidence interval ... excludes a degree of inferiority of the test treatment as large as, or larger than, the margin, the test treatment can be declared non-inferior; if the confidence interval includes a difference as large as the margin, the test treatment cannot be declared non-inferior." | 직접 |
| ICH E9 (1998) 3.3.2 | 마진은 사전에 명시하고 신뢰구간으로 분석한다. "차이가 유의하지 않다"를 비열등의 근거로 쓰는 것은 "inappropriate" | 조사 (3.3.2의 "one-sided interval" 문장은 직접) |
| ICH E9 5.5 | 단측 검정의 1종 오류는 양측 관례값의 절반 | 조사 |
| CONSORT 비열등성 확장 (Piaggio 외, JAMA 2012) Figure 1 | 신뢰구간이 마진을 걸치면 "inconclusive", 전체가 마진 밖이면 열등 | 경유 |
| 유의수준 관례: FDA, *Multiple Endpoints in Clinical Trials* (2022) II.B | "The most widely used values for α are 0.05 for two-sided tests and 0.025 for one-sided tests." | 조사 |

옮겨 쓴 점: 위 지침은 차이(C−T)의 구간 상한을 마진과 비교한다. 이 실험의 지표는 비(R)이므로 "R의 구간 하한을 0.90과 비교"로 바꿔 썼다. 형식은 같고 방향만 뒤집힌 것이다. 지침의 마진 산정법(M1, M2)은 약효 보존에 관한 것이라 쓰지 않았다. 0.90은 지시서의 값이다.

### 2.3 신뢰구간 계산

쌍체·층화 부트스트랩의 백분위수 구간. 벤치마크마다 문항을 그 벤치마크의 문항 수만큼 복원추출하고, 뽑힌 같은 문항을 구성과 기준선 양쪽에 쓴다. 표본마다 R을 계산해 10,000개를 정렬하고 양 끝을 잘라 낸다. 시드 20261206. 구현: `scripts/58_retention.py`.

| 정한 것 | 근거 | 확인 |
|---|---|---|
| 문항 단위 부트스트랩 | 업무지시서 6장 "유지율의 95% 신뢰구간: 문항 단위 부트스트랩" | — |
| 백분위수 구간 | Koehn, *Statistical Significance Tests for Machine Translation Evaluation* (EMNLP 2004) §5: "If we drop the top 2.5% and bottom 2.5% ... we have the remaining 95%" | 직접 |
| 같은 문항 표본을 양쪽에 함께 씀 | 같은 논문 §6 "paired bootstrap resampling" ("For each set, we compute the evaluation metric score for both systems"). Miller, *Adding Error Bars to Evals* (arXiv 2411.00640, 프리프린트) §4.2: "We therefore recommend using the paired version ... wherever practicable." | 직접 / 직접 |
| 공식 대신 부트스트랩 | Miller: 부트스트랩은 "unnecessary unless a complicated sampling scheme or estimator is being used". R은 네 평균의 평균끼리의 비라서 닫힌 식의 표준오차가 없다 | 직접 |
| 10,000회, 시드 고정 | 횟수는 계산 오차만 줄이고 판정 방향을 바꾸는 선택이 아니다. Koehn의 예시값(1,000)보다 크게 잡았다. 시드를 고정해 같은 입력이면 같은 구간이 나온다 | — |

벤치마크 안에서 층화하는 것은 위 문헌에 직접 적혀 있지 않다. 벤치마크별 문항 수(300/300/300/164)가 설계로 고정돼 있어서 그렇게 했다(6장).

### 2.4 실행마다의 흔들림

temperature 0, 시드 고정이어도 동시 요청 4에서는 응답이 실행마다 달라진다(기준선 두 실행에서 MMLU-Pro 300문항 중 295문항의 원문이 다름).

- 문항 점수의 분산에는 문항 사이의 차이와 같은 문항 안에서의 실행 간 차이가 함께 들어 있다. 따라서 문항 단위로 계산한 구간은 한 번 잰 결과의 실행 간 흔들림을 이미 포함한다. 근거: Miller §3의 분산 분해 Var(s) = Var(x) + E[σᵢ²] ("follows from the law of total variance") [직접].
- 여러 번 잰 구성은 문항별로 실행 평균을 내서 그 평균으로 구간을 계산한다. 응답 전체를 한데 모아 계산하지 않는다. 근거: Miller §3.1 ("computing a pooled standard error across all KN answers will be inconsistent") [직접].
- 기준선은 2회(업무지시서 7장 1단계), 다른 구성은 1회 잰다. 최종 답으로 보고할 구성은 한 번 더 재서 3장의 방법으로 두 실행을 대조하고, 두 실행 평균으로 계산한 유지율과 구간을 함께 적는다. 확증 판정 자체는 순서(2.5) 안에서 처음 잰 실행으로 내린 것을 유지하고, 재측정에서 구간 하한이 0.90 아래로 내려가면 그 사실을 최종 답 옆에 적는다.
- 흔들림을 줄이려고 temperature나 설정을 바꾸지 않는다. 근거: Miller §3.3 ("In neither case should the sampling temperature be adjusted for the sake of reducing variance") [직접].

### 2.5 여러 구성을 판정할 때 (다중성)

구성마다 0.025로 따로 검정하면, 실제로는 합격선 이하인 구성 가운데 하나라도 우연히 합격으로 나올 확률이 0.025보다 커진다 (FDA 2022 II.C). 이를 막기 위해 다음을 측정 전에 정한다.

1. **계열 3개에 단측 0.025를 같은 비중으로 나눈다.** 계열마다 단측 0.025/3 = 0.00833, 양측 신뢰수준으로는 1 − 0.05/3 = **98.33%**.
   - 계열 A: 양자화만 (지시서 2단계)
   - 계열 B: 가지치기만 (지시서 3단계)
   - 계열 C: 가지치기+양자화 조합(지시서 4단계)과 채택 기법 시험
2. **계열 안에서는 고정 순서로 판정한다.** 순서대로 합격이 이어지는 동안만 확증 판정을 내리고, 처음으로 합격이 아닌 구성이 나오면 그 뒤 구성은 재더라도 "참고(확증 아님)"로만 적는다.
   - 계열 A의 순서: 비트 수가 높은 것부터 낮은 것 (지시서 2단계 "높은 비트부터 낮은 비트 순으로"). 같은 비트대의 파일이 여럿이면 파일 크기가 큰 것부터. 받을 파일 목록은 2단계 다운로드 승인 때 확정해 이 파일 7장에 적는다.
   - 계열 B의 순서: 남긴 전문가 224 → 192 → 128 (지시서 3단계의 순서, 적게 제거한 것부터).
   - 계열 C의 순서: 그 계열의 첫 측정 전에 정해 7장에 적는다. 파일 크기가 큰 것부터.
3. 지시서 2단계의 "90% 아래로 내려간 뒤 한 단계 더 측정"은 그대로 하되, 그 결과는 위 2에 따라 참고로 적는다.
4. 구성별 95% 구간은 지시서가 요구한 값이므로 모든 구성에 대해 함께 보고한다. 확증 판정에는 98.33% 구간을 쓴다.

| 근거 | 원문 | 확인 |
|---|---|---|
| 전체 α를 나눔: FDA 2022 부록 1 | "The most common form of the Bonferroni method divides the available total α ... equally among the chosen endpoints." 가중치를 달리할 수도 있으나 "should be prespecified" | 조사 |
| 합이 전체 α: 같은 문서 부록 4 | "the sum of all the individual alphas should equal the overall alpha" | 조사 |
| 고정 순서: 같은 문서 부록 5 | "tests endpoints in a predefined order, all at the same significance level alpha ..., moving to the next endpoint only after a success on the previous endpoint. Such a testing procedure requires (1) prospective specification of the testing sequence and (2) no further testing once the sequence breaks" | 조사 |
| 고정 순서: EMA(CPMP), *Points to Consider on Multiplicity Issues in Clinical Trials* (2002) 2.1.2 | "no reduction or splitting of α is necessary. The hierarchical order for testing null hypotheses, however, has to be pre-specified in the study protocol." 순서는 "a natural one"일 수 있다 | 직접 |
| 여러 비열등 검정에서 구간을 넓힘: FDA NI 2016 IV.G | "use of larger intervals that reflect adjustment for multiplicity (e.g., 97.5% confidence intervals or higher) may be needed" | 조사 |
| Bonferroni는 가정이 필요 없음: FDA 2022 부록 2 | "The Bonferroni and the Holm procedures are well known for being assumption-free." | 조사 |

"α를 계열에 나누고 각 계열 안에서 고정 순서로 검정한다"는 조합에 이름을 붙여 설명한 문장은 위 지침에서 찾지 못했다. 두 절차를 각각 지침대로 쓴 것이고, FDA 2022 부록 8의 그래프 방법(초기 α를 여러 가설에 나누고 합을 전체 α로 유지, 성공하면 다음 가설로 넘김)으로 그릴 수 있는 형태다. 계열을 3개로 나눈 것은 지시서의 단계 구성을 따른 것이다(6장).

### 2.6 작은 시험 (벤치마크당 앞 50문항)

채택 기법을 전체 문항으로 잴지 정하는 선별용이다. 합격 판정에 쓰지 않는다. 같은 통계량(R, 95% 구간, 기준선의 같은 200문항)을 계산하고, **95% 구간 상한이 0.90 아래일 때만 기각**한다(2.2의 "불합격" 조건, CONSORT Figure 1의 열등). 그 밖에는 전체 측정 후보로 남기고 수치와 함께 사용자에게 보고한다. 서버가 올라가지 않거나 실행 점검(5장)에 걸린 것은 판정 이전의 실패로 적는다.

## 3. 두 실행의 대조 (재현성)

같은 구성을 두 번 잰 결과가 체계적으로 다른지 검정한다. 구현: `scripts/56_compare_runs.py`.

- 벤치마크마다 McNemar 검정. 두 실행 가운데 한쪽만 맞힌 문항 수 b, c에 대해 귀무가설 "두 실행의 정답률이 같다"를 검정한다. p값은 정확 검정(b+c개가 확률 0.5의 이항분포를 따름, 양측)으로 구한다. 연속성 보정 카이제곱 (|b−c|−1)²/(b+c)도 함께 적는다(기준값 3.841).
- 벤치마크 4개를 검정하므로 Holm 절차로 보정한다. 전체 유의수준 양측 0.05.
- 하나라도 기각되면 측정을 멈추고 보고한다. 기각되지 않으면 두 실행의 문항 평균을 쓴다.

| 근거 | 원문 | 확인 |
|---|---|---|
| 쌍체 이진 자료에 McNemar: Dietterich, *Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms* (Neural Computation 1998) 초록, 3.1 | "McNemar's test is the only test with acceptable Type I error" (한 번만 실행할 수 있는 경우). 통계량과 기준 "χ²₁,₀.₉₅ = 3.841459" | 직접 |
| 정확(이항) 검정: NIST Dataplot Reference Manual, "McNemar Test" | b + c ≤ 20이면 이항분포(p = 0.5, n = b + c)로 판정, 그보다 크면 χ² 근사 | 직접 |
| Holm: FDA 2022 부록 2 | p값을 작은 것부터 α/m, α/(m−1), …와 비교. "The procedure stops ... whenever a step yields a non-significant result." | 조사 |
| 유의수준 0.05 | FDA 2022 II.B (위 2.2) | 조사 |

NIST는 b+c > 20이면 카이제곱 근사를 쓰지만, 근사가 흉내 내는 원래 분포가 이항분포이므로 모든 경우에 정확 검정을 쓴다.

한계: 이 검정은 두 실행의 **정답률 차이**만 본다. 응답이 얼마나 자주 뒤바뀌는지는 검정하지 않는다(Dietterich 3.1: McNemar는 "internal randomness"에서 오는 변동을 직접 재지 않는다). 그 변동은 2.4에 따라 신뢰구간에 들어간다. 또 "기각되지 않음"은 두 실행이 같다는 증명이 아니다 (ICH E9 3.3.2). 그래서 보고서에는 벤치마크별 불일치 문항 수와 점수 차이를 그대로 적는다.

2026-12-06 기준선 두 실행(채점 v3): 정확 p = 0.163(MMLU-Pro), 1.000(GSM8K), 0.585(KMMLU), 0.625(HumanEval). 기각 없음.

## 4. 채점 규칙

구현은 `scripts/57_score.py`(채점 규칙 v3)와 `scripts/score_humaneval.py`. 저장된 응답 원문을 채점하므로 같은 응답이면 언제 다시 채점해도 같은 점수가 나온다.

| 벤치마크 | 규칙 | 근거 | 확인 |
|---|---|---|---|
| MMLU-Pro | 응답에서 `**`를 지운 뒤 정규식 `answer is \(?([ABCDEFGHIJ])\)?`의 첫 일치 | 정규식과 첫 일치: lm-evaluation-harness 0.4.13 `mmlu_pro` 태스크의 필터. 출제 측 TIGER-AI-Lab/MMLU-Pro `extract_answer`의 1단계와 같은 식. `**` 제거: 출제 측 `evaluate_from_api.py` 236행 `response = response.replace('**', '')` | 직접 |
| GSM8K | 정규식 `The answer is (\-?[0-9\.\,]+).`의 첫 일치. 예측과 정답에서 `,` `\$` `(?s).*#### ` `\.$`를 지우고 대소문자 무시 문자열 비교 | lm-evaluation-harness 0.4.13 `gsm8k_cot_zeroshot` strict-match 필터와 exact_match 설정. 추출 실패가 오답인 것은 openai/grade-school-math `dataset.py`(`[invalid]`)와 같다 | 직접 |
| HumanEval | `프롬프트 + 응답의 코드 + 테스트 + check(entry_point)`를 격리 컨테이너에서 실행. 제한 시간 3.0초 | openai/human-eval `execution.py`의 `check_program` 구성, `evaluation.py`의 기본값 `timeout: float = 3.0`. 격리 실행은 업무지시서 6장 | 직접 |
| KMMLU | "정답: X" 형식의 마지막 일치 | **이 실험에서 정한 규칙**(6장) | — |

### 4.1 빈 응답과 추출 실패

- 오답으로 세고 분모에 남긴다. 실패 비율로 실행을 버리는 기준은 두지 않는다.
- 벤치마크별 실패 건수(빈 응답, 추출 실패)를 유지율 옆에 항상 적는다.
- 민감도 분석 세 가지를 함께 계산한다: (가) 추출을 "마지막 일치"로 바꿨을 때, (나) 기준선의 실패 문항을 모두 정답으로 쳤을 때(압축 구성에 가장 불리한 가정), (다) MMLU-Pro에서 `**`를 지우지 않고 lm-evaluation-harness 필터만 썼을 때.
- 원문에서 추출이 잘못되고 있는 것이 보이면 비율과 관계없이 멈추고 보고한다(업무지시서 9장).

| 근거 | 원문 | 확인 |
|---|---|---|
| 모든 문항을 분석에 넣음: ICH E9 5.2.1 | "the primary analysis should include all randomised subjects" | 직접 |
| 실패를 불리한 쪽으로 채움: FDA NI 2016 IV.F | "Imputation of missing data under the inferiority null hypothesis is one possible approach" | 조사 |
| 민감도 분석: ICH E9 5.3 | "An investigation should be made concerning the sensitivity of the results of analysis to the method of handling missing values" | 조사 |
| 비열등 판정에서의 단서: ICH E9 3.3.2, 5.2.3 | 전체 분석 집합은 비열등 판정에서 "generally not conservative" | 직접(3.3.2) / 조사 |

단서를 적용하면: 압축 구성의 실패를 오답으로 세는 것은 구성에 불리한 방향이라 문제가 없다. 기준선의 실패를 오답으로 세면 기준선 점수가 낮아져 유지율이 올라가는 쪽으로 치우칠 수 있다. 그래서 민감도 분석 (나)를 둔다.

### 4.2 공식 구현과 다른 점

- MMLU-Pro 출제 측 스크립트(`evaluate_from_local.py`)는 추출 실패를 무작위 추측으로 바꾼다. 여기서는 lm-evaluation-harness처럼 오답으로 센다. 무작위 추측은 점수에 우연을 더하고, 4.1의 근거와 방향이 다르기 때문이다.
- 출제 측의 2·3단계 추출(다른 형식, 마지막 단독 대문자)은 쓰지 않는다. lm-evaluation-harness와 같다.
- `**` 제거는 출제 측 API용 스크립트에만 있고, 출제 측 로컬 스크립트(`evaluate_from_local.py`)와 lm-evaluation-harness에는 없다. 이 실험은 채팅 형식으로 답을 받으므로 API용 스크립트의 처리를 따랐다. 채팅 모델은 답을 굵은 글씨로 감싸는 일이 있고("The answer is **(E)**."), 지우지 않으면 모델이 분명히 적은 답이 추출 실패가 된다. 압축 구성이 굵은 글씨를 쓰는 빈도가 기준선과 다르면 유지율이 형식 때문에 움직이게 된다. 지우지 않았을 때의 결과는 민감도 분석 (다)로 항상 함께 보고한다.
- 프롬프트는 네 벤치마크 모두 이 실험의 0-shot 채팅 형식이다(`scripts/lm_eval_tasks/`). MMLU-Pro와 KMMLU 논문의 5-shot 설정과 다르므로 이 실험의 절대 점수는 공개 순위표의 점수와 비교할 수 없다. 모든 구성에 같은 프롬프트를 쓰므로(업무지시서 4장 4항) 유지율 비교에는 영향이 없다.
- HumanEval 공식 구현은 모델이 함수 본문만 이어 쓴다고 전제한다. 채팅 모델은 함수 전체를 내므로 응답에서 코드 블록을 꺼내 프롬프트 뒤에 붙인다. 프롬프트의 보조 함수와 import가 살아 있게 하려는 것으로, 공식 `check_program`의 순서를 지킨다.

### 4.3 채점 규칙을 고친 경위 (2026-12-06)

기준선 두 실행을 잰 뒤 `q4-verify`가 v1 채점의 결함을 찾았다: HumanEval 2문항(38, 50번)이 프롬프트의 보조 함수가 빠져 NameError로 오답 처리됐고, MMLU-Pro 정규식이 대소문자 무시·마지막 일치여서 "Daniel", "just" 같은 낱말에서 답을 뽑았다. 위 공식 구현에 맞춰 고치고 저장된 응답을 다시 채점했다. 응답은 다시 생성하지 않았다.

- v1 → v2 기준선 평균: run1 0.8473 → 0.8478, run2 0.8534 → 0.8531. 정오가 바뀐 문항: run1 MMLU-Pro 3개(112, 230, 253), run2 MMLU-Pro 4개(22, 112, 160, 274), HumanEval 38·50번(두 실행 모두 오답 → 정답).
- **v2 → v3 (같은 날)**: v2를 `q4-verify`가 검토해, 위 MMLU-Pro 7개 가운데 6개(253 제외)는 모델이 정답을 굵은 글씨로 적었는데 lm-evaluation-harness 정규식이 `**` 때문에 잡지 못해 오답이 된 것임을 원문에서 확인했다. 출제 측 API용 스크립트의 `**` 제거를 더해 v3으로 다시 채점했다. 바뀐 문항은 그 6개뿐이다(모두 오답 → 정답). 기준선 평균: run1 0.8478 → 0.8495, run2 0.8531 → 0.8564.
- v3에서 남은 추출 실패: run1 MMLU-Pro 2개(188: 4,096토큰에서 잘려 답 없음, 224: `\boxed{}` 형식), run1 GSM8K 1개(32: 잘려 답 없음). run2는 0개. 잘린 응답 2개(run1 MMLU-Pro 119, 253)는 본문의 가정문("if the answer is D")에서 첫 일치가 뽑히지만 최종 답이 없어 어느 쪽이든 오답이다.
- 이 수정은 기준선의 응답을 본 뒤에 했다. 압축 구성의 전체 측정 결과는 아직 없었으므로 어느 구성에 유리한지 알 수 없는 상태였다. v1 정오는 `scores.json`의 `v1_exact_match`와 `humaneval_scored.json`에, `**`를 지우지 않은 v2 정오는 `correct_no_strip`에 남아 있다.

## 5. 판정 기준이 아닌 실행 점검

아래는 실행이 정해진 조건으로 돌았는지 확인하는 장치다. 통계적 판단이 아니며 근거는 업무지시서다.

| 점검 | 근거 |
|---|---|
| 슬롯당 컨텍스트 32768, 슬롯 4, 추론 off, temperature 0, 시드 1234가 아니면 시작하지 않음. 최대 출력 4,096은 태스크 설정 파일에 있고 그 해시를 기록 | 업무지시서 4장 4항, 6장 "고정 설정" |
| GPU 90°C 이상이 60초 이어지면 중단 | 업무지시서 9장 (90°C는 지시서 기본값. "유지"를 5초 간격 12회 연속으로 구현) |
| 메모리 부족은 1회로 중단, 같은 오류 2회면 중단 | 업무지시서 9장 |
| 프롬프트·문항 파일(`scripts/lm_eval_tasks/`, `results/eval_items.json`, `data/eval/`)의 해시가 기준선 `run.json`과 다르거나, 채점 파일의 해시(`scores.json`의 `scorer_sha256`)가 기준선 `scores.json`과 다르면 검증 실패 | 업무지시서 4장 4항, 7항 |

## 6. 근거 문헌 없이 이 실험에서 정한 것

숨기지 않고 여기에 모은다. 보고서에도 옮겨 적는다.

1. **KMMLU 정답 추출식**과 **0-shot 채팅 프롬프트**. KMMLU 논문은 정규식을 공개하지 않았고 공식 저장소는 열리지 않았다. 기준선 600개 응답에서 추출 실패 0건, 원문 대조로 확인했다.
2. **부트스트랩을 벤치마크 안에서 층화**하는 것(2.3).
3. **계열을 3개로 나눈 것과 같은 비중**(2.5). 지시서의 단계 구성에서 왔고, 같은 비중은 Bonferroni의 가장 흔한 형태다. 계열 수가 달랐다면 확증 수준(98.33%)도 달라진다.
4. **부트스트랩 10,000회와 시드 값**. 판정 방향에 영향을 주는 선택이 아니다.
5. **최종 답 구성을 한 번 더 재는 것**(2.4). Miller의 재표집 권고를 따르되 횟수 2는 기준선과 맞춘 것이다.
6. **온도 "유지"를 60초로 구현한 것**(5장).

## 7. 판정 순서 (측정 전에 적는다)

| 계열 | 순서 | 적은 날 |
|---|---|---|
| A 양자화 | Q8_0 → UD-Q6_K_XL → UD-Q5_K_XL → UD-Q4_K_XL → UD-Q3_K_XL → UD-Q2_K_XL (`unsloth/Qwen4-35B-A3B-GGUF`, 비트마다 하나, 높은 비트부터). 이 밖의 양자화본을 나중에 재면 "참고(확증 아님)"로 적는다 | 2026-12-06 (다운로드 승인 시점, 측정 전) |
| B 가지치기 | 224 → 192 → 128 | 2026-12-06 |
| C 조합·채택 기법 | REAP128 + UD-Q4_K_XL → REAP128 + UD-Q3_K_XL → REAP128 + UD-Q2_K_XL (파일 크기가 큰 것부터, 2.5의 규칙). 첫째는 공개 파일 `anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF`의 `Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf`(sha256 5a4bdb64…, 층당 128개 유지)이다. 둘째·셋째는 같은 저장소가 공개한 남긴 전문가 목록(`selections/qwen4-reap50.json`)으로 Unsloth의 해당 양자화본을 재양자화 없이 잘라 만드는 구성이며, 사용자가 4단계에서 승인할 때만 만든다. 테이블은 모두 Unsloth IQ4_NL. 이 밖의 조합이나 채택 기법을 재면 "참고(확증 아님)"로 적는다 | 2026-12-16 (계열 C의 첫 측정 전, 다운로드 전) |

## 8. 한계

- 문항이 벤치마크당 164~300개라 구간이 넓다. 기준선의 한 실행을 다른 한 실행과 비교해도 95% 구간 폭이 약 ±1.8%p다. 유지율이 90%에 가까운 구성은 "판정 불가"가 될 가능성이 크다. Miller는 새 평가 세트에 1,000문항 이상을 권한다. Dror 외(ACL 2018)는 쌍체 부트스트랩이 작은 테스트 세트에서 덜 효과적이라고 적었다.
- 백분위수 구간보다 정확하다고 알려진 BCa 구간은 쓰지 않았다. 1차 문헌을 열어 확인하지 못했기 때문이다.
- 계열 C의 순서는 계열 A·B의 결과를 본 뒤 정한다. 같은 문항을 쓰므로 앞 결과와 완전히 독립은 아니다.
- 인용한 임상 지침은 환자를 무작위 배정한 시험을 위한 문서다. 판정의 틀(사전 마진, 신뢰구간 한쪽 끝과 비교, 유의수준, 다중성 통제, 사전 명시)을 가져왔고, 계산은 같은 문항을 두 모델이 푸는 쌍체 구조에 맞는 방법(Koehn, Miller, Dietterich)을 썼다.
- 0.05/0.025는 관례다. NIST e-Handbook 7.1.3.1은 "The choice of α is somewhat arbitrary"라고 적고, 미국통계학회 성명(Wasserstein & Lazar 2016)은 p값이 기준선을 넘었는지만으로 결론을 내리지 말라고 한다. 그래서 판정과 함께 유지율, 구간, 실패 건수, 민감도 분석을 모두 보고한다.
- 확인하지 못해 인용하지 않은 것: McNemar(1947)와 Holm(1979) 원 논문, Efron·Tibshirani의 부트스트랩 횟수 권고, Fieller 정리, KMMLU 공식 저장소. FDA 두 문서는 조사 에이전트가 쪽 이미지로 읽었고 지휘는 원문 파일을 내려받지 못했다.

## 9. 보조 지표: 퍼플렉시티와 KL 발산 (판정에 쓰지 않는다)

2026-12-07 사용자 지시로 업무지시서 6장에 추가됐다. 1~8장의 판정 규칙과 채점 규칙은 바뀌지 않는다. 이 지표로는 합격·불합격을 정하지 않고, 유지율 옆에 나란히 적는다.

| 항목 | 규칙 | 근거 |
|---|---|---|
| 무엇을 재는가 | 구성마다 퍼플렉시티, 원본(BF16) 대비 퍼플렉시티 비율, 평균 KL 발산, 원본과 1순위 토큰이 같은 비율. 도구가 내는 불확도(±)를 함께 적는다 | llama.cpp `tools/perplexity/README.md`: 양자화 품질 지표로 퍼플렉시티, KL 발산, 토큰 확률 통계를 정의하고 불확도 계산법을 적는다 (설치된 소스 a105b192에서 지휘가 확인) |
| 글 | WikiText-2 테스트 세트 전체 (`wiki.test.raw`). 조각 수를 줄이지 않는다 | 같은 README: "The convention among contributors is to use the Wikitext-2 test set for testing unless noted otherwise" |
| 기준 | BF16의 로짓을 `--kl-divergence-base`로 저장하고, 각 구성을 같은 파일과 `--kl-divergence`로 비교 | 같은 README의 절차 |
| 조건 | 컨텍스트 512, 배치 2048 (도구 기본값), 시드 1234, 모델 로드 옵션은 서버 측정과 같음. 구성 사이에 바뀌는 것은 모델 파일뿐 | 업무지시서 4장 (모든 구성에 같은 조건) |
| 왜 판정에 쓰지 않는가 | 이 값들은 원본의 출력 분포에서 얼마나 멀어졌는지를 말하고, 과제 정확도로 환산되지 않는다. 합격 기준은 지시서 1장의 벤치마크 평균이다 | 업무지시서 1장, 6장 |

- 왜 넣는가: 벤치마크 1,064문항의 유지율 구간은 반폭이 약 0.015~0.018이라 그보다 작은 저하를 가려내지 못한다(8장). 토큰 단위 지표는 표본이 훨씬 많아 작은 차이도 드러난다.
- 구현: `scripts/75_perplexity.sh`, `scripts/76_ppl_parse.py`. 결과는 `results/ppl/<이름>.json`, 도구 출력 원문은 `logs/ppl_<이름>.log`.
- 근거 문헌 없이 정한 것: 컨텍스트 512와 배치 2048을 도구 기본값 그대로 쓴 것, WikiText-2 하나만 쓴 것(C4는 필요하면 승인을 받아 추가). 값 자체를 판정에 쓰지 않으므로 판정 방향에는 영향이 없다.
- 한계: WikiText-2는 영어 백과사전 글이라 한국어·코드·산수 풀이에서의 차이는 재지 못한다. 양자화본을 만든 쪽의 보정 데이터에 위키 글이 들어 있었는지는 확인하지 못했다. 양자화 논문들(GPTQ 등)이 같은 데이터로 퍼플렉시티를 보고한다는 것은 이번에 원문을 열어 확인하지 않아 근거로 쓰지 않았다.

## 변경 기록

- 2026-12-06 최초 확정 (커밋 17b2f5b).
- 2026-12-06 채점 v2 → v3: MMLU-Pro 추출 전 `**` 제거(4장 표, 4.2, 4.3), 민감도 분석 (다) 추가, 5장의 시작 전 점검과 해시 대조 규칙을 코드와 맞춤. `q4-verify`의 검토 결과에 따른 수정이다. 이 시점까지 압축 구성의 전체 측정은 없다.
- 2026-12-06 7장에 계열 A의 판정 순서를 적음. 규칙 변경은 없다.
- 2026-12-07 9장(보조 지표: 퍼플렉시티와 KL 발산) 추가. 사용자 지시와 승인(2026-12-07)에 따른 것이고 업무지시서 6장에도 같은 날 추가됐다. 1~8장의 판정·채점 규칙은 바꾸지 않았으므로 저장된 응답을 다시 채점하지 않는다. 이 시점에 양자화 6개 구성의 전체 측정과 검증이 끝나 있었고, 그 실행들의 `run.json`에는 이 변경 전의 파일 해시(fd4fb93c…)가 남아 있다.
- 2026-12-16 7장에 계열 C의 판정 순서를 적음. 계열 C의 어떤 구성도 받거나 재기 전이다. 규칙 변경은 없으므로 저장된 응답을 다시 채점하지 않는다. 순서에 넣을 구성을 고른 것(공개된 128개 유지 목록 하나와 계열 A에서 잰 4·3·2비트)은 이 실험에서 정한 것이다.

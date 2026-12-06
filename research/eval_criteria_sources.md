# 평가·판정 기준의 근거 문서 조사

- 작성: q4-research, 2026-12-06
- 목적: 판정 규칙(비열등성 판정, 재현성 판정, 다중성, 추출 실패 처리, 유의수준)을 공신력 있는 문서에 근거하게 하기 위한 1차 문서 확인 기록.
- 이 문서는 문서가 **무엇이라고 하는지**만 정리한다. 우리 규칙은 지휘가 정한다.
- 표기
  - 원문 인용은 영어 원문 그대로 둔다. 번역은 `→` 뒤에 붙인다.
  - **[직접 확인]**: PDF 쪽 이미지나 원문 텍스트를 직접 보고 옮긴 것.
  - **[도구 경유]**: 웹 페이지를 요약 도구(WebFetch)로 읽어 인용문을 돌려받은 것. 원문의 문장을 짧게 돌려받았지만 쪽 이미지를 직접 보지는 않았다. 판정 규칙 문서에 인용하기 전에 원문에서 문구를 한 번 더 대조하기를 권한다.
  - **[추정]**: 문서 내용을 우리 실험에 옮길 때의 내 해석. 문서의 주장이 아니다.

---

## 1. 비열등성(non-inferiority) 판정

### 1-A. FDA, "Non-Inferiority Clinical Trials to Establish Effectiveness — Guidance for Industry"

- 기관·연도: U.S. FDA (CDER/CBER), 2016년 11월. 비구속 권고(Contains Nonbinding Recommendations).
- 링크: https://www.fda.gov/media/78504/download
- 읽은 범위: 일부만 읽음. PDF 1–12쪽(문서 표지~p.9), 17–19쪽(p.14–16), 30–35쪽(p.27–32)을 쪽 이미지로 직접 읽음. 부록 예시(p.37 이후)는 읽지 않음.

근거 인용 [직접 확인]

1. CI 상한과 마진 비교 (III.A, p.5)
   > "A statistical test of the above hypothesis is provided by comparing the upper bound of the two-sided confidence interval for C-T with the NI margin, M, which is specified in advance. If the upper bound is less than M, non-inferiority of T relative to C is established."

   → C−T(대조 − 시험)의 양측 신뢰구간 상한을 사전에 정한 마진 M과 비교해, 상한이 M보다 작으면 비열등이 입증된다.
2. 가설 (III.A, p.4): "Ho: C – T ≥ M (T is inferior to the control (C) by M or more)" / "Ha: C – T < M (T is inferior to the control (C) by less than M)"
3. 양측 95% = 단측 0.025 (III.C, p.8)
   > "This is generally done by ensuring that the upper bound of the 95% two-sided confidence interval for C-T in the NI trial is smaller than M1. Use of this interval corresponds to a one-sided test size (alpha level) of 0.025 in testing the NI hypothesis stated above."

   같은 쪽: "just as a two-sided test size (alpha level) of 0.05 is traditionally the standard used for defining success in a superiority trial."
   III.A(p.3)에서도 양측 95% CI 하한을 "equivalent to the lower bound of a one-sided 97.5% confidence interval"이라고 쓴다.
4. 효과 보존 비율, 상대 척도 마진 (III.C p.9, IV.C.1 p.28)
   - p.9: "This can be described as an absolute difference in effect (typical of antibiotic trials) or as a fraction of the risk reduction provided by the control (typical in cardiovascular outcome trials)."
   - p.28: "Choosing M2 as 50% of M1 has become usual practice for cardiovascular (CV) outcome studies" / "Note that the M2 of 50% of M1 is on a relative scale, whereas the 10-15% is on the risk difference scale for antibiotic drugs."
   - 정의(p.9): "M1 = the entire effect of the active control assumed to be present in the NI study" / "M2 = the largest clinically acceptable difference (degree of inferiority) of the test drug compared to the active control"
   - 합성법(synthesis, IV.C.2, p.29): "In the synthesis approach, M1 is not prespecified, but the percent of active control effect to be preserved is prespecified."
5. 결과 분류 (Figure 2와 설명, p.6). 시나리오별 결론을 그림으로 보인다.
   - "NI is demonstrated"(1, 4)
   - "NI is not demonstrated"(2, 3)
   - "superiority and NI are demonstrated"(5)
   - 6번: "demonstrating NI ... but at the same time the 95% CI for C-T is above zero, indicating that T is actually inferior to C, even while meeting the NI standard"

   이 문서에는 "inconclusive"라는 낱말이 없다. 대신 "NI is not demonstrated"를 쓴다.
6. 마진의 사전 명시 (III.C p.8 "prespecified NI margin (M)", IV.G p.31)
   > "An unplanned determination of non-inferiority following failure to show superiority, when the margin was not determined until results of the trial were known, would not be sufficient for demonstrating non-inferiority of the test drug."
7. 마진 경계 근처의 판단 (IV.D, p.30)
   > "failing to exclude M2 by a small amount (e.g., ruling out a loss of 52% of M1 rather than a prespecified loss of 50% of M1) may be acceptable"

   M1을 배제하지 못하면 받아들이지 않는다는 것과 구분해서 쓴다.

구체적 값: 양측 95% CI(단측 α = 0.025). 사전에 정한 마진. CV 연구에서는 M2 = M1의 50%가 관례, 항생제 연구에서는 위험차 10–15%가 관례(p.28).

우리 실험에 옮길 때 주의 [추정]
- 이 지침의 마진은 "활성 대조약의 위약 대비 효과" 일부를 보존하는 구조(M1, M2)다. 우리의 "원본 정확도의 90%"는 효과 보존 비율이 아니라 **원본 점수 자체에 대한 비**다. "비율 형태의 마진"이라는 형식만 같다. 지침의 0.5(50% 보존) 같은 값을 우리 0.90의 근거로 쓸 수는 없다. 0.90은 지시서가 정한 값으로 인용해야 한다.
- 지침은 차이(C−T)의 CI를 쓴다. 우리 지표는 비(구성/기준선)이므로 "비의 CI 하한 ≥ 0.90"으로 바꿔 써야 한다. 비의 CI 계산법은 4절 참조.

### 1-B. ICH E9, "Statistical Principles for Clinical Trials"

- 기관·연도: ICH Harmonised Tripartite Guideline, Step 4, 1998-02-05.
- 링크: https://database.ich.org/sites/default/files/E9_Guideline.pdf
- 읽은 범위: 일부만 읽음. PDF 1–5쪽(목차·서론), 18–20쪽(3.3, p.14–16), 25–30쪽(4.5 끝~5.7, p.21–26)을 쪽 이미지로 직접 읽음.

근거 인용 [직접 확인]
- 3.3.2 (p.15): "An equivalence margin should be specified in the protocol; ... only the lower margin is needed for the active control non-inferiority trial."
- 3.3.2 (p.15–16): "Statistical analysis is generally based on the use of confidence intervals (see Section 5.5). ... For non-inferiority trials a one-sided interval should be used."
- 3.3.2 (p.16): "Concluding equivalence or non-inferiority based on observing a non-significant test result of the null hypothesis that there is no difference between the investigational product and the active comparator is inappropriate."

  → "차이가 유의하지 않다"를 비열등 근거로 쓰면 안 된다.
- 3.3.2 (p.15): "The equivalence (or non-inferiority) trial is not conservative in nature, so that many flaws in the design or conduct of the trial will tend to bias the results towards a conclusion of equivalence."
- 5.5 (p.25): "The approach of setting type I errors for one-sided tests at half the conventional type I error used in two-sided tests is preferable in regulatory settings."

구체적 값: 단측 검정의 α는 양측 관례값의 절반(0.05 → 0.025). 마진은 프로토콜에 명시.

### 1-C. ICH E10, "Choice of Control Group and Related Issues in Clinical Trials"

- ICH, Step 4, 2000-07-20.
- 링크: https://database.ich.org/sites/default/files/E10_Guideline.pdf
- 읽은 범위: 일부만 읽음. PDF 1–4쪽(목차), 15–17쪽(1.5.1.1–1.5.1.2, p.9–11)을 직접 읽음.

근거 인용 [직접 확인]
- 1.5.1.1 (p.9): "If the confidence interval for the difference between the test and control treatments excludes a degree of inferiority of the test treatment as large as, or larger than, the margin, the test treatment can be declared non-inferior; if the confidence interval includes a difference as large as the margin, the test treatment cannot be declared non-inferior."
- 1.5.1.1 (p.9): "The determination of the margin in a non-inferiority trial is based on both statistical reasoning and clinical judgment, should reflect uncertainties in the evidence on which the choice is based, and should be suitably conservative."
- 같은 절: "Note that exactly how to calculate the margin is not described in this document"

구체적 값: 없음(CI 수준은 E9로 넘김).

### 1-D. CONSORT 비열등성·동등성 확장 (Piaggio, Elbourne, Pocock, Evans, Altman; CONSORT Group)

- JAMA 2012;308(24):2594–2604.
- 링크: https://jamanetwork.com/journals/jama/fullarticle/1487502
- 읽은 범위: 일부만 읽음. 도구 경유로 앞 100,000자를 읽었고 나머지 약 30,000자는 읽지 않음. 쪽 이미지는 보지 않음.

근거 인용 [도구 경유]
- Item 12a 설명: "Judgment of the results in relation to the study hypothesis is based on the location of the whole CI in relation to Δ"
- Item 12a 설명: "the upper bound of the 2-sided (1 − 2α) × 100% CI for the (deleterious) treatment effect or the upper bound of the 1-sided (1 − α) × 100% CI"
- Item 12a 예시 2: "Noninferiority was declared if the upper limit of the one-sided 97.5% confidence interval (CI)" (뒷부분은 돌려받지 못함)
- Figure 1 제목: "Possible Scenarios of Observed Treatment Differences for Adverse Outcomes (Harms) in Noninferiority Trials". 캡션: "Error bars indicate 2-sided 95% CIs."
  - 시나리오 B, C: "the new treatment is noninferior but not shown to be superior"
  - 시나리오 E, F: noninferiority에 대해 "inconclusive"
  - 시나리오 H: CI 전체가 Δ 위에 있으면 열등(inferior)
- Item 7a 설명: "The margin of noninferiority Δ should be specified and preferably justified on clinical grounds."
- Item 22 설명: "whether those conclusions are stable with respect to different types of analyses (eg, ITT, per-protocol)"

구체적 값: 양측 (1−2α)×100% CI 또는 단측 (1−α)×100% CI. 예시는 단측 97.5% / 양측 95%.

**"비열등 / 열등 / 판정 불가(inconclusive)" 3분류를 명시적으로 쓰는 문서는 CONSORT 확장(Figure 1)이다(도구 경유 확인).** FDA 2016은 "NI is demonstrated / not demonstrated"와 "T is actually inferior" 시나리오로 나눈다.

### 1절 공통: 우리 실험에 옮길 때 주의 [추정]
- 임상 지침은 독립된 두 군(무작위 배정)을 전제로 한다. 우리는 같은 문항을 두 모델이 푸는 쌍체 자료라서 CI 계산은 쌍체 방법(2, 4절)으로 해야 한다. 판정 틀(CI 한쪽 끝과 사전 마진 비교, 단측 2.5%)은 그대로 옮길 수 있다고 본다.
- "모집단"은 환자가 아니라 "벤치마크 문항의 초모집단"이다. Miller(2절)가 이 관점을 명시한다.

---

## 2. LLM 평가의 통계 처리

### 2-A. Evan Miller, "Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations"

- arXiv:2411.00640v1, 2024-11-01. **프리프린트.** 저자 소속은 열어서 확인하지 않음.
- 링크: https://arxiv.org/abs/2411.00640 , HTML: https://arxiv.org/html/2411.00640v1
- 읽은 범위: 본문 읽음(도구 경유, HTML 전체를 질의). 식은 HTML 렌더링에서 재구성된 것이라 PDF 표기와 조금 다를 수 있다고 도구가 알려 왔다.

근거 인용 [도구 경유]
- 권고 목록(§1)
  1. "Computing standard errors of the mean using the Central Limit Theorem"
  2. "When questions are drawn in related groups, computing clustered standard errors"
  3. "Reducing variance by resampling answers and by analyzing next-token probabilities"
  4. "conducting statistical inference on the question-level paired differences" + "rather than the population-level summary statistics"
  5. "Using power analysis to determine whether an eval (or a random subsample) is capable of testing a hypothesis of interest"
- 표준오차 보고(§2.1): "We suggest reporting the standard error of the mean alongside (beneath) the mean when reporting eval scores."
- 95% CI 식
  - 식 (3): CI₉₅% = s̄ ± 1.96 × SE_CLT
  - 식 (5): CI_{A−B,95%} = μ̂_{A−B} ± 1.96 × SE_{A−B}
- 쌍체(§4.2): "We therefore recommend using the paired version of the standard error estimate wherever practicable."
  - 식 (7): SE_{A−B,paired} = √( Var(s_{A−B}) / n ), 여기서 Var는 문항별 차이 s_{A−B,i}의 표본분산 (1/(n−1))Σ(s_{A−B,i} − s̄_{A−B})²
  - 무번호 식: Var(μ̂_{A−B,paired}) = (Var(s_A) + Var(s_B) − 2Cov(s_A, s_B))/n. 두 모델의 문항별 점수가 양의 상관이면 분산이 줄어든다.
- 재표집(답이 실행마다 달라지는 경우)
  - §3.1: "Suppose each question is sampled (answered) K times". 문항 점수는 K개 답의 평균이고, 표준오차는 문항 수준 평균들로 계산한다.
  - §3.1: "Note that computing a pooled standard error across all KN answers will be inconsistent"
  - 분산 분해(§3, 무번호): Var(μ̂) = Var(s)/n = (Var(x) + E[σᵢ²])/n. "This decomposition is additive, and follows from the law of total variance." (x: 문항의 조건부 평균 점수, σᵢ²: 문항 i 안의 답 사이 분산)
  - 문항 i의 평균 점수 분산(§3.1, 무번호): Var(sᵢ) = σᵢ²/K
- K의 선택(§3.3 "Don't touch the thermostat!"): "choose a $K$ such that $\mathbb{E}[\sigma_i^2]/K \ll \mathrm{Var}(x)$". 같은 절: "In neither case should the sampling temperature be adjusted for the sake of reducing variance in the scores."
- 군집 표준오차(§2.2, 식 (4)), 쌍체+군집(식 (8)).
- 검정력/표본 크기(§5)
  - 식 (9): n = (z_{α/2} + z_β)² (ω² + σ²_A/K_A + σ²_B/K_B) / δ²
  - 식 (10): 최소 검출 효과(MDE) δ
  - "new evals should contain at least 1,000 questions in order to have good signaling ability."
- 부트스트랩에 대해: "we regard bootstrapping as unnecessary unless a complicated sampling scheme or estimator is being used."
- 이 논문에 없는 것: McNemar, 다중 비교, 두 평균의 비, 비열등성(도구가 "언급 없음"으로 답함). 소표본에서 CLT의 한계도 정량적으로 다루지 않는다("having scores with finite variance and a large number of questions"라는 조건만 있음).

구체적 값: 95% CI = ±1.96·SE. K는 E[σᵢ²]/K ≪ Var(x)가 되도록. 새 평가 세트는 1,000문항 이상 권장.

우리 실험에 옮길 때 주의 [추정]
- 우리 기준선 2회 측정에서 정오가 뒤바뀐 문항(11–32개/300)은 Miller의 σᵢ²(문항 안 분산)가 0이 아니라는 직접 증거다. Miller 틀에서는 실행 1회 결과의 SE가 E[σᵢ²]/n 항을 이미 포함한다(1회=K=1). 따라서 단일 실행으로 계산한 쌍체 SE도 재표집 잡음을 반영한다. 다만 K=1이면 그 잡음을 줄이지 못한다.
- 우리 지표는 차이가 아니라 비다. Miller는 비를 다루지 않으므로 비의 CI는 4절 방법으로 보충해야 한다. "estimator가 복잡하면 부트스트랩"이라는 Miller의 단서가 여기에 해당한다고 본다.
- 문항 300개는 Miller의 "1,000문항 이상" 권고보다 적다. 이 권고는 새 평가 세트를 설계할 때의 것이며, 기존 세트를 재는 우리 경우에는 검정력이 낮다는 뜻으로 읽힌다.

### 2-B. Dror, Baumer, Shlomov, Reichart, "The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing"

- ACL 2018 (Long Papers), pp.1383–1392.
- 링크: https://aclanthology.org/P18-1128.pdf
- 읽은 범위: 일부만 읽음. PDF 1–6쪽(서론~3.3)을 쪽 이미지로 직접 읽음. 4절 이후(설문 결과·열린 문제)는 읽지 않음.

근거 인용 [직접 확인]
- 2.1 (p.1385): "the researcher should pre-define an arbitrary, fixed threshold value α, a.k.a the significance level. Only if p−value < α then the null hypothesis is rejected."
- 3.2.2 McNemar (p.1387): "This test is designed for paired nominal observations (binary labels)." / "Under the null hypothesis, with a sufficiently large number of disagreements between the algorithms, the test statistic has a distribution of χ2 with one degree of freedom."
- 3.2.2 Paired bootstrap (p.1388): "The test is less effective for small test sets, as it assumes that the test set distribution does not deviate too much from the population distribution."
- Figure 1 결정 트리(p.1388): 검정통계량의 분포를 알면 모수 검정, 모르면 자료 크기에 따라 "Use bootstrap or randomization test"(작을 때) / "Use sampling-free non-parametric test"(클 때).

### 2-C. 그 밖의 문서
- NIST의 LLM 벤치마크 비교 통계 자료와 다른 주요 학회 논문은 찾아보지 못했다(시간 배분상 검색하지 않음). "확인하지 못한 것"에 적었다.

---

## 3. 쌍체 이진 자료의 유의성 검정 (McNemar)

### 3-A. Dietterich, "Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms"

- Neural Computation 10(7):1895–1923, 1998. 아래 링크는 저자 사본(1997-12-30 판).
- 링크: https://web.engr.oregonstate.edu/~tgd/publications/dietterich-approximate-statistical-tests-nc1998.pdf
- 읽은 범위: 일부만 읽음. PDF 1–8쪽(초록, 1–3.2절)을 쪽 이미지로 직접 읽음. 실험·결론 절은 읽지 않음.

근거 인용 [직접 확인]
- 초록: "For algorithms that can be executed only once, McNemar's test is the only test with acceptable Type I error. For algorithms that can be executed ten times, the 5x2cv test is recommended"
- 3.1 (p.7): 분할표 n00(둘 다 틀림), n01(A만 틀림), n10(B만 틀림), n11(둘 다 맞음). "Under the null hypothesis, the two algorithms should have the same error rate, which means that n01 = n10."
- 3.1 식(p.7), 연속성 보정 포함:

      (|n01 − n10| − 1)² / (n01 + n10)

  > "The following statistic is distributed (approximately) as χ2 with 1 degree of freedom; it incorporates a "continuity correction" term (of −1 in the numerator)"

  > "If the null hypothesis is correct, then the probability that this quantity is greater than χ²₁,₀.₉₅ = 3.841459 is less than 0.05."
- 3.1 한계 (p.7–8): "it does not directly measure variability due to the choice of the training set or the internal randomness of the learning algorithm. ... Hence, McNemar's test should only be applied if we believe these sources of variability are small."
- 3.2 (p.8): 같은 테스트 세트에서 잰 두 비율을 독립으로 보는 차이 검정은 "because pA and pB are each measured on the same test set T, they are not independent."라서 문제가 된다. 대안으로 se′ = √((n01+n10)/n²)를 쓴다.
- 정확(이항) 검정으로 바꾸는 조건: 읽은 범위(1–8쪽)에서는 **찾지 못함**.

구체적 값: χ²(1) 기준 3.841459 (α = 0.05). 연속성 보정 −1.

### 3-B. NIST Dataplot Reference Manual, "MCNEMAR TEST"

- 기관: NIST Information Technology Laboratory. 문서 연도는 페이지에서 확인하지 않음.
- 링크: https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/mcnemar.htm
- 읽은 범위: 페이지 전체(도구 경유).

근거 인용 [도구 경유]
- 귀무가설: "P1 = P2 for all i" (P1 = P(Xi=0, Yi=1), P2 = P(Xi=1, Yi=0))
- 대표본: "If b + c > 20, T1 = (b - c)2/(b + c)". 기각역 "T1 > χ²(1-α,1)".
- 소표본: "If b + c ≤ 20, T2 = b". 이항분포(p = 0.5, n = b + c)로 판정(BINPPF(α/2, 0.5, b+c)).
- 연속성 보정판: "There is also a continuity corrected version of the T1": (|b − c| − 1)²/(b + c)
- 참고문헌: Conover (1999) *Practical Nonparametric Statistics*, 3rd ed., pp.166–169. Fleiss, Levin, Paik (2003) *Statistical Methods for Rates and Proportions*, 3rd ed., p.375.
- 페이지의 출력 예시는 "SMALL SAMPLE CASE (N < 20)"라는 표기를 쓰는데, 본문의 기준(b+c ≤ 20)과 표기가 조금 다르다.

구체적 값: 불일치 쌍 b + c ≤ 20이면 정확 이항 검정, > 20이면 χ²(1) 근사. α는 기본값 없음.

### 3-C. McNemar (1947) 원 논문, Agresti 교재
- 열지 못함. McNemar 1947(Psychometrika)은 유료 접근이라 시도하지 않았고, Agresti 교재도 열지 않았다. Dror 2018이 McNemar 1947을 인용하는 것만 확인했다.

### 3절: 우리 실험에 옮길 때 주의 [추정]
- 기준선 2회 측정의 MMLU-Pro 불일치 쌍은 20 + 12 = 32 > 20이다. 그래서 NIST 기준으로는 χ² 근사 구간에 들어간다. 불일치가 11개 같은 벤치마크는 ≤ 20이라 정확 이항 검정 쪽이다.
- McNemar는 **두 방향 불일치의 비대칭**(n01 ≠ n10)을 검정한다. 불일치 쌍의 **총수**가 많은지는 검정하지 않는다. 같은 모델을 두 번 잰 경우 귀무가설 "두 실행의 정답률이 같다"를 검정하는 데는 맞다. 하지만 "응답이 얼마나 흔들리는가"(재현성 정도)는 McNemar로 판정되지 않는다. 그 양은 Miller의 E[σᵢ²]에 해당한다.
- Dietterich의 권고 맥락은 "학습을 한 번만 돌릴 수 있는 두 알고리즘 비교"다. 우리처럼 같은 모델을 반복 추론해 생기는 내부 무작위성은 Dietterich가 McNemar로는 측정되지 않는다고 적은 바로 그 출처("internal randomness")에 해당한다.

---

## 4. 비율(두 평균의 비)의 신뢰구간

### 4-A. Koehn, "Statistical Significance Tests for Machine Translation Evaluation"

- EMNLP 2004.
- 링크: https://aclanthology.org/W04-3250.pdf
- 읽은 범위: 본문 읽음(8쪽 전체 직접).

근거 인용 [직접 확인]
- §5 (p.5): "If we do this for a large number s of test sets (say 1000 times), we can sort the corresponding BLEU scores. If we drop the top 2.5% and bottom 2.5% of BLEU scores, we have the remaining 95% of BLEU scores in an interval [a, b]."
- §5 가정(p.5): "Estimating the confidence interval from a large number of test sets with n test sentences drawn from a set of n test sentences with replacement is as good as estimating the confidence interval for test sets size n from a large number of test sets with n test sentences drawn from an infinite set of test sentences."
- §5 (p.6): "We use the 1000 BLEU scores to estimate the confidence interval. We drop the top 25 and bottom 25 BLEU scores"
- §6 쌍체 부트스트랩(p.6): "we repeatedly (say, 1000 times) create new virtual test sets by drawing sentences with replacement from the collection. For each set, we compute the evaluation metric score for both systems. ... If, say, one system outperforms the other system 95% of the time, we draw the conclusion that it is better with 95% statistical significance. We call this method paired bootstrap resampling"
- §7.1 (p.7): 300문장 테스트 세트에 대해 "we can reliably draw the right conclusion, if the true BLEU score difference is at least 2-3%." 단서: "this particular finding is specific to our test scenario"
- §7.2 (p.7): "While the 95% statistical significance level is the most commonly used for historical reasons"

구체적 값: 재표집 1000회. 백분위수 95% 구간(상하 2.5% 제거). 300문장 세트에서 검증.

### 4-B. Efron & Narasimhan, "The automatic construction of bootstrap confidence intervals"

- Journal of Computational and Graphical Statistics 29(3):608–619, 2020. doi:10.1080/10618600.2020.1714633.
- 링크: https://pmc.ncbi.nlm.nih.gov/articles/PMC7958418
- 읽은 범위: 본문 읽음(도구 경유).

근거 인용 [도구 경유]
- B 권고(§1): "modern computing power makes B = 2000 bootstrap replications routinely feasible in a great range of real applications"
- §1: "Stopping at B = 1000 would magnify the Monte Carlo error by about 2." / §3(당뇨병 예): "B = 2000 was sufficient and not greatly wasteful."
- BCa 끝점: 식 (2.2), 편향 보정 ẑ0와 가속 â 사용. 백분위수 방법은 식 (2.2)에서 z0 = a = 0인 경우(§2). ẑ0 = Φ⁻¹(Ĝ(θ̂)) (식 2.9).
- 가속 추정(§3): 잭나이프 차이 d_i = θ̂(i) − θ̂(·). 식 (3.12): â = (1/6) Σ d_i³ / (Σ d_i²)^{3/2}
- 몬테카를로 오차: bcajack은 "an estimate of standard deviation of the Monte Carlo bootstrap confidence limits"를 보고한다(§1). B개 복제를 J개 군으로 나눠 잭나이프로 추정한다(§3).
- 비모수 일표본 부트스트랩(§3): "a one-sample problem" / 표본은 "n random draws, with replacement, from the set of original observations". 행(사례) 단위로 재표집한다(§1, 당뇨병 자료).

구체적 값: CI용 B = 2000. B = 1000이면 몬테카를로 오차가 약 2배.

### 4-C. Efron & Tibshirani 1986 (Statistical Science), Efron 1987 (JASA, BCa), Efron & Tibshirani 1993 교재
- 열지 못함.
  - Project Euclid(1986 논문)는 빈 페이지를 돌려줬다.
  - core.ac.uk 사본은 403이 났다.
  - Efron & Hastie *Computer Age Statistical Inference* PDF는 404가 났다.
  - JASA 1987은 유료라 시도하지 않았다.
- "SE에는 B ≈ 200, CI에는 B ≈ 1000"이라는 널리 알려진 권고는 2차 문헌 검색 결과에만 보였다. 1차 문서에서 **확인하지 못했다.** 인용에 쓰지 말 것.

### 4-D. Fieller 정리, 델타 방법
- 1차 문서를 찾거나 열지 않았다(확인하지 못함).

### 4절: 우리 실험에 옮길 때 주의 [추정]
- 우리 비 R = (4개 벤치마크 평균 정확도_구성) / (같은 것_기준선)은 Efron & Narasimhan의 "복잡한 통계량"에 해당한다. 문항이 벤치마크별로 다른 모집단이므로 재표집은 **벤치마크 안에서 층화**해야 각 벤치마크의 문항 수가 유지된다. 이 층화는 문서에 직접 쓰여 있지 않다. 쌍체 유지(같은 문항 표본을 양쪽에 함께 쓰기)는 Koehn §6의 방식과 같다.
- 정확도가 0/1이고 문항 수가 164–300이라 BCa의 가속 보정이 백분위수 구간과 얼마나 다를지는 확인하지 않았다.
- Koehn의 B = 1000과 Efron & Narasimhan의 B = 2000은 서로 모순되지 않는다. 앞의 것은 예시값("say"), 뒤의 것은 몬테카를로 오차를 고려한 권고다. 현재 설정 10,000회는 둘보다 크다.

---

## 5. 여러 구성을 차례로 검정할 때의 다중성

### 5-A. FDA, "Multiple Endpoints in Clinical Trials — Guidance for Industry"

- U.S. FDA (CDER/CBER), 2022년 10월(최종본). 비구속 권고.
- 링크: https://www.fda.gov/media/162416/download
- 읽은 범위: 일부만 읽음. PDF 1–4쪽, 7–8쪽(II.B–C, p.4–5), 21–24쪽(부록 1–7, p.18–21)을 쪽 이미지로 직접 읽음.

근거 인용 [직접 확인]
- 유의수준 관례(II.B, p.4): "The most widely used values for α are 0.05 for two-sided tests and 0.025 for one-sided tests."
- 사전 명시(II.B, p.5): "To control the Type I error rate, it is critical that sponsors prospectively specify the following: all endpoints ... all data analyses that will be performed"
- 다중성 예시(II.C, p.5): 독립 끝점 2개면 약 0.05, 3개면 약 7%, 10개면 약 22%로 전체 1종 오류율이 커진다.
- 고정 순서 절차(부록 5, p.20, 225–231행)
  > "A fixed-sequence statistical testing procedure tests endpoints in a predefined order, all at the same significance level alpha (e.g., α = 0.05), moving to the next endpoint only after a success on the previous endpoint. Such a testing procedure requires (1) prospective specification of the testing sequence and (2) no further testing once the sequence breaks"
- 같은 절(233–236행): "The appeal of the fixed-sequence testing method is that it does not require any alpha adjustment of the individual tests. Its main drawback is that if a hypothesis in the sequence is not rejected, statistical significance cannot be achieved for the endpoints planned for the subsequent hypotheses"
- 같은 절(244–248행): "carefully selecting the ordering of the tests of hypotheses is critical. ... It is often not possible to determine a priori the best order for testing"
- Holm 절차(부록 2, p.18–19): p값을 작은 순으로 정렬하고 p(1)을 α/m, p(2)를 α/(m−1), …, 마지막을 α와 비교한다. "The procedure stops, however, whenever a step yields a non-significant result."
- (p.19) "The Bonferroni and the Holm procedures are well known for being assumption-free."
- 방법 선택(부록 서두, p.18): "The method, however, should be decided upon prospectively."
- NI 지침과의 연결: FDA NI 2016 IV.G(p.31–32)는 여러 끝점이나 여러 용량의 NI 검정에서 "it would not be appropriate to apply 95% confidence intervals for multiple tests ... use of larger intervals that reflect adjustment for multiplicity (e.g., 97.5% confidence intervals or higher) may be needed."라고 쓴다. 같은 쪽에서 끝점 1개·용량 1개면 NI 다음에 우월성을 검정하는 순차 절차는 "Type I error rates for tests of both non-inferiority and superiority controlled at the 2.5% level"이라고 한다.

### 5-B. EMA(CPMP), "Points to Consider on Multiplicity Issues in Clinical Trials"

- CPMP/EWP/908/99, 2002-09-19 채택.
- 링크: https://www.ema.europa.eu/en/documents/scientific-guideline/points-consider-multiplicity-issues-clinical-trials_en.pdf
- 읽은 범위: 일부만 읽음. PDF 1–5쪽(1–2.4절)을 직접 읽음. 11쪽 중 6–11쪽은 읽지 않음. EMA 페이지에 개정 작업 이력이 보였으나 현재 유효 판이 이 2002년 판인지 확인하지 않았다.

근거 인용 [직접 확인]
- 2.1.2 (p.3/10): "No formal adjustment is necessary. However, no confirmatory claims can be based on variables that have a rank lower than or equal to that variable whose null hypothesis was the first that could not be rejected."
- 같은 절: "Again, no reduction or splitting of α is necessary. The hierarchical order for testing null hypotheses, however, has to be pre-specified in the study protocol."
- 같은 절: "Confidence intervals that are consistent with this hierarchical test procedure can be derived."
- 2 (p.2/10): "pre-definition of the preferred multiple-level-α-test is necessary. ... details of the procedure should be contained in the study protocol or the statistical analysis plan."
- 1 (p.1/10): 이 문서에서 "control of type I error"는 "control of the family-wise type I error in the strong sense"를 줄인 말이다.

### 5-C. Holm 1979 원 논문, Maurer·Hothorn·Lehmacher 1995, Dmitrienko 외
- 열지 못함(검색·열람 시도하지 않음). Holm 절차의 서술은 FDA 2022 부록 2에서 확인했다.

### 5절: 우리 실험에 옮길 때 주의 [추정]
- 두 지침의 고정 순서 절차는 서로 다른 **끝점**(가설)을 미리 정한 순서로 검정하는 상황이다. 우리 상황은 "구성 13개마다 '유지율 ≥ 0.90' 가설을 하나씩 세우고, 그중 합격한 가장 작은 것을 고르는" 구조다. 가설들 사이에 순서를 두는 방식(예: 큰 구성부터 작은 구성 순으로 검정하고 처음 실패에서 멈춤)이면 고정 순서 절차의 형식에 맞는다. 다만 순서는 측정 전에 정해야 한다(FDA "prospective specification", EMA "pre-specified in the study protocol").
- 순서가 크기 순과 품질 순 중 어느 쪽이 자연스러운지는 문서가 정해 주지 않는다. FDA는 오히려 "It is often not possible to determine a priori the best order"라고 단서를 단다.
- Holm은 순서를 미리 정하지 않아도 되지만 단계마다 α/m, α/(m−1)…로 엄격해진다.

### 5-추가. 계열(family) 사이에 유의수준을 나누는 근거 (2026-12-06 추가 확인)

읽은 범위
- FDA 다중 끝점 2022: 본문 전체(p.1–14)와 부록 전체(p.18–26)를 쪽 이미지로 직접 읽음. 이 PDF는 26쪽에서 끝난다. 참고문헌(p.15–17)은 읽지 않음.
- FDA NI 2016: IV.G(p.31–32)를 직접 읽음(앞서 읽은 쪽).

**(1) Bonferroni: 전체 α를 나누는 문장, 균등하지 않아도 된다는 문장** [직접 확인]
- 부록 1, p.18, 127–131행:
  > "The most common form of the Bonferroni method divides the available total α (typically 0.05 two-sided) equally among the chosen endpoints. The method then concludes that a treatment effect is significant at the α level for each one of the m endpoints for which the endpoint's p-value is less than α/m. Thus, with two endpoints, the critical α for each endpoint is two-sided 0.025."
- 같은 절, 131–134행:
  > "The Bonferroni test can also be performed with different weights assigned to endpoints, with the sum of the relative weights equal to 1.0 (e.g., 0.4, 0.3, 0.2, and 0.1 for four endpoints). These weights should be prespecified in the design of the trial"
- 부록 4(PAAS), p.20, 220–221행: "for the Bonferroni method the sum of all the individual alphas should equal the overall alpha."
- 부록 8, p.23, 358–361행:
  > "A key requirement is that the sum of all of the endpoint-specific alpha levels is equal to the total alpha level available for the study (the overall Type I error rate). At each step of the algorithm, endpoints are tested at the endpoint-specific significance levels using Bonferroni procedure."

**(2) α를 나눈 뒤 각 부분 안에서 순차 검정하는 방식** [직접 확인]
- **"fallback method"라는 이름은 이 지침에서 찾지 못함.** 본문과 부록을 모두 읽었다.
- 가장 가까운 서술은 다음과 같다.
  - 부록 7 gatekeeping, p.21, 273–277행: "Gatekeeping procedures (e.g., Dmitrienko et al. 2008, Dmitrienko and D'Agostino 2013) address the problems of testing hierarchically ordered families of null hypotheses. ... Inferences in each family depend on the acceptance or rejection of null hypotheses in the earlier families"
  - 부록 7 병렬 gatekeeping, p.22, 292–295행: "A parallel gatekeeping strategy is applied when the endpoints in the primary family are not all co-primary endpoints, and a separable testing method (e.g., Bonferroni method or Truncated Holm method) is specified for the primary family. In this strategy, the second endpoint family is examined when at least one of the endpoints in the first family has shown statistical significance."
  - 부록 7, p.21–22, 285–288행(직렬 gatekeeping): 두 번째 계열은 "can be tested at the overall alpha level by any prespecified acceptable method (e.g., Holm procedure, the fixed-sequence method, or others ...)"
  - 부록 7 Figure A1, p.23, 332–333행 캡션: "Example of a flow diagram for non-inferiority and superiority tests ... with logical restrictions, where α1 + α2 = α."
  - 같은 쪽 338–339행: "Note that for this type of procedure, if multiple branches split off from a single node, the alpha should be split across the multiple branches."
  - 부록 8, p.23, 356–357행: "Each vertex (hypothesis) is allocated an initial amount of alpha"
  - 부록 8, p.24, 381–387행: 고정 순서 절차를 그래프로 그리면 초기 α가 "α, 0, and 0"이다. 성공하면 "the full alpha is shifted along to the next test"이고, H1이 실패하면 "there is no pre-assigned non-zero alpha for H2 to allow testing of H2, so the testing stops."
  - 부록 8, p.25, 395–397행: "Another valuable feature of the graphical method occurs when the available alpha level is split between two or more endpoints into endpoint-specific alpha levels"
  - 부록 8, p.25, 417–419행: "Testing on the diagram can start at any of the vertices that have non-zero alpha in the initial diagram, and all vertices with non-zero alpha can be tested until one is found for which the test is successful"
  - 본문 IV, p.13: "Other viable methods apply a combination of partial alpha allocation and hierarchies, such as graphical methods (Bretz et al. 2009)"
  - 본문 IV, p.14: NI 다음에 우월성과 다른 끝점을 함께 검정할 때 "testing could proceed to both the superiority hypothesis for the primary endpoint and to the hypotheses for the additional endpoints, with alpha allocation across these multiple hypotheses" … "(e.g., test the secondary endpoint only if the primary endpoint superiority is shown or split alpha between the two tests)"
- 본문 III.A.3, p.7: "The overall Type I error rate should control for the primary and secondary endpoint families all together."
- [추정] "α를 계열별로 나누고(합 = 전체 α), 각 계열 안에서 고정 순서로 검정한다"는 구조를 지침이 이름 붙여 설명하지는 않는다. 그래프 방법의 구성 요소(초기 α를 여러 정점에 배분하되 합 = 전체 α, 각 정점에서 나가는 화살표로 고정 순서 사슬 구성)로는 그릴 수 있는 형태다. 이 연결은 내 해석이며 지침의 문장이 아니다.

**(3) FDA NI 2016 IV.G 원문** [직접 확인] (p.31 끝~p.32 첫 단락)
> "When multiple endpoints or multiple doses of the test treatment are to be evaluated in an NI study that also includes a test for superiority, careful planning of the order in which hypothesis tests are to be carried out is needed. ... In general, it would not be appropriate to apply 95% confidence intervals for multiple tests of non-inferiority and superiority across multiple endpoints or multiple doses because of the potential to inflate the Type I error rate for the trial; use of larger intervals that reflect adjustment for multiplicity (e.g., 97.5% confidence intervals or higher) may be needed."

같은 단락: "A decision tree can be helpful in determining whether adjustments for multiplicity are needed and to what tests they should be applied to ensure that adequate control of the Type I error rate is achieved for the trial."

**(4) "α를 나눈 만큼 신뢰구간 수준을 높인다"는 서술**
- 직접 대응하는 일반 공식(예: 수준 1 − α/m)은 **찾지 못함**(FDA 2022, FDA NI 2016 모두).
- 가장 가까운 문장은 위 (3)의 FDA NI IV.G "use of larger intervals that reflect adjustment for multiplicity (e.g., 97.5% confidence intervals or higher)"다. 97.5%가 어떤 분할에서 나온 값인지는 원문에 적혀 있지 않다.
- 관련 문장은 둘 더 있다. ICH E9 5.6의 제목이 "Adjustment of Significance and Confidence Levels"(p.26)이고, 본문은 "may necessitate an adjustment to the type I error"라고만 쓴다. EMA PtC 2.1.2(p.3/10)는 "Confidence intervals that are consistent with this hierarchical test procedure can be derived."라고 쓴다. 둘 다 구체적인 수준 계산식은 주지 않는다.
- FDA 2022 부록 1의 "with two endpoints, the critical α for each endpoint is two-sided 0.025"는 α 분할의 수치 예다. 신뢰구간 수준으로 바꿔 쓴 문장은 아니다.

---

## 6. 사전 명시와 조작 방지, 누락·실패 처리

### 6-A. ICH E9 (1-B와 같은 문서)

근거 인용 [직접 확인]
- 5.1 사전 명시 (p.21): "When designing a clinical trial the principal features of the eventual statistical analysis of the data should be described in the statistical section of the protocol."
- 5.1 (p.21): 분석 계획은 "should be finalised before breaking the blind. Formal records should be kept of when the statistical analysis plan was finalised"
- 5.1 (p.21): "Only results from analyses envisaged in the protocol (including amendments) can be regarded as confirmatory."
- 5.2 원칙 (p.22): "Decisions concerning the analysis set should be guided by the following principles : 1) to minimise bias, and 2) to avoid inflation of type I error."
- 5.2.1 ITT·FAS (p.22): "The intention-to-treat (see Glossary) principle implies that the primary analysis should include all randomised subjects." / "'full analysis set' is used to describe the analysis set which is as complete as possible and as close as possible to the intention-to-treat ideal of including all randomised subjects."
- 5.2.1 (p.23): 추적이 끊긴 대상을 분석에 넣는 방법으로 "a simpler choice of outcome (e.g. success / failure)"를 언급하고, "The use of any of these strategies should be described and justified in the statistical section of the protocol"이라고 쓴다.
- 5.2.3 NI에서의 한계 (p.24): "However, in an equivalence or non-inferiority trial use of the full analysis set is generally not conservative and its role should be considered very carefully."
- 3.3.2 (p.16): "Subjects who withdraw or dropout of the treatment group or the comparator group will tend to have a lack of response, and hence the results of using the full analysis set ... may be biased toward demonstrating equivalence"
- 5.2.3 (p.24): "In confirmatory trials it is usually appropriate to plan to conduct both an analysis of the full analysis set and a per protocol analysis"
- 5.3 결측 (p.24): "Unfortunately, no universally applicable methods of handling missing values can be recommended. An investigation should be made concerning the sensitivity of the results of analysis to the method of handling missing values"

### 6-B. FDA NI 2016 (1-A와 같은 문서)

근거 인용 [직접 확인]
- III.D.3 (p.14): "intent-to-treat approaches, which preserve the principle that all patients are analyzed according to the treatment to which they have been randomized even if they do not receive it, although conservative in superiority trials, are not necessarily conservative in an NI study and can lead to an incorrect finding of non-inferiority."
- IV.F (p.31): "Imputation of missing data under the inferiority null hypothesis is one possible approach to countering the bias due to attrition."

### 6-C. EMA 다중성 PtC (5-B와 같은 문서)
- 2.3 (p.4/10): "Multiplicity concerns would immediately arise, if such procedures offered obvious opportunities for selecting a favourable analysis strategy" / "the need to change important key features of a study on a post hoc basis may question the credibility of the study"

### 6-D. ASA 성명 원칙 4 (7-A와 같은 문서)
- "Proper inference requires full reporting and transparency" / "Researchers should disclose the number of hypotheses explored during the study, all data collection decisions, all statistical analyses conducted, and all p-values computed." [직접 확인]

### 6절: 우리 실험에 옮길 때 주의 [추정]
- ITT/FAS 원칙("무작위 배정된 대상을 모두 분석에 넣는다")은 "빈 응답·추출 실패 문항을 분모에서 빼지 않는다"는 규칙과 형식이 같다. 문항을 대상, 구성을 처치로 보는 대응이다. 다만 ICH E9 5.2.3과 FDA NI III.D.3은 **비열등 설계에서는 FAS/ITT가 보수적이지 않을 수 있다**고 명시한다. 임상에서는 탈락이 두 군의 차이를 줄여 "비슷해 보이게" 만들기 때문이다.
- 우리 경우 "실패 = 오답"은 압축 모델의 실패가 많을수록 점수를 낮춘다. 그래서 FDA가 걱정하는 "차이가 줄어드는" 방향과는 다를 것으로 본다. 하지만 기준선에도 실패가 있으면 기준선 점수도 낮아져 분모가 작아지고, 유지율이 올라가는 방향의 편향이 생길 수 있다. 문서는 이 경우를 다루지 않는다.
- FDA의 "imputation ... under the inferiority null hypothesis"는 결측을 불리한 쪽으로 채우라는 방향이다. "실패 = 오답"은 압축 구성 쪽에서는 이 방향과 같다.
- MMLU-Pro 공식 스크립트는 추출 실패를 무작위 추측으로 대체한다(8절). 우리 규칙과 공식 구현이 갈리는 지점이다.

---

## 7. 유의수준 0.05 관례의 출처

### 7-A. Wasserstein & Lazar, "The ASA's Statement on p-Values: Context, Process, and Purpose"

- The American Statistician 70(2):129–133, 2016. doi:10.1080/00031305.2016.1154108.
- 링크: 출판사 https://www.tandfonline.com/doi/full/10.1080/00031305.2016.1154108 (403으로 열리지 않음). 읽은 사본: https://www.stat.berkeley.edu/%7Ealdous/Real_World/ASA_statement.pdf (출판사 PDF를 2017-08-29에 내려받은 사본으로 보임).
- 읽은 범위: 본문 읽음(6쪽 전체 직접).

근거 인용 [직접 확인]
- 원칙 3 (p.131): "Scientific conclusions and business or policy decisions should not be based only on whether a p-value passes a specific threshold."
- 같은 원칙: "Practices that reduce data analysis or scientific inference to mechanical "bright-line" rules (such as "p < 0.05") for justifying scientific claims or conclusions can lead to erroneous beliefs and poor decision making."
- 같은 원칙: "Pragmatic considerations often require binary, "yes-no" decisions, but this does not mean that p-values alone can ensure that a decision is correct or incorrect."
- 원칙 6 (p.132): "a p-value near 0.05 taken by itself offers only weak evidence against the null hypothesis."
- 서문(p.129): Cobb의 문답 "Q: Why do so many colleges and grad schools teach p = 0.05? A: Because that's still what the scientific community and journal editors use."
- 원칙 5: "Statistical significance is not equivalent to scientific, human, or economic significance."

이 성명은 0.05를 권하지 않는다. 0.05가 널리 쓰인다는 사실과 그 한계를 적은 문서다.

### 7-B. NIST/SEMATECH e-Handbook of Statistical Methods

- 링크: 7.1.3.1 https://www.itl.nist.gov/div898/handbook/prc/section1/prc131.htm , 1.3.5 https://www.itl.nist.gov/div898/handbook/eda/section3/eda35.htm
- 읽은 범위: 두 절 페이지(도구 경유).

근거 인용 [도구 경유]
- 7.1.3.1 "Critical values and p values": "The choice of α is somewhat arbitrary, although in practice values of 0.1, 0.05, and 0.01 are common."
- 같은 절: "A value of α = 0.05 implies that the null hypothesis is rejected 5 % of the time when it is in fact true."
- 1.3.5 "Quantitative Techniques": "in practice values of 0.1, 0.05, and 0.01 are commonly used."

### 7-C. 규제 문서의 관례 서술 [직접 확인]
- FDA 다중 끝점 2022 II.B (p.4): "The most widely used values for α are 0.05 for two-sided tests and 0.025 for one-sided tests."
- FDA NI 2016 III.C (p.8): "a two-sided test size (alpha level) of 0.05 is traditionally the standard used for defining success in a superiority trial."
- ICH E9 5.5 (p.25): 단측 α는 양측 관례값의 절반.
- Koehn 2004 §7.2: "the 95% statistical significance level is the most commonly used for historical reasons"
- Dror 2018 §2.1: α는 "an arbitrary, fixed threshold value"이며 미리 정한다.

### 7절: 정리 [추정]
- "0.05(양측)/0.025(단측)가 관례"라는 사실은 FDA 2022와 NIST가 가장 직접 뒷받침한다.
- "관례일 뿐 임의적"이라는 한계는 NIST("somewhat arbitrary"), Dror("arbitrary"), ASA(원칙 3, 6)가 뒷받침한다.

---

## 8. 벤치마크 공식 채점 방식

### 8-A. MMLU-Pro (TIGER-AI-Lab/MMLU-Pro)

- 파일: `evaluate_from_local.py`, `evaluate_from_api.py` (main 브랜치, 2026-12-06 열람)
  - https://raw.githubusercontent.com/TIGER-AI-Lab/MMLU-Pro/main/evaluate_from_local.py
  - https://raw.githubusercontent.com/TIGER-AI-Lab/MMLU-Pro/main/evaluate_from_api.py
- 읽은 범위: 두 파일(도구 경유, 짧은 줄 단위로 돌려받음). 줄 번호는 받지 못했다.

코드 [도구 경유]
```python
# extract_answer (1단계)
pattern = r"answer is \(?([A-J])\)?"
# extract_again (2단계)
match = re.search(r'.*[aA]nswer:\s*([A-J])', text)
# extract_final (3단계: 마지막 단독 대문자 A–J)
pattern = r"\b[A-J]\b(?!.*\b[A-J]\b)"
```
```python
# evaluate_from_local.py: 추출 실패(pred 없음) 처리
random.seed(12345)            # 모듈 수준
if not each["pred"]:
    x = random.randint(0, len(each["options"]) - 1)
    if x == each["answer_index"]:
...
accu = corr / (corr + wrong)
```
- 생성 설정(local): `SamplingParams(temperature=0, max_tokens=max_new_tokens,` / `max_new_tokens = 2048` / `parser.add_argument("--ntrain", "-k", type=int, default=5)`
- 프롬프트(api, 도구 요약): "The following are multiple choice questions (with answers) about {category}."로 시작한다. 이어서 "Think step by step and then output the answer in the format of" "The answer is (X)" "at the end."를 지시한다. 응답에서 `**`를 지운 뒤 추출한다.
- 처리 차이(도구 요약)
  - `evaluate_from_local.py`: 추출 실패를 **무작위 추측으로 대체**하고, 맞으면 정답으로 센다.
  - `evaluate_from_api.py`: 실시간 루프에서는 실패를 오답으로 센다. 저장 결과를 다시 불러올 때(`update_result`)는 무작위 추측을 쓴다.
  - `evaluate_from_api.py`: API 예외가 난 문항은 집계에서 아예 빠진다.

### 8-B. GSM8K (openai/grade-school-math)

- 파일: `grade_school_math/dataset.py`
- 링크: https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/dataset.py
- 읽은 범위: 파일 전체(도구 경유, 전문을 돌려받음).

코드 [도구 경유]
```python
ANS_RE = re.compile(r"#### (\-?[0-9\.\,]+)")
INVALID_ANS = "[invalid]"

def extract_answer(completion):
    match = ANS_RE.search(completion)
    if match:
        match_str = match.group(1).strip()
        match_str = match_str.replace(",", "")
        return match_str
    else:
        return INVALID_ANS

def is_correct(model_completion, gt_example):
    gt_answer = extract_answer(gt_example["answer"])
    assert gt_answer != INVALID_ANS
    return extract_answer(model_completion) == gt_answer
```
- 추출에 실패하면 `"[invalid]"`가 되어 정답과 같지 않으므로 오답이다. 비교는 문자열 완전 일치다(쉼표만 제거).
- 원 논문(Cobbe et al. 2021, arXiv:2110.14168)은 열지 않았다.

### 8-C. HumanEval (openai/human-eval)

- 파일: `human_eval/execution.py`, `human_eval/evaluation.py`
  - https://raw.githubusercontent.com/openai/human-eval/master/human_eval/execution.py
  - https://raw.githubusercontent.com/openai/human-eval/master/human_eval/evaluation.py
- 읽은 범위: 두 파일의 해당 부분(도구 경유).

코드 [도구 경유]
```python
# execution.py, unsafe_execute 안
check_program = (
    problem["prompt"]
    + completion
    + "\n"
    + problem["test"]
    + "\n"
    + f"check({problem['entry_point']})"
)
...
with time_limit(timeout):
...
    result.append("passed")
except TimeoutException:
    result.append("timed out")
except BaseException as e:
    result.append(f"failed: {e}")
```
```python
# check_correctness 시그니처
def check_correctness(
    problem: Dict, completion: str, timeout: float, completion_id: Optional[int] = None
) -> Dict:
# evaluation.py, evaluate_functional_correctness 기본값
k: List[int] = [1, 10, 100],
timeout: float = 3.0,
# estimate_pass_at_k
return 1.0 - np.prod(1.0 - k / np.arange(n - c + 1, n + 1))
```
- 공식 방식은 **prompt + completion + test**를 이어 붙여 실행한다. 제한 시간 기본값은 3.0초다. completion은 프롬프트(함수 시그니처·독스트링) 뒤에 이어지는 본문을 전제로 한다.
- execution.py에는 신뢰할 수 없는 코드를 실행한다는 경고 주석이 있다("Users are strongly encouraged to sandbox this evaluation suite"). `reliability_guard` 독스트링은 "This function is NOT a security sandbox."라고 쓴다.

채팅 모델이 함수 전체를 출력할 때의 처리 [도구 경유]
- lm-evaluation-harness `humaneval_instruct`
  - 파일: https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/lm_eval/tasks/humaneval/humaneval_instruct.yaml , `utils.py`
  - `doc_to_text`: "Write a solution to the following problem and make sure that it passes the tests:\n```python\n{{ prompt }}\n```\n"
  - `gen_prefix`: "Here is the completed function:\n```python\n{{ prompt }}\n". 응답 앞에 프롬프트를 미리 채워 두고 모델이 본문을 이어 쓰게 한다.
  - 필터: `utils.build_predictions_instruct`. 핵심 줄은 `doc["prompt"] + (r if r.find("```") == -1 else r[: r.find("```")])`로, 첫 코드 펜스 앞에서 자르고 프롬프트를 앞에 붙인다.
  - 채점: `hf_evaluate.load("code_eval")`. 이 설정에서 시간 제한 값은 확인하지 못했다.
- EvalPlus `sanitize`
  - 파일: https://raw.githubusercontent.com/evalplus/evalplus/master/evalplus/sanitize.py
  - 시그니처: `def sanitize(code: str, entrypoint: Optional[str] = None) -> str:`
  - tree-sitter로 파싱해 import, 최상위 클래스, return이 있는 함수, 모듈 수준 대입을 남긴다. entrypoint가 주어지면 의존 그래프에서 도달 가능한 정의만 남긴다(`name2deps = get_deps(definition_nodes)`). 결과가 비면 `code_extract()`로 문법이 맞는 가장 긴 줄 구간을 쓴다.
  - 모델이 출력한 함수 정의를 그대로 두고 **프롬프트를 앞에 붙이지 않는다**. `script()`에서는 표본에 `completion`만 있고 `solution`이 없을 때만 프롬프트를 앞에 붙이며, 이 단계는 sanitize 이전이다.
  - 도구 요약에 따르면 마크다운 펜스를 찾는 별도 단계는 이 파일에 없다.

### 8-D. KMMLU

- 논문: Son et al., "KMMLU: Measuring Massive Multitask Language Understanding in Korean", arXiv:2402.11548v2(2024-06-06 개정). **프리프린트.**
- 링크: https://arxiv.org/abs/2402.11548 , HTML: https://arxiv.org/html/2402.11548v2
- 읽은 범위: 본문 앞 100,000자(도구 경유). 끝 약 6,800자는 읽지 않음.
- HAERAE-HUB/KMMLU GitHub 저장소: https://github.com/HAERAE-HUB/KMMLU 가 **404**로 열리지 않았다.

근거 인용 [도구 경유]
- §4.1 Direct: "the Direct method prompts the model to generate the most plausible option via greedy decoding." 템플릿(Fig. 12)은 질문, "A. {A}"…"D. {D}", "정답：" 순서다.
- §4.1 CoT: "CoT allows the model to generate text freely and leverages RegEx to parse the results." 템플릿(Fig. 13)은 "질문: {Question}" … "정답: 차근 차근 생각해봅시다."
- §4.1: "all evaluations in this paper, regardless of the method, are done in a few-shot setting with five exemplars."
- §3.2: 보기는 4개(A–D).
- 논문은 정규식 내용과 파싱 실패 처리를 적지 않았다(도구가 "찾지 못함"으로 답함).

lm-evaluation-harness의 KMMLU 작업 [도구 경유]
- 폴더: https://github.com/EleutherAI/lm-evaluation-harness/tree/main/lm_eval/tasks/kmmlu (하위 `cot_hard`, `default`, `direct`, `direct_hard`, `hard`)
- README: "kmmlu_direct solves questions using a straightforward generative multiple-choice question-answering approach" / "lm-eval-harness is using the micro average as the default." / 논문 재현에는 "take the macro average"
- `direct/_direct_kmmlu_yaml` (https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/lm_eval/tasks/kmmlu/direct/_direct_kmmlu_yaml)
  - `doc_to_text`: "{{question.strip()}}\nA. {{A}}\nB. {{B}}\nC. {{C}}\nD. {{D}}\n정답："
  - `doc_to_target`: "{{['A', 'B', 'C', 'D'][answer-1]}}"
  - `output_type`: generate_until. 온도 0, 샘플링 끔.
  - 지표: exact_match(대소문자·구두점 무시, 공백 제거).
  - 정규식 추출 필터: 받은 내용에서 찾지 못함.

### 8절: 우리 실험에 옮길 때 주의 [추정]
- MMLU-Pro 공식 로컬 스크립트는 추출 실패를 무작위 추측으로 처리한다(10지선다면 기대 정답률 10%). "실패 = 오답"과 다르다. 공식 방식을 따른다고 쓰려면 이 차이를 밝혀야 한다.
- HumanEval 공식 방식은 completion이 본문이라는 전제에서 prompt를 앞에 붙인다. 채팅 모델이 함수 전체를 내면 lm-eval은 gen_prefix로 본문만 이어 쓰게 하고, EvalPlus는 출력 코드를 그대로 쓰고 프롬프트를 붙이지 않는다. 두 공신력 있는 구현의 방식이 다르다.
- 공식 제한 시간 3.0초는 실행 장비 속도에 따라 결과가 바뀔 수 있다. 문서가 장비 기준을 주지는 않는다.

---

## 문서끼리 권고가 엇갈리는 부분

1. **부트스트랩의 필요성**: Miller(2024)는 "complicated sampling scheme or estimator"가 아니면 부트스트랩이 불필요하다고 본다. Koehn(2004), Dror(2018)는 지표 분포를 모를 때 부트스트랩을 권한다. 우리 비 지표는 "복잡한 추정량"에 해당하므로 두 쪽 모두와 맞을 수 있다 [추정].
2. **B(반복 횟수)**: Koehn은 1000(예시, "say"), Efron & Narasimhan은 2000(B = 1000이면 몬테카를로 오차가 약 2배)을 쓴다.
3. **ITT/FAS의 보수성**: ICH E9 5.2.1은 FAS가 우월성 시험에서 보수적이라고 한다. ICH E9 5.2.3과 FDA NI III.D.3은 NI 시험에서는 보수적이지 않을 수 있다고 한다. "실패를 분모에 남긴다"의 근거로 ITT를 인용할 때 이 단서를 함께 적어야 한다.
4. **추출 실패 처리**
   - MMLU-Pro 공식 로컬 스크립트: 무작위 추측으로 대체.
   - MMLU-Pro API 스크립트: 실시간에는 오답, 다시 불러올 때는 무작위 추측, API 오류는 집계에서 제외.
   - GSM8K 공식: `[invalid]`로 오답.
   - 공식 구현끼리, 또 같은 저장소 안에서도 처리가 다르다.
5. **HumanEval 채팅 출력 처리**: lm-eval `humaneval_instruct`(프롬프트를 미리 채워 본문만 이어 쓰게 하고 펜스에서 자른 뒤 프롬프트를 앞에 붙임)와 EvalPlus sanitize(출력 코드에서 entrypoint 관련 정의만 남기고 프롬프트를 붙이지 않음)가 다르다.
6. **판정 결과 분류**: CONSORT 확장은 "inconclusive"를 명시한다. FDA NI 2016은 "NI is not demonstrated"와 "T is actually inferior"를 쓰고 "inconclusive"라는 낱말은 쓰지 않는다.
7. **McNemar의 정확 검정 전환 기준**: NIST Dataplot은 b + c ≤ 20이면 이항으로 바꾼다. Dietterich는 읽은 범위에서 χ² 근사(연속성 보정)만 쓰고 전환 기준을 주지 않는다. NIST의 대표본 식은 연속성 보정이 없는 판(T1)이 기본이고, 보정판은 따로 언급된다. Dietterich의 식은 보정판이다.
8. **다중성 처리**: FDA 2022 고정 순서 절차와 EMA 2.1.2 위계 절차는 같은 내용이다(α를 나누지 않고, 순서를 사전에 정하고, 처음 실패에서 멈춤). FDA NI 2016 IV.G는 NI 검정이 여러 개면 "97.5% confidence intervals or higher"가 필요할 수 있다고 쓴다. 이 서술은 고정 순서가 아닌 일반적인 경우의 언급으로 읽힌다 [추정].

---

## 확인하지 못한 것

- McNemar (1947) 원 논문: 열지 않음(유료).
- Agresti 교재: 열지 않음.
- Dietterich 1998의 정확 이항 검정 조건: 읽은 1–8쪽에서 찾지 못함. 9쪽 이후는 읽지 않음.
- Efron & Tibshirani 1986 (Statistical Science): Project Euclid가 빈 응답을 돌려줘서 열지 못함.
- Efron 1987 JASA (BCa): 열지 못함(유료).
- Efron & Tibshirani 1993 교재: 열지 못함(core.ac.uk 403).
- Efron & Hastie CASI: 열지 못함(404).
- "SE는 B ≥ 200, CI는 B ≥ 1000" 권고: 1차 문서에서 확인 못 함. 2차 인용만 있음.
- Fieller 정리, 델타 방법의 1차 문서: 찾지 않음/열지 않음.
- Holm 1979 원 논문, Maurer·Hothorn·Lehmacher 1995, Dmitrienko 외: 열지 않음. Holm과 고정 순서 절차의 내용은 FDA 2022와 EMA 2002에서 확인함.
- EMA 다중성 문서의 현재 유효 판(2002년 판의 개정 여부): 확인하지 않음.
- ICH E9(R1) 추정 대상(estimand) 부록(2019): 열지 않음. 실패·중단 같은 중간 사건 처리와 관련이 있을 수 있음.
- CONSORT 확장: 쪽 이미지를 보지 않았고, 웹 본문 끝 약 30,000자를 읽지 않음.
- Miller 2024: HTML을 도구 경유로만 읽음. PDF 식 번호와 표기는 대조하지 않음. 저자 소속도 확인하지 않음.
- NIST의 LLM 평가 통계 자료, 그 밖의 주요 학회 LLM 비교 통계 논문: 검색하지 않음.
- HAERAE-HUB/KMMLU GitHub 저장소: 404. KMMLU 논문의 정규식과 파싱 실패 처리: 원문에서 찾지 못함.
- GSM8K 원 논문(Cobbe et al. 2021): 열지 않음. 저장소 코드만 확인.
- lm-eval `humaneval_instruct`의 시간 제한 값: 확인하지 못함.
- KMMLU lm-eval direct 작업의 정규식 필터: 받은 내용에 없었음.

---

## 검색·열람 로그 (모두 2026-12-06)

검색어 (WebSearch)
1. Piaggio 2012 Reporting of noninferiority and equivalence randomized trials extension of the CONSORT 2010 statement
2. Dietterich 1998 "Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms" pdf
3. NIST Dataplot McNemar test reference manual
4. Efron Tibshirani 1986 "Bootstrap Methods for Standard Errors, Confidence Intervals, and Other Measures of Statistical Accuracy" projecteuclid
5. Efron Hastie Computer Age Statistical Inference pdf bootstrap confidence intervals chapter 11
6. Efron Tibshirani number of bootstrap replications confidence interval "B = 1000" "B = 200" standard error recommendation pdf
7. Efron 1987 "Better Bootstrap Confidence Intervals" pdf
8. EMA "Points to consider on multiplicity issues in clinical trials" pdf hierarchical order
9. ASA statement on p-values 2016 Wasserstein Lazar full text pdf amstat.org

연 링크 (결과)
- https://arxiv.org/abs/2411.00640 (열림)
- https://arxiv.org/html/2411.00640v1 (열림, 2회 질의)
- https://www.fda.gov/media/78504/download (PDF, 일부 쪽 직접 읽음)
- https://database.ich.org/sites/default/files/E9_Guideline.pdf (PDF, 일부 쪽 직접 읽음)
- https://database.ich.org/sites/default/files/E10_Guideline.pdf (PDF, 일부 쪽 직접 읽음)
- https://jamanetwork.com/journals/jama/fullarticle/1487502 (열림, 앞 100,000자)
- https://web.engr.oregonstate.edu/~tgd/publications/dietterich-approximate-statistical-tests-nc1998.pdf (PDF, 1–8쪽 직접)
- https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/mcnemar.htm (열림)
- https://projecteuclid.org/journals/statistical-science/volume-1/issue-1/Bootstrap-Methods-for-Standard-Errors-Confidence-Intervals-and-Other-Measures/10.1214/ss/1177013815.pdf (빈 응답)
- https://projecteuclid.org/download/pdf_1/euclid.ss/1032280214 (빈 응답)
- https://www.projecteuclid.org/euclid.ss/1177013815 (빈 응답)
- https://core.ac.uk/download/25324852.pdf (403)
- https://web.stanford.edu/~hastie/CASI_files/PDF/casi_corrected_11102017.pdf (302) → https://hastie.su.domains/CASI_files/PDF/casi_corrected_11102017.pdf (404)
- https://hastie.su.domains/CASI/ , https://hastie.su.domains/CASI/order.html , https://hastie.su.domains/CASI_files/PDF/casi.pdf.download.html (빈 응답) , https://hastie.su.domains/CASI_files/PDF/casi.pdf (404)
- https://pmc.ncbi.nlm.nih.gov/articles/PMC7958418 (열림)
- https://aclanthology.org/W04-3250.pdf (PDF, 전체 직접)
- https://www.fda.gov/media/162416/download (PDF, 일부 쪽 직접)
- https://www.ema.europa.eu/en/documents/scientific-guideline/points-consider-multiplicity-issues-clinical-trials_en.pdf (PDF, 1–5쪽 직접)
- https://www.tandfonline.com/doi/full/10.1080/00031305.2016.1154108 (403)
- https://www.stat.berkeley.edu/%7Ealdous/Real_World/ASA_statement.pdf (PDF, 전체 직접)
- https://www.itl.nist.gov/div898/handbook/prc/section1/prc131.htm (열림)
- https://www.itl.nist.gov/div898/handbook/eda/section3/eda35.htm (열림)
- https://raw.githubusercontent.com/TIGER-AI-Lab/MMLU-Pro/main/evaluate_from_api.py (열림)
- https://raw.githubusercontent.com/TIGER-AI-Lab/MMLU-Pro/main/evaluate_from_local.py (열림)
- https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/dataset.py (열림)
- https://raw.githubusercontent.com/openai/human-eval/master/human_eval/execution.py (열림)
- https://raw.githubusercontent.com/openai/human-eval/master/human_eval/evaluation.py (열림)
- https://github.com/HAERAE-HUB/KMMLU (404)
- https://arxiv.org/abs/2402.11548 (열림) , https://arxiv.org/html/2402.11548v2 (열림, 앞 100,000자)
- https://github.com/EleutherAI/lm-evaluation-harness/tree/main/lm_eval/tasks/kmmlu (열림)
- https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/lm_eval/tasks/kmmlu/direct/_direct_kmmlu_yaml (열림)
- https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/lm_eval/tasks/humaneval/humaneval_instruct.yaml (열림)
- https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/lm_eval/tasks/humaneval/utils.py (열림)
- https://raw.githubusercontent.com/evalplus/evalplus/master/evalplus/sanitize.py (열림)
- https://aclanthology.org/P18-1128.pdf (PDF, 1–6쪽 직접)

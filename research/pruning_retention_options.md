# 가지치기를 하면서 유지율을 지키는 방법 (Qwen4-35B-A3B)

- 작성: q4-research, 2026-12-17. 웹 자료를 읽기만 했다. 모델·데이터·코드를 받거나 돌리지 않았다.
- 요청: 사용자 지시(2026-12-17) "가지치기를 진행해서 유지율을 높일 방법 찾기". 같은 날 범위가 넓어졌다: "가지치기를 하면서 성능을 완벽하게 보존하는 방법 모색, 기존 방법론 말고도 가능할 것 같은 방법은 전부 시험".
- 표기
  - **[확인]**: 직접 연 자료에서 읽은 것. 모든 자료는 웹 페이지 요약 도구를 거쳐 읽었다. 원문 파일을 받아 대조하지는 않았다.
  - **[추정]**: 이 에이전트의 판단이다.
  - **[제안]**: 문헌 근거가 없는 아이디어다.
  - 다른 모델의 수치에는 모델 이름을 붙였다. Qwen4 예상치로 쓰지 않는다.
- 같이 볼 문서
  - `research/techniques.md`: 기법 목록. 이번에 18~24번을 새로 올렸다.
  - `research/reap_qwen4_feasibility.md`: REAP 코드를 Qwen4에서 돌릴 수 있는지 조사한 기록.
  - `results/observations.md`: 측정값.

---

## 0. 먼저 볼 것: 가지치기로 "지금보다 작은 구성"이 나오려면

### [확인] 이 저장소의 측정값 (`results/observations.md`)

| 구성 | 파일 크기 | 유지율 | 비고 |
|---|---|---|---|
| UD-IQ1_S | 21.3GB | 0.9658 | 지금까지 잰 가장 작은 구성. 판정 순서 밖이라 "참고" |
| UD-Q2_K_XL | 27.7GB | 1.0007 | 확증 합격 |
| 공개 REAP128 + UD-Q4_K_XL | 24.9GB | 0.6921 | KMMLU 0.000 |

- 모든 구성에 PLE 테이블(IQ4_NL, 11.52GB)이 붙는다. 테이블은 가지치기 대상이 아니다.
- 그러므로 21.3GB 아래로 내려가려면 **본체가 약 9.8GB 아래여야 한다.** 이것은 UD-IQ1_S의 본체 크기와 같다.

### [추정] 남긴 전문가 수(K)에 따른 본체 크기

계산식은 다음과 같다.

> 본체(K) ≈ 본체 × (1 − s × (256 − K) / 256)

- s는 본체에서 전문가 텐서가 차지하는 비율이다.
- anik-jha 카드는 UD-Q4_K_XL에서 s를 "89%"라고 적었다. 실제로 K=128에서 23.0GiB → 12.5GiB였다(MTP 블록 제거 포함).
- 저비트 UD 파일의 s는 확인하지 못했다. 아래 표는 s = 0.85를 가정했다.
- 정확한 값은 `q4-prune`가 gguf-py로 파일 헤더의 텐서 크기를 합하면 모델을 돌리지 않고 바로 구할 수 있다.

| 바탕 파일(본체) | K=224 | K=192 | K=160 | K=128 |
|---|---|---|---|---|
| UD-Q2_K_XL (본체 약 16.2GB) | 약 14.5 → 합계 26.0 | 약 12.7 → 24.2 | 약 11.0 → 22.5 | 약 9.3 → 20.8 |
| UD-IQ2_XXS (본체 약 11.9GB) | 약 10.6 → 22.1 | 약 9.4 → 20.9 | 약 8.1 → 19.6 | 약 6.8 → 18.3 |
| UD-IQ1_S (본체 약 9.8GB) | 약 8.7 → 20.3 | 약 7.7 → 19.2 | 약 6.7 → 18.2 | 약 5.6 → 17.1 |

(단위 GB, 합계는 IQ4_NL 테이블 11.52GB를 더한 값)

- **[추정] 결론**: 덜 자르는 구성(K=224, 192)이 지금 가장 작은 구성(21.3GB)보다 작아지려면 저비트 바탕(UD-IQ2_XXS, UD-IQ1_S)에 얹어야 한다.
  - 바탕이 4비트나 3비트이면, 유지율을 지켜도 UD-IQ1_S보다 크다.
  - 테이블 재양자화(`techniques.md` 항목 3, Q2_0이면 약 5.8GB)가 함께 되면 이 계산이 달라진다.
- **[확인] 가지치기와 양자화가 겹칠 때**: "Half the Experts"(Qwen3.6-35B-A3B)와 REAP 부록 E(Qwen3-30B-A3B)는 "가지치기는 양자화가 3비트 아래로 내려가야 할 때만 이긴다"고 적었다. MoEXBench Finding 5는 "손실은 더해지는 식이 아니다"라고 적었다(`techniques.md` 항목 5, `reap_qwen4_feasibility.md` 6절). 저비트 바탕에 가지치기를 얹은 Qwen4 수치는 아직 없다.

---

## 1. 질문별 근거

### 1.1 덜 자르기: 압축률별 공개 수치

#### [확인] 다른 모델 (같은 계열 또는 비슷한 구조)

| 모델 | 방법 | 남긴 비율 | 수치 | 출처 |
|---|---|---|---|---|
| Qwen3.6-35B-A3B (256전문가, top-8) | 빈도(llama.cpp 사용 횟수), GGUF 바이트 자르기 | 224 / 192 / 128 | PPL 8.82 → 8.83(+0.12%) / 8.92(+1.13%) / 9.33(+5.83%). 라우팅 질량 평균(최악 층): 99.31%(95.13%) / 97.65%(88.65%) / 90.80%(72.43%) | https://andrasivanyi.com/en/blog/aemie-moe-experiment (2026-05-28, 블로그) |
| Qwen3.6-35B-A3B | REAP / RAZOR, 9개 과제 매크로 평균(원본 61.6) | 192 / 128 | REAP 59.8 / 55.7, RAZOR 62.1 / 58.7 | `techniques.md` 항목 6 (arXiv 2609.30465) |
| Qwen3.5-35B-A3B | REAP, Tulu3 평균(원본 48.87) | 75% / 70% / 60% / 50% | 48.73 / 48.45 / 43.16 / 43.00 | `techniques.md` 항목 9 (HOPE, arXiv 2609.18916) |
| Qwen3-30B-A3B (128전문가) | REAP, 코드 / 객관식 / 수학 (원본 0.558 / 0.721 / 0.887) | 75% / 50% | 0.551 / 0.665 / 0.888, 0.541 / 0.503 / 0.857 | `techniques.md` E2 (arXiv 2510.13999) |
| Qwen3-30B-A3B-Instruct-2507 | REAP, 원본 대비 유지율(판별형 / 생성형), 다국어 실무 과제 | 75% / 50% | 101.5 / 93.6, 99.1 / 70.3 | arXiv 2611.12240 표 2 |
| Qwen3-30B, Qwen3.6-35B, Gemma-4-26B, GLM-4.7-Flash | REAP, 영어 / 리투아니아어 / 혼합 보정 | 75% / 50% | 1.2절 표 참고. 75%→50%에서 24개 설정 중 최소 21개가 유의하게 나빠짐 | arXiv 2611.07654 |

#### [확인] Qwen4-35B-A3B 자체의 공개 가지치기본 (모두 개인 저장소, 1.5절 목록)

| 저장소 | 남긴 수 | 기준 | 공개 수치 |
|---|---|---|---|
| `yanyu03/qwen4-224-expert-prune` | 224 | imatrix 사용 빈도 | HumanEval 86.59% vs 원본 85.98%(thinking off, temp 0). 다른 점수는 원본 비교 없음 |
| `alessiomercurio/Mercury-mini-V1` | 176 | REAP(llama.cpp `cb_eval`), 영어 보정 | 247문항 85.8% → 83.4%("97.2% overall retention"). MMLU-Pro(50문항) 78.0% → 70.0%, HumanEval+(82) 89.0 → 87.8, MATH-500(50) 88 → 86, BFCL(50) 90 → 86 |
| `ivanessalingren/Qwen4-35B-A3B-REAP192-MTP-GGUF` | 192 | imatrix 2차 모멘트 × Q8_0 down 열 노름 | WikiText-2 PPL 7.5200 → 7.6334(Q8_0 기준, 가지치기만), 러시아어 위키 PPL 6.2034 → 6.2557 |
| `swarmagents/Qwen4-35B-A3B-Bonsai-GGUF` | 192 | `reap_blend`(REAP 40% + REAP-flow 60% 순위) | 기준 대비 평균 KLD 0.14080, top-1 일치 92.66%, 자체 40문항 38/40 |
| `Privoid-ai/Qwen4-35B-A3B-12GB-VRAM-GGUF` | 192 | REAP, 코드·도구 호출 보정, IQ2_S | Q8_0 기준 평균 80.5 → 65.4(양자화 포함). 카드: "일반 상식, 창작, 다국어 산문은 더 크게 나빠진다"(wiki KLD 1.345 vs 코드 0.230) |
| anik-jha (우리 측정) | 128 | REAP, 코드 위주 보정 | 유지율 0.6921, KMMLU 0.000 |

- **[추정] 읽을 거리**
  - 192 이상에서는 PPL·KLD 변화가 작다는 보고가 일관된다.
  - 다만 Mercury-mini(176)의 MMLU-Pro 8점 하락(50문항이라 구간이 넓음)과 Privoid의 "다국어 산문이 더 나빠진다"는 서술을 함께 보면, **지식·비영어 과제는 코드·수학보다 먼저 떨어진다.** 우리 측정(MMLU-Pro 0.640, KMMLU 0)과 같은 방향이다.
  - 한국어 수치가 있는 Qwen4 가지치기본은 찾지 못했다.

### 1.2 보정 데이터의 언어·도메인

**[확인] Rasymas & Kvedaras, "English Calibration Erodes Lithuanian in Expert-Pruned Mixture-of-Experts Language Models"**

- 출처: https://arxiv.org/abs/2611.07654 (v1 2026-11-05, v2 2026-11-06, 프리프린트). HTML 본문 앞 10만 자를 읽었다. 코드는 "요청 시 제공".
- 실험 설정
  - 모델: Qwen3-30B-A3B-Instruct-2507, Qwen3.6-35B-A3B, gemma-4-26B-A4B-it, GLM-4.7-Flash
  - 방법: REAP(llm-compressor 0.15.0), 25%·50% 제거
  - 보정: Wikipedia 또는 Europarl, 1,024표본 × 2,048토큰. 언어는 영어(EN), 리투아니아어(LT), 50/50 혼합(MIX)
- 표 3: LT−EN 격차의 평균. 양수면 리투아니아어가 더 잃는다.

  | 보정 | 제거 비율 | Belebele 격차 | Wikipedia NLL 격차 |
  |---|---|---|---|
  | EN | 25% | +23.5pp | +50.0% |
  | EN | 50% | +30.6pp | +116.7% |
  | LT | 25% | +3.0pp | 해당 없음 |
  | LT | 50% | +5.1pp | 해당 없음 |
  | MIX | 25% | +5.6pp | 해당 없음 |
  | MIX | 50% | +6.2pp | 해당 없음 |

- 표 4: MIX−EN 차이. 리투아니아어 Belebele +22.5pp, 영어 Belebele +1.4pp. **혼합 보정은 영어를 해치지 않으면서 대상 언어 손실을 대부분 막았다.** 영어 언어모델링 쪽이 혼합에서 나빠진 설정은 16개 중 1개다.
- 라우팅 집중: 마지막 층들에서 리투아니아어는 선택의 55~72%를 가장 많이 쓰는 8개 전문가에 보낸다. 영어는 19~39%다. 영어 보정은 이 8개 가운데 층당 평균 0.86~2.88개를 지운다.
- 실패 양상: 끝내지 못함, 영어로 바뀜(50% EN 보정에서 EN→LT 출력의 59.4%), "A"만 답함.
  - [추정] 우리 REAP128 측정의 "중국어·영어로 답함, 반복 붕괴"와 같은 양상이다.
- 저자 권고: 대상 언어 또는 혼합으로 보정하고, 보수적으로 자르고, 대상 언어로 평가한다. 최선의 절충은 Qwen3.6 25% + Europarl-LT 또는 MIX였다.

**[확인] Ebing & Glavaš, "Watch Your Norms: On Test-Time Expert Reduction in Multilingual MoEs"**

- 출처: https://arxiv.org/abs/2612.13386 (2026-12-08, EMNLP 2026). HTML 본문 앞 10만 자를 읽었다. 코드 링크는 없다.
- 가지치기가 아니라 토큰당 선택 수(top-k)를 줄이는 실험이다. 저자원 언어일수록 더 크게 잃는다.
- 한국어(T4)는 Qwen3.5-35B-A3B에서 r=2일 때 유지율 55.5%(보정 없음)였다.

**[확인] Salim 외, "Towards Robust Calibration Dataset for Domain-General Mixture of Experts Pruning"**

- 출처: https://arxiv.org/abs/2610.15578 (2026-10-11, 프리프린트). HTML 본문을 읽었다.
- 실험 설정: gpt-oss-20b, Lu 외(2024)의 재구성 오차 기준.
- 저자 결론
  - 보정 표본을 늘려도 이득이 거의 없다.
  - 영어만으로 보정해도 7개 언어(아랍어, 독일어, 프랑스어, 일본어, 러시아어, 중국어 포함. 한국어 없음)로 잘 옮겨 갔다.
  - 사전학습 분포와 비슷한 넓은 데이터가 좋다.
- 언어별 수치는 그림에만 있고 본문에 없다.
- [추정] 고자원 언어에서는 영어 보정이 통한다는 결과다. 우리 REAP128 측정(KMMLU 0)은 보정이 코드 쪽으로 치우친 경우라 이 결과와 충돌하지 않는다.

**[확인] Ali 외, "What We Keep of What We Forget"**

- 출처: https://arxiv.org/abs/2610.41366 (2026-10-30, 프리프린트)
- 보정 도메인을 바꾸면, 같은 토큰 예산에서 일반 텍스트를 다시 뽑을 때보다 남는 집합이 4~9배 더 움직인다.

**[확인] REAP 논문 부록 표 A8** (`techniques.md` E2): Qwen3-30B 50%를 C4로 보정하면 코드 생성이 무너진다(Eval+ 0.329, 원본 0.814).

**[추정] 이 실험에 대한 해석**

- 우리 측정에서 KMMLU가 0이 된 것은 50% 제거와 한국어 없는 보정이 겹친 결과로 보는 것이 위 근거와 맞는다.
- 한국어를 섞은 보정과 더 적게 자르기를 함께 쓰는 것이 근거가 가장 강한 방향이다.

**보정 데이터 후보** (평가 문항과 겹치지 않는 것. 크기와 라이선스는 직접 확인한 것만 적음)

| 이름 | 언어·성격 | 크기 | 라이선스 | 확인 |
|---|---|---|---|---|
| `wikimedia/wikipedia` 의 `20231101.ko` | 한국어 위키백과 | 648k행 (바이트 크기 표기 없음) | cc-by-sa-3.0, gfdl | [확인] 데이터 카드 |
| `HuggingFaceFW/fineweb-2` 의 `kor_Hang` `test` 분할 | 한국어 웹 | 54MB(폴더 합계) | odc-by (Common Crawl 이용약관 적용) | [확인] 폴더 화면, README 메타데이터 |
| `Nickyang/RazorCal` | 영어·중국어. 코딩 512, 수학·과학·중국어 STEM·지시 따르기·도구 호출·세계 지식 각 256 | 2,048표본, 8.37MB | "source-specific-terms" (출처별 조건) | [확인] 데이터 카드 |

- [추정] 주의
  - KMMLU는 한국 시험 문제에서 나왔다. 한국어 웹 텍스트에는 같은 기출 문항이 섞여 있을 수 있다. 보정 데이터를 만들 때 평가 문항(`data/eval/`)과 n-gram 겹침을 검사해서 걸리는 문서를 빼야 한다.
  - Mercury-mini는 MMLU-Pro validation을, ivanessalingren과 mchen04는 GSM8K train을 보정에 썼다. 평가 문항과 같은 출처의 다른 분할이므로, 우리 실험에서는 쓰지 않는 편이 "평가 문항은 보정에 쓰지 않는다" 규칙의 취지에 맞는다.
  - 한국어 일반 텍스트를 보정에 쓰는 것이 지시서의 "도메인 데이터 사용" 제외에 닿는지는 사용자 판단이 필요하다. 학습에 쓰는 것이 아니라 전문가 선택 통계에만 쓰인다는 점은 함께 알릴 사실이다.

### 1.3 선택 기준의 대안

| 기준 | 학습 | 코드 | Qwen4 fused 전문가 적용 | GGUF만으로 계산 | 근거 |
|---|---|---|---|---|---|
| 빈도(선택 횟수) | 아니오 | llama.cpp `llama-imatrix`의 `.counts`(본체 도구) | 가능 | **가능** [확인: imatrix 소스] | Qwen3.6 224/192에서 PPL +0.12% / +1.13% (블로그). REAP 논문류는 50%에서 빈도가 REAP보다 나쁘다고 보고(EvoESAP 표, `techniques.md` 항목 10) |
| 활성 노름(게이트 없음, MAN·EAN류) | 아니오 | unified-expert-pruning(Qwen3만). GGUF 근사는 ivanessalingren 카드에 식만 있음 | 가능 | **근사 가능**: imatrix `ffn_down_exps.in_sum2` × down 가중치 열 노름 제곱 [확인: 카드 식, imatrix 소스] | MAN: Qwen3-30B 25% C4 보정 평균 0.707 vs REAP 0.619 (`techniques.md` 항목 7) |
| REAP(게이트 × 출력 노름) | 아니오 | REAP 공개 코드(Qwen4 미지원) / tmiland 포크 / llama.cpp `cb_eval`로 모았다는 카드 2개(코드 비공개) | 가능 | **가능하나 도구를 새로 써야 함** [확인: 그래프의 `ffn_moe_weights_norm`, `ffn_moe_topk` 콜백 이름] | `techniques.md` E2 |
| RAZOR(대체 가능성) | 아니오 | 있음(qwen4_moe 미지원) | 가능 | [추정] 전문가 출력 전체와 가중 혼합이 필요해 콜백 도구로 가능하나 구현량이 큼 | Qwen3.6 50%에서 REAP보다 +3.0 (`techniques.md` 항목 6) |
| AIMER(가중치만) | 아니오 | 있음(Qwen3만) | 가능 | **가능**: BF16/Q8_0 GGUF 전문가 텐서만 읽음 [추정] | Qwen3-30B 50%에서 수학이 REAP보다 크게 낮음 (`techniques.md` 항목 8) |
| 재구성 오차(Lu 외 2024, OMP-MoE) | 아니오 | 확인 못 함 | [추정] 256개 중 조합 탐색이라 계산량이 큼 | 확인 못 함 | gpt-oss-20b(2610.15578) |
| 층별 비균일 비율(EvoESAP 등) | 아니오 | 있음 | **llama.cpp 불가**: 전문가 수 키가 모델 전체에 하나 [확인: 이전 조사의 변환기·그래프 소스. 이번 검색에서도 층별 지원 PR을 찾지 못함] | 해당 없음 | `techniques.md` 항목 10 |
| 병합(REAM, PRIME) | 아니오 | REAM 있음(qwen3_5), PRIME 없음 | 새 가중치를 만들므로 재양자화 필요 | [추정] BF16 GGUF를 역양자화해 평균한 뒤 다시 양자화하면 이론상 가능. 구현 없음 | Qwen3-30B 다국어 실무에서 REAP가 REAM을 20개 비교 중 16개에서 유의하게 앞섬(2611.12240). PRIME은 초록만 읽음 |
| 언어·과제별 보존 제약 | 아니오 | 찾지 못함 | 가능 | 가능(빈도 통계로) | 리투아니아어 논문의 "마지막 층 상위 8개 집중" 관찰이 간접 근거. 3절 제안 P2 |

### 1.4 원본 체크포인트 없이 GGUF + llama.cpp에서 통계 모으기

**[확인] `llama-imatrix`** (https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/imatrix/imatrix.cpp)

- 모든 `MUL_MAT_ID`(전문가 행렬곱)를 잡는다. 전문가마다 따로 다음을 쌓는다.
  - `e.counts[ex]++`: 그 전문가가 선택된 횟수
  - `values += x*x`: 입력 제곱합
- GGUF 형식 출력에 텐서별로 `<이름>.in_sum2`(모양: 입력 폭 × 전문가 수), `<이름>.counts`(전문가 수)를 쓴다.
  - `ffn_down_exps`의 `.counts`가 곧 층별·전문가별 선택 횟수다.
  - `ffn_down_exps`의 `.in_sum2`는 그 전문가의 중간 활성(act(gate)·up)의 제곱합이다.
- **라우터 가중치(게이트 값)는 기록하지 않는다.** 선택된 전문가 ID만 읽는다.
- 옵션: `--parse-special`, `--chunks`, `--output-frequency`, `--save-frequency`, `--show-statistics`, MTP 블록 포함 `--nextn`.
- 전문가 텐서 이름을 지정하지 않고 `MUL_MAT_ID`면 모두 잡는다. 묶인 `ffn_gate_up_exps`를 따로 다루는지는 소스에 없었다.

**[확인] llama.cpp 그래프의 MoE 콜백 이름** (https://raw.githubusercontent.com/ggml-org/llama.cpp/master/src/llama-graph.cpp, `build_moe_ffn`)

- 순서대로 `ffn_moe_logits`, `ffn_moe_probs`, `ffn_moe_argsort`, `ffn_moe_topk`, `ffn_moe_weights`, `ffn_moe_weights_sum`, `ffn_moe_weights_norm`, `ffn_moe_gate_up`/`ffn_moe_up`/`ffn_moe_gate` 등.
- `ffn_moe_down` 이후는 파일 앞 10만 자 밖이라 읽지 못했다.
- 주의 1: 블로그(andrasivanyi)는 `ffn_moe_topk`가 argsort 위의 비연속 뷰라서, 연속 메모리로 읽으면 모든 전문가가 같은 횟수로 나오는 버그가 났다고 적었다. `ffn_moe_argsort`의 앞 8행을 읽어야 한다고 했다.
- 주의 2: 융합 top-k 커널 경로에서는 일부 콜백이 생기지 않을 수 있다는 주석이 있다.

**[확인] 공개 사례**

| 사례 | 경로 | 공개 범위 |
|---|---|---|
| Mercury-mini-V1 (Qwen4, 176) | `cb_eval`로 `ffn_moe_topk-{il}`, `ffn_moe_weighted-{il}`에서 REAP 점수 | 서술만 있고 코드 비공개 |
| ivanessalingren REAP192 (Qwen4) | imatrix `in_sum2`와 Q8_0 `ffn_down_exps` 열 노름으로 `sqrt(Σ_j in_sum2[e,j]·‖W_down[e,:,j]‖²)` | 식만 있고 스크립트 비공개 |
| andrasivanyi (Qwen3.6) | eval-callback 예제를 새로 만들어 선택 횟수 수집, `prune_gguf.py`로 자름(23GB 파일에 약 12초) | 코드 링크 없음 |
| yanyu03 (Qwen4, 224) | imatrix → `analyze_imatrix.py` → `prune_gguf.py` | 코드 있음 (Apache-2.0 표기, 이전 조사) |

**[추정] 이 길로 할 수 있는 것과 한계**

- **할 수 있는 것**
  - 이미 받은 Q8_0(60.0GB, 테이블 포함) 또는 BF16 GGUF로 `llama-imatrix`를 돌리면 **빈도**와 **게이트 없는 출력 노름 근사**(MAN류)를 층·전문가별로 얻는다.
  - 코드 수정이 없다. 보정 데이터만 우리가 정한다.
  - 한국어를 넣은 보정으로 선택 목록을 새로 만들 수 있다. 113GB를 받을 필요가 없다.
- **진짜 REAP 점수**(게이트 × 전문가 출력 노름)
  - llama.cpp 본체를 고칠 필요는 없다. `cb_eval`을 쓰는 새 예제 프로그램(작업 폴더 안의 별도 도구)을 써야 한다.
  - `ffn_moe_weights_norm`(정규화된 게이트)과 전문가별 down 출력이 필요하다. down 출력의 콜백 이름은 확인하지 못했다.
  - 규모는 C++ 수백 줄로 추정한다.
- **한계**
  - (1) imatrix의 `in_sum2`는 합이므로 빈도가 섞인다. ivanessalingren 식은 열 사이의 교차항을 무시한 근사다.
  - (2) Q8_0의 활성은 BF16과 약간 다르다. MoEXBench는 Qwen3.6에서 4비트 대리 모델로 매긴 점수가 BF16 점수보다 조금 나빴다고 보고했다(GSM8K 0.8779 vs 0.8825, 이전 조사). Q8_0이면 차이가 더 작을 것으로 본다.
  - (3) 보정을 llama.cpp의 연속 텍스트 청크로 넣으면 채팅 템플릿이 빠진다. anik-jha는 `llama-server /apply-template`로 템플릿을 적용했다.
  - (4) 메모리: Q8_0 측정 때 최대 76.2GB였다. imatrix 실행도 이 범위일 것으로 본다.
- **시간**: 1M 토큰을 처리하는 데 걸리는 시간은 재 보지 않았다. 처리 속도가 초당 1,000~3,000토큰이라면 수십 분 이내다(추정).

### 1.5 Qwen4-35B-A3B의 다른 공개 가지치기본 (목록만. 개인 저장소 파일은 별도 승인 필요)

| 저장소 | K | 바탕 | 크기 | 보정 데이터 | 언어 | 선택 목록 공개 |
|---|---|---|---|---|---|---|
| `ivanessalingren/Qwen4-35B-A3B-REAP192-MTP-GGUF` | 192 (MTP 포함 41층) | 직접 양자화 IQ4_XS / IQ3_XXS / IQ2_XS | 두 조각 합계 25.27 / 21.93 / 19.73 GiB(테이블 10.73GiB 포함) | 영어 WikiText-2, **러시아어 위키**, GSM8K, MBPP, 다국어 코드, 도구 호출. `--chunks 48`, `-c 2048` | 러시아어 PPL 따로 보고. 한국어 없음 | 카드에 없음 |
| `swarmagents/Qwen4-35B-A3B-Bonsai-GGUF` | 192 (41층) | `Qwen4-35B-A3B-Pro.gguf`에서 바이트 자르기 | 36.44GiB(테이블 Q8_0 포함), 본체 16.16GiB | `calib_qwen4_balanced_512` (내용 비공개, 해시만) | 서술 없음 | `reap192_keep_set.json` |
| `Privoid-ai/Qwen4-35B-A3B-12GB-VRAM-GGUF` | 192 | 직접 양자화 IQ2_S | 20.0GB(디스크) | 코딩·저장소 편집·도구 호출 1,024대화 1.4M토큰 | 영어. "다국어 산문 저하" 경고 | `kept_experts.json` |
| `alessiomercurio/Mercury-mini-V1` | 176 | UD-IQ4_XS에서 바이트 자르기 | 본체 14.86GB | 영어 ChatML 890표본(evol-codealpaca, hermes-function-calling, Mixture-of-Thoughts, sciq, mmlu auxiliary_train, **MMLU-Pro validation**) | 영어 | 서술 없음 |
| `yanyu03/qwen4-224-expert-prune` (GitHub) | 224 | UD-IQ4_XS | 카드 표기 16.51GB(원본 29.84GB에서. 테이블 분리 여부 불명) | 명시 없음 | 메타데이터 zh, en | 스크립트 있음 |
| `mchen04/Qwen4-35B-A3B-REAP192-{6bit,8bit}-MLX` | 192 | MLX(GGUF 아님) | 8bit 49.02GiB | gsm8k/wikitext2/mbpp train 96표본 | 없음 | `reap_manifest.json`. REAP128 8bit는 "unseen factual QA 실패"로 비공개 |
| `tmiland/Qwen4-35B-A3B-REAP-GGUF` | 128 | 직접 양자화 | 이전 조사 | 코드·추론 | 없음 | 이전 조사 |

- **한국어 또는 다국어 보존을 표방한 Qwen4 가지치기본은 찾지 못했다.** 검색 두 번과 카드 확인으로 본 범위다.
- K=224 GGUF는 yanyu03 하나뿐이고, K=160 공개본은 찾지 못했다.
- [추정] 공개 목록(Bonsai, Privoid의 192 목록)을 받아 우리 UD 파일에서 자르는 것은 기술적으로 가능하다. 같은 원본 모델의 전문가 번호이기 때문이다. 다만 두 목록 모두 보정에 한국어가 없거나(Privoid) 알 수 없어서(Bonsai) KMMLU 보존 근거가 없다.

### 1.6 가지치기 뒤 학습 없이 품질을 되찾는 방법

**[확인] Qwen4의 학습 규칙과 llama.cpp 가지치기본의 동작**

- Qwen4 라우터는 softmax → top-8 → 합 1로 재정규화한다(`norm_topk_prob` 기본 True, 이전 조사).
- GGUF에서 라우터 행을 잘라내면 남은 전문가끼리 softmax → top-8 → 재정규화가 된다.
  - [추정] 재정규화 뒤의 비율은 softmax 분모와 무관하다.
  - 따라서 이것은 "지운 전문가를 뺀 나머지 중 상위 8개를, 학습 때와 같은 재정규화 규칙으로" 쓰는 것과 같다.
- Ali 외(2610.41366, 표 1)에 따르면, 재정규화로 학습된 라우터(Moonlight, Granite)에서는 학습 때의 척도(재정규화)가 50% 제거에서 더 낫다(+1.68, +2.08점). 재정규화 없이 학습된 라우터에서만 재정규화가 손해였다(0.8~8.5점).
- Cheng 외(2611.05804, "Matching the Training-Time Weight Rule in Inference-Time Expert Deactivation", 2026-11-04, v2 11-23, 초록만 읽음)도 "학습 때의 가중 규칙을 따르라"는 결론이다.
- **[추정] 따라서 Qwen4에서는 지금의 바이트 자르기 동작이 이미 권장 규칙과 맞다. 재정규화를 손봐서 얻을 몫은 작을 것이다.**

**[확인] Watch Your Norms(2612.13386)의 두 보정**

- 대상은 top-k를 줄였을 때다.
- 방법
  - **Global α**: MoE 출력 × α. α는 [0.25, 1.0]에서 격자 탐색. 언어당 Flores+ 10문장으로 맞춘다.
  - **Token α (식 4)**: α = Σ_{남은 r개} w / Σ_{원래 k개} w. 하이퍼파라미터가 없다.
- Qwen3.5-35B-A3B, r=4(50%) 유지율: 보정 없음 92.2%, Global α 98.1%, Token α 98.2%.
- 한국어, r=2: 55.5% → 93.2% / 93.3%.
- **정적 가지치기에는 시험하지 않았다**고 논문이 적었다.
- llama.cpp 이슈 #34540(2026-12-13, 열림, 응답 없음, 연결된 PR 없음)이 `--moe-norm-cal` 옵션을 제안했다. 작성자 포크에 12개 파일 +83/−29줄이 있다.
- [추정] 정적 가지치기에 Token α를 쓰려면 지운 전문가의 라우터 행이 남아 있어야 한다(원래 top-8 확률 합을 알아야 함). 그러므로 "라우터는 256행 그대로, 전문가 텐서만 축소" 같은 llama.cpp 수정이 필요하다. Global α는 상수 하나라 수정이 더 작지만 역시 엔진 수정이다(GGUF에 스케일을 굽는 방법은 3절 P4 참고).

**[확인] 지운 전문가 자리를 채우는 대체 연산 (Ali 외 2610.41366, 표 4. OLMoE, DeepSeek-V2-Lite, Moonlight, Granite)**

| 연산 | 정의 | 결과 |
|---|---|---|
| MoNE 상수 | 지운 전문가의 평균 출력 μ를 그 자리에 넣음 | 25% 제거에서 객관식은 92~97% 유지, GSM8K는 5~65%, 코드는 0~17% |
| tilted novice | 지운 전문가 입력의 저랭크(r=32) 닫힌 형식 회귀 | 50%에서 파라미터 1.2~1.8% 추가, 상수 대비 OLMoE +3.45, Moonlight +1.37 |
| 슬롯 재매핑(ConMoE), 대리 전문가(MoRA), COMPEL | 지운 전문가 자리를 남은 전문가로 대체 | 저자 재구현에서 어느 모델에서도 학습 척도 재배정(trained-scale rerouting)을 넘지 못함 |
| "부분 복사" | 지운 전문가의 일부 뉴런만 남김 | tilted novice와 구분되지 않음(2개 모델) |

- 코드는 공개되지 않았다.
- GEAR(2611.20616, 2026-11-16, 초록만 읽음): 활성 전문가의 출력을 조정해 재사용하는 학습 없는 방법이다. 학습 없는 비교 대상보다 최대 4pp 높았다. GEAR²의 잔차가 학습인지는 초록에 없다. 코드 없음.
- [추정] 이 연산들은 모두 llama.cpp 그래프 수정이 필요하다. 지운 전문가가 선택됐는지 알려면 라우터 원본 행이 있어야 하고, 상수·저랭크 항을 더하는 연산도 새로 넣어야 한다. 근거가 OLMoE 같은 작은 모델이고, Qwen4에서는 재배정이 이미 학습 규칙과 맞는다. 그래서 우선순위는 낮다.

**top-k 조정**

- llama.cpp는 `--override-kv <arch>.expert_used_count=int:N`으로 선택 수를 바꿀 수 있다(README의 `--override-kv` 서술 [확인]. 키 이름은 이슈 #34540과 yanyu03 서술에서 읽음).
- 줄이는 방향의 근거는 위 Watch Your Norms 하나다. 가지치기 뒤 **늘리는** 방향의 근거는 찾지 못했다(3절 P4).

### 1.7 "사실상 손실 없는 가지치기"의 근거

- **[확인] 사용 0인 전문가는 없다** (Qwen3.6-35B-A3B, 블로그, 약 3.4만 토큰)
  - "완전히 죽은 전문가는 0개"였다.
  - 층별 최대/최소 사용 비 중앙값은 2,810이고, 깊은 층일수록 치우친다(std/mean 층 0 1.75, 층 39 3.19).
  - 상위 224개가 라우팅 질량의 평균 99.31%를 덮지만 최악 층은 95.13%다.
  - [추정] Qwen4에서도 부하 균형 손실 때문에 "한 번도 안 쓰이는 전문가"가 많지 않을 것으로 본다. 그러므로 **정말로 손실이 없는 가지치기는 기대하기 어렵다.** 현실적인 목표는 "KL·top-1 일치가 양자화 한 단계 수준인 K"를 찾는 것이다.
- **[확인] 덜 쓰는 전문가는 데이터에 따라 다르다**
  - Ali 외: 가장 덜 쓰이는 지운 전문가의 사용 빈도가 OLMoE에서 GSM8K일 때 일반 텍스트보다 약 28배 낮다.
  - 리투아니아어 논문: 영어로 보정해 지운 전문가들이 리투아니아어 라우팅의 20.2%를 담당하고 있었다(영어는 13.6%).
  - [추정] "넓은 분포에서 드문 전문가"를 정하려면 보정에 평가 대상 언어(한국어)가 반드시 들어가야 한다.
- **[확인] 출력 일치 지표를 기준으로 쓴 사례**
  - Bonsai 카드: 가지치기본의 평균 KLD 0.14080, top-1 일치 92.66%를 25청크로 보고.
  - Privoid 카드: top-1 일치 88.2%, KLD 0.230(코드)과 1.345(위키).
  - 이 지표를 **선택 기준이나 중단 기준으로 쓴** 공개 방법은 찾지 못했다.
  - KL 경계에서 점수를 만든 방법(MAEP, arXiv 2611.05927)은 검색 결과 요약만 봤고 열지 않았다.
- **[확인] 이 저장소에는 비교 기준이 이미 있다**
  - `results/observations.md` 5절에 양자화 구성의 PPL·KLD가 기록돼 있다(판정에 쓰지 않는 보조 지표).
  - [추정] "가지치기본의 KLD가 이미 합격한 양자화 구성(예: UD-IQ2_XXS, UD-IQ1_S)의 KLD 이하"를 문항을 쓰지 않는 선별 기준으로 쓸 수 있다(3절 P1).

### 1.8 버리는 대신 다른 방식으로 줄이는 방법

| 방법 | [확인] 사실 | [추정] 이 실험에서 |
|---|---|---|
| 전문가 병합 (REAM, PRIME) | 2611.12240: Qwen3-30B 다국어 실무에서 REAM이 REAP보다 나쁨(생성형 25% 62.5% vs 93.6%). REAM 논문은 반대 결과. PRIME은 코드 없음(초록) | 새 가중치를 만들므로 재양자화(직접 양자화)가 필요하다. 근거가 엇갈리고 다국어에서는 불리하다 |
| 전문가별 다른 비트 | GGUF는 층마다 전문가 전체를 텐서 하나에 한 형식으로 저장한다. Alderson은 llama.cpp 패치를 따로 만들었다(`techniques.md` 항목 13) | 수정 없는 llama.cpp로는 불가능하다. 대안은 층 단위 비트(`llama-quantize --tensor-type blk.N.ffn_*_exps=형식`)이고 직접 양자화다. 근거 없음 |
| 전문가 저랭크 근사 | tilted novice(지운 전문가의 저랭크 대체), GS-MoE(`techniques.md` 항목 16). "What We Keep": SVD 복사는 상수 대체보다 겨우 나음 | 새 연산이라 llama.cpp 수정이 필요하다 |
| 디스크에 두고 필요할 때 읽기 | (1) `--lazy-mode`: README에 "on-demand reading of certain tensors, for example per-layer embeddings". 전문가에 적용된다는 서술 없음. (2) `--moe-cache-mib`(PR #29887, 2026-10 병합): CPU 쪽 전문가를 GPU 메모리에 LRU로 캐시하는 기능이고, 벤치마크는 별도 GPU 카드뿐. (3) RFC #23324: Metal 전용 PoC를 포크에 둔 것이고 병합 안 됨. 작성자는 "CUDA 등도 고정 메모리가 필요해 수동 관리가 필요하다"고 댓글을 씀 | DGX Spark는 통합 메모리라 GPU 캐시가 메모리를 줄여 주지 않는다. 1.7절처럼 죽은 전문가가 거의 없으면 1,064문항 동안 거의 모든 전문가 페이지가 읽힐 것이다. "메모리 사용량" 정의(`free` used, RSS)에 따라 수치만 바뀔 가능성이 크다. 효과 근거가 없다 |
| 언어·도메인별 전문가 집합을 요청마다 바꾸기 | 이 방식의 공개 결과는 찾지 못함. SlimWise(2609.34117, 초록만)는 prefill은 전체 모델, decode는 가지치기본으로 하는데 전체 모델이 메모리에 있어야 함 | 요청마다 다른 GGUF를 띄우면 서버 재기동이 필요하다. "모든 구성에 같은 조건, 서버 고정" 규칙과 맞지 않는다. 측정 대상으로 부적합하다 |

### 1.9 학습이 필요한 방법 (제외 항목, 제안만)

- 회복 학습, 증류(REAP 이슈 #32의 Top-64 KL 증류, SlimWise의 decode 증류), 저랭크 복원 어댑터(anik-jha 10GB, `techniques.md` 항목 17), MoRA(라우터 편향 학습), GEAR²(잔차가 학습이면).
- 지시서 제외 항목이라 이번 문서에서는 다루지 않는다.

---

## 2. 방법별 정리

각 방법의 (가) 무엇인지, (나) 근거, (다) 필요한 것, (라) 학습과 llama.cpp, (마) 기대와 불확실성.

### M1. 한국어를 넣은 보정으로 선택 목록을 GGUF에서 새로 만들기 (빈도 또는 활성 노름)

- (가) 이미 받은 Q8_0 GGUF에 `llama-imatrix`를 돌린다. 보정은 한국어 + 영어 일반 + 수학 + 코드 혼합이다. `ffn_down_exps.counts`(빈도)와 `in_sum2`×down 열 노름(MAN 근사)으로 층마다 순위를 매긴다. UD 파일에서 바이트를 잘라낸다.
- (나) [확인]
  - 리투아니아어 논문: 혼합 보정이 대상 언어 손실을 대부분 막았다(MIX−EN, Belebele LT +22.5pp).
  - imatrix 소스가 전문가별 counts·in_sum2를 저장한다.
  - ivanessalingren(Qwen4 192)이 같은 경로로 만들었다. 러시아어 PPL +0.8%(Q8_0 기준).
- (다)
  - 다운로드: 보정 데이터만(한국어 위키 일부 또는 FineWeb-2 kor_Hang test 54MB, 1.2절).
  - 코드: imatrix를 읽어 순위를 내는 스크립트와 GGUF 자르기 스크립트(yanyu03 `prune_gguf.py`가 참고 구현. 묶인 `gate_up_exps`와 MTP 처리 추가 필요). Python 수백 줄(추정).
  - 메모리: Q8_0 구동 수준(측정 때 최대 76.2GB).
  - 시간: imatrix 수십 분(추정), 자르기 분 단위.
- (라) 학습 없음. llama.cpp 수정 없음. 결과물은 수정 없는 llama.cpp에서 돈다(anik-jha·andrasivanyi 사례 [확인]).
- (마)
  - 기대: KMMLU 붕괴의 직접 원인으로 보이는 "한국어 없는 보정"을 고친다.
  - 불확실성: 빈도·MAN이 REAP보다 나은지 나쁜지는 문헌이 엇갈린다(1.3절). Qwen4 한국어 수치는 아무도 내지 않았다.

### M2. 덜 자르기 (K=224, 192)와 KL 선별

- (가) M1의 순위로 K=224/192/160 가지치기본을 여러 개 만든다. 문항을 쓰지 않는 KLD·top-1 일치로 먼저 거른 뒤 200문항으로 잰다.
- (나) [확인]
  - Qwen3.6 빈도 기준: 224에서 PPL +0.12%, 192에서 +1.13%.
  - RAZOR 표: Qwen3.6 25% 제거에서 REAP 59.8 vs 원본 61.6, RAZOR 62.1.
  - HOPE 표: Qwen3.5 30% 제거까지 거의 손실 없음, 40%부터 급락.
  - 리투아니아어 논문: 25%→50%에서 대부분 유의하게 나빠짐.
- (다) M1과 같다. 추가로 `llama-perplexity --kl-divergence-base`로 기준 로그잇을 한 번 만든다(Q8_0 또는 BF16, 이미 쓰는 도구). 가지치기본마다 수 분~수십 분(추정).
- (라) 학습 없음. llama.cpp 수정 없음.
- (마)
  - 기대: 유지율 90%를 지킬 가능성이 가장 높은 영역이다.
  - 한계: 0절 계산대로 4비트 바탕이면 크기 이득이 없다. 저비트 바탕(UD-IQ2_XXS, UD-IQ1_S)에 얹어야 21.3GB보다 작아진다. 저비트 + 가지치기에서 손실이 어떻게 겹치는지는 Qwen4 자료가 없다.

### M3. llama.cpp 콜백으로 진짜 REAP 점수를 모으는 도구 (한국어 혼합 보정)

- (가) `cb_eval`로 `ffn_moe_argsort`(앞 8개), `ffn_moe_weights_norm`, 전문가별 down 출력을 읽어 REAP 점수를 누적하는 작은 C++ 예제를 만든다.
- (나) [확인] Mercury-mini가 이 방식이라고 적었다(176, MMLU-Pro 50문항 78 → 70, 영어 보정, 코드 비공개). 콜백 이름은 llama-graph.cpp에서 확인했다. 비연속 뷰 함정은 블로그에서 읽었다.
- (다)
  - 다운로드 없음(보정 데이터 제외).
  - 코드: 새 예제 프로그램 수백 줄(추정). llama.cpp 본체는 건드리지 않지만 그 소스 트리 안에서 빌드해야 한다.
  - 메모리: M1과 같다. 시간은 콜백에서 호스트로 복사하는 비용 때문에 M1보다 느릴 것이다(추정, 재 보지 않음).
- (라) 학습 없음. 엔진 수정은 없고 도구만 추가한다.
- (마)
  - 기대: 문헌에서 가장 많이 검증된 기준(REAP)을 우리 보정 데이터로 쓸 수 있다.
  - 불확실성: M1(빈도·MAN)보다 나은지는 Qwen4 자료가 없다.
  - 보조: M1과 같은 보정에서 두 목록을 만들어 KLD로 비교하면 고를 수 있다.

### M4. 공개 192 목록 재사용 (Bonsai, Privoid)

- (가) 개인 저장소의 선택 목록 JSON(수 kB~수십 kB 추정)만 받아 우리 UD 파일을 자른다.
- (나) [확인] Bonsai: KLD 0.14080, top-1 92.66%. Privoid: 코드·도구 위주 보정에 다국어 저하 경고.
- (다) 다운로드: JSON 하나(사용자 승인 필요). 코드: M1의 자르기 스크립트.
- (라) 학습 없음. llama.cpp 수정 없음.
- (마) 가장 빠르다. 그러나 Privoid 목록은 우리가 겪은 실패(한국어 붕괴)를 다시 낳을 위험이 크다. Bonsai는 보정 내용을 알 수 없다. **KMMLU 보존 근거가 없어 권하지 않는다**(추정).

### M5. 원본 113GB로 REAP / RAZOR (tmiland 포크 기반)

- (가) `reap_qwen4_feasibility.md`의 (가) 경로에 보정을 한국어 혼합으로 바꾼 것이다.
- (나) RAZOR가 Qwen3.6 50%에서 REAP보다 +3.0([확인], `techniques.md` 항목 6). Qwen4 실행 사례는 tmiland뿐이고 점수가 없다.
- (다) 다운로드 113.6GB. 코드: 포크 위에 수십 줄 + transformers 5.26 환경. 메모리 위험이 높다(feasibility 3절). 시간 미상.
- (라) 학습 없음. 결과는 HF 체크포인트라 GGUF로 변환한 뒤 직접 양자화하거나 목록만 뽑아 바이트 자르기.
- (마) M1~M3으로 같은 목적을 이룰 수 있어 우선순위가 낮다. RAZOR 기준을 꼭 쓰고 싶을 때만 의미가 있다(추정).

### M6. 정적 가지치기 뒤 출력 스케일 보정 (Watch Your Norms α)

- (가) 가지치기본의 MoE 출력에 α를 곱한다. Global α 또는 Token α.
- (나) [확인] top-k 감소에서만 효과가 보고됐다(Qwen3.5 50%: 92.2% → 98.2%). 정적 가지치기는 시험되지 않았다. llama.cpp 이슈 #34540은 열린 상태이고 PR이 없다.
- (다) llama.cpp 수정(포크 +83/−29줄 규모 참고). Token α는 지운 전문가의 라우터 행 보존까지 필요하다.
- (라) 학습 없음. **llama.cpp 수정 필요.**
- (마) [추정] 정적 가지치기에서는 남은 전문가 중 8개를 재정규화해 쓰므로 출력 노름이 학습 때와 같은 방식으로 유지된다. top-k 감소의 "노름 부풀림" 문제가 생기지 않을 가능성이 있다. 효과는 불확실하다.

### M7. 지운 전문가 자리 대체 (MoNE 상수, tilted novice, 슬롯 재매핑)

- (가)~(마)는 1.6절 표와 같다.
- llama.cpp 수정이 필요하고 코드가 없다. 근거 모델도 작다. Qwen4에서는 재배정이 이미 학습 규칙과 맞는다. **우선순위 낮음**(추정).

### M8. 병합 / 전문가별 비트 / 저랭크 / 디스크 지연 적재 / 요청별 교체

- 1.8절 표와 같다.
- 모두 직접 양자화, llama.cpp 수정, 측정 규칙 충돌 가운데 하나 이상에 걸린다. 근거도 엇갈리거나 없다. **권하지 않음**(추정).

---

## 3. 제안 (근거 없음, 추정) — 이 구조에서 될 것 같은 아이디어

이 모델의 구조는 다음과 같다: 전문가 256개 중 8개 선택, 공유 전문가 1개, 묶인 텐서, GGUF 바이트 자르기 가능, 선택 목록만 있으면 이 장비에서 제작 가능. 아래 넷은 문헌에서 확인한 방법이 아니다.

**P1. KL 계단식 탐색: 중단 기준이 있는 가지치기**

- 내용
  - M1·M3의 순위로 K=240, 224, 208, 192, 176, 160을 만든다.
  - 한국어·영어 보류 텍스트(보정과 평가 문항 모두와 겹치지 않는 것)에서 Q8_0 기준 KLD와 top-1 일치율을 잰다.
  - "이미 합격한 같은 바탕 양자화본의 KLD 이하"를 만족하는 가장 작은 K를 고른다.
- 시험 방법: `llama-perplexity --kl-divergence-base/--kl-divergence`만 쓴다. 문항을 쓰지 않는다. 통과한 K 하나만 200문항 작은 시험에 올린다.

**P2. 과제·언어별 상위 집합의 합집합 보존**

- 내용
  - 보정을 묶음별(한국어 일반, 영어 지식, 수학, 코드)로 나눠 imatrix counts를 따로 모은다.
  - 층마다 각 묶음의 라우팅 질량 X%(예: 99%)를 덮는 전문가 집합을 구하고, 그 합집합을 남긴다.
  - llama.cpp는 층마다 같은 수를 요구한다. 그래서 층별 합집합 크기의 최댓값을 K로 하고, 모자란 층은 전체 순위로 채운다.
- 시험 방법: 먼저 counts만으로 K가 얼마나 나오는지 계산한다(모델 실행은 imatrix뿐). K가 224 이하로 나오면 P1과 같이 KLD로 거른다.

**P3. 저비트 바탕 위의 가벼운 가지치기**

- 내용: UD-IQ2_XXS 또는 UD-IQ1_S에서 K=224 또는 192로 자른다. 0절 계산상 21.3GB보다 작아지는 유일한 영역이다.
- 근거 공백: 저비트 바탕의 가지치기 손실이 더해지는지 곱해지는지 Qwen4 자료가 없다.
- 시험 방법: 이미 받은 파일에서 바이트를 자른다. KLD를 원래 UD-IQ1_S·UD-IQ2_XXS와 비교한다. 그 다음 200문항.

**P4. 가지치기 뒤 선택 수를 GGUF 메타데이터로 늘리기 (8 → 9, 10)**

- 내용
  - 지운 전문가로 가던 라우팅 몫을 남은 전문가 1~2개에 더 나눠 준다.
  - 서버 인자(`--override-kv`)가 아니라 GGUF의 `expert_used_count` 값으로 구워 넣으면 "구성 사이에 바뀌는 것은 모델 파일뿐" 조건을 지킨다.
- 위험: 학습 때와 다른 k는 출력 분포를 바꾼다(2611.05804의 "학습 규칙 불일치" 경고). 계산량과 속도도 바뀐다.
- 시험 방법: 같은 가지치기본에 `--override-kv`로 k=8/9/10의 KLD를 먼저 비교한다(문항 미사용). 나아지는 경우에만 메타데이터로 구운 파일을 만든다.

---

## 4. 필요 자원이 작은 순 비교 표

| 순 | 방법 | 원본 113GB 필요 | 이미 받은 GGUF만으로 | 학습 | llama.cpp 수정 | 새 다운로드 | 코드 작성 | 근거 강도 |
|---|---|---|---|---|---|---|---|---|
| 1 | M4 공개 192 목록 재사용 | 아니오 | 예 | 아니오 | 아니오 | JSON 1개(개인 저장소, 승인 필요) | 자르기 스크립트 | 약함(한국어 근거 없음) |
| 2 | P4 선택 수 증가 (8→9/10) | 아니오 | 예(가지치기본 위) | 아니오 | 아니오 | 없음 | 메타데이터 수정 수십 줄 | 없음(제안) |
| 3 | M1 한국어 혼합 보정 + imatrix 빈도·MAN | 아니오 | 예(Q8_0) | 아니오 | 아니오 | 보정 데이터(수십 MB) | 순위·자르기 스크립트 수백 줄 | 중간(언어 보정 근거 강함, 기준 근거 엇갈림) |
| 4 | M2 + P1 덜 자르기와 KL 선별 | 아니오 | 예 | 아니오 | 아니오 | M1과 같음 | M1 + KLD 실행 | 중간~강함(다른 모델의 비율별 수치 일관) |
| 5 | P2 과제·언어 합집합 보존 | 아니오 | 예 | 아니오 | 아니오 | M1과 같음 | M1 + 집합 계산 수십 줄 | 없음(간접 근거만) |
| 6 | P3 저비트 바탕 가벼운 가지치기 | 아니오 | 예 | 아니오 | 아니오 | 없음 | M1과 같음 | 없음(제안) |
| 7 | M3 콜백 REAP 도구 | 아니오 | 예(Q8_0) | 아니오 | 아니오(새 도구 추가) | 보정 데이터 | C++ 수백 줄(추정) | 중간(REAP 문헌 + Qwen4 사례 1건) |
| 8 | M6 출력 스케일 α | 아니오 | 예 | 아니오 | **예** | 없음 | 엔진 +80~수백 줄 | 약함(정적 가지치기 미검증) |
| 9 | M7 지운 전문가 대체 연산 | 아니오(보정 통계 필요) | 예 | 아니오 | **예** | 없음 | 엔진 수정 + 적합 스크립트 | 약함(작은 모델) |
| 10 | M5 원본으로 REAP/RAZOR | **예** | 아니오 | 아니오 | 아니오(변환 뒤 직접 양자화 또는 목록만 사용) | 113.6GB | 포크 + 환경 | 중간(RAZOR > REAP, 이전 세대) |
| 11 | M8 병합·전문가별 비트·저랭크·지연 적재·요청별 교체 | 방법에 따라 | 방법에 따라 | 아니오 | 대부분 예 | 방법에 따라 | 큼 | 약함 또는 없음 |

- 메모리는 1~7이 모두 Q8_0 구동 수준(측정 최대 76.2GB) 이하일 것으로 본다(추정).
- 시간
  - 1·2·6: 수 분~수십 분
  - 3~5·7: imatrix 또는 콜백 실행 수십 분~수 시간 + 구성당 200문항 작은 시험 시간
  - 모두 추정이다. 200문항 작은 시험 시간은 기존 측정 기록에서 구할 수 있다.

---

## 5. 근거가 가장 강한 방법 (의견)

1. **M1: 한국어를 섞은 보정으로 목록을 새로 만들기.**
   - 우리 측정의 실패(KMMLU 0, 한글 비율 0, 반복 붕괴)가 리투아니아어 논문이 보고한 "영어 보정 → 비영어 붕괴" 양상과 같다.
   - 그 논문에서 혼합 보정은 영어를 거의 해치지 않고 대상 언어 손실의 대부분을 막았다.
   - 이 장비에서 이미 받은 Q8_0과 수정 없는 llama.cpp로 할 수 있다.
2. **M2 + P1: 덜 자르기(K=224, 192)와 KLD 선별.**
   - Qwen3.6·Qwen3.5·Qwen3-30B 모두에서 25% 안팎 제거는 손실이 작고 50%에서 급해진다.
   - Qwen4 공개본(176, 192, 224)의 수치도 같은 방향이다.
   - 다만 0절 계산대로 크기 이득을 보려면 저비트 바탕에 얹어야 한다(P3). 이 부분은 근거가 없다.
3. **M3: 콜백 REAP 도구.** M1의 기준(빈도·MAN)이 부족할 때 같은 보정으로 REAP 점수를 얻는 길이다. 113GB와 메모리 위험(M5)을 피한다.

**지휘에게 알릴 점 (추정)**

- "완벽한 보존"의 근거는 없다. 죽은 전문가가 거의 없다는 Qwen3.6 관찰로 보아, 가지치기는 늘 약간의 손실을 낳는다.
- 현실적 목표는 "합격한 양자화 구성과 같은 수준의 KLD를 내는 가장 작은 K"다.

---

## 6. 찾지 못한 것, 확인하지 못한 것

- **찾지 못함**
  - Qwen4-35B-A3B 가지치기본의 한국어 수치. 한국어·다국어 보존을 표방한 Qwen4 가지치기본. K=160 공개본.
  - 한국어 보정이 MoE 가지치기에서 한국어 성능을 지켰다는 직접 결과. 가장 가까운 것은 리투아니아어 결과와 Watch Your Norms의 한국어 행(top-k 감소)이다.
  - KLD·top-1 일치를 선택·중단 기준으로 쓴 공개 방법.
  - 가지치기 뒤 top-k를 늘린 결과.
  - 요청별 전문가 집합 교체의 공개 결과.
  - 층별로 다른 전문가 수를 받는 llama.cpp 변경.
- **확인하지 못함**
  - llama-graph.cpp의 `ffn_moe_down` 이후 콜백 이름(파일 앞 10만 자만 읽음).
  - imatrix가 묶인 `ffn_gate_up_exps`를 따로 다루는지.
  - `--lazy-mode`가 전문가 텐서에 적용되는지(README는 PLE만 예로 듦).
  - `--moe-cache-mib`가 통합 메모리에서 하는 일.
  - 저비트 UD 파일의 전문가 비율 s.
  - nanjmingo 포크의 `llama-prune`: 저장소 첫 화면에 서술이 없었고 `tools/`를 열지 않음.
  - Bonsai의 "REAP-flow" 정의.
  - ivanessalingren·Bonsai·Mercury 카드의 날짜.
- **초록만 읽음**: 2611.05804, 2611.20616(GEAR), 2610.13982(PRIME), 2609.34117(SlimWise).
- **검색 결과 요약만 보고 열지 않음**: MAEP(2611.05927), OMP-MoE(2609.31631), KL-MoE(ACM), siendsi Qwen3.6 KMP 카드.

## 7. 읽은 범위 (모두 요약 도구 경유)

| 자료 | 범위 |
|---|---|
| arXiv 2611.07654 v2 (리투아니아어 보정, 프리프린트) | abs, HTML 앞 10만 자(방법·결과·권고) |
| arXiv 2610.15578 (보정 데이터, 프리프린트) | abs, HTML 본문 |
| arXiv 2612.13386 (Watch Your Norms, EMNLP 2026) | abs, HTML 앞 10만 자 |
| arXiv 2610.41366 (대체 연산, 프리프린트) | abs, HTML 앞 10만 자(표 1, 표 4) |
| arXiv 2611.12240 (Prune, Don't Merge) | HTML 앞 10만 자(표 2, 5.4절) |
| arXiv 2611.05804, 2611.20616, 2610.13982, 2609.34117 | abs만 |
| llama.cpp `tools/imatrix/imatrix.cpp` | 전체 |
| llama.cpp `src/llama-graph.cpp` | 앞 10만 자(`build_moe_ffn` 앞부분) |
| llama.cpp `tools/server/README.md` | 앞 10만 자(옵션) |
| llama.cpp PR #29887, Discussion #23324, Issue #34540 | 페이지 |
| HF 카드: ivanessalingren REAP192, swarmagents Bonsai, Privoid-ai 12GB, mchen04 REAP192-8bit, alessiomercurio Mercury-mini-V1, PrasanthKK GLM-5.3, inference-optimization Qwen3.6 REAP25/REAP20 | 카드 전체 |
| GitHub yanyu03/qwen4-224-expert-prune README | 전체 |
| andrasivanyi.com 블로그 (2026-05-28) | 전체 |
| HF 데이터셋: wikimedia/wikipedia 카드, fineweb-2 README 메타데이터·kor_Hang/test 폴더, Nickyang/RazorCal 카드 | 위 범위 |
| GitHub nanjmingo/llama.cpp | 첫 화면만(도구 서술 없음) |

## 8. 로그

검색어 (모두 2026-12-17)

- `Qwen4-35B-A3B REAP pruned GGUF 192 experts OR 224 experts` (extended)
- `llama.cpp expert usage statistics MoE routing counts per expert imatrix tool` (extended)
- `MoE expert pruning multilingual calibration data language-specific experts preserve non-English` (extended)
- `llama.cpp REAP saliency GGUF eval callback ffn_moe_weights expert pruning tool github` (extended)
- `llama.cpp "--lazy-mode" "--load-mode" mmap lazy tensor read option` (standard)
- `llama.cpp PR 29887 moe-cache-mib expert LRU cache merged` (standard)
- `training-free MoE expert pruning reroute pruned expert tokens to most similar remaining expert router logit redistribution` (extended)
- `MoE expert pruning KL divergence output matching greedy selection criterion training-free 2026 arXiv` (extended)
- `Qwen3.6-35B-A3B expert pruning 25% Korean OR multilingual benchmark retention REAP` (extended)
- `llama.cpp per-layer expert count non-uniform MoE pruning support n_expert array GGUF` (standard)
- `Korean pretraining corpus Hugging Face license FineWeb-2 kor_Hang OR "KOREAN-WEBTEXT" OR Korean Wikipedia dataset size` (standard)
- `training-free MoE expert merging 2026 Qwen3.5-35B-A3B OR Qwen3.6-35B-A3B results merging vs pruning` (standard)
- `Qwen4-35B-A3B pruned experts Korean OR multilingual calibration GGUF` (standard)
- `Qwen4-35B-A3B REAP 160 OR REAP224 OR "224 experts" OR "160 experts" huggingface` (standard)

연 링크 (열림, 예외는 표시)

- https://huggingface.co/ivanessalingren/Qwen4-35B-A3B-REAP192-MTP-GGUF
- https://huggingface.co/swarmagents/Qwen4-35B-A3B-Bonsai-GGUF
- https://huggingface.co/Privoid-ai/Qwen4-35B-A3B-12GB-VRAM-GGUF
- https://huggingface.co/mchen04/Qwen4-35B-A3B-REAP192-8bit-MLX
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/imatrix/imatrix.cpp
- https://github.com/yanyu03/qwen4-224-expert-prune
- https://arxiv.org/abs/2611.07654 , https://arxiv.org/html/2611.07654v2 (앞 10만 자)
- https://arxiv.org/abs/2610.15578 , https://arxiv.org/html/2610.15578
- https://github.com/ggml-org/llama.cpp/issues/34540
- https://arxiv.org/abs/2612.13386 , https://arxiv.org/html/2612.13386 (앞 10만 자)
- https://github.com/nanjmingo/llama.cpp (첫 화면, 도구 서술 없음)
- https://andrasivanyi.com/en/blog/aemie-moe-experiment
- https://github.com/ggml-org/llama.cpp/pull/29887
- https://github.com/ggml-org/llama.cpp/discussions/23324
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md (앞 10만 자)
- https://arxiv.org/abs/2610.41366 , https://arxiv.org/html/2610.41366 (앞 10만 자)
- https://arxiv.org/abs/2611.20616v1
- https://huggingface.co/inference-optimization/Qwen3.6-35B-A3B-REAP25
- https://huggingface.co/inference-optimization/Qwen3.6-35B-A3B-REAP20
- https://arxiv.org/abs/2611.05804
- https://huggingface.co/datasets/HuggingFaceFW/fineweb-2 (본문이 잘려 정보 없음)
- https://huggingface.co/datasets/HuggingFaceFW/fineweb-2/raw/main/README.md (앞 10만 자)
- https://huggingface.co/datasets/HuggingFaceFW/fineweb-2/tree/main/data/kor_Hang/test
- https://huggingface.co/datasets/wikimedia/wikipedia
- https://huggingface.co/datasets/Nickyang/RazorCal
- https://huggingface.co/PrasanthKK/GLM-5.3-Pruned-GGUF
- https://huggingface.co/alessiomercurio/Mercury-mini-V1
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/src/llama-graph.cpp (앞 10만 자)
- https://arxiv.org/html/2611.12240v1 (앞 10만 자)
- https://arxiv.org/abs/2610.13982
- https://arxiv.org/abs/2609.34117

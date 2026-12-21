# 논문 선행 연구 조사: 주장 A~E는 이미 발표된 것인가

- 작성: q4-research, 2026-12-21. 지휘 요청에 따른 선행 연구 조사다. 기법 목록(`techniques.md`)과는 별개 파일이다.
- 목적: 이 실험의 주장(A~E)과 겹치는 선행 연구를 최대한 찾아 "새롭다고 쓸 수 있는 범위"를 좁힌다. 결론을 유리하게 내지 않는 것을 원칙으로 했다.
- **확인 방식**: 모든 문헌은 WebFetch(웹 페이지를 받아 작은 모델이 요약·발췌해 주는 도구)로 열었다. 따라서 "원문 직접"이 아니라 **요약 도구 경유**다. 인용문은 도구가 돌려준 발췌다. 지휘가 판정·논문 본문에 쓰기 전에 원문 PDF에서 다시 대조해야 한다.
- **읽은 범위 표기**: [abs] = arXiv 초록 페이지만, [본문 일부] = HTML 본문의 앞 10만 자 또는 지정 구간, [본문 대부분] = HTML 전 구간을 나눠 읽음.
- **동료 심사 표기**: abs 페이지의 Comments/Journal-ref에 학회·저널이 적혀 있으면 그대로 적었다. 없으면 "프리프린트". 학회 채택 여부를 다른 곳에서 확인하지는 않았다.
- 날짜 기준: 오늘 2026-12-21. "최근"은 2025~2026년이다.

---

## 0. 한눈에 보는 판단

| 주장 | 판단 | 한 줄 이유 |
|---|---|---|
| A. 보정 분야가 남는 능력을 정한다 | **부분적으로 새로움 (핵심 명제는 이미 알려짐)** | "일반 글 보정 → 코드 붕괴"(REAP 부록, MoEXBench의 Qwen3.6-35B-A3B 표 6), "영어 보정 → 다른 언어 붕괴, 혼합 보정으로 회복"(리투아니아어 논문), "분야 간 전문가 중요도 상관이 0에 가깝다"(2609.04453)가 모두 나와 있다. 새로울 수 있는 것은 한국어(KMMLU)라는 대상, 같은 모델·같은 파이프라인 안에서 **양방향** 붕괴(코드 보정 → 한국어 소실, 일반 글 보정 → 코드 소실)를 함께 보인 것, 4분야 순위 상관과 버려진 라우팅 몫의 정량 표, Qwen4(N-gram 테이블이 붙은 MoE)라는 새 모델 정도다. |
| B. 위키·웹 KL/퍼플렉시티 선별이 분야 붕괴를 못 잡았다 | **이미 알려짐 (사례 추가 수준)** | 퍼플렉시티가 압축 손상을 숨긴다는 것(Jaiswal ICLR 2024), WikiText PPL·상식 평균이 코드 52점 격차를 숨긴다는 것(2606.03328), 퍼플렉시티가 망가진 가지치기본을 멀쩡한 것보다 높게 친다는 것(2607.16721, Qwen3.6-35B-A3B), WikiText KLD가 원본 근처에서 벤치마크와 상관을 잃고 코드 실패를 잘 못 맞춘다는 것(2606.19558, Qwen3.6-35B-A3B GGUF 28개)이 있다. 가지치기 구성을 "위키 KL"로 골랐다가 코드가 0이 된 구체 사례라는 점만 덧붙일 수 있다. |
| C. 같은 크기에서 가지치기+2비트가 양자화만 한 것을 넘지 못했다 | **이미 알려짐** | 같은 계열 모델(Qwen3.6-35B-A3B, GGUF, llama.cpp)에서 "같은 메모리에서 가지치기는 양자화가 3비트 아래로 내려가야 할 때만 이긴다"는 결과가 있다(2607.16721). 고밀도 모델에서는 "대부분 양자화가 낫다"(Kuzmin 2023), MoE에서는 "같은 저장 크기에서 균일 3비트가 더 강하다(일반 과제)"(2610.41366). 우리 결과는 이 방향과 일치하는 확인 사례다. |
| D. 동시 4 슬롯에서는 temperature 0·시드 고정에서도 응답이 달라진다 | **이미 알려짐** | 배치 불변성이 없는 커널 때문에 부하(배치 크기)에 따라 temperature 0 출력이 달라진다는 설명(Thinking Machines 블로그 2025), BF16에서 배치 크기·GPU 수에 따라 정확도가 최대 9% 흔들린다는 측정(2506.09501), llama.cpp 관리자의 "결정성은 KV 캐시 안의 위치에 달려 있다"는 답변, llama.cpp 서버 README의 "배치 크기가 다르면 로짓이 비트 단위로 같다는 보장이 없다"는 서술이 있다. |
| E. 비열등성 판정, 쌍체·층화 부트스트랩, 사전 판정 순서, 다중성 보정 | **부분적으로 새로움 (개별 요소는 이미 쓰임)** | 문항 단위 쌍체·과제 층화 부트스트랩 10,000회·백분위수 구간·Holm 보정은 MoE 가지치기 논문(2610.41366)이 그대로 썼다. McNemar·쌍체 부트스트랩·BH(2611.07654), 압축 모델의 등가성 검정·사전 마진·감사(2608.15046), McNemar 기반 열화 검정(Kübler 외, ICLR 2026), 압축 LLM에 사전 지정 비열등 마진(2612.01198)도 있다. 찾지 못한 것은 **"기준선 대비 비율(유지율 0.90)"을 마진으로 한 비열등 판정**과 **계열별 α 분할 + 계열 안 고정 순서 검정**을 압축 구성 선택에 쓴 사례다. |

### 가장 위험한 겹침 3개 (새로움을 가장 크게 깎는 것)

1. **Benazir 외, "Benchmarking Composable Compression Techniques in Mixture-of-Experts LLMs" (MoEXBench), arXiv 2608.21693, 2026-08, 프리프린트.** Qwen3.6-35B-A3B(우리 모델의 바로 앞 세대, 같은 35B-A3B 형태)에서 30% 가지치기의 보정만 바꿔 HumanEval이 0.713(공식 혼합) → 0.281(C4 일반 글)로 떨어진다는 표 6이 있다. 가지치기+GGUF 양자화 조합, llama.cpp 실행, "평균 점수가 과제별 붕괴를 숨긴다"는 결론까지 겹친다. 주장 A의 "일반 글 보정 → 코드 소실"과 주장 C의 조합 평가를 직접 깎는다.
2. **Rasymas & Kvedaras, "English Calibration Erodes Lithuanian in Expert-Pruned Mixture-of-Experts Language Models", arXiv 2611.07654, 2026-11, 프리프린트.** REAP, Qwen3.6-35B-A3B 포함 4개 MoE에서 보정 언어가 남는 언어 능력을 정하고, 혼합 보정이 대상 언어 손실을 대부분 막으며, 지워진 전문가가 대상 언어 라우팅의 20.2%를 맡고 있었다는 라우팅 분석, 쌍체 부트스트랩·McNemar·BH 보정까지 있다. 주장 A의 "한국어 소실과 혼합 보정으로 회복"과 E의 통계 방법을 깎는다.
3. **Jha, "Half the Experts, All the Code: One-Shot Domain Pruning of Mixture-of-Experts LLMs for Coding", arXiv 2607.16721, 2026-07, 프리프린트(단독 저자).** 우리가 측정한 공개 가지치기본(anik-jha REAP128)의 저자다. Qwen3.6-35B-A3B를 코드 위주(70/30) 보정 REAP로 자르고, GGUF·llama.cpp로 돌려 "같은 메모리에서 가지치기는 3비트 아래에서만 이긴다"(주장 C), "퍼플렉시티가 망가진 모델을 멀쩡한 모델보다 높게 친다"(주장 B), "손상은 주로 코드 밖 능력에 간다"(주장 A의 한쪽 방향)를 보였다. 쌍체 부트스트랩과 McNemar도 썼다.

차순위: Ali 외, arXiv 2610.41366(보정 분야가 선택 집합을 재표집보다 4~9배 더 움직인다, 과제 층화 쌍체 부트스트랩 + Holm, "같은 저장 크기의 양자화 기준선을 보고하라"는 체크리스트). 주장 A·C·E에 모두 닿는다.

---

## 1. 주장별 표

### 주장 A (중심): 보정 글의 분야가 가지치기 뒤 남는 능력을 정한다

| 가장 가까운 선행 연구 | 그 연구가 실제로 보인 것 (도구 경유 발췌) | 겹치는 부분 | 겹치지 않는 부분 | 판단 |
|---|---|---|---|---|
| Lasby, Lazarevich, Sinnadurai, Lie, Ioannou, Thangarasa, "REAP the Experts: Why Pruning Prevails for One-Shot MoE compression", 2025-10 (v3 2026-05), arXiv 프리프린트(abs에 학회 표기 없음). https://arxiv.org/abs/2510.13999 [본문 대부분] | 5.1절 "The importance of domain-specific calibration": "C4 calibration results in a collapse in accuracy"(코드 생성). 부록 표 A8: Qwen3-30B-A3B, C4 보정 50% REAP에서 EvalPlus 0.329(원본 0.814), 같은 조건 evol-codealpaca 보정은 0.780(표 A7). 그림 A8 캡션: "Using domain-specific calibration datasets substantially improves compressed model quality within the target domain." 그림 A9: 코드·글쓰기·수학 혼합 보정에서 REAP가 가장 잘 버틴다. 부록 F: C4 보정은 객관식은 약간 높지만 "the resulting code generation quality is abysmal." | 일반 글 보정 → 코드 붕괴, 혼합 보정이 낫다는 것. 우리와 같은 REAP 기준. | 언어(한국어) 효과 없음. 코드 보정 → 다른 능력 소실 방향은 측정하지 않음. 분야별 전문가 순위 상관 분석 없음("does not analyze expert specialization by domain"로 도구가 답함). | 이미 알려짐(코드 쪽 방향) |
| Benazir, Chen, Qu, Huang, Li, Lyu, "Benchmarking Composable Compression Techniques in Mixture-of-Experts LLMs"(MoEXBench), 2026-08, 프리프린트. https://arxiv.org/abs/2608.21693 [본문 일부] | 표 6(Qwen3.6-35B-A3B, r=0.30): HumanEval 0.713(공식 혼합) / 0.281(C4) / 0.665(코드만) / 0.720(수학만). "calibration materially changes the retained capability profile." | 우리 모델 직전 세대의 같은 형태 MoE에서 같은 벤치마크(HumanEval)로 일반 글 보정의 코드 손실을 보였다. | 한국어·다국어 벤치마크 없음. 순위 상관·라우팅 분석 없음. 통계 검정 없음(기하평균 점수). | 이미 알려짐(코드 쪽 방향) |
| Rasymas & Kvedaras, "English Calibration Erodes Lithuanian in Expert-Pruned Mixture-of-Experts Language Models", 2026-11, 프리프린트. https://arxiv.org/abs/2611.07654 [본문 일부, 앞 10만 자] | Qwen3-30B-A3B, Qwen3.6-35B-A3B, gemma-4-26B-A4B, GLM-4.7-Flash에 REAP 25/50%. 영어 보정에서 25% 제거 시 영어 독해 중앙값 −1.7점, 리투아니아어 −21.4점. 혼합(50/50) 보정이 대상 언어 손실을 대부분 막음. 영어 보정으로 지운 전문가가 "had received 20.2% of the Lithuanian selections but only 13.6% of the English ones." 영어·리투아니아어 보정의 REAP 점수 Spearman 상관 "0.72–0.85 on average over layers". 코드·수학 평가는 하지 않음. | 보정 언어 → 남는 언어 능력, 혼합 보정으로 회복, "지운 전문가가 맡던 라우팅 몫"이라는 분석 틀이 우리 "버린 코드 라우팅 가중치 28.9~47.3%"와 같은 형태다. | 한국어 아님(리투아니아어, 저자원). 코드 분야 없음. 반대 방향(코드 보정 → 자연어 언어 소실)은 없음. 그들의 영어–리투아니아어 상관(0.72~0.85, 같은 위키 분야)은 우리 영어–한국어 0.452보다 높다 [추정: 우리 영어·한국어 글의 출처·분야 차이가 섞였을 수 있어 직접 비교는 어렵다]. | 이미 알려짐(언어 쪽 방향, 다른 언어) |
| Kapusuzoglu, Pryor, Cho, Chakraborty, Zhang, Sahu, Naphade, "When Load-Balancing Goes Too Far: Expert Pruning in Over-Dispersed Mixture-of-Experts Models", 2026-09, 프리프린트. https://arxiv.org/abs/2609.04453 [본문 대부분] | 수학·코드·상식·과학·지시 따르기·일반 지식 6분야 보정(분야당 1,000개). OLMoE prefill 보정에서 분야 간 라우팅 질량 상관 "math–knowledge −0.068, science–knowledge 0.004, instruction–knowledge −0.066"(≈0). decode 보정에서는 0.57~0.86. gpt-oss-20b 분야별 상위 8 전문가 Jaccard 0.41~0.47. 최악 분야 손실을 줄이는 분야 인지 할당(MESA) 제안. REAP와 비교. | 분야별 전문가 중요도 상관이 0 근처라는 관찰(우리 코드–영어 0.037, 수학–한국어 0.029와 같은 종류). 여러 분야 통계를 합쳐 최악 분야를 지키는 방향. | 한국어·다국어 없음. 상관이 Pearson인지 Spearman인지 본문에서 확인 못함. prefill/decode에 따라 상관이 크게 바뀐다는 점은 우리 실험이 통제하지 않은 변수다. | 이미 알려짐(상관 ≈0 관찰) |
| Ali, Bibi, Moetesum, Shafait, "What We Keep of What We Forget: Replacement Operators and Routing Semantics in Training-Free MoE Expert Pruning", 2026-10, 프리프린트. https://arxiv.org/abs/2610.41366 [본문 대부분] | "Changing the calibration domain moves the pruned set 4–9 times as much as resampling general text." GSM8K 보정 50%에서 일반 글 보정과 지운 집합 겹침 65~70%, 일반 글 재표집끼리는 93.6~95.8%. 일반 글 보정 25%에서 "only 5–65% of GSM8K and 0–17% of code scores" 유지. 체크리스트 4번: 마스크의 보정 분야와 토큰 예산을 보고하라. | 보정 분야가 선택 집합을 바꾸고, 일반 글 보정이 수학·코드를 잃는다는 것. | 코드 보정 결과는 없음(REAP 인용으로만). 언어 없음. 모델이 OLMoE·DeepSeek-V2-Lite·Moonlight·Granite. | 이미 알려짐 |
| Hu 외, "Mosaic Pruning: A Hierarchical Framework for Generalizable Pruning of Mixture-of-Experts Models", 2025-11, 프리프린트. https://arxiv.org/abs/2511.19822 [abs] | 일반 데이터 하나로 기준을 정한 가지치기는 다른 분야에서 "a catastrophic performance degradation when the pruned model is applied to other domains"를 보인다. 분야별로 다시 가지치기해야 한다. | 분야 일반화 실패라는 문제 설정 자체. | 초록만 읽음. 수치·모델 확인 못함. | 이미 알려짐(문제 설정) |
| Dong 외, "Domain-Specific Pruning of Large Mixture-of-Experts Models with Few-shot Demonstrations"(EASY-EP), 2025-04, 프리프린트. https://arxiv.org/abs/2504.06792 [본문 일부] | DeepSeek-R1에서 분야별 상위 16 전문가가 "largely disjoint across datasets". 표 1: 코드 전문가를 지우면 LiveCodeBench −6.64, 수학 전문가를 지우면 AIME24 −9.75, 과학은 GPQA −11.82. "domain-specific experts play a critical role in the relevant domain but are redundant for other domains." | 분야별로 다른 전문가 집합을 쓴다는 것, 그 분야 전문가를 지우면 그 분야만 무너진다는 것. | 언어 분야 없음. 보정 혼합 회복 실험 아님. | 이미 알려짐 |
| Salim, Wu, Tran, Ku, Li, "Towards Robust Calibration Dataset for Domain-General Mixture of Experts Pruning", 2026-10, 프리프린트. https://arxiv.org/abs/2610.15578 [본문 일부] | gpt-oss-20b. 영어 보정이 7개 언어로 잘 옮겨 감(한국어 없음). MATH 보정은 MathQA 0.408로 높지만 MMLU 0.585(C4 0.617). "a narrow calibration can favor the evaluation distribution it resembles, whereas a broad calibration may better preserve capabilities across unrelated tasks." 통계 검정 없음. | 좁은 보정이 다른 능력을 해친다는 방향. | **반대 증거 포함**: 영어 보정이 다국어로 잘 옮겨 간다. 우리 한국어 소실은 "코드 위주 보정"이라 이것과 충돌하지 않는다 [추정]. | 부분적으로 겹침(반대 증거 있음) |
| Williams & Aletras, "On the Impact of Calibration Data in Post-training Quantization and Pruning", ACL 2024. https://arxiv.org/abs/2311.09755 [abs] | 고밀도 LLM에서 보정 데이터 선택에 따라 "substantial variations in downstream task performance". 기존의 "보정 데이터에 둔감하다"는 주장과 반대. | 보정 데이터 민감도의 일반 명제. | 고밀도, MoE 아님. 초록만 읽음. | 이미 알려짐(일반 명제) |
| Ji 외, "Beware of Calibration Data for Pruning Large Language Models", ICLR 2025. https://arxiv.org/abs/2410.17711 [abs] | 보정 데이터는 높은 희소도에서 특히 중요하고, 사전학습과 비슷한 데이터가 낫다. 자기 생성 보정 제안. | 일반 명제. | 고밀도. 초록만 읽음. | 이미 알려짐(일반 명제) |
| Bandari 외, "Is C4 Dataset Optimal for Pruning? An Investigation of Calibration Data for LLM Pruning", EMNLP 2024. https://arxiv.org/abs/2410.07461 [abs] | C4가 최선이 아니고, 산술 데이터 보정이 사전학습 데이터와 비슷하거나 낫다. 하류 과제 데이터로 보정해도 그 과제가 꼭 좋아지지는 않는다. | 보정 분야 선택의 중요성. | 고밀도. **"분야 맞춤 보정이 그 분야를 꼭 지키지는 않는다"는 반대 방향 결과**가 있다. 초록만 읽음. | 부분적으로 겹침 |
| Xu 외, "Rethinking Calibration for High-Sparsity LLM Pruning: From Single Sources to Capability Coverage", 2026-06(v4 2026-10), 프리프린트. https://arxiv.org/abs/2606.03328 [본문 일부] | LLaMA-3.1-8B·Qwen2.5-7B(고밀도), Wanda·SparseGPT, 15개 보정원. 60% SparseGPT에서 코드 유지가 C4 0.41, Wikipedia 7.08, 코드 위주 59.77, 4분야 균등 혼합(Balanced) 52.34. "No single one of the 15 calibration sources tested preserves every capability"(도구 요약). "Capability coverage is a first-order design variable for high-sparsity pruning." 한계 절: MoE는 시험하지 않음. | "한 분야 보정은 모든 능력을 지키지 못하고, 분야를 고르게 섞으면 회복된다"는 우리 A의 구조가 고밀도에서 그대로 있다. | 고밀도·비구조 가지치기. 전문가 단위 아님. 한국어 없음. | 이미 알려짐(고밀도에서) |
| Kurz, Chen, Flek, Zhao, "On the Limitations of Language Targeted Pruning: Investigating the Calibration Language Impact in Multilingual LLM Pruning", TACL(채택 표기). https://arxiv.org/abs/2408.14398 [abs] | 대상 언어 보정은 퍼플렉시티를 지키지만 "it does not consistently improve downstream task performance." | 보정 언어 효과. | 고밀도. **대상 언어 보정이 하류 성능을 꼭 지키지 않는다는 반대 결과.** 초록만 읽음. | 부분적으로 겹침(반대 증거) |
| Liu 외, "How to Score Experts for One-Shot MoE Expert Pruning", EMNLP 2026 Findings. https://arxiv.org/abs/2606.15716 [abs] | 과제 무관 가지치기에는 게이트 없는 활성 노름 기준(MAN, MSAN)이, 과제 특화에는 빈도·게이트 정보가 낫다. 4개 MoE, 16개 벤치마크. | 기준 선택과 분야 범위가 상호작용한다는 것. | 보정 분야 효과를 직접 다루는지는 초록에서 확인 못함. | 간접 |
| Liu 외, "AIMER: Calibration-Free Task-Agnostic MoE Expert Pruning", EMNLP 2026 Findings. https://arxiv.org/abs/2603.18492 [abs] | 기존 과제 무관 방법은 "calibration-dependent"라 결정이 보정에 따라 바뀐다. 가중치만 보는 보정 없는 기준 제안. C4 보정 기준선보다 낫다. | 보정 의존성이라는 문제 인식. | 초록만 읽음. | 간접 |
| MoE 라우팅의 언어·분야 특화(주장 A의 배경): Bandarkar 외, "Multilingual Routing in Mixture-of-Experts", ICLR 2026, https://arxiv.org/abs/2510.04694 [abs] / Chen 외, "Understanding Multilingualism in Mixture-of-Experts LLMs", 2026-01, 프리프린트, https://arxiv.org/abs/2601.14050 [abs] / Muennighoff 외, "OLMoE", 2024, https://arxiv.org/abs/2409.02060 [본문 일부, 5.3절] / Jiang 외, "Mixtral of Experts", 2024, https://arxiv.org/abs/2401.04088 [본문 일부, 5절] | Bandarkar: "MoE models route tokens in language-specific ways in the early and late decoder layers", 중간층은 언어 간 정렬. Chen: 고자원 언어는 공유 전문가, 저자원 언어는 언어 전용 전문가에 기댐. OLMoE 5.3절: arXiv 분야에 "nearly 100% specialized"된 전문가가 있다. Mixtral 5절: "we do not observe obvious patterns in the assignment of experts based on the topic." | 세밀한(fine-grained) MoE에서 언어·분야 특화가 있다는 배경. | 가지치기 결과와 연결하지 않음(Bandarkar, Chen). Mixtral은 반대 증거(주제 특화 없음). | 배경 지식 |
| 전문가 가지치기의 언어 특화 활용: Koishekenov 외, "Memory-efficient NLLB-200: Language-specific Expert Pruning", 2022(v3 2023), https://arxiv.org/abs/2212.09811 [abs] / Martin, Bandarkar, Peng, "Extracting Small Translation Specialists from LLMs by Aggressively Pruning Experts", EMNLP 2026, https://arxiv.org/abs/2605.28042 [abs] | NLLB-200에서 언어별 전문가를 남기면 80%까지 지워도 번역 품질 유지. 번역 전문 모델 추출에서 절반 제거 시 손실 미미. | 언어별 전문가 집합을 골라 남길 수 있다는 것. | 번역 과제 한정. 범용 능력 손실은 다루지 않음. | 배경 지식 |

**주장 A 종합 판단: 부분적으로 새로움.** 명제 자체("보정 분야가 남는 능력을 정하고, 섞으면 회복된다")는 MoE(REAP, MoEXBench, 리투아니아어 논문, Ali 외)와 고밀도(2606.03328, Williams & Aletras)에서 이미 보고됐다. 우리 실험에서 선행 연구를 찾지 못한 부분은 아래뿐이다.

- 한국어(KMMLU)를 대상으로 한 전문가 가지치기의 보정 언어 효과. 찾은 다국어 연구는 리투아니아어(저자원), gpt-oss-20b의 7개 언어(한국어 없음)였다. 한국어 KMMLU로 압축 모델을 잰 것은 토큰(어휘) 가지치기 논문 하나만 검색에 걸렸고 열지 않았다.
- 같은 모델·같은 기준(REAP)·같은 평가 안에서 **두 방향의 붕괴**를 함께 보인 것: 코드 위주 보정 → 한국어 소실(KMMLU 0), 영어·한국어 일반 글 보정 → 코드 소실(HumanEval 0.00~0.04). 각 방향은 따로 알려져 있다(코드 쪽: REAP·MoEXBench, 언어 쪽: 리투아니아어 논문).
- 4분야(코드·영어·한국어·수학) 전문가 순위의 Spearman 행렬과, 2분야 선택 목록이 버린 코드 라우팅 가중치(28.9~47.3%)를 한 모델에서 함께 보고한 것. 형태가 같은 분석(2609.04453의 분야 간 상관, 2611.07654의 "지운 전문가가 맡던 몫")은 있다.
- N-gram 테이블(PLE)이 붙은 Qwen4-35B-A3B라는 모델 자체. 이 모델에 대한 선행 연구는 찾지 못했다(검색 범위 안에서).

### 주장 B: 위키·웹 KL/퍼플렉시티 선별이 분야 특이적 붕괴를 못 잡았다

| 가장 가까운 선행 연구 | 그 연구가 실제로 보인 것 | 겹치는 부분 | 겹치지 않는 부분 | 판단 |
|---|---|---|---|---|
| Xu 외, arXiv 2606.03328 (위 A 참고), 프리프린트 [본문 일부] | 초록: 가지치기는 보통 "judged by WikiText perplexity or by mean accuracy on general-domain commonsense benchmarks", "This single-axis view hides capability-specific effects". 그림 1: "reveals a 51.9-point Code gap that a 2.85-point commonsense average conceals". | WikiText 지표가 코드 붕괴를 숨긴다는 것. | 고밀도. KL이 아니라 PPL·상식 정확도. | 이미 알려짐 |
| Jha, arXiv 2607.16721, 프리프린트 [본문 일부] | 퍼플렉시티가 "can rate a broken model above an intact one." 예: 무작위 가지치기 Qwen3.6-35B-A3B가 코드 퍼플렉시티 4.82(원본 5.38)인데 HumanEval+ pass@1을 57.9점 잃음. | MoE 전문가 가지치기에서 퍼플렉시티가 순위를 뒤집는 사례. 같은 계열 모델. | 우리처럼 "위키·웹 글로 잰 KL"이 "코드"를 놓친 구조(분야 불일치)가 아니라, 같은 분야(코드) 퍼플렉시티가 틀린 사례다. | 이미 알려짐 |
| Nikolić, Zadeh, Torres Sanchez, Moshovos, "Displacement Is Not Direction: Evaluating Fidelity Metrics for Quantized LLM Deployment", 2026-06, arXiv 프리프린트(도구가 관련 DOI가 EMNLP 2026 Industry를 가리킨다고 답함. 미확인). https://arxiv.org/abs/2606.19558 [본문 일부] | Qwen3.6-35B-A3B의 공개 GGUF 28개(2.17~6.14bpw, llama.cpp)와 Devstral 41개. WikiText KLD와 벤치마크의 상관은 전체에서 강하지만(ρ −0.72, −0.86) 원본 근처에서는 "collapses to non-significance"(Qwen ρ +0.00). LiveCodeBench에서 KLD가 낮은 쪽이 맞을 확률 42.3~49.4%(동전 던지기 수준). | GGUF·llama.cpp·WikiText KLD·코드 벤치마크로, KLD가 코드 실패를 잘 못 맞춘다는 것. 우리와 측정 도구가 거의 같다. | 양자화만 다룸(가지치기 없음). 우리는 원본 근처가 아니라 "KL은 원본과 거의 같은데 코드가 0"인 큰 붕괴 사례라, 그들의 "전체 범위에서는 상관이 강하다"와 다른 영역이다. 다국어 벤치마크 없음. | 이미 알려짐(양자화에서) |
| Kapusuzoglu 외, arXiv 2609.04453, 프리프린트 [본문 대부분] | gpt-oss-20B에서 "the pruning configuration with the lowest perplexity performed worst on math reasoning"(도구 요약). Mixtral에서는 이 현상이 없었다. | MoE 가지치기 구성 선택에서 퍼플렉시티 최저가 과제 최악. | 수학, KL 아님. | 이미 알려짐 |
| Ali 외, arXiv 2610.41366, 프리프린트 [본문 대부분] | 퍼플렉시티는 "It is not a safe test of whether an operator beats the constant at all." 재정규화 재라우팅이 퍼플렉시티는 낮추면서 정확도 손상은 45% 늘린 사례. | MoE 가지치기에서 퍼플렉시티가 위험한 대리 지표. | 대체 연산 비교 맥락. 분야 불일치 아님. | 이미 알려짐 |
| Jaiswal, Gan, Du, Zhang, Wang, Yang, "Compressing LLMs: The Truth is Rarely Pure and Never Simple", ICLR 2024. https://arxiv.org/abs/2310.01382 [abs] | 퍼플렉시티 변화가 거의 없어도 25~30% 희소도에서 지식 과제 성능이 크게 떨어짐. | 퍼플렉시티 대리 지표 실패의 대표 인용. | 고밀도. 초록만 읽음. | 이미 알려짐 |
| Khanal & Capone, "Evaluating the Impact of Compression Techniques on Task-Specific Performance of Large Language Models", 2024-09, 프리프린트. https://arxiv.org/abs/2409.11233 [abs] | SparseGPT·Wanda가 50%에서 퍼플렉시티는 안정적인데 하류 과제는 크게 떨어짐. JS 발산 제안. 과제 특화 보정이 하류 성능을 높임. | 같은 명제. | 고밀도, LLaMA-2-7B. | 이미 알려짐 |
| Marchisio 외, "How Does Quantization Affect Multilingual LLMs?", Findings of EMNLP 2024. https://arxiv.org/abs/2407.03211 [abs] | 자동 지표가 손상을 과소평가: 일본어 자동 과제 평균 1.7% 하락이 사람 평가에서 16.0% 하락. 비라틴 문자 언어가 가장 크게 손상. | 대리 지표가 언어별 손상을 놓친다는 것. | 양자화, 고밀도. | 배경 |
| **반대 증거**: Dutta, Krishnan, Kwatra, Ramjee, "Accuracy is Not All You Need", NeurIPS 2024. https://arxiv.org/abs/2407.09141 [abs] / Rasymas & Kvedaras, "Prune, Don't Merge", 2026-11, 프리프린트, https://arxiv.org/abs/2611.12240 [abs] | Dutta: KL 발산과 정답 뒤집힘(flips)이 "well correlated"이고 압축 평가 지표로 제안. Prune Don't Merge: "Cross-perplexity, logit divergence, and repetition-loop rate tracked production quality"(도구 요약). | KL을 압축 평가에 쓰는 근거. | 우리 결론과 반대 방향의 일반 주장. 다만 그들은 KL을 평가 과제의 분포에서 재거나 전체 범위의 상관을 본 것이고, 우리는 평가 분야와 다른 글(위키·웹)에서 쟀다는 차이가 있다 [추정]. | 반대 증거, 반드시 다뤄야 함 |

**주장 B 종합 판단: 이미 알려짐(사례 추가 수준).** "KL을 잰 글에 없는 분야(코드)의 손상은 KL이 보지 못한다"는 우리 해석은 상식적이고, 2606.03328·2606.19558·2607.16721이 가까운 내용을 보였다. 우리 고유 기여로 쓸 수 있는 것은 "가지치기 구성 선별에 위키·웹 KL을 썼을 때 KLD가 가지치기 없는 2비트와 거의 같은(0.113 vs 0.111) 구성이 HumanEval 0.96 → 0.04로 무너진 구체 사례" 정도다. 분야 맞춤 KL(코드 글로 잰 KL)이었다면 잡혔는지는 재지 않았으므로 주장할 수 없다.

### 주장 C: 같은 크기(약 25.5GB)에서 가지치기+2비트가 더 낮은 비트의 양자화만 한 것을 넘지 못했다

| 가장 가까운 선행 연구 | 그 연구가 실제로 보인 것 | 겹치는 부분 | 겹치지 않는 부분 | 판단 |
|---|---|---|---|---|
| Jha, arXiv 2607.16721, 프리프린트 [본문 일부] | Qwen3.6-35B-A3B, imatrix GGUF, llama.cpp. 같은 메모리에서 가지치기는 양자화가 "below 3 bits per weight"로 내려가야 할 때만 이김. 가지치기 50% Q5(13.3GB) HumanEval+ 0.915 vs 원본 IQ2_M(13.0GB) 0.896, 차이 +6.7점 유의(p=0.003). 원본 Q3_K_M(17.1GB) MBPP+ 0.775 vs 가지치기 Q8(19.75GB) 0.728, 차이 유의(p=0.0009). 나머지 쌍은 잡음 안. | 같은 계열 모델·같은 형식(GGUF)·같은 엔진(llama.cpp)에서 같은 크기 비교. 결론 방향("양자화 3비트 이상이면 가지치기가 못 이긴다")이 우리와 맞는다. | 코드 벤치마크만. 우리는 4개 벤치마크(한국어 포함) 평균의 유지율이고, 가지치기 쪽도 2비트 바탕이다. N-gram 테이블이 크기의 약 3분의 1인 모델이라 "같은 크기"의 구성이 다르다. | 이미 알려짐 |
| Ali 외, arXiv 2610.41366, 프리프린트 [본문 대부분] | DeepSeek-V2-Lite: "uniform 3-bit expert quantization remains stronger at the budget we tested"(일반 과제). 반면 25% 가지치기+4비트가 같은 저장 크기에서 GSM8K는 4.25점 앞섬. 체크리스트 5번: "A quantization baseline at matched storage." | 같은 저장 크기에서 양자화가 일반 과제에서 낫다는 것. 같은 크기 양자화 기준선을 요구하는 체크리스트. | 과제에 따라 역전(GSM8K). 모델이 작음. | 이미 알려짐 |
| Benazir 외(MoEXBench), arXiv 2608.21693, 프리프린트 [본문 일부] | 10개 MoE, GGUF·llama.cpp. 가지치기가 "the dominant degradation source". Qwen3-30B-A3B 양자화만 18.63GB(성능 점수 99.91) vs 가지치기+양자화 13.42GB(96.35). 같은 크기 비교는 하지 않음. 순서: "limited order sensitivity (but is not order invariant)"(실험 없음). | 가지치기가 양자화보다 손상이 크다는 방향, 조합 평가. | 같은 크기 비교가 아님. | 부분적으로 겹침 |
| Kuzmin, Nagel, van Baalen, Behboodi, Blankevoort, "Pruning vs Quantization: Which is Better?", 2023(v2 2024), abs에 학회 표기 없음. https://arxiv.org/abs/2307.02973 [abs] | "in most cases quantization outperforms pruning." 매우 높은 압축률에서만 가지치기가 나을 수 있음. | 일반 명제. | 고밀도·비 LLM 포함, 비구조 가지치기. | 이미 알려짐(일반 명제) |
| Jaiswal 외, ICLR 2024 (위 B 참고) [abs] | 양자화가 가지치기보다 잘 버팀. | 일반 명제. | 고밀도. | 이미 알려짐 |
| Huang 외, "Mixture Compressor for Mixture-of-Experts LLMs Gains More"(MC-MoE), ICLR 2025. https://arxiv.org/abs/2410.06270 [abs] | 전문가별 혼합 정밀도 양자화 + 동적 가지치기. 2.54비트에서 76.6% 압축, 평균 정확도 손실 3.8%. | MoE에서 양자화와 가지치기 조합. | 정적 전문가 가지치기와 같은 크기 비교는 초록에서 확인 못함. | 간접 |

**주장 C 종합 판단: 이미 알려짐.** 같은 계열 모델에서 거의 같은 결론(2607.16721)이 있다. 또 우리 수치(0.9886 vs 0.9937)는 차이가 작고, 두 구성의 차이에 대한 쌍체 검정 결과가 이 파일 작성 시점에 확인되지 않았다(유지율 95% 구간은 0.9688~1.0083으로 서로 겹칠 것으로 보인다 [추정]). 따라서 "양자화가 낫다"가 아니라 "가지치기를 더해도 나아지지 않았다"까지만 쓸 수 있다.

### 주장 D: 동시 요청 4에서 temperature 0·시드 고정에도 응답이 달라진다

| 가장 가까운 선행 연구 | 그 연구가 실제로 보인 것 | 겹치는 부분 | 겹치지 않는 부분 | 판단 |
|---|---|---|---|---|
| He(Horace He) 외 Thinking Machines Lab, "Defeating Nondeterminism in LLM Inference", 블로그, 2025-09-10(동료 심사 아님). https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/ [본문] | temperature 0 비결정성의 주원인은 배치 불변성이 없는 커널이다. "the load (and thus batch-size) nondeterministically varies!" Qwen3-235B-A22B에 같은 프롬프트 1,000회 → 80종 완성문, 103번째 토큰에서 갈라짐. 배치 불변 커널을 켜면 1,000개 모두 같음. | 동시 처리(배치 크기 변화)가 temperature 0 출력을 바꾼다는 핵심 메커니즘. | llama.cpp가 아니라 vLLM 계열. 벤치마크 점수 영향은 다루지 않음. | 이미 알려짐 |
| Yuan 외, "Understanding and Mitigating Numerical Sources of Nondeterminism in LLM Inference", 2025-06(v2 2025-10), abs에 학회 표기 없음. https://arxiv.org/abs/2506.09501 [abs] | BF16 탐욕 디코딩에서 평가 배치 크기·GPU 수·GPU 종류에 따라 DeepSeek-R1-Distill-Qwen-7B 정확도 최대 9%, 응답 길이 9,000토큰 차이. 부동소수점 비결합성 때문. | 배치 크기에 따른 temperature 0 평가 점수 변동. | llama.cpp 서버 슬롯이 아님. | 이미 알려짐 |
| Atil 외, "Non-Determinism of \"Deterministic\" LLM Settings", 2024-08(v5 2025-04), 프리프린트. https://arxiv.org/abs/2408.04667 [abs] | 결정적 설정에서도 5개 LLM, 8과제, 10회 실행에서 정확도가 최대 15% 흔들림. 원인으로 공유 입력 버퍼 배치를 추정. | 결정적 설정의 실행 간 변동. | API 모델 중심. | 이미 알려짐 |
| llama.cpp 관리자(ggerganov) 답변, GitHub Discussion #4130 "Parallelization / Batching Explanation", 2024-01-08. https://github.com/ggml-org/llama.cpp/discussions/4130 [본문] | "The determinism of the results is now also a function of where the tokens of a sequence are placed in the KV cache." | llama.cpp 병렬 디코딩에서 결정성이 깨진다는 것을 엔진 측이 인정. | 공식 문서가 아닌 토론 답변. | 이미 알려짐 |
| llama.cpp 서버 README(`tools/server/README.md`, master), `cache_prompt` 항목. https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md [본문 대부분] | "enabling this option can cause nondeterministic results." 같은 항목에 배치 크기가 다르면 로짓이 비트 단위로 같다는 보장이 없다는 서술(도구가 인용 길이 제한으로 요약만 돌려줌). `-np`에 대한 비결정성 문장은 찾지 못함. | 엔진 문서 수준의 근거. | 슬롯 수(-np) 자체에 대한 문장은 아님. | 이미 알려짐 |
| Kübler 외, "When LLMs get significantly worse", ICLR 2026. https://arxiv.org/abs/2602.10144 [abs] | 초록에 "Even at temperature zero, numerical errors can change generations"(도구 요약)라는 전제를 두고, 작은 정확도 하락이 실제 열화인지 잡음인지 가리는 검정을 제안. | 비결정성을 압축 평가의 잡음원으로 다룬다는 점. | 슬롯 수 효과는 측정 안 함. | 이미 알려짐 |
| Messina & Scotta, "Introducing Background Temperature to Characterise Hidden Randomness in LLMs", arXiv 2604.22411, Journal-ref에 TMLR 2026-02 표기(arXiv 제출일 2026-04보다 앞서 이상함). https://arxiv.org/abs/2604.22411 [abs] | temperature 0의 잔여 무작위성을 "background temperature"로 정량화하는 방법. | 같은 현상. | 측정 대상이 API 제공자. | 이미 알려짐 |

**주장 D 종합 판단: 이미 알려짐.** 쓸 수 있는 것은 "llama.cpp 서버 `-np 4`, GGUF, 통합 메모리 장비에서 문항 단위로 몇 건이 달라졌고, 그것이 벤치마크별 McNemar 검정에서 유의하지 않았다"는 측정 기록뿐이다. 참고로 2607.16721은 "Greedy decoding, so repeated runs of one checkpoint are identical"라고 적었다(동시 처리 조건은 확인 못함). 우리 결과와 대비되므로 실험 조건 차이(슬롯 수)로 설명할 수 있다 [추정].

### 주장 E (방법): 비열등성 판정, 문항 단위 쌍체·층화 부트스트랩, 사전 판정 순서, 다중성 보정

| 가장 가까운 선행 연구 | 그 연구가 실제로 보인 것 | 겹치는 부분 | 겹치지 않는 부분 | 판단 |
|---|---|---|---|---|
| Ali 외, arXiv 2610.41366, 프리프린트 [본문 대부분] | "Paired, task-stratified item bootstrap with B = 10,000 resamples, reporting 95% percentile intervals"(도구 요약), Holm 보정 "within each table of contrasts and over all 111 specified comparisons together". "we call an effect established only if it has the same sign on every draw." | 문항 단위 쌍체·과제 층화 부트스트랩, 10,000회, 백분위수 구간, Holm. **우리 신뢰구간 방법과 사실상 같다.** | 비열등 마진 없음(유의성 검정과 기술 통계). 사전 등록 언급은 확인 못함. | 이미 알려짐(구간·보정 방법) |
| Singh, "Certifying Compressed Language Models: An Audit and a Statistical Toolkit", 2026-08, 프리프린트. https://arxiv.org/abs/2608.15046 [본문 일부] | 압축 모델의 "동등" 주장 16건을 사전 등록 감사: "No audited source declares a prospective numerical equivalence margin." 선언된 마진의 쌍체 등가성 검정(TOST, α=.05, 검정력 80%), 불일치율로 표본 수 계산, "we will not interpret failure to reject a difference as equivalence." 순 차이의 약 5배인 문항 뒤집힘(churn). GPTQ vs AWQ에서 보정 표본만 바꿔도 8칸 중 5칸에서 순서가 뒤집힘. | 압축 모델 평가에 사전 마진 + 쌍체 검정을 쓰자는 주장 자체. "차이 없음 ≠ 동등"이라는 원칙. | 절대 마진(±1~3pp). 비율(유지율) 마진 없음. 다중성 보정·층화 추론은 보이는 범위에서 확인 못함. MoE·가지치기·GGUF 없음. | 이미 알려짐(틀) |
| Kübler, Budhathoki, Kleindessner, Zhou, Yin, Khetan, Karypis, "When LLMs get significantly worse: A statistical approach to detect model degradations", ICLR 2026. https://arxiv.org/abs/2602.10144 [abs] | 문항 단위 McNemar 기반 열화 검정(위양성률 통제), 여러 벤치마크를 하나의 결정으로 묶는 3가지 방법, lm-evaluation-harness 위에 구현. 0.3% 하락도 실제 열화로 판정 가능. | 압축(양자화) 평가에 문항 단위 쌍체 검정, 벤치마크 통합 결정. 우리 "두 실행의 대조"(McNemar)와 같은 도구. | 비열등이 아니라 열화 검출(우월성 방향). | 이미 알려짐 |
| Rasymas & Kvedaras, arXiv 2611.07654 [본문 일부] / Jha, arXiv 2607.16721 [본문 일부] | 2611.07654: 쌍체 부트스트랩 95% 구간, McNemar, Benjamini–Hochberg. 2607.16721: 쌍체 부트스트랩 95% 구간, 정확 McNemar, 다중성 보정은 확인 못함. | MoE 가지치기 논문에서 같은 도구를 이미 씀. | 비열등 마진 없음. | 이미 알려짐 |
| Kulkarni 외, "NeuroBlu Medication Insights Model", 2026-12, 프리프린트. https://arxiv.org/abs/2612.01198 [abs] | FP8·NVFP4 양자화본을 BF16과 "a prespecified margin"(F1 3점)으로 비열등 검정. | 압축 LLM에 사전 지정 비열등 마진. | 절대 마진, 임상 추출 과제, 고밀도. | 이미 알려짐(사전 마진 비열등) |
| Patodiya, "Choosing Quantized Code LLMs by File Size and Energy per Solved Task", 2026-11, 워크숍 투고 표기. https://arxiv.org/abs/2611.17605 [abs] | 90% 구간이 "limits any 3B-q4_K_M deficit to 2.4 points"(비열등 형태). 검색 결과 발췌에는 마진을 "chosen after seeing the data"라고 적었다고 나오지만 본문은 열지 않음. | GGUF 양자화본 선택에 비열등형 구간. | 사후 마진(미확인), 다중성 보정 없음(미확인). | 부분적으로 겹침 |
| Miller, "Adding Error Bars to Evals", 2024-11, 프리프린트. https://arxiv.org/abs/2411.00640 [abs] / Dror, Baumer, Shlomov, Reichart, "The Hitchhiker's Guide to Testing Statistical Significance in NLP", ACL 2018. https://aclanthology.org/P18-1128/ [abs] / Madaan 외, "Quantifying Variance in Evaluation Benchmarks", 2024-06, 프리프린트. https://arxiv.org/abs/2406.10229 [abs] / Kotawala, "Resolution Diagnostics for Paired LLM Evaluation", ICML 2026 워크숍. https://arxiv.org/abs/2605.30315 [abs] / Chandrahas, "evalci", 2026-07, 프리프린트. https://arxiv.org/abs/2607.04429 [abs] | LLM 평가를 실험으로 보고 오차 막대·쌍체 비교를 권고(Miller), NLP 유의성 검정 지침(Dror), 벤치마크 분산(Madaan), 쌍체 평가의 검정력 부족(Kotawala), 쌍체 순열 검정·다중 비교 보정 도구(evalci). | 일반 통계 평가 방법론. | 비열등·압축 전용 아님. | 배경 |

**주장 E 종합 판단: 부분적으로 새로움(좁음).** 쌍체·층화 부트스트랩, McNemar, Holm/BH, 사전 마진 비열등은 모두 이미 압축 LLM 평가에 쓰였다. 우리가 검색 범위에서 찾지 못한 것은 아래 조합이다.

- 마진을 절대 점수가 아니라 **기준선 대비 비율(4개 벤치마크 평균 유지율 ≥ 0.90)**로 두고, 비율의 쌍체·층화 부트스트랩 구간으로 판정한 것.
- 압축 구성들을 계열(양자화 / 가지치기 / 조합)로 나눠 α를 나누고, 계열 안에서 **미리 적은 순서로 판정(고정 순서 검정)**한 것.
- 기준선 자체를 두 실행의 문항별 평균(0, 0.5, 1)으로 두어 실행 간 흔들림을 구간에 넣은 것.

이 조합은 임상시험 비열등 설계(FDA·ICH·CONSORT, `research/eval_criteria_sources.md`)의 표준 절차를 옮긴 것이므로, "새 통계 방법"이 아니라 "압축 구성 선택에 적용한 평가 절차"로 써야 한다.

---

## 2. 주장별로 쓸 수 있는 문장과 쓰면 안 되는 문장

모든 "쓸 수 있는 문장"에는 "우리가 찾은 범위에서"라는 단서를 붙인다. 리뷰어가 2611.07654, 2608.21693, 2607.16721, 2610.41366, 2609.04453을 모를 가능성은 낮다.

### 주장 A

쓸 수 있는 문장
- "선행 연구는 일반 글 보정이 코드 생성을 무너뜨리고(Lasby 외; Benazir 외), 영어 보정이 다른 언어를 무너뜨린다(Rasymas & Kvedaras)는 것을 각각 보였다. 우리는 같은 모델과 같은 선택 기준에서 두 방향의 붕괴가 함께 일어남을 보인다: 코드 위주 보정은 한국어를, 영어·한국어 일반 글 보정은 코드 생성을 지웠다."
- "우리가 아는 범위에서, 한국어 벤치마크(KMMLU)로 MoE 전문가 가지치기의 보정 분야 효과를 잰 첫 보고다." (단, 2026-12 검색 기준이라고 적는다)
- "코드와 일반 글의 전문가 중요도 순위는 거의 무상관이었다(Spearman 0.037). 이는 Kapusuzoglu 외가 OLMoE에서 보고한 분야 간 라우팅 질량 상관 ≈0과 같은 방향이다."
- "2분야 목록이 버린 전문가는 코드 라우팅 가중치의 28.9~47.3%를 맡고 있었다. Rasymas & Kvedaras가 리투아니아어에서 보인 '지운 전문가가 맡던 몫' 분석을 코드 분야로 옮긴 것이다."
- "5분야 통계를 합친 선택이 코드 붕괴를 없앴다. 이는 혼합 보정이 손실을 막는다는 선행 결과(REAP 그림 A9, Rasymas & Kvedaras 표 4, Xu 외 Balanced)와 일치한다."

쓰면 안 되는 문장
- "보정 데이터의 분야가 가지치기 결과를 정한다는 것을 처음 보였다." (REAP 5.1절, MoEXBench 표 6, Ali 외, 2606.03328이 있다)
- "혼합 보정으로 회복할 수 있음을 처음 보였다." (REAP A9, 리투아니아어 논문 MIX, 2606.03328 Balanced, 2609.04453 MESA)
- "MoE 전문가는 분야별로 특화돼 있음을 발견했다." (OLMoE 5.3절, EASY-EP, Bandarkar 외 등)
- "보정 분야가 일반적으로 남는 능력을 결정한다"처럼 모델 하나에서 일반화하는 문장. (모델 1개, 반대 증거: 2610.15578의 영어 보정 다국어 전이, 2410.07461과 2408.14398의 "분야 맞춤 보정이 꼭 그 분야를 지키지 않는다")
- "5분야 보정이 유지율 0.9886을 회복시켰다"를 보정 효과만으로 쓰는 것. 이 구성은 K=224(12.5% 제거)이고, 무너진 2분야 구성 중에는 K=128~192도 섞여 있다. 같은 K에서 보정만 바꾼 대조를 앞에 두어야 한다(`results/observations.md`의 2분야 K224 vs 5분야 K224가 그 대조다. 다만 200문항 작은 시험 수치다).
- 영어–한국어 0.452를 리투아니아어 논문의 0.72~0.85와 직접 비교해 "한국어가 더 분리돼 있다"고 쓰는 것. 보정 글의 출처·분야가 같지 않다.

### 주장 B

쓸 수 있는 문장
- "위키·웹 글로 잰 KL 발산은 가지치기 없는 2비트와 거의 같았지만(0.113 vs 0.111) HumanEval은 0.96에서 0.04로 떨어졌다. KL을 잰 글에 없는 분야의 손상은 KL이 보지 못한다는 사례다. 이는 WikiText 지표가 코드 손상을 숨긴다는 Xu 외(고밀도)와, WikiText KLD가 코드 실패를 잘 예측하지 못한다는 Nikolić 외(양자화)의 관찰을 MoE 전문가 가지치기로 넓힌다."

쓰면 안 되는 문장
- "KL 발산은 압축 모델 평가에 쓸모없다." (Dutta 외 NeurIPS 2024, Nikolić 외의 "전체 범위에서는 강한 상관", Prune Don't Merge의 "logit divergence tracked production quality"와 충돌)
- "분야 맞춤 KL이면 붕괴를 잡았을 것이다." (재지 않았다)
- "퍼플렉시티가 압축 성능을 대변하지 못한다는 것을 보였다"를 새 발견처럼 쓰는 것. (Jaiswal 외 ICLR 2024 등)

### 주장 C

쓸 수 있는 문장
- "약 25.5GB에서 전문가 가지치기(224/256)+2비트 구성의 유지율은 0.9886으로, 가지치기 없는 양자화 구성(0.9937)을 넘지 못했다. 이는 같은 메모리에서 가지치기가 양자화가 3비트 아래로 내려가야 할 때만 이긴다는 Jha의 Qwen3.6-35B-A3B 결과, 같은 저장 크기에서 균일 3비트가 더 강하다는 Ali 외의 결과와 같은 방향이다."
- "본체의 약 3분의 1이 N-gram 테이블인 모델에서도 이 관계가 유지됐다." (테이블 처리 방식을 함께 적는다)

쓰면 안 되는 문장
- "양자화가 가지치기보다 낫다." (두 값의 차이에 대한 쌍체 검정이 없거나 유의하지 않으면 우열을 말할 수 없다. 2608.15046의 "차이 없음 ≠ 동등" 원칙도 같다)
- "MoE에서 가지치기와 양자화를 같은 크기에서 처음 비교했다." (2607.16721, 2610.41366)
- "가지치기는 쓸모없다." (2607.16721에서는 2비트 아래 예산에서 가지치기가 유의하게 이겼다)

### 주장 D

쓸 수 있는 문장
- "llama.cpp 서버에서 슬롯 4개로 동시 처리하면 temperature 0·시드 고정에서도 실행마다 응답 원문이 달라졌다. 이는 배치 구성에 따른 수치 차이로 temperature 0 출력이 바뀐다는 알려진 현상(Thinking Machines 2025; Yuan 외 2025; llama.cpp 관리자 답변)이 이 엔진·설정에서도 나타난 것이다. 우리는 이 흔들림을 기준선 2회 평균과 문항 단위 신뢰구간에 넣어 처리했다."

쓰면 안 되는 문장
- "temperature 0이 비결정적임을 발견했다." / "원인은 X다"처럼 원인을 단정하는 문장. (우리는 원인을 분리하는 실험을 하지 않았다. 동시 1에서는 4비트 10문항이 완전히 재현됐다는 관찰만 있다)

### 주장 E

쓸 수 있는 문장
- "압축 구성의 합격을 기준선 대비 유지율 0.90이라는 비율 마진의 비열등 판정으로 정하고, 문항 단위 쌍체·층화 부트스트랩 구간, 계열별 α 분할과 사전에 적은 판정 순서로 다중성을 통제했다. 개별 요소는 임상시험 비열등 설계와 기존 LLM 평가 연구(Ali 외; Singh; Kübler 외)에 있으며, 우리는 이를 압축 구성 선택 절차로 묶어 적용했다."
- "Singh(2026)의 감사에서 압축 모델의 동등 주장 16건 중 사전 수치 마진을 선언한 것은 없었다. 우리는 판정 기준과 순서를 측정 전에 적었다." (사실 확인: `EVAL_CRITERIA.md`의 변경 기록과 커밋 시각으로 입증할 수 있어야 한다)

쓰면 안 되는 문장
- "LLM 압축 평가에 처음으로 통계적 검정을 도입했다." / "처음으로 비열등성 판정을 썼다." (2612.01198, 2611.17605, 2608.15046)
- "새 통계 방법을 제안한다." (표준 절차의 적용이다)

---

## 3. 반드시 인용해야 할 논문

필수(리뷰어가 빠졌다고 지적할 가능성이 높은 것)
1. Lasby 외, REAP, arXiv 2510.13999 (방법의 출처이자 보정 분야 효과의 첫 보고) — 프리프린트
2. Rasymas & Kvedaras, arXiv 2611.07654 (보정 언어, 혼합 회복, 라우팅 몫 분석, Qwen3.6-35B-A3B 포함) — 프리프린트
3. Benazir 외, MoEXBench, arXiv 2608.21693 (Qwen3.6-35B-A3B C4 보정 HumanEval 붕괴, 가지치기+GGUF 조합) — 프리프린트
4. Jha, arXiv 2607.16721 (우리가 잰 공개 가지치기본의 방법, 같은 메모리 비교, 퍼플렉시티 오판) — 프리프린트
5. Ali 외, arXiv 2610.41366 (보정 분야가 마스크를 움직임, 층화 쌍체 부트스트랩 + Holm, 같은 크기 양자화 기준선 체크리스트) — 프리프린트
6. Kapusuzoglu 외, arXiv 2609.04453 (분야 간 라우팅 상관 ≈0, 퍼플렉시티 최저 구성이 수학 최악, 분야 인지 할당) — 프리프린트
7. Xu 외, arXiv 2606.03328 (고밀도에서 한 분야 보정의 한계, WikiText·상식 평균이 코드 격차를 숨김, 균등 혼합) — 프리프린트
8. Nikolić 외, arXiv 2606.19558 (Qwen3.6-35B-A3B GGUF에서 WikiText KLD의 한계) — 프리프린트(EMNLP 2026 Industry로 보이나 미확인)
9. Salim 외, arXiv 2610.15578 (반대 증거: 영어 보정의 다국어 전이) — 프리프린트
10. Williams & Aletras, ACL 2024 (보정 데이터 민감도의 대표 인용)
11. Jaiswal 외, ICLR 2024 (퍼플렉시티 대리 지표 실패)
12. Dutta 외, NeurIPS 2024 (반대 증거: KL·flips를 지표로 제안)
13. Thinking Machines 블로그 2025, Yuan 외 arXiv 2506.09501 (temperature 0 비결정성)
14. Kübler 외, ICLR 2026; Singh, arXiv 2608.15046 (압축 평가의 통계 검정·등가성)

권장
- Ji 외 ICLR 2025; Bandari 외 EMNLP 2024; Kurz 외 TACL; Khanal & Capone 2024 (보정 데이터, 반대 증거 포함)
- Dong 외 EASY-EP 2504.06792; Hu 외 Mosaic 2511.19822; Liu 외 2606.15716(EMNLP 2026 Findings); Liu 외 AIMER 2603.18492(EMNLP 2026 Findings); Lu 외 "Not All Experts are Equal" ACL 2024(https://arxiv.org/abs/2402.14800, 과제 특화 가지치기) [abs]
- Bandarkar 외 ICLR 2026; Chen 외 2601.14050; OLMoE 2409.02060; Mixtral 2401.04088 (라우팅 특화 배경과 반대 증거)
- Marchisio 외 Findings of EMNLP 2024; Chimoto 외 "Calibrating Beyond English" EACL 2026(https://arxiv.org/abs/2601.18306) [abs]; Borgersen & Goodwin "English K_Quantization of LLMs Does Not Disproportionately Diminish Multilingual Performance"(https://arxiv.org/abs/2503.03592, imatrix 언어, 유의차 없음) [abs] — imatrix 보정 언어를 다룰 때 필요
- Kuzmin 외 2307.02973; Huang 외 MC-MoE ICLR 2025 (가지치기 vs 양자화)
- Atil 외 2408.04667; llama.cpp Discussion #4130 (비결정성)
- Miller 2411.00640; Dror 외 ACL 2018; Madaan 외 2406.10229; Kulkarni 외 2612.01198 (통계 평가)
- Rasymas & Kvedaras "Prune, Don't Merge" 2611.12240 (반대 증거: logit divergence가 품질을 따라감)

---

## 4. 심사자가 요구할 추가 실험 (우선순위 순)

1. **두 번째 MoE 모델에서 재현** (Qwen3.6-35B-A3B 또는 Qwen3-30B-A3B 권장, 가능하면 다른 계열 하나 더: gemma-4-26B-A4B, gpt-oss-20b, OLMoE). 이유: 선행 연구(2611.07654는 4개 모델, 2608.21693은 10개)에 비해 모델 1개는 일반화를 주장하기 어렵다. Qwen3.6-35B-A3B를 고르면 MoEXBench 표 6, Jha, 리투아니아어 논문의 수치와 직접 맞대어 볼 수 있다. Qwen4의 N-gram 테이블이 결과에 끼어드는지도 가를 수 있다.
2. **같은 K에서 보정 분야만 바꾸는 통제 실험 + 분야 하나 빼기(leave-one-out)**. 이유: 지금 회복 결과(5분야)와 붕괴 결과(2분야, 공개본)가 K(남긴 전문가 수)와 보정 크기·출처가 함께 달라 교란된다. 각 단일 분야(코드만, 영어만, 한국어만, 수학만)와 5분야에서 하나씩 뺀 조합을 같은 토큰 예산·같은 K로 비교해야 "분야가 능력을 정한다"를 인과적으로 말할 수 있다. 공개본(anik-jha)은 보정·도구가 우리와 달라 직접 비교군으로 약하다.
3. **같은 분야 안에서 보정 표본을 다시 뽑는 반복(시드 3~5개)**. 이유: Ali 외는 분야 변경 효과를 재표집 효과와 비교했고(4~9배), Singh은 보정 표본만 바꿔도 방법 순위가 뒤집힌다고 보였다. 분야 효과가 표본 잡음보다 큰지 보여야 한다. Spearman 상관에도 재표집 구간을 붙여야 한다.
4. **가지치기 비율 곡선(K=224/192/160/128)을 보정 구성별로 전체 문항 측정**. 이유: 리투아니아어 논문과 REAP 모두 효과가 비율에 따라 커진다. 지금 K별 결과는 200문항 작은 시험이라 선별용이다.
5. **분야 맞춤 대리 지표 비교**: KL/퍼플렉시티를 위키·웹, 코드, 한국어, 수학 글에서 각각 재고, 구성 간 벤치마크 점수와의 순위 상관을 보고. 이유: 주장 B를 "위키 KL이 못 잡았다"에서 "어떤 분야의 KL이면 잡는가"로 바꿔야 Nikolić 외·Dutta 외와 구별되는 기여가 된다.
6. **같은 크기 예산 여러 점에서 가지치기+양자화 vs 양자화만, 쌍체 검정 포함**. 이유: 주장 C는 한 점(25.5GB)이고 차이가 작다. Jha의 "3비트 교차점"이 N-gram 테이블이 있는 Qwen4에서도 같은 위치인지 곡선으로 보여야 한다. 테이블을 어떤 비트로 두었는지 분리해 적어야 한다.
7. **선택 기준 비교(REAP / 빈도 / 활성 노름(MAN) / 분야 인지 할당(MESA 류))**. 이유: 2606.15716과 2609.04453은 기준에 따라 분야별 손실이 달라진다고 보였다. 분야 효과가 REAP 특유인지 가려야 한다.
8. **한국어 생성 과제와 출력 언어 검사**. 이유: KMMLU는 객관식이다. 리투아니아어 논문은 실패 양상으로 언어 전환(영어로 답함)을 보고했다. 한국어 생성(요약·번역 등)에서 언어 전환 비율을 재면 "한국어 출력을 잃었다"를 직접 보일 수 있다.
9. **prefill vs decode 통계, 채팅 템플릿 유무**. 이유: 2609.04453에서 prefill과 decode 보정의 분야 간 상관이 ≈0 대 0.57~0.86으로 크게 달랐다. 우리 통계가 어느 쪽인지 적고, 다른 쪽에서도 상관이 낮은지 보여야 한다.
10. **동시 1 vs 동시 4의 문항 뒤집힘 수 정량화**. 이유: 주장 D를 "현상 확인"에서 "평가 잡음 크기와 구성 간 차이의 비교"로 바꾸면 쓸모가 생긴다(Singh의 churn 비교와 같은 형식). 기준선 2회의 뒤집힘 수와 압축 구성의 뒤집힘 수를 나란히 둔다.
11. **보정 데이터와 평가 문항의 오염 검사 결과 보고**. 이유: 한국어 웹 글에 KMMLU 기출이 섞일 수 있다(`research/pruning_retention_options.md` 1.2절). 리뷰어가 회복 결과의 오염 가능성을 물을 것이다.

---

## 5. 확인하지 못한 것

- **원문 직접 대조를 하지 않았다.** 모든 인용·수치는 WebFetch 요약 도구가 돌려준 것이다. 도구는 인용 길이를 제한해 일부 문장을 요약으로만 돌려줬다(예: llama.cpp README의 배치 크기 문장, 여러 초록). 논문에 쓰기 전에 PDF에서 다시 확인해야 한다.
- **초록만 읽은 문헌**: 2311.09755, 2410.17711, 2410.07461, 2408.14398, 2409.11233, 2511.19822, 2606.15716, 2603.18492, 2402.14800, 2510.04694, 2601.14050, 2212.09811, 2605.28042, 2612.13386, 2611.12240, 2310.01382, 2407.09141, 2407.03211, 2503.03592, 2601.18306, 2307.02973, 2410.06270, 2606.00079(BitsMoE, 가지치기 비교 없음), 2609.31631(OMP-MoE, "Codes will be available after acceptance"), 2506.09501, 2408.04667, 2604.22411, 2601.07239, 2602.10144, 2411.00640, 2406.10229, 2605.30315, 2607.04429, 2611.17605, 2611.18587, 2612.01198, Dror 외(ACL Anthology 페이지).
- **본문 일부만 읽은 문헌**: 2510.13999(전 구간), 2611.07654(앞 10만 자, 끝 약 1.8만 자 못 읽음), 2610.41366(앞 20만 자, 끝 약 7만 자 못 읽음), 2608.21693, 2607.16721, 2606.03328(앞 10만 자), 2609.04453(앞 10만 자, 끝 4천 자 못 읽음), 2610.15578, 2606.19558, 2608.15046(앞 10만 자, 나머지 24.6만 자 못 읽음), 2504.06792, 2409.02060(앞 10만 자), 2401.04088.
- **확인 못한 세부**
  - 2609.04453의 분야 간 상관이 Pearson인지 Spearman인지.
  - 2608.15046의 다중성 보정·층화 추론 여부(앞 10만 자에 없음).
  - 2611.17605가 마진을 사후에 정했다는 것(검색 발췌에만 있음, 본문 미확인).
  - 2606.19558의 EMNLP 2026 Industry 채택(도구가 관련 DOI로 추정), 2611.12240의 관련 DOI(10.3390/info17121260)가 무엇인지, 2212.09811의 학회, 2307.02973의 학회(기억으로는 NeurIPS 2023이지만 abs 페이지에 없어 미확인), 2604.22411의 TMLR 날짜가 arXiv 제출일보다 앞선 이유.
  - Chen 외(2601.14050)가 쓴 모델(검색 요약은 Qwen3-30B-A3B라 했지만 abs 페이지에 모델 이름이 없어 미확인).
  - MC-MoE가 같은 비트 예산에서 정적 전문가 가지치기와 비교했는지.
  - EASY-EP의 상위 16 전문가 겹침 수치(그림에만 있음. 검색 요약의 0.33~0.40은 미확인이라 본문에 쓰지 않음).
  - llama.cpp 공식 문서에서 `-np`(슬롯 수)와 비결정성을 직접 연결한 문장. 검색 요약은 README에 그런 문장이 있다고 했지만, README를 두 구간으로 나눠 열었을 때 찾지 못했다. 서버 테스트 코드의 "unified KV cache nondeterminism" 주석도 미러 사본에서만 언급돼 열지 않았다.
- **찾았으나 열지 않은 것**: Kapočiūtė-Dzikienė 외(2025, 4비트 양자화가 리투아니아어를 더 해침, 2611.07654가 인용), 한국어 토큰 가지치기 논문(arXiv 2604.16235, KMMLU 사용, 가중치 가지치기가 아님), Bielik 7B(2410.18565, imatrix 폴란드어), Modality-Aware Expert Pruning(2611.05927, 텍스트·시각 간 Spearman), 생의학 분야 가지치기(2607.01444), linguaprune 저장소(카자흐어, README 주장), Song 외 "The Good, The Bad, and The Greedy"(NAACL 2025).
- **찾지 못한 주제**
  - 한국어 또는 CJK 언어를 대상으로 한 MoE 전문가 가지치기의 보정 언어 효과 연구.
  - "코드 보정 → 자연어(특정 언어) 소실" 방향을 측정한 MoE 가지치기 연구(Jha는 일반 대화 퍼플렉시티 상승만 보고).
  - N-gram 테이블(PLE)이 붙은 MoE의 가지치기·양자화 연구, Qwen4-35B-A3B에 대한 논문.
  - 비율(유지율) 마진 비열등 판정을 LLM 압축에 쓴 연구.
  - llama.cpp 서버 슬롯 수가 벤치마크 점수에 주는 영향을 정량화한 논문.
  - 가지치기와 양자화의 적용 순서를 실험으로 바꿔 본 MoE 연구(MoEXBench는 "순서에 약하게 민감"이라고만 서술).

---

## 6. 검색어와 연 링크 로그

검색어 (WebSearch)
1. calibration data domain MoE expert pruning code capability loss (extended)
2. "calibration data" pruning large language models sensitivity Wanda SparseGPT study
3. MoEXBench expert pruning benchmark calibration data halves coding score
4. Mixture-of-Experts language-specific experts routing analysis multilingual 2025
5. expert pruning MoE "domain-specific experts" code math routing specialization overlap
6. Compressing LLMs truth is rarely pure never simple perplexity LLM-KICK
7. LLM inference nondeterminism temperature 0 batch size batch invariance reproducibility arXiv
8. Mixture-of-Experts compression expert pruning versus quantization same memory budget comparison (extended)
9. non-inferiority test LLM compression evaluation confidence interval bootstrap paired
10. quantization multilingual LLM degradation non-Latin languages automatic metrics underestimate human evaluation
11. pruning quantization LLM perplexity KL divergence poor proxy downstream task degradation knowledge code 2025
12. llama.cpp server parallel slots different output same prompt temperature 0 nondeterministic batch
13. nondeterminism LLM evaluation benchmark scores concurrency batching variance greedy decoding 2026 study
14. statistical significance testing LLM evaluation benchmarks paired comparison multiple comparisons recommendations arXiv 2025 2026
15. "non-inferiority" margin quantized LLM evaluation retention 90% confidence interval
16. equivalence testing TOST machine learning model comparison compressed model "equivalence" language models arXiv
17. expert importance ranking correlation across domains calibration MoE pruning Spearman overlap code math multilingual (extended)
18. multilingual expert pruning mixture-of-experts language-specific calibration non-English degradation Chinese Korean Japanese (extended)
19. MC-MoE Mixture Compressor mixed-precision quantization dynamic pruning MoE LLM ICLR 2025
20. REAP pruned model loses multilingual non-English ability Cerebras REAP calibration code only
21. imatrix calibration dataset language effect GGUF quantization multilingual KL divergence evaluation study
22. KMMLU pruning OR quantization Korean performance degradation compressed LLM
23. Thinking Machines Qwen3 MoE "Half the Experts" OR "expert pruning" perplexity KL divergence misleading selection code collapse 2026

연 링크 (모두 열림. 예외는 표시)
- https://arxiv.org/abs/2510.13999 , https://arxiv.org/html/2510.13999v3 (두 구간 모두)
- https://arxiv.org/abs/2611.07654 , https://arxiv.org/html/2611.07654v2 (앞 10만 자)
- https://arxiv.org/abs/2610.41366 , https://arxiv.org/html/2610.41366 (0~20만 자)
- https://arxiv.org/abs/2610.15578 , https://arxiv.org/html/2610.15578
- https://arxiv.org/abs/2311.09755
- https://arxiv.org/abs/2410.17711
- https://arxiv.org/abs/2410.07461
- https://arxiv.org/abs/2606.03328 , https://arxiv.org/html/2606.03328 (앞 10만 자)
- https://arxiv.org/abs/2511.19822
- https://arxiv.org/abs/2609.31631
- https://arxiv.org/abs/2603.18492
- https://arxiv.org/abs/2504.06792 , https://arxiv.org/html/2504.06792v2
- https://arxiv.org/abs/2606.15716
- https://arxiv.org/abs/2510.04694
- https://arxiv.org/abs/2601.14050
- https://arxiv.org/abs/2409.02060 , https://arxiv.org/html/2409.02060 (앞 10만 자)
- https://arxiv.org/abs/2401.04088 , https://arxiv.org/html/2401.04088
- https://arxiv.org/abs/2407.09141
- https://arxiv.org/abs/2310.01382
- https://arxiv.org/abs/2607.16721 , https://arxiv.org/html/2607.16721
- https://arxiv.org/abs/2608.21693 , https://arxiv.org/html/2608.21693
- https://arxiv.org/abs/2606.00079
- https://arxiv.org/abs/2606.19558 , https://arxiv.org/html/2606.19558
- https://arxiv.org/abs/2409.11233
- https://arxiv.org/abs/2602.09130
- https://arxiv.org/abs/2506.09501
- https://arxiv.org/abs/2604.22411
- https://arxiv.org/abs/2408.04667
- https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md (두 구간)
- https://github.com/ggml-org/llama.cpp/issues/9013 (관련 내용 없음)
- https://github.com/ggml-org/llama.cpp/issues/17989 (관련 내용 없음)
- https://github.com/ggml-org/llama.cpp/issues/16517 (관련 내용 없음)
- https://github.com/ggml-org/llama.cpp/discussions/4130
- https://arxiv.org/abs/2601.07239
- https://arxiv.org/abs/2611.18587
- https://arxiv.org/abs/2611.17605
- https://arxiv.org/abs/2411.00640
- https://arxiv.org/abs/2602.10144
- https://arxiv.org/abs/2607.04429
- https://arxiv.org/abs/2605.30315
- https://arxiv.org/abs/2608.15046 , https://arxiv.org/html/2608.15046 (앞 10만 자)
- https://arxiv.org/abs/2402.14800
- https://arxiv.org/abs/2609.04453 , https://arxiv.org/html/2609.04453 (앞 10만 자)
- https://arxiv.org/abs/2611.12240
- https://arxiv.org/abs/2605.28042
- https://arxiv.org/abs/2212.09811
- https://arxiv.org/abs/2307.02973
- https://arxiv.org/abs/2410.06270
- https://arxiv.org/abs/2612.13386
- https://arxiv.org/abs/2406.10229
- https://aclanthology.org/P18-1128/
- https://arxiv.org/abs/2612.01198
- https://arxiv.org/abs/2408.14398
- https://arxiv.org/abs/2503.03592
- https://arxiv.org/abs/2407.03211
- https://arxiv.org/abs/2601.18306

참고한 내부 파일(읽기만): `research/pruning_retention_options.md`(1.2절, 링크 목록), `research/eval_criteria_sources.md`(문헌 목록), `results/observations.md`(가지치기 재시도 표, KL·Spearman 관찰).

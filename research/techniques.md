# 경량화 기법 목록 (Qwen4-35B-A3B)

- 작성: q4-research, 2026-12-05 (첫 작성)
- 대상: Qwen4-35B-A3B (본체 약 35B, 활성 약 3.8B, N-gram 테이블(PLE) 약 20.5B), DGX Spark 1대(통합 메모리 128GB), llama.cpp(GGUF)
- 목적: 기존 계획(Unsloth 공개 양자화본 비트별 측정, REAP 가지치기)보다 작은 메모리로 "원본 대비 평균 90%"를 달성할 기법, 또는 두 기법을 더 잘 쓰는 방법을 찾는다.
- 표기: **[확인]** 은 직접 연 자료에서 읽은 것, **[추정]** 은 자료를 바탕으로 한 이 에이전트의 판단이다. 다른 모델의 수치는 모델 이름을 붙여 적고 Qwen4 예상치로 쓰지 않는다.
- "상태" 열은 지휘가 관리한다. 새 항목은 `후보`, 업무지시서 기본 계획에 있던 것은 `기존 계획`으로 올렸다.

## 이 조사에서 새로 확인한 Qwen4 구조 정보 (참고)

[확인] Hugging Face `Qwen/Qwen4-35B-A3B` 의 `config.json`과 HF 블로그(https://huggingface.co/blog/qwen4)에서 읽음.

- `architectures: Qwen4MoeForConditionalGeneration`, `model_type: qwen4_moe`, `transformers_version: 5.26.0.dev0`.
- 40층, `layer_types`는 `linear_attention`(Gated DeltaNet) 3개 + `full_attention`(QSA) 1개가 10번 반복. `hidden_size` 2048, 전문가 256개, 토큰당 8개, `moe_intermediate_size` 512, 공유 전문가 `shared_expert_intermediate_size` 512.
- PLE: `ple_layer_ids: [2]`(1부터 센 번호. 2번째 층, 0부터 세면 층 1 하나에만 붙음. 2026-12-17 정정: 이전 서술 "3번째 층"은 틀림, 근거는 `reap_qwen4_feasibility.md` 2절), `ple_embed_dim` 2048, `ngram_size` 3, `heads_per_ngram` 8, `ngram_vocab_size_base` 10,000,000, `split_ngram_parts` 128. 블로그 설명: 토큰마다 16행을 읽음(직전 2토큰 키 8행 + 직전 3토큰 키 8행), 합쳐서 게이트를 거쳐 잔차 스트림에 더함.
- 잔차 스트림 4개를 학습된 게이트로 섞는 구조(블로그). MTP 1층.
- [확인] bartowski 모델 카드: `per_layer_token_embd`는 행 폭이 128이라 llama.cpp의 256폭 K/IQ 블록 형식을 쓸 수 없고, 32폭 형식(Q4_0~Q8_0, IQ4_NL)만 받는다. 공개 테이블의 최소 크기가 11.52GB(IQ4_NL, 4.5bpw)에서 멈춘 이유로 보인다.
- [확인] Unsloth 문서의 MTP 서술: "모든 GGUF에 MTP 헤드가 들어 있다"(UD-IQ1_S~UD-Q3_K_XL은 Q4_K 0.49GB). 저장소 최상위에는 `MTP/` 폴더도 있다. 지휘가 받은 사실("MTP 블록 파일 따로 있음")과 둘 다 맞을 수 있으나, 본체 파일 크기에 MTP가 포함돼 있는지는 측정 쪽에서 확인이 필요하다.

## 지휘의 판단 (2026-12-05)

채택 기준(CLAUDE.md): 학습 없이 된다, 구현이 공개돼 있거나 작은 수정으로 된다, 이 장비 메모리에서 돈다, 결과물이 llama.cpp에서 돈다.

- **채택 후보 4개 (1, 2, 3, 5)**: 네 기준을 모두 만족한다. 다만 모두 사용자 승인이나 결정이 먼저 필요해 아직 시험하지 않았다.
  - 5번: 공개 가지치기본(`anik-jha/Qwen4-35B-A3B-16GB-GGUF`)은 Qwen 공식·Unsloth가 아닌 개인 저장소라 따로 승인이 필요하다. 지시서 3단계의 대안으로 이미 적혀 있는 파일이다.
  - 3번: 직접 양자화라 지시서 범위 밖이다. 원본 테이블은 지금 받고 있는 BF16의 3번 파일(40.96GB)일 가능성이 높아 새 다운로드가 없을 수 있다(확인 필요).
  - 2번: bartowski 저장소도 Qwen 공식·Unsloth가 아니라 승인이 필요하다.
  - 1번: 파일이 아니라 서버 실행 옵션을 바꾸는 것이고, "메모리 사용량"을 무엇으로 볼지에 따라 효과가 달라진다. 채택하면 모든 구성에 같이 적용해야 하므로 기준선 측정 전에 정하는 것이 맞지만, 기준선은 현재 설정으로 이미 걸려 있다.
- **보류 4개 (6, 7, 8, 12)**: 5번에서 가지치기가 유망한지, 3단계에서 REAP이 Qwen4에서 도는지 본 뒤 판단한다. 6~8번은 모두 `qwen4_moe` 지원 수정이 필요하다.
- **기각 9개 (4, 9, 10, 11, 13, 14, 15, 16, 17)**: 이유는 요약 표의 상태 칸에 적었다.

## 요약 표

| 번호 | 기법 | 종류 | 학습 필요 | 코드 공개 | Qwen4 적용 가능성 | 상태 |
|---|---|---|---|---|---|---|
| E1 | Unsloth 공개 양자화본(UD) 비트별 측정 | 양자화 | 아니오 | 공개 파일 | 높음 | 기존 계획 |
| E2 | REAP 전문가 가지치기 | 전문가 가지치기 | 아니오(보정 데이터 필요) | 있음(Qwen4 미지원) | 중간 | 기존 계획 |
| 1 | PLE 테이블 디스크 mmap 배치 | 테이블 배치(런타임) | 아니오 | llama.cpp 기본 옵션 | 높음 | 채택 후보 (메모리 정의·설정 변경, 사용자 결정 대기) |
| 2 | bartowski 공개 GGUF (모델별 계산 레이아웃 + 대화형 imatrix) | 양자화 | 아니오 | 공개 파일 | 높음 | 채택 후보 (다운로드 승인 대기) |
| 3 | PLE 테이블 2비트 이하 재양자화 (Q2_0 / Q1_0) | 테이블 압축 | 아니오 | llama.cpp 기본 도구 | 중간 | 채택 후보 (직접 양자화 승인 대기) |
| 4 | Conditional Program (테이블 행 트렐리스 부호화) | 테이블 압축 | 아니오 | 없음 | 낮음 | 기각 (구현 없음, llama.cpp 미지원) |
| 5 | GGUF 공간 가지치기와 순서 (양자화 후 가지치기 vs 가지치기 후 양자화) | 조합 | 아니오 | 일부 공개 | 높음 | 채택 후보 (다운로드 승인 대기) |
| 6 | RAZOR (대체 가능 전문가 가지치기) | 전문가 가지치기 | 아니오(보정 데이터 필요) | 있음(qwen4_moe 미지원) | 중간 | 보류 (5번 결과와 3단계 REAP 동작 확인 뒤 판단) |
| 7 | MAN / MSAN 점수 | 전문가 가지치기 | 아니오(보정 데이터 필요) | 있음(Qwen3 계열만) | 중간 | 보류 (6번과 같음) |
| 8 | AIMER (보정 데이터 없는 가지치기) | 전문가 가지치기 | 아니오 | 있음(Qwen3 계열만) | 중간 | 보류 (6번과 같음) |
| 9 | HOPE (전문가 상호작용을 넣은 2차 가지치기) | 전문가 가지치기 | 아니오(보정 데이터 필요) | 없음(공개 예정) | 낮음 | 기각 (코드 미공개) |
| 10 | EvoESAP (층별 가지치기 비율 탐색) | 전문가 가지치기 | 아니오 | 있음 | 낮음 | 기각 (층별로 다른 전문가 수를 llama.cpp가 받지 못함) |
| 11 | REAM (전문가 병합) | 전문가 병합 | 아니오(보정 데이터 필요) | 있음 | 낮음 | 기각 (적용 가능성 낮음, 가지치기보다 나은 근거 부족) |
| 12 | APEX (층 위치·역할별 혼합 정밀도 GGUF) | 양자화 | 아니오 | 있음(MIT) | 중간 | 보류 (직접 양자화 필요, 2·3번 결과 뒤 판단) |
| 13 | 전문가별 비트 배분 (hot/cold, AlphaQ 등) | 양자화 | 아니오 | 일부 | 낮음 | 기각 (전문가별 비트를 GGUF에 담을 수 없음) |
| 14 | GSQ (GGUF K-quant 재최적화) | 양자화 | 경사 최적화(학습 성격) | 있음 | 낮음 | 기각 (경사 최적화라 학습 제외 항목에 닿음) |
| 15 | 층 제거 (`--prune-layers`) | 구조 축소 | 아니오 | llama.cpp 기본 도구 | 낮음 | 기각 (적용 가능성 낮음) |
| 16 | 전문가 부분공간 공유·폭 축소 (GS-MoE) | 구조 축소 | 아니오 | 있음 | 낮음 | 기각 (적용 가능성 낮음) |
| 17 | 공개 가지치기본 + 복원 어댑터 (anik-jha 10GB) | 조합 | 예(복원 학습) | 공개 파일 | 중간 | 기각 (복원 학습 필요, 지시서 제외 항목) |
| 18 | GGUF에서 전문가 점수 수집 (imatrix 빈도·활성 노름, cb_eval REAP) → 바이트 자르기 | 전문가 가지치기 | 아니오(보정 데이터 필요) | imatrix는 llama.cpp 본체 도구, 순위·자르기 스크립트는 참고 구현만 | 높음 | 후보 |
| 19 | 한국어 혼합 보정 데이터 (언어 보존) | 전문가 가지치기(보정) | 아니오 | 해당 없음(데이터 선택) | 높음 | 후보 |
| 20 | 덜 자르기 (K=224/192) + KL·top-1 선별, 저비트 바탕에 얹기 | 조합 | 아니오 | 바이트 자르기 + llama-perplexity | 중간 | 후보 |
| 21 | 공개 Qwen4 192/176 선택 목록 재사용 (Bonsai, Privoid, Mercury-mini 등) | 전문가 가지치기 | 아니오 | 목록 공개(일부) | 중간 | 후보 |
| 22 | 가지치기 뒤 MoE 출력 스케일 보정 (Watch Your Norms α) | 가지치기 뒤 보정 | 아니오 | 없음(llama.cpp 이슈·포크만) | 낮음 | 후보 |
| 23 | 지운 전문가 자리 대체 연산 (MoNE 상수, tilted novice, 슬롯 재매핑, GEAR) | 가지치기 뒤 보정 | 아니오 | 없음 | 낮음 | 후보 |
| 24 | 전문가 디스크 지연 적재 (lazy-mode, moe-cache, 디스크 페이징) | 메모리 배치(런타임) | 아니오 | 일부(통합 메모리용 아님) | 낮음 | 후보 |

---

## E1. Unsloth 공개 양자화본 (UD) 비트별 측정 — 기존 계획

- **이름과 출처**: `unsloth/Qwen4-35B-A3B-GGUF` (https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), 문서 https://unsloth.ai/docs/models/qwen4
- **한 줄 요약**: Unsloth Dynamic 방식(텐서별 비트 배분 + imatrix)으로 만든 공개 GGUF를 비트별로 잰다.
- **종류**: 양자화
- **필요한 것**: 공개 파일 다운로드만. 학습·보정 없음.
- **보고된 효과** [확인, Unsloth 문서의 자체 측정]:
  - 평균 KLD(11개 평가 세트): UD-IQ1_S 0.3008, UD-IQ2_M 0.1084, UD-Q2_K_XL 0.0928, UD-Q3_K_XL 0.0569, UD-Q4_K_XL 0.0375, UD-Q8_K_XL 0.0171.
  - 정확도(GSM8K, MATH-500, CRUXEval-O, MMLU-Pro, 300문항 × 4샘플, **thinking 켬**): BF16 95.3%, UD-Q4_K_XL 95.0%, UD-Q3_K_XL 94.0%, UD-IQ2_XS 93.8%, UD-IQ1_S 89.6%.
  - 테이블 정밀도별 KLD(본체 UD-Q4_K_XL 고정): BF16 0.0352, Q8_0 0.0352, Q5_1 0.0358, IQ4_NL 0.0375. 테이블 상대 RMSE: Q8_0 0.0053, Q5_1 0.0377, IQ4_NL 0.0758.
- **Qwen4에 적용할 때**: [추정] Unsloth 자체 측정은 thinking을 켠 상태이고 KMMLU·HumanEval이 없다. 우리 설정(thinking off, KMMLU 포함)에서 1비트가 90%를 넘는다는 근거로 쓰면 안 된다. 다만 "UD-IQ1_S도 Unsloth 측정에서 BF16 대비 약 94%"라는 점은 1~2비트 구간을 건너뛰지 말아야 할 이유가 된다.
- **지시서 범위**: 범위 안
- **시험하려면**: 지시서 기본 계획 그대로.
- **읽은 범위**: 문서 읽음, 저장소 파일 목록 봄
- **상태**: 기존 계획

## E2. REAP 전문가 가지치기 — 기존 계획

- **이름과 출처**: Lasby 외, "REAP the Experts: Why Pruning Prevails for One-Shot MoE compression", https://arxiv.org/abs/2510.13999 (v1 2025-10-15, v3 2026-05-13, ICLR 2026). 코드 https://github.com/CerebrasResearch/reap (Apache-2.0)
- **한 줄 요약**: 전문가 j의 점수 = j가 선택된 토큰에서의 (게이트 값 × 전문가 출력 L2 노름) 평균. 점수가 낮은 전문가를 층마다 같은 비율로 지운다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 보정 데이터. 110B 이하 모델은 1,024샘플을 2,048토큰으로 묶음. 데이터는 C4, evol-codealpaca 등. 학습 없음. transformers 체크포인트 기준. 실행 시간·메모리는 본문에 없음.
- **보고된 효과** [확인]:
  - Qwen3-30B-A3B (코드 / 객관식 / 수학 평균): 원본 0.558 / 0.721 / 0.887, 25% 0.551 / 0.665 / 0.888, 50% 0.541 / 0.503 / 0.857.
  - 보정 데이터 영향(부록 표 A8): Qwen3-30B 50%를 C4로 보정하면 Eval+ 0.329(원본 0.814). 코드 생성이 무너짐. 일반 혼합(evol-codealpaca + WritingPrompts + tulu-3 math)이 과제 전반을 가장 잘 유지.
  - 양자화와 조합은 항목 5 참고.
- **Qwen4에 적용할 때**:
  - [확인] `src/reap/model_util.py`의 `MODEL_ATTRS`에 Qwen3, Llama4, Mixtral, DeepseekV2, Ernie4.5, gpt-oss, Glm4Moe만 있다. `qwen4_moe` 없음. 그대로는 돌지 않는다.
  - [확인] 공개 사례 `mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX`는 "CerebrasResearch/reap" 표기만 있고 Qwen4용 수정 내용·스크립트는 공개하지 않았다.
  - [확인] vLLM llm-compressor에 `REAPPruningModifier` 예제가 있다(점수: saliency, layerwise_saliency, count, magnitude, `uniform=True/False`). 문서에 든 모델은 Qwen3-30B-A3B, Moonlight이며 Qwen4는 없다.
  - [추정] BF16 체크포인트가 약 113GB라 128GB 장비에 통째로 올려 보정하기는 어렵다. 층 단위 보정(REAP의 `pruning-layerwise-cli.sh`)이나 llama.cpp 그래프에서 점수를 모으는 방식(항목 5)이 필요하다.
  - [확인, 다른 모델] Qwen3.6-35B-A3B(같은 256전문가·top-8 구조)에서 REAP 25% 59.8, 50% 55.7(원본 61.6, 9개 과제 평균, RAZOR 논문 표 1). HOPE 논문의 Qwen3.5-35B-A3B Tulu3 평균은 원본 48.87, REAP 30% 48.45, 40% 43.16, 50% 43.00(evol-codealpaca 보정).
  - [추정] 우리 평가에 KMMLU가 있다. "Prune, Don't Merge"(항목 11)는 영어 위주 보정에서 비영어 품질이 더 떨어지는 경향을 보고했다. 보정 데이터에 한국어 일반 텍스트를 넣을지는 지시서의 "도메인 데이터 제외"와 겹칠 수 있어 지휘·사용자 판단이 필요하다.
- **지시서 범위**: 범위 안(기본 계획)
- **시험하려면**: 지시서 기본 계획 그대로. 가장 빠른 대리 시험은 이미 공개된 `anik-jha/Qwen4-35B-A3B-16GB-GGUF`(REAP 128개 유지, 12.5GB + IQ4_NL 테이블)를 50문항으로 재는 것이다.
- **읽은 범위**: 본문 읽음(방법·실험·부록 E, A8), 저장소 README와 `model_util.py` 봄
- **상태**: 기존 계획
- **2026-12-16 추가 (q4-research)**: 3단계 1번 가능성 확인은 `research/reap_qwen4_feasibility.md`에 있다(소스 읽기만 함, 실행 안 함). 바뀌거나 새로 확인한 사실:
  - [확인] REAP main은 2026-04-17 이후 커밋이 없고 `transformers==4.55.0`으로 고정돼 있다. Qwen3.5 MoE 지원 PR #25와 디스크 스트리밍 PR #26은 열린 채 병합되지 않았다.
  - [확인] 공개 포크 `tmiland/reap`의 브랜치 `qwen4-moe-support`(2026-12-12~14)가 Qwen4 지원을 넣었다. 6개 파일 +247/−65줄이고, `Qwen4MoeForCausalLM`, 묶인 전문가 경로, `--skip_ple`를 담았다. 이 포크로 만든 공개본은 `tmiland/Qwen4-35B-A3B-REAP-GGUF`이며 벤치마크 점수는 없다. 수정 범위 등급은 (b)로 판단했다(추정).
  - [확인] Qwen4의 전문가는 `nn.ModuleList`가 아니라 묶인 3차원 텐서(`gate_up_proj`, `down_proj`)다. MoE 블록은 router logits 없이 텐서 하나만 돌려준다. MTP 층도 자체 전문가 256개를 갖는다.
  - [확인] PLE는 0부터 세어 층 1(`model.language_model.layers.1.ple`)에 있다. `ple_layer_ids: [2]`는 1부터 센 번호다. 이 문서 9절 15행의 "3번째 층"은 "2번째 층"이 맞다.
  - [확인] llama.cpp 변환기는 전문가 수를 `text_config.num_experts`에서 읽고 256을 하드코딩하지 않는다. 모델 전체에 전문가 수 하나만 쓰며 MTP 블록도 같은 수를 쓴다. `--no-mtp`, `--no-ple` 옵션이 있다.
  - [확인] `anik-jha` 카드(현재 `...-16GB-DFlash-GGUF`)에 코딩 점수가 새로 올라왔다. LiveCodeBench 108/130 vs 114/130, HumanEval+ 146/164 vs 150/164, MBPP+ 278/378 vs 271/378(가지치기 안 한 UD-Q4_K_XL 대비). 스크립트는 여전히 비공개다. 남긴 목록을 다른 비트 양자화본에 쓰는 것에 대한 서술은 카드, provenance, "Half the Experts" 어디에도 없다.
  - [추정] 메모리: 층 단위 보정도 처음에 모델 전체를 CPU 쪽에 올리는데, 통합 메모리 장비에서는 이것이 메모리를 아끼지 않는다. 층 사이 은닉 상태 캐시도 잔차 스트림 4개 때문에 폭이 8,192다. REAP 논문 설정(1,024표본 × 2,048토큰) 그대로는 121GiB에 들어가지 않을 가능성이 높다.

---

## 1. PLE 테이블 디스크 mmap 배치

- **이름과 출처**: Unsloth Qwen4 문서(https://unsloth.ai/docs/models/qwen4), `anik-jha/Qwen4-35B-A3B-16GB-GGUF`·`-10GB-GGUF` 모델 카드. 논문 없음(런타임 옵션).
- **한 줄 요약**: 테이블을 메모리에 올리지 않고 디스크에서 mmap으로 필요한 행만 읽는다. 파일 크기는 그대로이고, 상주 메모리만 줄어든다.
- **종류**: 테이블 배치(런타임). 압축은 아니다.
- **필요한 것** [확인]: llama.cpp 옵션. Unsloth 문서 `--load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU`. anik-jha 카드 `-lm mmap -lzm on` + `--ple`. 학습·보정 없음.
- **보고된 효과** [확인]:
  - Unsloth 문서: 테이블을 SSD로 보내 RAM+VRAM 사용이 30% 넘게 줄어든다고 서술. 비트별 RAM+VRAM 추정치(테이블 SSD 배치 가정): 1비트 10~11GB, 2비트 12~16GB, 3비트 17~19GB, 4비트 21~25GB.
  - anik-jha 16GB 카드(DGX Spark 측정): 32K 컨텍스트에서 GPU 메모리 13.1GB(가지치기 본체 12.5GB + IQ4_NL 테이블 mmap). 10GB 카드: 서버 프로세스 RAM 0.8GB + OS 파일 캐시.
- **Qwen4에 적용할 때**:
  - [확인] 현재 `scripts/40_serve.sh`는 `-ot per_layer_token_embd=CPU`만 주고 `--load-mode`/`--lazy-mode`는 주지 않는다. 메모리는 `free`의 used와 서버 `VmRSS`로 잰다.
  - [추정] 우리 4비트 측정의 시스템 메모리 54~65GB에는 테이블 11.52GB가 상주한 것으로 보인다. mmap으로 바꾸면 `free`의 used에서는 빠지고 buff/cache로 옮겨 갈 가능성이 높다. 반면 RSS에는 접근한 파일 페이지가 잡힐 수 있다. **이 기법의 효과는 "메모리 사용량"을 어떻게 정의하느냐에 달려 있다.**
  - [추정] 디스크 읽기로 속도가 떨어질 수 있다. 토큰당 16행만 읽으므로 페이지 캐시에 자주 쓰는 행이 남으면 손실이 작을 것으로 보이나 측정 전에는 모른다.
- **지시서 범위**: 모델 파일은 그대로지만 **고정 설정(서버 실행 인자) 변경**에 해당한다. CLAUDE.md는 "구성 사이에 바뀌는 것은 모델 파일뿐"이라고 하므로 채택하려면 사용자 승인과 메모리 정의 확정이 필요하다.
- **시험하려면**: 새 파일 없음. 이미 있는 UD-Q4_K_XL 본체 + IQ4_NL 테이블로 같은 50문항을 `--load-mode mmap --lazy-mode on`만 바꿔 돌린다. 점수는 같아야 한다(같지 않으면 옵션이 결과를 바꾸는 것이므로 문제). 비교 항목은 `free` used, RSS, tok/s. 예상 메모리 [추정]: 기존보다 최대 약 11.5GB 감소.
- **읽은 범위**: 문서와 모델 카드 읽음. llama.cpp 옵션 소스는 보지 않음
- **상태**: 후보

## 2. bartowski 공개 GGUF (모델별 계산 레이아웃 + 대화형 imatrix)

- **이름과 출처**: `bartowski/Qwen4-35B-A3B-GGUF` (https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF), llama.cpp b12969로 양자화
- **한 줄 요약**: 표준 혼합 규칙 대신 "교차 모델 KL 민감도 사전값"으로 텐서별 비트를 다시 배분한 레이아웃과, 채팅 템플릿으로 렌더링한 보정 말뭉치(산문 + 도구 호출 + 추론 대화)로 만든 imatrix를 쓴 공개 양자화본.
- **종류**: 양자화(혼합 정밀도, imatrix)
- **필요한 것** [확인]: 공개 파일 다운로드만. 레이아웃 파일(`layouts/*.layout.json`, `*.tensor-types.txt`)과 `Qwen4-35B-A3B-imatrix.gguf`도 공개. imatrix 레시피 "calibration-v6": 137개 대화, 512토큰 544청크.
- **보고된 효과** [확인, 카드 자체 측정, wiki.test.raw 100청크, BF16 대비]:
  - 파일 크기(테이블 포함 단일 파일로 보임. BF16 112.81GB = Unsloth 본체 71.85 + 테이블 40.96과 일치) / 평균 KLD: Q4_K_M 37.31GB 0.0586, IQ4_XS 32.23GB 0.0661, Q3_K_M 29.72GB 0.1291, IQ3_XXS 27.92GB 0.1705, Q2_K 26.32GB 0.2840, IQ2_M 25.52GB 0.2832, IQ2_XS 23.59GB 0.3960, IQ1_M 21.80GB 0.6980.
  - 계산 레이아웃 vs 표준 레이아웃(같은 크기 환산 KLD 비율): Q4_K_M 0.87배, Q3_K_M 0.28배, IQ1_M 0.80배.
- **Qwen4에 적용할 때**:
  - [확인] 수정 없는 llama.cpp에서 도는 표준 GGUF. MTP는 Q8_0 파일을 빼고 Q4_0으로 들어 있다.
  - [추정] Unsloth 수치와 평가 세트가 달라 KLD를 서로 비교할 수 없다. 같은 총 크기에서 Unsloth UD와 어느 쪽이 나은지는 우리 측정으로만 알 수 있다.
  - [추정] 테이블이 파일 안에 들어 있어 `--ple`로 다른 테이블과 조합할 수 있는지는 확인하지 못했다. 테이블 정밀도도 카드에 파일별로 적혀 있지 않다(32폭 형식 중 하나라는 서술만 있음).
- **지시서 범위**: 범위 안(공개 파일 그대로 사용)
- **시험하려면**: 같은 크기대 Unsloth 구성과 짝지어 비교한다. 예: bartowski `IQ3_XXS`(27.92GB) vs Unsloth UD-Q3_K_XL(19.36 + 11.52 = 30.88GB), bartowski `IQ2_M`(25.52GB) vs UD-IQ2_M(15.09 + 11.52 = 26.61GB). 받을 파일은 bartowski 저장소의 해당 양자화 파일(정확한 파일명은 저장소에서 확인 필요). 예상 메모리는 [추정] 파일 크기 + KV·버퍼(기존 4비트 측정에서 파일 대비 약 20~30GB 추가).
- **읽은 범위**: 모델 카드와 `layouts/` 폴더 목록 봄. 레이아웃 계산 방법의 상세(민감도 사전값의 출처)는 카드에 없음
- **상태**: 후보

## 3. PLE 테이블 2비트 이하 재양자화 (Q2_0 / Q1_0)

- **이름과 출처**: 기법 근거는 아래 자료를 조합한 것이다. 이 조합을 Qwen4에 적용한 공개 사례는 찾지 못했다.
  - llama.cpp `ggml/src/ggml-common.h`: `QK2_0 64`(2.25bpw), `QK1_0 128`(1.125bpw) 정의. `ggml.c`의 type_traits에 `dequantize_row_q2_0`, `dequantize_row_q1_0` 있음. `tools/quantize/quantize.cpp` 선택지에 `Q1_0`(" 1.125 bpw quantization"), `Q2_0`(" 2.25 bpw quantization (group 64)") 있음. `--tensor-type 이름=형식`(정규식 가능), `--allow-requantize` 있음.
  - Han 외, "N-Gram Memories at Two Bits: Quantizing Lookup Tables in Large Language Models", https://arxiv.org/abs/2610.21810 (2026-10-15, v3 2026-10-21). 해시 n-gram 테이블의 RTN 저비트 내성 수치.
  - Unsloth 문서의 테이블 정밀도별 KLD(E1).
- **한 줄 요약**: 테이블(`per_layer_token_embd`)만 llama.cpp의 64폭/128폭 블록 형식(Q2_0, Q1_0)으로 다시 양자화해 11.52GB 아래로 줄인다. 행 폭 128이 64와 128로 나누어떨어지므로 형식상으로는 쓸 수 있다.
- **종류**: 테이블 압축
- **필요한 것**: 원본 테이블 파일(BF16 40.96GB 또는 Q8_0 21.76GB), `llama-quantize`. 학습 없음. imatrix가 필요한지는 확인 못 함.
- **보고된 효과** [확인, 다른 모델·다른 테이블]:
  - CP 논문의 "Qwen" 해시 n-gram 테이블 모델(테이블 102.4GB, Qwen4 아님), WikiText-2 퍼플렉시티: 원본 4.671, RTN 3비트 4.757, RTN 2비트 5.089, 테이블 제거 6.476. DeepSeek 테이블 출력 KL: RTN 3비트 0.029, 2비트 0.069.
  - Gemma PLE(토큰 인덱스, 부록 H): BOS 행과 자주 쓰는 약 100개 행에 무거운 꼬리 분포가 있고 손실을 좌우함. 이 행들만 bf16으로 두면(+0.006bpp) 2.0bpp 최악 도메인 KL이 0.106 → 0.027(E2B).
  - Qwen4 테이블 4비트까지(Unsloth): IQ4_NL 테이블은 Q8_0 대비 KLD 0.0352 → 0.0375(+약 7%).
- **Qwen4에 적용할 때**:
  - [추정] 크기: 20.5B × 2.25 / 8 ≈ 5.8GB(Q2_0), 20.5B × 1.125 / 8 ≈ 2.9GB(Q1_0). IQ4_NL 11.52GB 대비 약 5.8GB, 8.6GB 감소. 4비트 이하 구성에서 테이블이 전체의 3분의 1~절반이므로 비율 효과가 크다.
  - [추정] Q2_0이 블록 64개마다 스케일 하나를 두는 단순 반올림이라면 CP 논문의 "RTN 2비트"와 성격이 비슷하다. 다른 모델의 해시 테이블에서 2비트 RTN의 퍼플렉시티 증가는 약 9%, 테이블 제거는 약 39%였다. Qwen4에서 얼마일지는 측정 전에는 모른다.
  - **확인하지 못한 막힐 지점**: (1) `llama-quantize`가 테이블만 담은 GGUF(`--ple` 파일)를 입력으로 받는지, (2) 테이블을 CPU에 둘 때 get_rows가 Q2_0/Q1_0을 처리하는지(역양자화 함수는 있음), (3) Q2_0/Q1_0 양자화에 imatrix가 강제되는지, (4) bartowski 카드가 32폭 형식만 언급한 것이 단순 생략인지 다른 제약 때문인지.
- **지시서 범위**: 범위 밖(직접 양자화). 사용자 승인이 필요하다.
- **시험하려면**:
  1. Unsloth `engram/` 폴더의 Q8_0 테이블(21.76GB, 파일명은 저장소에서 확인. IQ4_NL 파일명이 `Qwen4-35B-A3B-ngram-table-IQ4_NL.gguf_file`인 것으로 보아 같은 규칙일 것으로 추정) 또는 BF16 테이블(40.96GB)을 받는다.
  2. `llama-quantize --allow-requantize --tensor-type per_layer_token_embd=q2_0` 로 테이블만 바꾼다(Q8_0에서 재양자화하면 품질이 더 떨어질 수 있으므로 BF16 원본이 낫다).
  3. 먼저 `llama-perplexity --kl-divergence`로 UD-Q4_K_XL 본체 + {IQ4_NL, Q2_0, Q1_0} 테이블의 KLD를 비교한다(빠르고 문항을 쓰지 않음).
  4. 가능성이 보이면 같은 본체로 200문항 작은 시험. 비교 대상은 같은 본체 + IQ4_NL 테이블.
  - 예상 메모리 [추정]: 양자화 작업은 테이블 텐서 하나(BF16 약 41GB)를 읽어 처리하므로 128GB 안에 들어갈 것으로 보인다. 서버 메모리는 기존 대비 약 5.8GB(Q2_0) 감소.
- **읽은 범위**: llama.cpp 소스 3개 파일 직접 읽음. CP 논문 본문(방법·실험·부록 H) 읽음
- **상태**: 후보

## 4. Conditional Program (테이블 행 트렐리스 부호화)

- **이름과 출처**: Han, Jung, Kwak, Lee, Lee, "N-Gram Memories at Two Bits: Quantizing Lookup Tables in Large Language Models", https://arxiv.org/abs/2610.21810 (2026-10-15 v1, 2026-10-21 v3). 구현 저장소 없음.
- **한 줄 요약**: 테이블 각 행을 짧은 트렐리스 코드(QTIP의 HYB 비트시프트 트렐리스 응용) + bf16 스케일 하나로 저장하고, 요청된 행만 공유 디코더로 복원한다.
- **종류**: 테이블 압축
- **필요한 것** [확인]: 학습·보정 데이터 없음(사후 부호화). 부호화 시간: DeepSeek 4×H200 약 3.1시간, "Qwen" 4 GPU 0.83시간.
- **보고된 효과** [확인, 다른 모델]:
  - 테이블 크기: DeepSeek 202.7 → 50.7GB, Qwen 102.4 → 13.4GB, LongCat 62.8 → 8.1GB.
  - 2비트 RTN 대비 출력 KL 41%/44%/63% 감소, QTIP 2비트 대비 3~9% 감소.
  - 과제 점수(0~100): Qwen 원본 75.6 → CP 1.5비트 75.4. DeepSeek 79.8 → 79.5.
  - Qwen 퍼플렉시티: CP 2비트 4.830, CP 1.5비트 4.994(원본 4.671, RTN 2비트 5.089).
- **Qwen4에 적용할 때**: [추정] llama.cpp에 트렐리스 디코더 형식이 없어 새 ggml 형식과 커널을 구현해야 한다. 코드도 공개되지 않았다. 품질 근거로는 유용하다. "2비트 RTN과 CP의 차이"가 퍼플렉시티로 5.089 vs 4.830이므로, 항목 3(Q2_0)이 부족할 때 갈 수 있는 상한선의 참고치가 된다.
- **지시서 범위**: 범위 밖(직접 양자화, 엔진 수정)
- **시험하려면**: 지금은 할 수 없다(코드 없음, llama.cpp 미지원).
- **읽은 범위**: 본문 읽음(방법, 실험, 부록 B·C·H 일부)
- **상태**: 후보

## 5. GGUF 공간 가지치기와 순서 (양자화 후 가지치기 vs 가지치기 후 양자화)

- **이름과 출처**:
  - Jha, "Half the Experts, All the Code: One-Shot Domain Pruning of Mixture-of-Experts LLMs for Coding", https://arxiv.org/abs/2607.16721 (2026-07-18). 코드 https://github.com/anik-jha/moep (MIT, 코드 있음)
  - REAP 논문 부록 E(E2)
  - `anik-jha/Qwen4-35B-A3B-16GB-GGUF`, `sirfyyn/Qwen3.8-Flash-Next-FLE-REAP448-GGUF` 모델 카드
- **한 줄 요약**: 가지치기와 양자화를 어떤 순서로, 어떤 비율로 섞을지에 대한 근거 모음.
  - (가) 공개 양자화 GGUF에서 남길 전문가만 바이트 그대로 잘라내는 방식(양자화 → 가지치기)
  - (나) BF16 체크포인트를 가지치기한 뒤 가지치기한 모델로 새 imatrix를 만들어 양자화하는 방식(가지치기 → 양자화)
- **종류**: 조합
- **필요한 것**: (가)는 GGUF 텐서를 자르는 스크립트와 llama.cpp 안에서 전문가 점수를 모으는 수단(공개 구현 없음). (나)는 BF16 체크포인트(약 113GB), 가지치기 코드(moep는 Qwen3.6·Gemma-4만 지원), imatrix 생성, 직접 양자화.
- **보고된 효과** [확인]:
  - Half the Experts(Qwen3.6-35B-A3B, DGX Spark, llama.cpp, 코딩 70%/일반 30% 보정 2,047샘플): 같은 메모리에서 비교하면 전체 모델을 3비트 이상으로 양자화하는 편이 낫고, **가지치기는 양자화가 3비트 아래로 내려가야 할 때만 이긴다.**
    - 가지치기 50% + Q4 11.4GB: HumanEval+ 0.902, MBPP+ 0.720
    - 가지치기 50% + Q5 13.3GB: 0.915 / 0.749
    - 원본 IQ2_M 13.0GB: 0.896 / 0.730
    - 원본 Q2_K 13.5GB: 0.848 / 0.754
    - 원본 Q3_K_M 17.1GB: 0.890 / 0.775
    - 원본 Q4_K_M 22.3GB: 0.884 / 0.759
    - 비코딩 지표는 일반 대화 퍼플렉시티뿐이며 50% 유지에서 2.3배 상승. MMLU·GSM8K 같은 점수는 없음.
  - REAP 부록 E(Qwen3-30B-A3B, AWQ, **4비트 양자화 후 가지치기**), Eval+ 기준: 16비트 81.4, 16비트 50% 가지치기 78.0, 4비트 80.5, 4비트 + 50% 가지치기 77.6, 2비트 + 50% 가지치기 28.6. 결론: "4비트까지는 양자화가 가지치기보다 낫고, 그 아래로는 4비트 + 가지치기가 더 공격적인 양자화보다 낫다"(저자 스스로 예비 결과라고 함).
  - sirfyyn(Qwen3.8-Flash-Next, Qwen4 아님): IQ3_M GGUF에서 512개 중 448개를 바이트 그대로 남김. 82.0GB에서 KLD 0.080/0.086/0.185로, 같은 82.0GB의 UD-IQ3_XXS(0.091/0.091/0.229)보다 낮음. 384개로 줄이면 "훨씬 나빴다".
  - anik-jha Qwen4 16GB: (가) 방식으로 UD-Q4_K_XL에서 128개 유지, 남은 881개 텐서가 원본과 바이트 단위로 일치. 수정 없는 llama.cpp(커밋 a274a3948)에서 구동. 점수 없음. "llama.cpp가 모든 층에 같은 전문가 수를 요구해서 128로 했다"고 적음.
- **Qwen4에 적용할 때**:
  - [추정] 우리 목표(90% 유지, 최소 메모리)로 옮기면 "본체 3비트 이상 양자화 vs 4~5비트 + 50% 가지치기"의 경계가 핵심이다. 우리 측정 계획의 UD-Q3_K_XL(본체 19.36GB)과 REAP128 + Q4(본체 약 12.5GB)를 같은 테이블로 비교하면 이 경계가 Qwen4에서도 성립하는지 바로 확인할 수 있다.
  - [추정] (가)는 BF16 체크포인트가 필요 없고 수정 없는 llama.cpp에서 돌아 이 장비에 맞다. 점수 수집은 llama.cpp의 eval-callback(그래프 텐서 훅)으로 MoE 게이트 가중치와 전문가 출력을 읽어야 하며, 공개 구현은 찾지 못했다(sirfyyn의 `llama-fle-reap`은 검색으로 저장소를 찾지 못함, 다른 포크 `dai8647/llama-cpp-turboquant-experts-laguna`는 404).
  - [추정] (가)에서는 imatrix가 가지치기 전 모델 기준이다. (나)는 가지치기 후 imatrix를 다시 만든다. 두 방식을 직접 비교한 자료는 찾지 못했다.
  - [확인] 층마다 남길 전문가 수가 달라지는 방식(항목 10 EvoESAP, llm-compressor `uniform=False`)은 llama.cpp에서 쓸 수 없다고 anik-jha 카드와 "Half the Experts" 논문이 서술한다. llama.cpp 소스로 직접 확인하지는 않았다.
- **지시서 범위**: (가) 범위 안으로 볼 여지가 있다(재양자화 없이 공개 파일을 자르기만 함). 자르는 스크립트 작성과 보정 데이터 준비가 필요하다. (나) 범위 밖(직접 양자화).
- **시험하려면**: 가장 작은 시험은 공개된 `anik-jha/Qwen4-35B-A3B-16GB-GGUF`(본체 12.5GB + Unsloth IQ4_NL 테이블 11.52GB)를 200문항으로 재고, 같은 테이블의 UD-Q3_K_XL·UD-Q2_K_XL·UD-IQ2_M과 비교하는 것이다. 새 코드 없이 경계 비교가 된다. 예상 메모리 [추정]: 본체 + 테이블 약 24GB + KV·버퍼.
- **읽은 범위**: Half the Experts 본문(결과·양자화 비교) 읽음, moep README 봄. REAP 부록 E 읽음. 모델 카드 2개 읽음
- **상태**: 후보

## 6. RAZOR (대체 가능 전문가 가지치기)

- **이름과 출처**: Song, Zheng, "RAZOR: Pruning Replaceable Experts in LLMs", https://arxiv.org/abs/2609.30465 (2026-09-24 v1, 2026-09-30 v4). 코드 https://github.com/nick7nlp/RAZOR (Apache-2.0, 코드 있음. 논문 abs 페이지에는 링크가 없지만 후속 논문 2611.01133이 이 저장소를 가리킴)
- **한 줄 요약**: 전문가를 지웠을 때 남은 전문가가 그 기능을 대신할 수 있는지를 "합의 잔차"(그 전문가 출력이 원래 가중 혼합에서 얼마나 벗어나는가)로 재서, 대체 가능한 전문가부터 지운다. 순전파만 쓴다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 보정 데이터 RazorCal 2,048샘플(코딩 512, 수학·과학·중국어 STEM·지시 따르기·도구 호출·세계 지식 각 256), HF `Nickyang/RazorCal`. 학습 없음. transformers 5.x. 원본 safetensors의 양자화 메타데이터를 보존해 내보냄. 층 스트리밍 지원. 실행 시간·최대 메모리는 논문이 "측정하지 않았다"고 적음.
- **보고된 효과** [확인, Qwen3.6-35B-A3B, 9개 과제 매크로 평균]: 원본 61.6.
  - 25% 제거: REAP 59.8, RAZOR 62.1
  - 50% 제거(층당 128개): REAP 55.7, RAZOR 58.7
  - 50% 과제별(RAZOR / REAP): HumanEval+ 92.1 / 88.4, IFEval 79.3 / 73.2, SuperGPQA 49.2 / 46.3
  - 후속 논문 "Rethinking LLM Pruning via Test-Time Scaling"(https://arxiv.org/abs/2611.01133, 같은 저자): Qwen3.6-35B-A3B에서 RAZOR 50%의 정확도 유지 평균 92.8%(수학·코드 4개 과제).
- **Qwen4에 적용할 때**:
  - [확인] README가 지원한다고 적은 것은 Qwen3.5/3.6 MoE와 `qwen4_exp` 구조(Qwen3.8 Flash Next)다. Qwen4-35B-A3B의 `model_type`은 `qwen4_moe`이므로 그대로는 지원 목록에 없다.
  - [추정] 이전 세대(같은 256전문가·top-8·40층)에서 REAP보다 50%에서 약 3점 높아, REAP128 구성의 품질을 올릴 가장 유력한 후보다. 결과물은 층마다 같은 수를 남기므로 llama.cpp 제약과 맞는다.
  - [추정] `qwen4_moe` 래퍼 추가가 필요하다. BF16 약 113GB를 층 스트리밍으로 처리할 수 있는지 확인이 필요하다. 출력이 HF 체크포인트이므로 GGUF 변환과 양자화(직접 양자화)가 뒤따른다. 점수만 RAZOR로 구해 항목 5(가)처럼 공개 GGUF를 자르는 방법도 있다.
- **지시서 범위**: 점수 계산은 범위 안(학습 없음). 결과물을 만들 때 직접 양자화를 하면 범위 밖. 점수만 쓰고 공개 GGUF를 자르면 범위 안으로 볼 여지가 있다.
- **시험하려면**: (1) RAZOR 저장소에 `qwen4_moe` 지원 추가(코드 수정, 작업 폴더 안), (2) RazorCal로 점수 계산(층 스트리밍, BF16 safetensors 약 113GB 필요 또는 Q8_0 GGUF에서 llama.cpp 훅으로 같은 값을 계산), (3) 층당 128개 유지, (4) UD-Q4_K_XL GGUF에서 해당 전문가만 잘라 REAP128(anik-jha)과 같은 조건으로 200문항 비교. 받을 파일: RazorCal(HF 데이터셋), 코드 저장소, 필요 시 `Qwen/Qwen4-35B-A3B` BF16(약 113.68GB).
- **읽은 범위**: 본문 일부(Qwen3.6 결과 표) 읽음, 저장소 README 봄
- **상태**: 후보

## 7. MAN / MSAN 점수

- **이름과 출처**: Liu 외, "How to Score Experts for One-Shot MoE Expert Pruning: A Systematic Formulation and Selection Principle", https://arxiv.org/abs/2606.15716 (2026-06-14 v1, 2026-10-30 v2, EMNLP 2026 Findings). 코드 https://github.com/ZongfangLiu/unified-expert-pruning (Apache-2.0, 코드 있음)
- **한 줄 요약**: 기존 점수를 (빈도, 게이트, 활성 크기) 세 요소로 정리하고, 과제와 무관한 가지치기에는 게이트를 뺀 "선택된 토큰에서의 평균 출력 노름"(MAN) 또는 그 제곱(MSAN)이 낫다고 주장한다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 보정 데이터 약 50만 토큰(과제 무관: C4). 학습 없음. 결과는 표준 HF 체크포인트.
- **보고된 효과** [확인]: Qwen3-30B-A3B 25%, C4 보정 평균: REAP 0.619, MAN 0.707, MSAN 0.700. evol-codealpaca 보정 50%: REAP 0.614, MAN 0.627.
  - 반대 근거 [확인]: Half the Experts(Qwen3.6-35B-A3B, 코딩 보정)에서 HumanEval+ REAP 0.896 / MAN 0.884(50%), 0.787 / 0.720(25% 유지). HOPE 논문의 Qwen3.5-35B-A3B에서는 MAN이 REAP와 비슷함. sirfyyn 카드(Qwen3.8-Flash-Next)는 "같은 크기에서 REAP가 평균 활성 노름 가지치기보다 나았다"고 적음.
- **Qwen4에 적용할 때**: [추정] 보정 데이터가 일반 텍스트(C4)일 때 REAP보다 유리하다는 결과다. 우리 평가는 MMLU-Pro·KMMLU 같은 지식 문항 비중이 커서 과제 무관 설정에 가깝다. REAP와 계산 비용이 같으므로(같은 순전파에서 게이트만 빼면 됨) REAP 점수를 모을 때 함께 계산해 두면 추가 비용 없이 비교할 수 있다. `qwen4_moe`는 지원하지 않는다.
- **지시서 범위**: 범위 안(학습 없음). 결과물 생성 방식은 항목 5와 같다.
- **시험하려면**: REAP 점수 수집과 같은 실행에서 MAN 점수도 계산해 층당 128개 유지 구성을 하나 더 만든다. 추가로 받을 파일은 없다(REAP 시험과 같음).
- **읽은 범위**: 본문 일부(정의, 결과 표) 읽음, 저장소 README 봄
- **상태**: 후보

## 8. AIMER (보정 데이터 없는 가지치기)

- **이름과 출처**: Liu, Chen, Shen, Tang, Wang, Yuan, "AIMER: Calibration-Free Task-Agnostic MoE Expert Pruning", https://arxiv.org/abs/2603.18492 (2026-03-19 v1, 2026-10-30 v4, EMNLP 2026 Findings). 코드 https://github.com/ZongfangLiu/AIMER (Apache-2.0, 코드 있음)
- **한 줄 요약**: 전문가의 gate/up/down 가중치를 이은 벡터 w에 대해 ‖w‖₁ / (√N · ‖w‖₂)를 계산하고, 값이 큰 전문가를 지운다. 가중치만 본다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 보정 데이터 없음. 점수 계산 0.22~2.06초(REAP는 0.75~2.96시간). 지원 `model_type`: olmoe, ernie4_5_moe, qwen3_moe. 출력은 HF 체크포인트 + `pruned_experts.json`.
- **보고된 효과** [확인, Qwen3-30B-A3B]:
  - 50% (코드 / 창작 / 수학 / 객관식): AIMER 0.361 / 0.413 / 0.579 / 0.638, REAP 0.046 / 0.226 / 0.849 / 0.628. 이 실험의 REAP는 코드가 무너졌다(REAP 논문에서는 코드 보정 시 0.541로, 보정 데이터 차이로 보임).
  - 25%: AIMER 0.595 / 0.604 / 0.826 / 0.723, REAP 0.589 / 0.568 / 0.852 / 0.725.
- **Qwen4에 적용할 때**:
  - [추정] 가중치만 쓰므로 BF16 GGUF나 Q8_0 GGUF의 전문가 텐서를 역양자화해 점수를 계산할 수 있다. transformers 지원이 필요 없다. 이 장비에서 가장 가볍게 만들 수 있는 가지치기 기준이다.
  - [추정] 보정 데이터를 쓰지 않으므로 "보정 데이터가 평가 문항과 겹치지 않는가" 확인 부담이 없다.
  - [추정] 4비트 양자화 가중치로 점수를 계산하면 원본 가중치와 순위가 달라질 수 있다. Q8_0이나 BF16에서 계산하는 편이 안전하다.
  - 근거의 한계 [확인]: 50%에서 수학은 REAP보다 크게 낮다(0.579 vs 0.849). GSM8K가 평가에 있으므로 불리할 수 있다.
- **지시서 범위**: 범위 안(학습·보정 없음). 결과물 생성은 항목 5와 같다.
- **시험하려면**: BF16 본체 GGUF(71.85GB) 또는 Q8_0 본체(38.23GB)에서 층마다 전문가 256개의 점수를 계산하는 스크립트(새로 작성, GGUF 읽기와 역양자화), 층당 128개 유지 목록 생성, UD-Q4_K_XL에서 잘라 REAP128과 200문항 비교. 예상 메모리 [추정]: 층 하나씩 읽으면 수 GB.
- **읽은 범위**: 본문 일부(공식, 결과 표) 읽음, 저장소 README 봄
- **상태**: 후보

## 9. HOPE (전문가 상호작용을 넣은 2차 가지치기)

- **이름과 출처**: Tseng, Kaul, Zancato, Xia, Soatto, "Higher-order pruning of experts in mixture-of-experts language models", https://arxiv.org/abs/2609.18916 (2026-09-16 v1, 2026-09-29 v3). 코드는 "공개 시 배포 예정"(재현성 서술). 저장소 없음.
- **한 줄 요약**: 층마다 E×E 전문가 상호작용 행렬을 보정 데이터에서 만들고, 지울 집합을 이차 계획 문제로 고른다. REAP는 상호작용 항을 뺀 특수한 경우다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 보정 데이터(evol-codealpaca 또는 SWE-Bench Verified 궤적). 순전파 1회, REAP보다 보정 시간 6~7% 더 걸림, QP는 층당 1~2초. 학습 없음.
- **보고된 효과** [확인, Qwen3.5-35B-A3B, Tulu3 평균, 원본 48.87, evol-codealpaca 보정]: (HOPE / REAP) 25% 48.51 / 48.73, 30% 48.05 / 48.45, 40% 46.94 / 43.16, 50% 42.93 / 43.00. SWE 보정 50%: 43.89 / 42.56.
- **Qwen4에 적용할 때**: [추정] 이전 세대에서는 40%에서만 분명히 앞섰고 25%·50%에서는 REAP와 비슷하다. 코드가 없어 직접 구현해야 한다. 이 논문의 표는 오히려 "Qwen3.5-35B-A3B에서 REAP 30%까지 거의 손실 없음, 40%부터 급락"이라는 비율 선택 근거로 쓸모가 크다.
- **지시서 범위**: 범위 안(학습 없음)이나 코드 없음
- **시험하려면**: 지금은 권하지 않는다. 구현하려면 REAP 점수 수집 코드에 층별 E×E 행렬 누적과 QP 풀이를 추가해야 한다.
- **읽은 범위**: 본문 일부(방법, Qwen3.5 표) 읽음
- **상태**: 후보

## 10. EvoESAP (층별 가지치기 비율 탐색)

- **이름과 출처**: Liu, Tang, Sun, Shen, Yuan, "EvoESAP: Non-Uniform Expert Pruning for Sparse MoE", https://arxiv.org/abs/2603.06003 (2026-03-06 v1, 2026-04-11 v2). 코드 https://github.com/ZongfangLiu/EvoESAP (Apache-2.0, 코드 있음)
- **한 줄 요약**: 층 안의 순위(REAP 등)는 고정하고, 전체 예산 아래에서 층마다 지울 수를 진화 탐색으로 정한다. 평가 지표는 교사 강제 방식의 "추측 디코딩 수락률" 근사(ESAP).
- **종류**: 전문가 가지치기
- **필요한 것** [확인]: 순위 보정 1,024샘플(evol-codealpaca), 탐색 64샘플(tulu-3-sft-personas-math). Qwen3-30B 25% 탐색 2×L40S 5.2시간.
- **보고된 효과** [확인, Qwen3-30B-A3B, 코드 / WildBench / 수학 / 객관식]: REAP 25% 균일 0.629 / 0.565 / 0.847 / 0.706 → 탐색 0.625 / 0.588 / 0.861 / 0.704. REAP 50% 균일 0.585 / 0.299 / 0.835 / 0.596 → 탐색 0.595 / 0.267 / 0.830 / 0.585. REAP와 함께 쓰면 이득이 작다. 빈도 기준 50%에서는 크게 오른다.
- **Qwen4에 적용할 때**: [확인] README는 "상위 vLLM은 층별 전문가 수가 다른 체크포인트를 지원하지 않는다"고 적었다. anik-jha 카드는 llama.cpp도 같은 수를 요구한다고 적었다. [추정] 층마다 수가 다르면 GGUF로 돌릴 수 없으므로 이 장비의 측정 경로와 맞지 않는다.
- **지시서 범위**: 범위 안(학습 없음)이나 결과물을 llama.cpp에서 못 돌림
- **시험하려면**: llama.cpp가 층별 전문가 수를 지원하지 않는 한 시험할 수 없다.
- **읽은 범위**: 본문 일부(방법, Qwen3 표) 읽음, 저장소 README 봄
- **상태**: 후보

## 11. REAM (전문가 병합)

- **이름과 출처**: Jha, Hashemzadeh, Pasand, Parviz, Lee, Knyazev, "REAM: Merging Improves Pruning of Experts in LLMs", https://arxiv.org/abs/2604.04356 (2026-04-06). 코드 https://github.com/SamsungSAILMontreal/ream (MIT, 코드 있음. `qwen3_5.py` 포함)
- **한 줄 요약**: REAP 점수로 중심 전문가를 고르고, 비슷한 전문가를 뉴런 정렬 후 가중치 평균으로 합친다. 층을 합친 뒤 다음 층의 활성을 다시 계산한다.
- **종류**: 전문가 병합
- **필요한 것** [확인]: 보정 512토큰 × 3,072시퀀스(C4, NuminaMath, The-Stack-Smol 혼합). Qwen3-30B-A3B 기준 약 1~1.5시간, VRAM 약 30GB. 학습 없음.
- **보고된 효과** [확인]:
  - REAM 논문(Qwen3-30B-A3B-Instruct-2507, 생성 평균, 원본 70.9): 25% REAM 69.8 vs REAP 68.6(각자 최적 혼합). 50% 표에서는 REAP 최고 62.8, REAM 최고 60.7.
  - 반대 근거 "Prune, Don't Merge"(https://arxiv.org/abs/2611.12240, 2026-11-09, 코드 없음): Qwen3-30B 생성 유지율 25% REAP 93.6% vs REAM 62.5%, 50% 70.3% vs 51.8%(다국어 실무 과제). 영어 위주 보정에서 비영어 품질 차이가 컸음.
- **Qwen4에 적용할 때**: [추정] 병합은 새 가중치를 만들므로 공개 GGUF를 바이트 그대로 자르는 방식(항목 5(가))을 쓸 수 없고 반드시 다시 양자화해야 한다(REAP 논문도 병합은 양자화 스케일을 맞춰야 해서 결합이 어렵다고 적음). 근거가 서로 엇갈리고, 우리 평가에 한국어(KMMLU)가 있어 "Prune, Don't Merge"의 다국어 결과가 더 가깝다. `qwen4_moe`는 지원하지 않는다.
- **지시서 범위**: 범위 밖(직접 양자화 필요)
- **시험하려면**: BF16 체크포인트(약 113GB) + 코드 수정 + GGUF 변환·양자화가 필요하다. 지금은 권하지 않는다.
- **읽은 범위**: REAM 본문 일부 읽음, 저장소 README 봄. Prune, Don't Merge 본문 일부 읽음
- **상태**: 후보

## 12. APEX (층 위치·역할별 혼합 정밀도 GGUF)

- **이름과 출처**: LocalAI 블로그 "APEX" (https://localai.io/blog/apex-moe-quantization/, 2026-04-10, Ettore Di Giacinto). 코드 https://github.com/localai-org/apex-quant (MIT, 코드 있음. `mudler/apex-quant`에서 넘어감)
- **한 줄 요약**: 라우팅 전문가는 공격적으로(가운데 층은 Q3_K~IQ2_S, 가장자리 5층은 Q6_K), 공유 전문가는 Q8_0 이상, 어텐션·SSM은 Q6_K로 두는 규칙 기반 텐서별 배분. 수정 없는 `llama-quantize` 셸 스크립트로 만든다.
- **종류**: 양자화(혼합 정밀도)
- **필요한 것** [확인]: F16 GGUF, 빌드된 llama.cpp. I-변형은 내장 보정 세트(대화·코드·추론·도구 호출, 위키 제외)로 imatrix를 만든다. 기본 설정은 40층 모델이고, 다르면 `NUM_LAYERS`로 바꾼다.
- **보고된 효과** [확인, Qwen3.5-35B-A3B, F16 64.6GB, PPL 6.537]:
  - APEX Compact 16.1GB: PPL 6.783, KL 0.0469, HellaSwag 82.5%
  - APEX Mini 12.2GB: PPL 7.088, KL 0.0870, HellaSwag 81.0%
  - bartowski IQ2_M 11.3GB: PPL 7.303, KL 0.1113, HellaSwag 80.3%
  - Unsloth UD-Q4_K_XL 20.7GB: PPL 6.554, KL 0.0097
  - 저자 관찰: MoE 전문가에서는 IQ 형식이 K-quant보다 못했다.
- **Qwen4에 적용할 때**: [추정] Qwen4도 40층이라 기본 설정의 층 수가 맞는다. 다만 Qwen3.5와 텐서 이름이 같은지, QSA·PLE·다중 잔차 게이트 텐서를 스크립트가 어떻게 다루는지는 확인하지 않았다. 테이블에는 적용되지 않는다(본체만). Qwen4용 공개 APEX 파일은 검색에서 찾지 못했다.
- **지시서 범위**: 범위 밖(직접 양자화)
- **시험하려면**: BF16 본체 GGUF(Unsloth `BF16/`, 71.85GB) 받기 → APEX 스크립트로 Compact·Mini 수준 생성(이 장비 CPU로 수십 분~수 시간 [추정]) → 같은 IQ4_NL 테이블로 UD-Q2_K_XL·UD-IQ2_M과 200문항 비교. 예상 메모리 [추정]: 양자화 중 BF16 파일 mmap + 출력.
- **읽은 범위**: 블로그 읽음, 저장소 README 봄
- **상태**: 후보

## 13. 전문가별 비트 배분 (hot/cold, AlphaQ 등)

- **이름과 출처**:
  - Martin Alderson 블로그 "Expert-aware quantisation: near-Q4 quality at near-Q2 size?" (https://martinalderson.com/posts/expert-aware-quantisation/, 2026-06-22). 코드·패치 공개 안 함
  - Yang 외, "AlphaQ: Calibration-Free Bit Allocation for Mixture-of-Experts Quantization", https://arxiv.org/abs/2606.04980 (2026-06-03). 코드 https://github.com/Superone77/AlphaQ (코드 있음, 라이선스 파일 없음)
- **한 줄 요약**: 자주 쓰는 전문가는 높은 비트, 드문 전문가는 낮은 비트로 둔다(Alderson). AlphaQ는 가중치 스펙트럼 꼬리 지수(PL_Alpha_Hill)로 행렬별 중요도를 매기고 정수 계획으로 1~4비트를 배분한다(보정 데이터 없음, 이후 GPTQ).
- **종류**: 양자화(전문가별 혼합 정밀도)
- **보고된 효과** [확인, 다른 모델]:
  - Alderson(Qwen3.6-35B-A3B, C++ 코드 퍼플렉시티, CPU): 균일 Q4 20GB 1.582, Q4-hot/Q2-cold(프로파일) 14GB 1.635, 같은 구성(무작위 선택) 1.684, 균일 Q2 13GB 2.103. 무작위로 64개만 높은 비트로 둬도 Q2→Q4 격차의 약 80%를 회복.
  - AlphaQ(Qwen3-30B-A3B, 2.5비트, WikiText2 PPL / 5과제 평균): 균일 10.29 / 68.76, AlphaQ 9.27 / 69.56, BF16 8.71 / 72.84. 저자는 전문가 단위보다 행렬 단위 배분이 낫다고 보고.
- **Qwen4에 적용할 때**:
  - [확인] GGUF는 층마다 모든 전문가를 하나의 텐서(`ffn_*_exps`)로 쌓아 한 형식으로 저장한다(Qwen3.6 GGUF 텐서 목록 검색 결과, Alderson이 llama.cpp 패치를 따로 만들어야 했다는 서술). [추정] 전문가별 비트는 수정 없는 llama.cpp에서 불가능하다. 층·텐서 단위 배분은 `--tensor-type` 정규식으로 할 수 있으며, 이 경우 항목 12(APEX)와 같은 범주가 된다.
  - [추정] Alderson 결과의 "무작위로도 80% 회복"은 이득의 대부분이 단순히 평균 비트를 올린 데서 왔을 가능성을 시사한다.
- **지시서 범위**: 범위 밖(직접 양자화 + llama.cpp 수정)
- **시험하려면**: 전문가별 비트는 llama.cpp 수정이 필요해 권하지 않는다. AlphaQ의 점수를 층·텐서 단위로 모아 `--tensor-type` 파일로 바꾸는 변형은 가능하나 근거가 없다.
- **읽은 범위**: Alderson 블로그 읽음. AlphaQ 본문 일부 읽음, 저장소 README 봄
- **상태**: 후보

## 14. GSQ (GGUF K-quant 재최적화)

- **이름과 출처**: Dadgarnia 외, "GSQ: Highly-Accurate Low-Precision Scalar Quantization for LLMs via Gumbel-Softmax Sampling", https://arxiv.org/abs/2604.18556 (2026-04-20, v3 2026-11-10, NeurIPS 2026). 코드 https://github.com/IST-DASLab/GSQ (Apache-2.0, 코드 있음)
- **한 줄 요약**: 격자 할당과 그룹 스케일을 Gumbel-Softmax 완화로 블록 단위 재구성 오차를 줄이도록 최적화한다. 기존 GGUF K-quant 파일을 시작점으로 써서 같은 형식으로 되돌릴 수 있다.
- **종류**: 양자화(저비트 품질 보존)
- **필요한 것** [확인]: 보정 기본 4,096시퀀스 × 4,096토큰. Lion 옵티마이저, 블록마다 10~20 에폭. 8×H200 기준 Llama-3.1-8B 10시간, 70B 68시간. README: Hopper 위주로 시험, 8B는 80GB GPU 1장.
- **보고된 효과** [확인]:
  - Qwen3-8B GGUF(AIME25, GPQA Diamond, MMLU-Pro 평균): Q2_K Unsloth 50.03 → GSQ 56.28, Q3_K_M 60.52 → 61.61.
  - Qwen3.6-35B-A3B 2비트 GSQ(GGUF 아님, vLLM 형식, 부록 D): 원본 87.35, OpenThoughts 보정 79.05, 혼합 보정 81.60(약 93% 유지).
- **Qwen4에 적용할 때**: [추정] 경사 기반 최적화를 장시간 돌려야 하므로 "학습"으로 볼 여지가 크다. 이 장비(GB10 1개)에서 35B MoE를 처리하는 데 걸리는 시간은 논문 수치로 보아 수십~수백 시간이다. Qwen4 지원과 IQ 형식 지원은 명시되지 않았다. 공개 Qwen4 GSQ 파일은 찾지 못했다(컬렉션에 Qwen3.6-35B-A3B-2Bit-GSQ만 있고 vLLM 전용).
- **지시서 범위**: 범위 밖(직접 양자화. 경사 최적화가 학습에 해당하는지는 사용자 판단)
- **시험하려면**: 지금은 권하지 않는다. 공개 Qwen4 GSQ GGUF가 나오면 공개 파일로 시험할 수 있다.
- **읽은 범위**: 본문 읽음(방법, 부록 D·E·G.4·J·K), 저장소 README·HF 컬렉션 봄
- **상태**: 후보

## 15. 층 제거 (`--prune-layers`)

- **이름과 출처**: llama.cpp `tools/quantize/README.md`의 `--prune-layers`("prune (remove) the layers in the list"). 효과 근거는 Song, Zheng, "Rethinking LLM Pruning via Test-Time Scaling", https://arxiv.org/abs/2611.01133 (2026-10-31)
- **한 줄 요약**: 디코더 층을 통째로 지운다.
- **종류**: 구조 축소
- **보고된 효과** [확인, Qwen3.6-35B-A3B]: 같은 50% 수준에서 전문가 가지치기(RAZOR)는 문제 커버리지 약 100% 유지, FFN 폭 축소 48.4%, 층 제거 약 9.4%. 층 60% 제거 시 AIME pass@512가 0. 결론: MoE에서는 층 제거가 가장 나쁘다.
- **Qwen4에 적용할 때**: [추정] Qwen4는 DeltaNet 3층 + QSA 1층의 4층 주기, 3번째 층에만 붙은 PLE, 4개 잔차 스트림 구조여서 층을 지우면 llama.cpp 그래프의 층 종류 판단이 어긋날 수 있다. 층 하나가 본체의 약 2.5%라 절감 대비 위험이 크다.
- **지시서 범위**: 범위 밖(직접 양자화 도구로 새 파일 생성)
- **시험하려면**: 권하지 않는다.
- **읽은 범위**: llama.cpp README 읽음, 논문 본문 일부 읽음
- **상태**: 후보

## 16. 전문가 부분공간 공유·폭 축소 (GS-MoE)

- **이름과 출처**: Cary 외, "GS-MoE: Training-Free MoE Compression via Groupwise Subspace Sharing and Pruning", https://arxiv.org/abs/2610.32009 (2026-10-23). 코드 https://github.com/cbacary/GS-MoE (저장소 링크만 확인, 열어 보지 않음)
- **한 줄 요약**: 전문가 묶음이 공유하는 저랭크 부분공간과, Nyström 근사로 전문가 안의 중간 폭을 줄이는 방법을 함께 쓴다. 층별 예산은 경사 없는 중요도로 배분.
- **종류**: 구조 축소(저랭크 분해)
- **보고된 효과** [확인, 초록]: DeepSeek-MoE-16B-Base에서 전체 파라미터 60% 감소 시 평균 추론 성능 약 90% 유지(D²-MoE 73%).
- **Qwen4에 적용할 때**: [추정] 공유 부분공간 구조는 llama.cpp에 없는 연산 구조라 엔진 수정이 필요하다. 전문가 중간 폭만 줄이는 부분은 GGUF의 텐서 모양만 바뀌므로 가능할 수도 있으나, 위 항목 15의 논문에서 Qwen3.6의 FFN 폭 축소는 전문가 가지치기보다 훨씬 나빴다.
- **지시서 범위**: 범위 밖(직접 양자화, 엔진 수정 가능성)
- **시험하려면**: 권하지 않는다.
- **읽은 범위**: 초록만 읽음
- **상태**: 후보

## 17. 공개 가지치기본 + 복원 어댑터 (anik-jha 10GB)

- **이름과 출처**: `anik-jha/Qwen4-35B-A3B-10GB-GGUF` (https://huggingface.co/anik-jha/Qwen4-35B-A3B-10GB-GGUF)
- **한 줄 요약**: Unsloth UD-Q4_K_XL에서 REAP 점수 상위 64개 + 복원 전문가 2개(층당 66개)만 남기고, 층 단위로 학습한 저랭크 보정 어댑터(약 0.6GB)를 `--lora-scaled`로 붙인다.
- **종류**: 조합(가지치기 + 복원 학습)
- **필요한 것** [확인]: 공개 파일(본체 7.6GB, 어댑터 0.6GB, Unsloth IQ4_NL 테이블). 수정 없는 llama.cpp(Qwen4 지원 PR #33626, 커밋 a274a3948), `--ple` 필수, `-lm mmap -lzm on`.
- **보고된 효과** [확인]: DGX Spark에서 32K, 어댑터 포함 GPU 메모리 8.8GB(가지치기 안 한 Unsloth 23.1GB). 어댑터는 보류 텍스트에서 층 출력 오차를 중앙값 33% 줄임. 벤치마크 점수 없음("측정 중"). LiveCodeBench 연습 4문제 중 3문제 해결, 1문제는 반복으로 중단.
- **Qwen4에 적용할 때**: [추정] 층당 66개(약 26% 유지)는 이전 세대 결과(Half the Experts의 25% 유지 HumanEval+ 0.787 vs 원본 0.890, 코딩 외 성능은 더 크게 하락)로 보아 지식 문항(MMLU-Pro, KMMLU) 90% 유지가 어려울 가능성이 높다. 카드가 반복을 끊는 `redraw.py`를 권하는데, 우리 평가 파이프라인에는 넣을 수 없다.
- **지시서 범위**: 범위 밖(학습 필요: 복원 어댑터와 복원 전문가가 학습됨). 공개 파일을 쓰는 것이므로 우리가 학습하지는 않지만, "회복 학습"의 결과물을 쓰는 것이라 사용자 판단이 필요하다.
- **시험하려면**: 본체 GGUF(약 8.19GB, HF 표기)와 어댑터 GGUF(0.6GB)를 받아 `--lora-scaled`를 추가한 서버로 200문항. 서버 인자가 바뀌므로 고정 설정 예외 승인도 필요하다.
- **읽은 범위**: 모델 카드 읽음
- **상태**: 후보

---

## 2026-12-17 추가 (q4-research): 가지치기 유지율 조사

자세한 근거와 비교 표는 `research/pruning_retention_options.md`에 있다. 아래 항목은 그 요약이다. 모든 자료는 요약 도구를 거쳐 읽었다.

## 18. GGUF에서 전문가 점수 수집 → 바이트 자르기

- **이름과 출처**
  - llama.cpp `tools/imatrix/imatrix.cpp`(https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/imatrix/imatrix.cpp)
  - llama.cpp `src/llama-graph.cpp`의 `build_moe_ffn` 콜백 이름
  - 사례 카드: `ivanessalingren/Qwen4-35B-A3B-REAP192-MTP-GGUF`(imatrix 기반), `alessiomercurio/Mercury-mini-V1`(cb_eval REAP), 블로그 https://andrasivanyi.com/en/blog/aemie-moe-experiment (2026-05-28, Qwen3.6 빈도)
  - 참고 구현: `yanyu03/qwen4-224-expert-prune`(자르기 스크립트)
- **한 줄 요약**: 이미 받은 Q8_0/BF16 GGUF를 llama.cpp로 돌려 층·전문가별 통계를 모아 순위를 매기고, UD 양자화본에서 남길 전문가만 바이트 그대로 잘라낸다. 원본 113GB가 필요 없다.
- **종류**: 전문가 가지치기
- **필요한 것** [확인]
  - `llama-imatrix`는 `MUL_MAT_ID`마다 전문가별 선택 횟수(`.counts`)와 입력 제곱합(`.in_sum2`, 모양: 입력 폭 × 전문가 수)을 GGUF로 저장한다. 라우터 가중치는 기록하지 않는다.
  - 진짜 REAP 점수(게이트 × 출력 노름)는 `cb_eval` 도구를 새로 써야 한다. 그래프의 `ffn_moe_argsort`, `ffn_moe_topk`, `ffn_moe_weights_norm`을 읽는다.
  - 블로그 경고: `ffn_moe_topk`는 비연속 뷰라서 연속 메모리로 읽으면 결과가 틀린다.
- **보고된 효과** [확인]
  - Qwen3.6-35B-A3B 빈도 기준 PPL: 8.82 → 224개 8.83(+0.12%), 192개 8.92(+1.13%), 128개 9.33(+5.83%). 블로그.
  - Qwen4 192(ivanessalingren, imatrix × down 열 노름): Q8_0 기준 WikiText-2 PPL 7.5200 → 7.6334, 러시아어 위키 6.2034 → 6.2557.
  - Qwen4 176(Mercury-mini, cb_eval REAP, 영어 보정): 247문항 85.8% → 83.4%, MMLU-Pro 50문항 78.0% → 70.0%.
- **Qwen4에 적용할 때**
  - [확인] 수정 없는 llama.cpp에서 바이트 자르기 결과물이 돈다(anik-jha, Mercury-mini).
  - [추정] imatrix 경로는 코드 수정이 없고, Q8_0 구동 메모리(측정 최대 76.2GB) 안에 든다.
  - [추정] 묶인 `gate_up_exps`와 MTP 블록(층 40) 처리를 자르기 스크립트에 넣어야 한다.
  - [추정] 보정 텍스트에 채팅 템플릿을 적용할지 정해야 한다.
- **지시서 범위**: 범위 안(학습·재양자화 없음). 보정 데이터 선택은 항목 19.
- **시험하려면**: 보정 텍스트로 Q8_0에 `llama-imatrix`를 돌린다 → 층별 순위 → UD 파일 자르기 → KLD 선별 → 200문항. 받을 파일은 보정 데이터뿐이다.
- **읽은 범위**: imatrix 소스 전체, llama-graph.cpp 앞 10만 자, 카드 3개, 블로그 전체
- **상태**: 후보

## 19. 한국어 혼합 보정 데이터

- **이름과 출처**
  - Rasymas & Kvedaras, "English Calibration Erodes Lithuanian in Expert-Pruned Mixture-of-Experts Language Models", https://arxiv.org/abs/2611.07654 (2026-11-05, v2 11-06, 프리프린트). 코드는 요청 시 제공.
  - 보조: Salim 외, https://arxiv.org/abs/2610.15578 (2026-10-11)
- **한 줄 요약**: 보정에 평가 대상 언어(한국어)를 섞어, 그 언어가 집중적으로 쓰는 전문가가 지워지지 않게 한다.
- **종류**: 전문가 가지치기(보정 데이터)
- **필요한 것**: 한국어 일반 텍스트. 후보 [확인]:
  - `wikimedia/wikipedia` `20231101.ko`: 648k행, cc-by-sa-3.0/gfdl
  - `HuggingFaceFW/fineweb-2` `kor_Hang` test 분할: 54MB, odc-by
  - 영어·중국어 일반 혼합으로 `Nickyang/RazorCal`: 2,048표본, 8.37MB, 출처별 조건
- **보고된 효과** [확인, Qwen3-30B·Qwen3.6-35B·Gemma-4·GLM-4.7-Flash, REAP]
  - 영어 보정 25% 제거에서 리투아니아어−영어 Belebele 격차 +23.5pp, 혼합 보정은 +5.6pp.
  - 혼합−영어 보정 차이: 리투아니아어 Belebele +22.5pp, 영어 +1.4pp.
  - 마지막 층들에서 리투아니아어는 선택의 55~72%를 상위 8개 전문가에 보낸다(영어 19~39%).
  - 반대 근거: gpt-oss-20b에서는 영어 보정이 7개 고자원 언어로 잘 옮겨 갔다(2610.15578, 한국어 없음).
- **Qwen4에 적용할 때**
  - [추정] 우리 REAP128 측정(코드 위주 보정)의 KMMLU 0, 한글 비율 0, 반복 붕괴가 이 논문의 실패 양상(영어로 바뀜, 끝내지 못함)과 같다.
  - [추정] 한국어 웹 텍스트에는 KMMLU 기출 문항이 섞여 있을 수 있어 평가 문항과 n-gram 겹침 검사가 필요하다.
- **지시서 범위**: 학습에 쓰지 않고 선택 통계에만 쓴다. 다만 "도메인 데이터 사용" 제외에 닿는지는 사용자 판단이 필요하다.
- **시험하려면**: 항목 18과 같은 실행에서 보정만 바꾼다. 비교군은 같은 기준·같은 K의 한국어 없는 보정 목록이다.
- **읽은 범위**: 2611.07654 HTML 앞 10만 자(방법·결과·권고), 2610.15578 HTML 본문, 데이터 카드 3개
- **상태**: 후보

## 20. 덜 자르기 (K=224/192) + KL·top-1 선별, 저비트 바탕에 얹기

- **이름과 출처**: 비율별 근거는 항목 6(RAZOR 표), 9(HOPE 표), E2(REAP), 18(블로그), 19(리투아니아어 논문). 선별 기준은 Bonsai·Privoid 카드의 KLD/top-1 보고 방식. 이 조합을 쓴 공개 방법은 찾지 못했다.
- **한 줄 요약**: 25% 안팎만 제거한 후보 여러 개를 문항을 쓰지 않는 KLD·top-1 일치로 먼저 거르고, 통과한 것만 200문항으로 잰다.
- **종류**: 조합
- **필요한 것**: 항목 18의 순위, `llama-perplexity --kl-divergence-base/--kl-divergence`(본체 도구), 보류 텍스트(한국어·영어)
- **보고된 효과** [확인, 다른 모델]
  - Qwen3.6 RAZOR 25% 제거: 62.1(원본 61.6).
  - Qwen3.5 REAP 30% 제거: 48.45(원본 48.87), 40% 제거: 43.16.
  - 리투아니아어 논문: 25%→50%에서 24개 설정 중 최소 21개가 유의하게 나빠짐.
- **Qwen4에 적용할 때** [추정]
  - 테이블(11.52GB)이 고정이라, 지금 가장 작은 UD-IQ1_S(21.3GB, 유지율 0.9658)보다 작아지려면 본체가 9.8GB 아래여야 한다.
  - 4비트 바탕에서 K=192면 약 30GB로 이득이 없다. UD-IQ2_XXS·UD-IQ1_S 바탕에서 K=224/192여야 약 19~21GB가 된다(전문가 비율 0.85 가정).
  - 저비트와 가지치기의 손실이 어떻게 겹치는지는 Qwen4 자료가 없다.
- **지시서 범위**: 범위 안(재양자화 없음)
- **시험하려면**: UD-IQ2_XXS·UD-IQ1_S에서 K=224/192를 자르고, KLD를 원래 파일과 비교한다. 기준을 통과한 것만 200문항. 새 다운로드는 없다(보정·보류 텍스트 제외).
- **읽은 범위**: `pruning_retention_options.md` 0절, 1.1절 참고
- **상태**: 후보

## 21. 공개 Qwen4 192/176 선택 목록 재사용

- **이름과 출처** [확인, 모두 개인 저장소]
  - `swarmagents/Qwen4-35B-A3B-Bonsai-GGUF`: 192, `reap192_keep_set.json`, 보정 내용 비공개
  - `Privoid-ai/Qwen4-35B-A3B-12GB-VRAM-GGUF`: 192, `kept_experts.json`, 코딩·도구 호출 1.4M토큰
  - `alessiomercurio/Mercury-mini-V1`: 176, 영어 ChatML 890표본, 목록 공개 여부 서술 없음
  - `ivanessalingren/Qwen4-35B-A3B-REAP192-MTP-GGUF`: 192, 러시아어 포함, 목록 공개 서술 없음
- **한 줄 요약**: 남이 고른 목록 JSON만 받아 우리 UD 파일을 자른다.
- **종류**: 전문가 가지치기
- **필요한 것**: JSON 하나(수 kB~수십 kB 추정, 사용자 승인 필요), 자르기 스크립트
- **보고된 효과** [확인]
  - Bonsai: 평균 KLD 0.14080, top-1 92.66%, 자체 40문항 38/40.
  - Privoid: 코드·도구 평균 80.5 → 65.4(IQ2_S 양자화 포함). "다국어 산문이 더 크게 나빠진다"(wiki KLD 1.345).
- **Qwen4에 적용할 때**: [추정] 한국어 보존 근거가 있는 목록이 없다. 우리 실패(한국어 붕괴)를 되풀이할 위험이 크다.
- **지시서 범위**: 범위 안(공개 파일 사용, 개인 저장소라 승인 필요)
- **시험하려면**: Bonsai 목록으로 UD-IQ2_XXS를 자르고 KLD 비교 → 200문항.
- **읽은 범위**: 카드 4개 전체
- **상태**: 후보

## 22. 가지치기 뒤 MoE 출력 스케일 보정 (Watch Your Norms α)

- **이름과 출처**
  - Ebing & Glavaš, "Watch Your Norms: On Test-Time Expert Reduction in Multilingual MoEs", https://arxiv.org/abs/2612.13386 (2026-12-08, EMNLP 2026). 코드 링크 없음.
  - llama.cpp 이슈 #34540(2026-12-13, 열림, PR 없음)
- **한 줄 요약**: top-k를 줄였을 때 MoE 출력에 전역 상수 α 또는 토큰별 α(남은 확률 합 ÷ 원래 top-k 확률 합)를 곱한다.
- **종류**: 가지치기 뒤 보정
- **보고된 효과** [확인, Qwen3.5-35B-A3B, top-k 4]: 92.2% → 98.1%(Global α) / 98.2%(Token α). 한국어 r=2: 55.5% → 93.2% / 93.3%.
- **Qwen4에 적용할 때**
  - [확인] 논문은 정적 가지치기를 시험하지 않았다.
  - [추정] Qwen4는 top-k 재정규화로 학습됐고, 바이트 자르기본은 남은 전문가 중 8개를 재정규화해 쓰므로 이미 학습 규칙과 맞는다(근거: 2610.41366 표 1, 2611.05804 초록). 이득이 작을 수 있다.
  - [추정] Token α는 지운 전문가의 라우터 행을 보존해야 하므로 llama.cpp 수정이 필요하다.
- **지시서 범위**: 범위 안(학습 없음)이나 엔진 수정이 필요하다
- **시험하려면**: llama.cpp에 스케일 옵션을 넣는 수정(이슈 작성자 포크 +83/−29줄 참고). 지금은 권하지 않는다.
- **읽은 범위**: HTML 앞 10만 자, 이슈 페이지
- **상태**: 후보

## 23. 지운 전문가 자리 대체 연산

- **이름과 출처**
  - Ali 외, "What We Keep of What We Forget: Replacement Operators and Routing Semantics in Training-Free MoE Expert Pruning", https://arxiv.org/abs/2610.41366 (2026-10-30, 프리프린트, 코드 없음)
  - GEAR, https://arxiv.org/abs/2611.20616 (2026-11-16, 초록만, 코드 없음)
- **한 줄 요약**: 라우터가 지운 전문가를 고를 때, 그 자리에 평균 출력 상수(MoNE)나 저랭크 근사(tilted novice)를 넣거나, 남은 전문가로 보낸다(슬롯 재매핑).
- **종류**: 가지치기 뒤 보정
- **보고된 효과** [확인, OLMoE·DeepSeek-V2-Lite·Moonlight·Granite]
  - tilted novice: 50% 제거에서 상수 대비 OLMoE +3.45, Moonlight +1.37.
  - 슬롯 재매핑 류: 학습 척도 재배정을 넘지 못함.
  - 재정규화로 학습된 라우터에서는 재정규화 재배정이 50%에서 더 낫다(Moonlight +1.68, Granite +2.08).
- **Qwen4에 적용할 때**: [추정] 모두 llama.cpp 그래프 수정과 원래 라우터 행이 필요하다. 근거 모델이 작다.
- **지시서 범위**: 범위 안(학습 없음)이나 엔진 수정
- **시험하려면**: 권하지 않는다.
- **읽은 범위**: 2610.41366 HTML 앞 10만 자(표 1, 표 4), GEAR 초록
- **상태**: 후보

## 24. 전문가 디스크 지연 적재

- **이름과 출처**
  - llama.cpp server README의 `--lazy-mode`("on-demand reading of certain tensors, for example per-layer embeddings")
  - `--moe-cache-mib`(PR #29887, 2026-10 병합)
  - Discussion #23324(Metal PoC, 포크, 병합 안 됨)
- **한 줄 요약**: 드물게 쓰는 전문가를 메모리에 두지 않고 디스크에서 필요할 때 읽는다.
- **종류**: 메모리 배치(런타임)
- **보고된 효과** [확인, 다른 장비]: Qwen3-30B-A3B Q6_K, M3 Pro에서 슬롯 64개일 때 고정 메모리 27.2 → 16.1GiB, 속도 38.1 → 27.5 tok/s(#23324).
- **Qwen4에 적용할 때**
  - [확인] `--lazy-mode`가 전문가 텐서에 적용된다는 서술은 없다. `--moe-cache-mib`는 CPU 쪽 전문가를 GPU 메모리에 캐시하는 기능이다.
  - [추정] 통합 메모리인 DGX Spark에서는 이득이 불분명하다. Qwen3.6에서 죽은 전문가가 0개였던 점으로 보아, 전체 문항 동안 대부분의 전문가가 읽힐 것이다. 서버 인자 변경이라 고정 설정 예외 승인도 필요하다.
- **지시서 범위**: 고정 설정 변경(승인 필요)
- **시험하려면**: 권하지 않는다.
- **읽은 범위**: README 앞 10만 자, PR·Discussion 페이지
- **상태**: 후보

## 기존 항목 갱신 (2026-12-17)

- **E2 (REAP)**: [확인] Qwen4의 다른 가지치기본 수치를 찾았다(항목 18, 21). 한국어 수치가 있는 Qwen4 가지치기본은 찾지 못했다. 우리 측정 REAP128(코드 위주 보정)의 유지율은 0.6921이다(`results/observations.md`).
- **항목 7 (MAN)**: [확인] ivanessalingren의 GGUF 점수 `sqrt(Σ_j in_sum2[e,j]·‖W_down[e,:,j]‖²)`는 게이트 없는 출력 노름의 근사라 MAN 계열에 가깝다. [추정] imatrix 출력만으로 계산할 수 있다(항목 18).
- **항목 10 (EvoESAP)**: [확인] 2026-12-17 검색에서도 llama.cpp에 층별 전문가 수를 받는 변경은 찾지 못했다.
- **항목 11 (REAM)**: [확인] 같은 저자 계열이 아닌 PRIME(https://arxiv.org/abs/2610.13982, 2026-09-23, 초록만, 코드 없음)이 가지치기와 병합을 하나의 정수계획으로 푼다. Qwen3-30B-A3B와 Qwen3.5-122B-A10B 결과가 있다고 초록에 적혀 있다. 판단은 바뀌지 않는다.
- **항목 13 (전문가별 비트)**: 변화 없음. GGUF에서 전문가별로 형식을 다르게 줄 수 없다는 판단을 유지한다.

---

## 추천 순서 (의견, 채택은 지휘)

1. **항목 5의 경계 비교: 공개 `anik-jha/Qwen4-35B-A3B-16GB-GGUF`(REAP128, 본체 12.5GB)를 UD-Q3_K_XL·UD-Q2_K_XL·UD-IQ2_M과 같은 IQ4_NL 테이블로 200문항 비교.** 새 코드나 직접 양자화 없이 공개 파일만으로 "가지치기 + 4비트 vs 3비트 이하 양자화"의 경계를 Qwen4에서 확인할 수 있다. 이전 세대(Qwen3.6-35B-A3B, 같은 DGX Spark)에서는 "3비트 아래로 내려가야 할 때만 가지치기가 이긴다"는 결과가 있어, 이 비교 하나로 이후 가지치기 투자 여부를 정할 수 있다.

2. **항목 3: 테이블을 Q2_0(약 5.8GB)으로 재양자화.** 4비트 이하 구성에서 테이블이 전체의 3분의 1~절반이라 절감 폭(약 5.8GB)이 본체를 한 단계 낮추는 것보다 크다. llama.cpp 소스에 형식·역양자화·양자화 선택지가 모두 있어 엔진 수정 없이 될 가능성이 있다. 다른 해시 테이블 모델에서 2비트 RTN의 손실은 테이블 제거보다 훨씬 작았다. 직접 양자화이므로 승인이 필요하다. 먼저 KLD로 걸러 문항을 쓰지 않고 판단할 수 있다.

3. **항목 1: 테이블 디스크 mmap 배치(설정 변경).** 파일과 점수는 그대로이고 상주 메모리만 최대 약 11.5GB 줄 수 있다. 다만 효과가 "메모리 사용량" 정의(`free` used인지 RSS인지)에 달려 있고 고정 설정을 바꾸는 일이다. 시험보다 먼저 지휘·사용자가 측정 정의를 정해야 한다. 정의가 정해지면 모든 구성에 공통으로 적용할 수 있다.

4. **항목 2: bartowski 공개 GGUF(같은 크기대 비교).** 범위 안(공개 파일)이고 바로 시험할 수 있다. 모델별 계산 레이아웃이 표준 레이아웃 대비 Q3_K_M에서 KLD를 0.28배로 줄였다는 자체 측정이 있어, 3비트대에서 Unsloth보다 나을 가능성이 있다. 테이블이 파일 안에 들어 있어 항목 3과 조합할 수 있는지는 확인이 필요하다.

5. **항목 6: RAZOR(또는 함께 계산할 수 있는 MAN, AIMER) 점수로 REAP128 대체.** 같은 구조의 이전 세대(Qwen3.6-35B-A3B) 50% 제거에서 REAP보다 매크로 평균이 3점 높았다(58.7 vs 55.7, 원본 61.6). 1번 비교에서 가지치기가 유망하다고 나오면 다음 단계로 둘 만하다. `qwen4_moe` 지원을 추가하는 코드 수정이 필요하다. AIMER는 보정 데이터 없이 GGUF 가중치만으로 계산할 수 있어 가장 가볍지만, 수학 성능 근거가 약하다.

## 추천 순서 추가 (2026-12-17, 가지치기 유지율, 의견)

위 2026-12-05 추천은 지우지 않고 둔다. 사용자 지시 "가지치기하면서 유지율 높이기"에 대한 추천이다.

1. **항목 18 + 19: 한국어를 섞은 보정으로 Q8_0 GGUF에서 imatrix 빈도·활성 노름 순위를 새로 만들기.** 우리 실패(KMMLU 0)와 같은 양상을 다른 언어에서 혼합 보정이 대부분 막았다는 근거가 있다(리투아니아어 Belebele +22.5pp). 원본 113GB도, llama.cpp 수정도 필요 없다.
2. **항목 20: K=224/192를 저비트 바탕(UD-IQ2_XXS, UD-IQ1_S)에 얹고 KLD로 먼저 거르기.** 다른 모델에서 25% 안팎 제거는 손실이 작고 50%에서 급해진다. 다만 지금 가장 작은 구성(21.3GB)보다 작아지려면 저비트 바탕이 필요하다. 이 조합의 근거는 없다.
3. **항목 18의 cb_eval REAP 도구.** 1번의 기준(빈도·MAN)이 부족할 때 같은 보정으로 REAP 점수를 얻는 길이다. llama.cpp 본체는 건드리지 않지만 새 도구 작성이 필요하다.
4. **항목 6 RAZOR(원본 113GB 경로).** 이전 세대에서 REAP보다 나았지만, 다운로드·메모리 위험이 커서 1~3번이 부족할 때만 권한다.

## 기존 계획에 대한 메모

- [추정]
  - 우리 평가에는 KMMLU가 있다. 가지치기 보정 데이터나 imatrix가 영어·코드 위주이면 KMMLU 유지율이 따로 떨어질 수 있다("Prune, Don't Merge"의 비영어 격차 근거).
  - Unsloth의 1~2비트 자체 측정은 thinking을 켠 상태라 우리 조건과 다르다.

## 로그 (2026-12-17 추가분)

- 이번에 쓴 검색어와 연 링크 전체는 `research/pruning_retention_options.md` 8절에 있다.
- 이 파일에서 고친 것
  - 15행 PLE 층 정정
  - 요약 표에 18~24행 추가
  - 18~24 항목 추가
  - 기존 항목 갱신 메모(E2, 7, 10, 11, 13)
  - 추천 순서 추가
- 지휘가 적은 상태와 판단은 건드리지 않았다.

## 시험 결과 (2026-12-18, 지휘 기록)

- **18번(GGUF에서 점수 수집 → 바이트 자르기)**: 동작 확인. 공개 가지치기본을 바이트 단위로 재현했고, 저비트 바탕 3종(UD-Q2_K_XL, UD-IQ2_XXS, UD-IQ1_S)에서도 자를 수 있다.
- **19번(한국어 혼합 보정)**: 한국어 출력은 유지됐다(KMMLU 응답 한글 비율 0.82~0.95). 그러나 코드·수학 글이 없는 통계로 고르면 HumanEval이 무너진다. → 20번 결과 참고.
- **20번(덜 자르기 + 저비트 바탕)**: `기각(시험 결과)`. 조합 10개(K=224/192/160/128 × 바탕 4종) 모두 200문항 유지율의 95% 신뢰구간 상한이 0.90 아래(0.25~0.68). 가장 덜 자른 K=224도 HumanEval 0.02~0.04. KL 발산 선별은 이 손상을 잡지 못했다(코드가 없는 글로 쟀기 때문). 수치는 `results/observations.md` 7장, `results/trial50/`.
- 시험하지 않은 것: 코드·수학 글을 넣은 통계로 다시 고르기(보정 데이터 다운로드 승인 필요), 21~24번.

## 시험 결과 (2026-12-19 ~ 12-21, 지휘 기록)

- **19번(혼합 보정 데이터) 재시도**: 통계를 5분야(영어 위키, 한국어 웹, 파이썬 표준 라이브러리, 코드 문답, 수학 문장제)로 늘려 다시 골랐다. 코드 대 영어·한국어의 전문가 순위 상관은 0.04 / -0.13이었고, 2분야 목록은 코드 라우팅 가중치의 29~47%를 버리고 있었다(`results/expert_usage/domain_compare.md`).
- **20번(덜 자르기 + 저비트 바탕) 재시도**: UD-Q2_K_XL 바탕 6개를 200문항으로 쟀다. K=224 두 개(유지율 0.953, 0.970), K=192(0.893), K=160(0.899)은 기각 기준에 걸리지 않음. K=128(0.834)과 수학 통계를 뺀 3분야 K=192(0.746)는 `기각(시험 결과)`.
- **전체 측정**: `combo_P5_Q2_K224_reap_max5c`(25.53GB) 유지율 0.9886, 95% [0.9688, 1.0083], 검증 통과, 참고(확증 아님). 가지치기 없는 UD-Q2_K_XL보다 2.16GB 작고, 같은 크기의 UD-IQ2_S(0.9937, 참고)보다 높지 않다.
- 생성 점검(직접 쓴 프롬프트 20개)은 반복 붕괴를 걸러 냈지만 통과한 구성 사이의 우열은 가리지 못했다.
- 시험하지 않은 것: 5분야 목록을 UD-IQ2_XXS·UD-IQ1_S 바탕에 적용, K=192·160의 전체 측정, 21~24번.

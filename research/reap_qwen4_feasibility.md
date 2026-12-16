# REAP을 Qwen4-35B-A3B에 적용할 수 있는가 (3단계 1번 "가능성 확인")

- 작성: q4-research, 2026-12-16
- 방법: **소스와 문서를 웹에서 읽기만 했다. 코드를 실행하거나 모델·코드를 받지 않았다.** 아래 판단은 실제로 돌려 본 결과가 아니다.
- 표기: **[확인]** 은 직접 연 소스·문서에서 읽은 것(모두 웹 페이지 요약 도구를 거쳐 읽음, 원문 파일을 내려받아 대조하지 않음), **[추정]** 은 이 에이전트의 판단이다. 다른 모델의 수치를 Qwen4 예상치로 쓰지 않는다.

## 결론

1. **CerebrasResearch/reap의 main(마지막 커밋 2026-04-17 `1970473`)은 Qwen4-35B-A3B에서 그대로 돌지 않는다.** [확인] 막히는 곳: `transformers==4.55.0` 고정(Qwen4는 5.26 계열 필요), `MODEL_ATTRS`·관측 설정 등록부에 Qwen4 없음, 관측 hook이 전문가를 `nn.ModuleList`로 보거나(Qwen4는 3차원 텐서 묶음 `gate_up_proj`/`down_proj`) Llama-4 전용 묶음 경로(`moe.router` 하드코딩, transformers v5에서 깨진다고 관리자가 답한 이슈 #11)를 탄다. MoE 블록이 router logits 없이 텐서 하나만 돌려주는 것도 hook의 가정(`*_, router_logits = output`)과 어긋난다.
2. **수정 범위 등급: (b) hook·가지치기 함수 수정 수준.** [확인] Qwen4의 MoE 블록은 Qwen3.5 MoE와 구조가 같고(라우터 `gate.weight`, 묶인 전문가, 공유 전문가 + 시그모이드 게이트), 공개 포크 `tmiland/reap`의 `qwen4-moe-support` 브랜치가 이미 Qwen4 지원을 6개 파일 +247/−65줄(커밋 `74f81ad`)과 안정화 +148/−7줄(`79dfea3`)로 넣었다. 새로 써야 하는 (c) 수준은 아니다. [추정] 다만 이 브랜치는 ROCm 장비에서 쓰였고, `pyproject.toml`이 여전히 `transformers==4.55.0`이며, 설정의 전문가 수를 `text_config`가 아닌 최상위에 쓰는 코드가 남아 있어 우리 장비에서는 추가 수정(수십 줄 추정)과 환경 구성이 더 필요하다.
3. **가장 큰 불확실성은 메모리다.** [추정] 층 단위 보정 스크립트(`pruning-layerwise-cli.sh`)는 있지만, main과 tmiland 브랜치 모두 처음에 모델 전체를 `device_map="cpu"`로 올린다. DGX Spark는 CPU·GPU가 같은 메모리를 쓰므로 이 "CPU로 내리기"가 메모리를 아껴 주지 않는다. BF16 가중치 113,646,523,896바이트(약 105.8GiB, [확인] index 메타데이터)를 121GiB에 올리면 남는 것이 약 15GiB이고, 층 사이 은닉 상태 캐시는 잔차 스트림 4개 때문에 폭이 8,192(=4×2048)라 표본 수에 따라 수십 GiB가 될 수 있다. tmiland 브랜치의 `--skip_ple`(약 38GiB인 PLE 층을 보정 중 빼기)로 메모리는 줄지만, PLE가 붙는 층(층 번호 1) 이후의 은닉 상태가 실제 추론과 달라져 점수가 왜곡될 수 있다.
4. **GGUF 변환은 막히지 않을 것으로 본다.** [확인] llama.cpp 변환기는 전문가 수를 `text_config.num_experts`에서 읽고(하드코딩 없음), 텐서 모양은 텐서에서 가져온다. 다만 llama.cpp는 전문가 수를 모델 전체에 하나만 두며 MTP 블록도 같은 수를 쓴다. 그래서 층마다 같은 수를 남겨야 하고, MTP는 빼거나(`--no-mtp`) 같은 수로 잘라야 한다.
5. **공개된 남긴 전문가 목록을 다른 비트의 양자화본에 그대로 쓰는 것에 대한 근거는 찾지 못했다.** [확인] anik-jha 카드, provenance, "Half the Experts" 본문 어디에도 그런 서술이나 결과가 없다. 가장 가까운 자료는 MoEXBench(2608.21693)다. Qwen3.6-35B-A3B를 30% 가지치기했을 때, 4비트 대리 모델로 매긴 점수가 BF16으로 매긴 점수보다 약간 낮았다(GSM8K 0.8779 vs 0.8825). 다만 이것은 같은 목록을 Q2·Q3에 적용한 실험이 아니다.

---

## 1. REAP 저장소의 현재 상태

### [확인] 커밋·PR·이슈 (2026-12-16 기준)

- main 커밋은 9개이고, 마지막은 2026-04-17 `1970473` "Add layerwise calibration observer (#17)"이다. 12월 5일 이후 main에 커밋은 없다. https://github.com/CerebrasResearch/reap/commits/main
- 열린 PR 중 관련 있는 것(모두 2026-07-19 aquilarubra, 리뷰 없음, 병합 안 됨):
  - #25 "Add Qwen3.5-MoE architecture support": `MODEL_ATTRS`에 `Qwen3_5MoeForConditionalGeneration`(`fused: True`, `gate_proj`/`up_proj`→`gate_up_proj`, `router: gate`)를 넣는다. `get_moe()`가 `model.model.language_model.layers`도 찾도록 고친다. 관측 설정 `Qwen3_5MoEObserverHookConfig`(블록 클래스 `Qwen3_5MoeSparseMoeBlock`, `experts.num_experts`, `gate.top_k`, `fused_experts=True`)를 추가한다. `prune.py`의 묶음 경로가 `moe.router` 하드코딩 대신 `model_attrs["router"]`를 쓰도록 하고, `select_retained_experts()`를 분리한다. 대략 model_util +22/−1, observer +14, prune +53/−28. https://github.com/CerebrasResearch/reap/pull/25 , diff는 https://patch-diff.githubusercontent.com/raw/CerebrasResearch/reap/pull/25.diff
  - #26 "Stream checkpoints from disk during layerwise observation/pruning": 저자가 기존 층 단위 경로를 "RAM-bounded in appearance"라고 지적한다. 관측 전에 `device_map="cpu"`로 모델 전체를 올리기 때문이다. `init_empty_weights()`와 safetensors 샤드 단위 읽기로 바꾼다. 저자 자체 보고에 따르면 실제 규모(약 807GB, 60층, 층당 전문가 512개)에서 RSS가 약 2~10GB에 머물렀다. 로컬 체크포인트 폴더에만 적용된다. #25에 의존한다. https://github.com/CerebrasResearch/reap/pull/26
  - #28 MTP 헤드 가지치기, #29 transformers 5.10 이상에서 묶인 전문가 순전파가 `torch._grouped_mm`으로 가고 그 메타 등록이 BF16 입력만 받아, float32로 도는 층 단위 재실행에서 죽는 문제를 eager 반복문으로 우회, #30 이미지 보정 배치. https://github.com/CerebrasResearch/reap/pull/29
- 이슈:
  - #11 "fused experts path ... shape mismatch"(2026-02-12, 열림): 관리자(mklasby, 2026-03-13)가 "fused experts path는 transformers v4.53.3용으로 만들었고 새 버전에서는 설명대로 죽는다", "transformers v5 백엔드로 옮기는 중"이라고 답했다. https://github.com/CerebrasResearch/reap/issues/11
  - #32(2026-12-14): Qwen3.6-35B-A3B와 Gemma-4에서 REAP + Top-64 KL 증류를 재현한 보고다(증류는 학습이라 우리 범위 밖). "NextN MTP MoE 헤드(`mtp.0`/`blk.40`)를 함께 잘라야 llama.cpp/llama-imatrix 텐서 차원이 맞는다"고 적었다. https://github.com/CerebrasResearch/reap/issues/32
  - Qwen4나 `qwen4_moe`를 다룬 이슈·PR은 없다.
- 포크: `tmiland/reap`의 브랜치 `qwen4-moe-support`(2026-12-12~14, 커밋 7개)가 Qwen4 지원을 넣었다. 자세한 내용은 5절에 있다. https://github.com/tmiland/reap/branches/all

### [확인] main의 모델별 가정 (파일·함수)

- `pyproject.toml`: `transformers==4.55.0`, `torch==2.7.1`, `vllm==0.10.0`, `accelerate>=1.7.0`. 주석에 "transformers==4.53.3 latest version working for ernie"라고 적혀 있다.
- `src/reap/model_util.py`
  - `MODEL_ATTRS`는 `model.__class__.__name__`을 키로 쓴다. 항목마다 `moe_block`, `gate_proj`, `up_proj`, `down_proj`, `experts`, `fused`, `router`, `num_experts`(config 키), `num_experts_per_tok`(config 키)가 있다. 등록된 키는 10개다: `Qwen3MoeForCausalLM`, `Qwen3-Coder-30B-A3B-Instruct`, `NonUniformQwen3MoeForCausalLM`, `Llama4ForCausalLM`(유일한 `fused: True`), `MixtralForCausalLM`, `DeepseekV2ForCausalLM`, `Ernie4_5_MoEForCausalLM`, `Ernie4_5_MoeForCausalLM`, `gpt-oss-20b`, `Glm4MoeForCausalLM`.
  - `get_moe(model, layer)`는 `getattr(model.model.layers[layer], moe_attr_name)`다. 경로가 `model.model.layers`로 고정돼 있다.
  - `assert_tied_weights`는 묶이지 않은 전문가만 처리한다.
- `src/reap/observer.py`
  - `MoETransformerObserverConfig`의 필드: `num_experts_attr_name`, `top_k_attr_name`, `fused_experts`, `renormalize_router_weights`, `record_pruning_metrics_only`, `module_class_name_to_hook_regex` 등.
  - `OBSERVER_CONFIG_REGISTRY`의 키 8개(Qwen3Moe, NonUniformQwen3Moe, Llama4, Mixtral, DeepseekV2, Ernie 2종, Glm4Moe)에 Qwen4는 없다.
  - `_hook_factory`, 묶이지 않은 경로: MoE 블록에 forward hook을 건다. `if not len(output) >= 2`면 오류를 낸다. `*_, router_logits = output`으로 블록 출력의 마지막 원소를 router logits로 쓴다. `for idx, expert in enumerate(module.experts): activations[idx] = expert(flat_input)`처럼 **모든 전문가를 모든 토큰에** 돌린다.
  - 묶음 경로(Llama-4): `module.router(flat_input)`를 부른 뒤 gather로 입력을 복제하고 `module.experts(routed_in)`를 부른다.
- `src/reap/prune.py`
  - 모델은 `AutoModelForCausalLM.from_pretrained(..., device_map="auto", torch_dtype="auto", trust_remote_code=True, local_files_only=True)`로 올린다.
  - 층마다 같은 개수를 지운다(`torch.topk(saliency, n_experts_to_prune, largest=False)`).
  - 묶이지 않은 경로: `nn.ModuleList`를 다시 만들고 `router.weight.data[retained]`로 행을 자르고 `router.out_features`를 고친다.
  - 묶음 경로("only tested for llama-4"): `gate_up_proj`/`down_proj`를 `[retained]`로 자르고 `moe.router.weight`를 잘라 `out_features`를 고친다. `moe.router`가 하드코딩돼 있다.
  - 저장: `setattr(model.config, model_attrs["num_experts"], n)` 뒤 `model.save_pretrained(dir)`. 원래 번호와 남긴 번호의 대응표는 저장하지 않는다(이슈 #14가 요청 중).
- `src/reap/layerwise_observer.py`
  - 첫 블록에 forward pre-hook을 걸어 입력을 잡고, 블록 0의 kwargs를 모든 블록에 다시 쓴다. `past_key_value(s)`는 버리고 `use_cache=False`로 둔다.
  - 블록 출력의 `outputs[0]`을 CPU에 저장해 다음 블록 입력으로 넣는다.
  - 지표 계산은 MoE 입력을 `(B, T, H)` 3차원으로 가정한다.
  - 묶음 경로는 `moe_module.router`가 하드코딩돼 있다.
- `src/reap/layerwise_prune.py`: 관측 단계에서 `device_map="cpu"`로 모델 전체를 올리고, 관측이 끝나면 지운 뒤 가지치기를 위해 `device_map="auto"`로 다시 올린다.

## 2. Qwen4의 transformers 구현

### [확인] 소스 위치와 클래스

- 원격 코드가 아니라 transformers 본체에 들어 있다. https://github.com/huggingface/transformers/tree/main/src/transformers/models/qwen4_moe 에는 `configuration_qwen4_moe.py`, `modeling_qwen4_moe.py`, `modular_qwen4_moe.py`가 있다. modular 파일을 보면 모든 클래스가 `..qwen4_exp`의 클래스를 그대로 물려받는다(`Qwen4MoeForConditionalGeneration(Qwen4ExpForConditionalGeneration)` 등). HF 모델 저장소 `config.json`에 `auto_map`은 없다.
- 생성된 `modeling_qwen4_moe.py`의 클래스 이름: `Qwen4MoeTextExperts`, `Qwen4MoeTextTopKRouter`, `Qwen4MoeTextSparseMoeBlock`, `Qwen4MoeTextNGramEmbedding`, `Qwen4MoeTextPLELayer`, `Qwen4MoeTextGatedResidual`, `Qwen4MoeTextQSAIndexer`, `Qwen4MoeTextDecoderLayer`, `Qwen4MoeTextModel`, `Qwen4MoeModel` 등.
- 구조는 `modeling_qwen4_exp.py`에서 읽었다.
  - **전문가** `...TextExperts`: `@use_experts_implementation`. `gate_up_proj = nn.Parameter(num_experts, 2*moe_intermediate_size, hidden)`, `down_proj = nn.Parameter(num_experts, hidden, moe_intermediate_size)`. `forward(hidden_states, top_k_index, top_k_weights)`는 텐서 하나를 돌려준다. **`nn.ModuleList`가 아니라 묶인 3차원 텐서 2개다.**
  - **라우터** `...TextTopKRouter`: `weight = nn.Parameter(num_experts, hidden)`이다. `nn.Linear`가 아니고 날 가중치다. softmax(float) → topk → `norm_topk_prob`이면 합 1로 재정규화한다. 편향이나 보정항은 보이지 않는다. 돌려주는 값은 `(router_logits, router_scores, router_indices)`다.
  - **MoE 블록** `...TextSparseMoeBlock`: `gate`, `experts`, `shared_expert`(MLP, 512), `shared_expert_gate = nn.Linear(hidden, 1)`. 순전파는 `_, routing_weights, selected_experts = self.gate(x)` → `self.experts(x, selected_experts, routing_weights)` → `sigmoid(shared_expert_gate(x)) * shared_expert(x)`를 더한다. **텐서 하나만 돌려준다.** router logits는 `_can_record_outputs`의 `OutputRecorder(...TopKRouter, index=0)`로 따로 기록된다.
  - **디코더 층**: `linear_attn`(Gated DeltaNet) 또는 `self_attn`, `mlp`(위 MoE 블록), `ple`(PLE 층에만), `attn_hyper_connection`, `mlp_hyper_connection`. 잔차 스트림은 `(batch, seq, hc_count*hidden)`으로 평평하게 저장되고, 각 하위 층은 스트림을 섞은 `(batch, seq, hidden)`을 입력으로 받는다. MoE 호출은 `hidden_states = self.mlp(hidden_states)`다. 층 인자에는 `position_embeddings`, `attention_mask`(full attention 층용 `indexed_attention` 마스크), `conv_mask`(linear attention 층용), `cache`, `ple_input_ids`(토큰 ID 원본)가 있다.
  - **텍스트 모델**: 임베딩을 `repeat(1, 1, hc_count)`로 4개 스트림에 복제하고, 마지막에 `hyper_connection_mixer`로 하나로 합친다.
  - **모듈 경로**: `Qwen4MoeForConditionalGeneration.model`(=`...Model`) → `.language_model`(텍스트 모델) → `.layers[i].mlp`. 체크포인트 키는 `model.language_model.layers.0.mlp.experts.gate_up_proj`, `...mlp.experts.down_proj`, `...mlp.gate.weight`, `...mlp.shared_expert.{gate,up,down}_proj.weight`, `...mlp.shared_expert_gate.weight`이다. 체크포인트에도 전문가가 묶인 형태로 저장돼 있다. (https://huggingface.co/Qwen/Qwen4-35B-A3B/raw/main/model.safetensors.index.json)
  - **MTP**: 체크포인트에 `mtp.layers.0.mlp.experts.gate_up_proj`, `mtp.layers.0.mlp.gate.weight` 등이 있고 **MTP 층도 자체 전문가 256개를 갖는다.** transformers는 `_keys_to_ignore_on_load_unexpected = [r"^mtp\."]`로 MTP를 읽지 않으므로 `save_pretrained` 결과에는 MTP가 빠진다.
  - **PLE 위치**: `config.json`의 `text_config.ple_layer_ids: [2]`는 설정 파일의 설명대로 "One-indexed"다. 체크포인트에서 PLE 키는 `model.language_model.layers.1.ple.*`(0부터 세면 층 1)에 있다. 테이블은 `layers.1.ple.ple_embedding.ngram_embedding.shard_0..127.weight`로 128개로 나뉘어 있다. llama.cpp 변환기도 `ple_layers = [i - 1 for i in ple_layer_ids]`로 바꾼다. **`techniques.md` 15행의 "3번째 층 하나에만 붙음"은 "2번째 층(0부터 세면 1)"이 맞다.**
  - `config.json`의 전문가 수와 top-k는 `text_config.num_experts: 256`, `text_config.num_experts_per_tok: 8`이다(최상위가 아니라 `text_config` 안). `norm_topk_prob` 키는 config.json에 없고, 설정 클래스 기본값이 True다.

### [확인] 이전 세대와의 차이

- **Qwen3 MoE(transformers 4.55.0, REAP main이 지원하는 형태)**: `gate = nn.Linear`, `experts = nn.ModuleList[Qwen3MoeMLP]`, 순전파가 `(final_hidden_states, router_logits)`를 돌려준다. 공유 전문가는 없다. REAP의 Qwen3 지원은 바로 이 세 가지 가정에 맞춰져 있다.
- **Qwen3.5 MoE(transformers main)**: `gate = Qwen3_5MoeTopKRouter`(날 가중치, softmax, 재정규화), `experts = Qwen3_5MoeExperts`(`@use_experts_implementation`, 묶인 `gate_up_proj`/`down_proj`, 모양 같음), `shared_expert` + `shared_expert_gate`(시그모이드). **MoE 블록은 Qwen4와 같은 구조다.** Qwen3.5 디코더 층에는 hyper-connection과 PLE가 없다.
- 결국 Qwen4가 Qwen3.5와 다른 점은 MoE 바깥에 있다. 잔차 스트림 4개(층 입출력 폭 8,192), PLE(층 1, `ple_input_ids` 필요), QSA(indexed attention) 마스크와 `conv_mask`, MTP 층의 자체 전문가다.

### [추정] REAP hook과 맞는가

- MoE 블록에 거는 hook 자체는 Qwen4에서도 쓸 수 있다. 블록 입력이 섞인 뒤의 `(B, T, 2048)`이기 때문이다.
- 다만 블록 출력에 router logits가 없으므로 hook 안에서 `module.gate(x)`를 다시 불러야 한다(PR #25와 tmiland 브랜치가 이렇게 함). 전문가별 출력은 `gate_up_proj[e]`, `down_proj[e]`로 직접 계산해야 한다. "모듈 리스트에서 빼기" 방식은 맞지 않고, 3차원 텐서를 `[retained]`로 인덱싱해 잘라야 한다. 이것은 main `prune.py`의 묶음 경로가 이미 하는 일이다.

## 3. 수정 범위 추정

### 등급: (b)

[확인] 공개된 수정 사례 두 개의 규모:

| 사례 | 대상 | 바뀐 파일과 줄 수 |
|---|---|---|
| PR #25 | Qwen3.5 MoE (MoE 블록이 Qwen4와 같음) | model_util +22/−1, observer +14, prune +53/−28 |
| tmiland `74f81ad` | Qwen4 | 6개 파일 +247/−65 (args +11, layerwise_observer +104/−22, layerwise_prune +36/−13, model_util +11, observer +64/−20, prune +21/−10) |
| tmiland `79dfea3` | 블록 재적재·GPU 오류 확인 | +148/−7 |
| tmiland `1bdc17a` | 전문가 출력을 `torch.stack`으로 모음 (GPU 커널 오류 우회) | +14/−7 |

[확인] tmiland 브랜치가 넣은 Qwen4 항목:

- `MODEL_ATTRS["Qwen4MoeForCausalLM"]`: `moe_block: "mlp"`, `gate_proj`/`up_proj: "gate_up_proj"`, `down_proj: "down_proj"`, `experts: "experts"`, `fused: True`, `router: "gate"`, `num_experts`/`num_experts_per_tok`.
- 관측 설정 `Qwen4MoEObserverHookConfig`: 블록 클래스 `Qwen4MoeTextSparseMoeBlock`, `gate.num_experts`, `gate.top_k`, `fused_experts=True`, `fused_experts_variant="qwen4"`.
- Qwen4 경로의 hook은 `router_logits, _, selected_experts = moe_module.gate(flat_input)`를 부르고, 전문가마다 `gate_up_proj[e]` → `chunk(2)` → `act(gate)*up` → `down_proj[e]`로 출력을 만든다.
- `prune.py`의 묶음 경로: `getattr(moe, model_attrs["router"])`, `num_experts`를 `experts`와 `moe`에 갱신.
- 층 단위 쪽: 재실행 kwargs에서 `cache`를 버리고, 블록을 CPU가 아니라 `to_empty(device="meta")`로 내리고 필요할 때 safetensors에서 다시 읽는다. `model.layers.N`을 `model.language_model.layers.N` 접두어로 대응시킨다. `--skip_ple`를 추가했고, `valid_token_mask[-num_tokens:]`로 마스크를 맞춘다. 커밋 설명은 "Qwen4의 시퀀스에 n-gram 문맥 위치가 앞에 붙는다"고 한다.
- 모델은 `AutoModelForCausalLM.from_pretrained(..., device_map="cpu", low_cpu_mem_usage=True)`로 올린다. 등록 키가 `Qwen4MoeForCausalLM`이므로 텍스트 전용 클래스로 올리는 것으로 보인다.
- 같은 브랜치에 AIMER, MAPLE, DO-ACP(`gld_reap`) 기준도 추가돼 있다(`f6007b8`, `3c1f07d`, `32e68bb`). `techniques.md` 항목 8(AIMER)과 관련이 있다.

[확인] tmiland 브랜치에 남은 문제(소스에서 읽은 것):

- `pyproject.toml`은 여전히 `transformers==4.55.0`이다. Qwen4를 올리려면 transformers 5.26 계열이 필요하다(Qwen4 config `transformers_version: 5.26.0.dev0`, mchen04 재현 스크립트는 `transformers==5.26.0`으로 고정). 실제로 어떤 버전으로 돌렸는지는 적혀 있지 않다.
- `prune.py`의 설정 갱신은 `setattr(model.config, "num_experts", n)` 그대로이고 `text_config`는 건드리지 않는다.
- `--skip_ple`로 뺀 PLE를 "가지치기 뒤 다시 넣는다"는 주석과 로그만 있고, 다시 넣는 코드는 `layerwise_prune.py`와 `prune.py` 어디에서도 찾지 못했다. 커밋 설명은 "가지치기할 때는 플래그를 끄라"고 한다.
- MTP 처리 코드는 없다. tmiland의 GGUF 카드는 MTP 전문가를 "router-row-norm 상위 128개"로 따로 잘랐다고 적었는데, 그 코드는 공개돼 있지 않다.
- 오류 메시지(HSA/HIP)로 보아 AMD ROCm 장비에서 쓴 코드다.

[추정] 우리가 이 브랜치를 바탕으로 할 때 더 고칠 곳:

| 고칠 곳 | 내용 | 규모(추정) |
|---|---|---|
| 환경 | transformers 5.26 계열, 그에 맞는 torch. REAP의 다른 고정 의존성(`vllm==0.10.0`, `lm-eval`, `evalplus`)은 보정·가지치기에 필요 없으므로 빼고 설치 | 설정 파일 수정. 의존성 충돌 여부는 해 봐야 안다 |
| `prune.py` 설정 갱신 | `model.config`에 `text_config`가 있으면 `text_config.num_experts`에도 쓴다 | 3~5줄 |
| transformers 5.10 이상의 `_grouped_mm` 문제 | PR #29처럼 eager 경로를 강제한다. tmiland의 Qwen4 hook은 전문가를 직접 계산하므로 관측 쪽은 피해 갈 수 있으나, 블록 순전파(`self.experts(...)`)는 여전히 기본 구현을 탄다 | 5~15줄 |
| MTP | 변환할 때 `--no-mtp`로 뺀다(4절). 그러면 코드 수정은 없다 | 0줄 |
| PLE | `--skip_ple`를 쓰지 않고 메모리를 맞추거나, 쓰는 경우 점수 왜곡을 받아들인다. 출력 체크포인트의 PLE는 변환 때 `--no-ple`로 빼고 Unsloth 테이블 파일을 쓸 수 있다(4절) | 0~수십 줄 |
| 대응표 저장 | 남긴 전문가 번호를 JSON으로 저장한다(GGUF 자르기 경로와 비교하려면 필요) | 10줄 안팎 |

합계는 tmiland 브랜치 위에 수십 줄 정도로 본다. tmiland 브랜치를 쓰지 않고 main에서 시작하면 PR #25 + tmiland 수준인 약 300~450줄이 바뀐다(추정).

### 메모리: BF16 약 113GB를 121GiB 한 대에서 보정할 수 있는가

[확인] 근거가 되는 사실:

- BF16 전체는 113,646,523,896바이트(105.8GiB)다. tmiland 코드 주석에 PLE 층이 "약 38GiB", "묶인 전문가 모델 65~70GB"라고 적혀 있다.
- main `prune.py`(층 단위가 아닌 경로)는 `device_map="auto"`로 전체를 올리고, 관측 hook이 모든 전문가(256개)를 모든 토큰에 돌린다.
- main `layerwise_prune.py`는 관측 단계에서 `device_map="cpu"`로 전체를 올린다(PR #26 저자도 같은 지적을 함). 관측 뒤에는 `device_map="auto"`로 다시 올려 가지치기한다.
- tmiland 브랜치는 관측 때 블록을 meta로 내리고 safetensors 샤드(약 3.8GiB씩)에서 다시 읽는다. 처음 적재는 여전히 `device_map="cpu"`다.
- PR #26(Qwen3.5 전용, 미병합)만 처음부터 meta 텐서로 올리고 디스크에서 블록 단위로 읽는다.
- `accelerate`의 디스크 오프로딩(`device_map`에 `"disk"`)을 쓰는 코드는 main에 없다.

[추정] 판단:

- DGX Spark는 CPU와 GPU가 같은 메모리를 쓰므로 "블록 하나만 GPU에, 나머지는 CPU에" 방식이 메모리를 줄이지 않는다. main의 층 단위 경로는 가중치만 약 106GiB를 차지하고, 블록을 GPU로 복사하는 순간 그 블록이 한 벌 더 생긴다.
- 층 사이 은닉 상태 캐시는 토큰당 8,192개 값(잔차 스트림 4개 × 2048)이다. REAP 논문 설정(1,024표본 × 2,048토큰)이면 bf16 약 32GiB, float32 약 64GiB다. PR #29는 재실행이 RoPE 때문에 float32로 돈다고 적었다. 입력과 출력을 둘 다 들고 있으면 두 배가 된다.
- 따라서 **REAP 논문 설정 그대로는 121GiB에 들어가지 않을 가능성이 높다.** 들어가게 하려면 다음 가운데 하나 이상이 필요하다.
  - (1) 표본 수를 줄인다. 예: 256표본이면 캐시가 float32로 약 16GiB.
  - (2) `--skip_ple`로 약 38GiB를 뺀다. 이 경우 층 1의 PLE 기여가 빠진 은닉 상태로 층 1~39를 채점하게 되어 점수가 왜곡될 수 있다.
  - (3) PR #26처럼 meta 적재와 디스크 스트리밍을 Qwen4에 맞게 옮긴다(수백 줄 규모, (c)에 가까움).
- 메모리 부족은 1회 실패로 중단하는 규칙(CLAUDE.md "실행 점검")이 있으므로 첫 시도 전에 표본 수와 경로를 정해 두는 것이 좋다.
- 계산량: 관측 hook이 전문가 256개를 모든 토큰에 돌리므로, 라우팅 전문가 연산이 일반 추론(토큰당 8개)의 32배다. 시간은 재 보지 않았다.

## 4. 가지치기한 체크포인트의 GGUF 변환

[확인] llama.cpp master에서 읽은 것:

- Qwen4 변환 클래스는 `conversion/qwen4exp.py`의 `Qwen4ExpTextModel`이다. 등록 이름은 `Qwen4ExpForConditionalGeneration`, `Qwen4ExpForCausalLM`, `Qwen4MoeForConditionalGeneration`, `Qwen4MoeForCausalLM`, `Qwen4ForConditionalGeneration`, `Qwen4ForCausalLM`이다. Qwen4 지원 PR은 #33626(2026-12-03 병합)이다. https://github.com/ggml-org/llama.cpp/pull/33626
- 전문가 수:
  - `conversion/base.py`의 `TextModel.__init__`이 `self.hparams = {**self.hparams, **self.hparams["text_config"]}`로 `text_config`를 최상위에 합친다. 같은 키가 둘 다 있으면 `text_config` 값이 이긴다.
  - `set_gguf_parameters`가 `find_hparam(["num_local_experts", "num_experts", "n_routed_experts"])`로 `add_expert_count`를 쓴다. 256은 하드코딩돼 있지 않다.
- 묶인 전문가 처리(`conversion/qwen.py`):
  - `gate_up_proj`는 `shape[-2] // 2`로 gate와 up으로 나눈다. 전문가 수는 텐서 모양에서 가져오고 `num_experts`와 대조하지 않는다.
  - 전문가별로 저장된 체크포인트는 `n_experts * 3`개가 모이면 쌓는다(전문가 수는 hparams에서 읽음).
- 층마다 다른 전문가 수: 변환기는 스칼라 하나만 쓴다. `src/models/qwen4exp.cpp`도 모든 층의 텐서를 `{n_embd, n_expert}`, `{n_ff_exp, n_embd, n_expert}`처럼 하나의 `n_expert`로 만든다. **MTP 블록도 같은 `load_block`과 같은 `n_expert`를 쓴다.** 따라서 층마다 같은 수를 남겨야 하고, MTP 블록이 남아 있다면 MTP 전문가도 같은 수여야 한다.
- MTP:
  - `_QwenMtpMixin`은 `mtp_num_hidden_layers`만큼 `block_count`를 늘리고, `mtp.layers.N.*`을 `model.layers.{40+N}.*`로 옮긴다.
  - MTP 텐서가 체크포인트에 없을 때 이를 잡아내는 검사는 보이지 않는다.
  - `convert_hf_to_gguf.py`에는 `--no-mtp`(`--no-nextn`, MTP 텐서를 빼고 변환)와 `--mtp`(MTP만 따로)가 있다.
- PLE:
  - `.ngram_embedding.shard_N` 128개를 모아 `per_layer_token_embd`로 쓰고, 개수를 `split_ngram_parts`와 대조한다.
  - `--no-ple`는 테이블을 빼되 메타데이터는 남긴다. `--ple-only`는 테이블만 따로 쓴다.
  - llama.cpp는 테이블 텐서를 필수(`TENSOR_READ_LAZY`)로 만든다. 그래서 따로 둔 테이블은 서버 `--ple`로 넘긴다(anik-jha 카드, agentengineering 글).

[추정] 가지치기 → 변환 순서에서 막힐 곳과 대처:

- **설정의 전문가 수**:
  - REAP `prune.py`가 `Qwen4MoeForConditionalGeneration`으로 올린 모델에서 `model.config.num_experts = 128`을 쓰면, 최상위에만 들어가고 `text_config.num_experts`는 256으로 남는다. 그러면 변환기가 합친 결과는 256이 되고, transformers로 다시 올릴 때도 모양이 어긋난다.
  - tmiland처럼 `Qwen4MoeForCausalLM`으로 올렸을 때 `model.config`가 텍스트 설정인지는 확인하지 못했다.
  - 어느 쪽이든 저장된 `config.json`에서 `text_config.num_experts`(또는 최상위 `num_experts`)가 128인지 확인하는 한 줄 점검이 필요하다.
- **MTP**:
  - transformers가 MTP를 읽지 않으므로 가지치기 출력에는 MTP가 없는데, `config.json`에는 `mtp_num_hidden_layers: 1`이 남는다. 그대로 변환하면 `blk.40` 텐서가 빠진 GGUF가 나올 수 있다.
  - `--no-mtp`로 변환하는 것이 가장 간단하다. anik-jha도 MTP 블록을 뺐고 수정 없는 llama.cpp에서 돌았다고 적었다.
  - 우리 고정 설정은 투기적 디코딩을 쓰지 않으므로 MTP가 빠져도 측정 조건은 같다. 다만 모든 구성의 GGUF에 MTP가 들어 있는지 여부가 메모리 비교에 영향을 줄 수 있다.
- **PLE**: `--no-ple`로 본체만 변환하고, 기존 구성과 같은 Unsloth 테이블 파일을 `--ple`로 붙이면 테이블 조건을 다른 구성과 맞출 수 있다.
- **텍스트 전용 클래스로 저장한 경우**: 키가 `model.layers.*`이고 시각 인코더가 빠진다. 변환기는 `Qwen4MoeForCausalLM`도 등록하고 있으나, 이 형태를 실제로 변환해 본 공개 기록은 tmiland 카드("vision tower 333 tensors grafted back")뿐이고 변환 절차는 공개돼 있지 않다.
- 변환 뒤 Q4 이하로 줄이려면 `llama-quantize`(+ imatrix)로 직접 양자화해야 한다. `techniques.md` 항목 5(나)와 같은 이유로 지시서 범위 밖일 수 있다.

## 5. Qwen4에 REAP류를 적용한 공개 사례의 구현 단서

| 사례 | 방식 | 코드 공개 | 확인한 것 |
|---|---|---|---|
| `tmiland/reap` 브랜치 `qwen4-moe-support` + `tmiland/Qwen4-35B-A3B-REAP-GGUF` | CerebrasResearch/reap 층 단위 REAP, 50%(층당 128개), 보정 1,280표본(evol-codealpaca, Mixture-of-Thoughts, SWE-smith 등), 2,048토큰, 라우터 재정규화, 시드 42 | **있음**(브랜치, 2026-12-12~14). README에는 Qwen4 언급 없음 | 카드: MTP를 지우지 않고 MTP 전문가를 "router-row-norm 상위 128개"로 자름. BF16 GGUF 79.75GB. 자체 imatrix로 만든 UD풍 양자화 23종(Unsloth와 바이트가 같지 않다고 명시). PLE 테이블은 가지치기하지 않음. **벤치마크 점수 없음.** 변환 절차·MTP 자르기 코드는 공개 안 됨 |
| `mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX` | REAP 128개, 보정 96표본(gsm8k/wikitext2/mbpp train), MLX 4비트 | **없음.** `reproduce.py`는 `qwen4_mlx.reap calibrate/evaluate/build-manifest/prune-weights`를 부를 뿐이고, `qwen4_mlx` 패키지는 저장소에 없음. 검색으로도 찾지 못함 | `reap_manifest.json`(834kB) 공개. `transformers==5.26.0` 고정. "Experimental — not verified" |
| `anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF` | UD-Q4_K_XL GGUF에서 128개를 바이트 그대로 남김 | **없음**(스크립트 비공개, 변화 없음) | 아래 6절 |
| `yanyu03/qwen4-224-expert-prune` (GitHub) | **REAP이 아님.** imatrix의 `ffn_down_exps` 사용 횟수(빈도)로 224개를 남김. GGUF를 직접 자름 | **있음**(`scripts/prune_gguf.py`, `analyze_imatrix.py`, Apache-2.0 표기) | `prune_gguf.py`: `blk.N.ffn_gate_inp/ffn_gate_exps/ffn_up_exps/ffn_down_exps`에서 마지막 차원이 256인 것만 자른다. 전문가 하나의 바이트를 `tensor_nbytes // 256`으로 잡아 남길 전문가 순서대로 복사한다(재양자화 없음). `qwen4exp.expert_count`만 고친다. `blk.40`(MTP)에는 층 39의 목록을 그대로 쓴다. 묶인 `gate_up_exps` 텐서는 처리하지 않는다. 경로가 Windows로 하드코딩돼 있다. 자체 측정 MMLU(400문항) 72.25% 등이 있으나 원본 점수와 같은 조건의 비교는 HumanEval뿐(86.59% vs 85.98%) |
| `chuurbz/Qwen4-35B-A3B-REAP128-IQ3_XXS` | `router_entropy * token_frequency` 근사(진짜 REAP 아님), GGUF 직접 자르기 | **없음**(링크가 `https://github.com/...` 자리표시) | "41개 층 각각 128개"로 MTP도 자른 것으로 읽힘 |

- [확인] `https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-GGUF`를 열면 `...-16GB-DFlash-GGUF` 카드 내용이 나왔다. 저장소 이름이 바뀐 것으로 보인다(추정). 마지막 변경(2일 전)은 DFlash 보조 모델과 측정 추가이고, `selections/`는 12일 전 그대로다.
- [확인] llm-compressor `REAPPruningModifier`: 개발자 문서는 "transformers v5 이후 `use_experts_implementation` 장식자를 쓰는 MoE는 모델별 코드 없이 처리한다"(묶인 전문가를 `LinearExperts2D`로 풀어 계산)고 적었다. `reap/base.py`에는 Qwen 이름이 나오지 않는다. 문서 예시의 "Qwen3.8-2.4T-A95B"는 config가 `Qwen3_5MoeForCausalLM`(`qwen3_5_moe_text`)이라 Qwen4 구조가 아니다.
- [추정] llm-compressor는 Qwen4 MoE 블록을 일반 경로로 처리할 가능성이 있는 세 번째 길이다(`pipeline="sequential"`, `device_map="auto_offload"` 예시가 있음). 그러나 hyper-connection·PLE가 순차 파이프라인과 맞는지, 저장 설정의 전문가 수 갱신, 출력이 풀린(2차원) 전문가 형태로 저장되는 점은 확인하지 못했다. Qwen4 적용 사례도 찾지 못했다.

## 6. GGUF에서 직접 자르는 길의 근거

### [확인] 공개된 목록과 출처 정보

- 목록 `selections/qwen4-reap50.json`(60.9kB)
  - 키는 `info`, `layer_ids`, `keep`이다.
  - `info.criterion: "reap"`, `keep_ratio: 0.5`, 층마다 `n_expert: 256`, `kept: 128`, `experts_kept: 5120`, `experts_total: 10240`이다.
  - 데이터 절반씩으로 나눠 낸 순위의 일치도(split-half)는 Spearman 중앙값 0.987, 최소 0.963, Jaccard 중앙값 0.925, 최소 0.869다.
  - `layer_ids`는 0~39다. **MTP(층 40) 항목은 없다.** `keep["0"]`은 2, 3, 5, 6, 8, ... 순이며, 0부터 세는 번호로 보인다(명시 없음).
- `eval/provenance.json`
  - 원본은 `Qwen/Qwen4-35B-A3B` 리비전 `849378c8...`, Unsloth `UD-Q4_K_XL` 두 파일(24,719,106,144바이트 + 11,520,258,240바이트)이다.
  - `"profiled_on": "unsloth/Qwen4-35B-A3B-GGUF UD-Q4_K_XL"`. 기준은 "REAP: mean over routed tokens of renormalized router weight x expert-output L2 norm"이다.
  - 보정 데이터: 2,047대화, 3,096,263토큰(evol-codealpaca 717, tulu-3-general 614, swe-smith-trajectories 358, hermes-function-calling 358). 모델 자체 채팅 템플릿을 `llama-server /apply-template`로 적용했다.
  - llama.cpp `a274a3948...`, `"local_patch": null`, `"dropped_blocks": [40]`, `"tensors_checked": 881, "identical": true`.
  - **점수를 어떤 도구로 모았는지는 적혀 있지 않다.** "llama.cpp 위에서 점수를 모았다"는 서술은 카드와 provenance 어디에도 직접 나오지 않는다. 확인되는 것은 GGUF(UD-Q4_K_XL)로 프로파일했다는 것과 llama.cpp에 로컬 패치가 없다는 것까지다.
- 카드에 새로 보인 점수(가지치기본 vs 가지치기 안 한 UD-Q4_K_XL, 코딩 위주): LiveCodeBench 108/130 vs 114/130, HumanEval+ 146/164 vs 150/164, MBPP+ 278/378 vs 271/378. DGX Spark 32K에서 GPU 메모리 13.1GB vs 23.1GB. 일반 지식·한국어 점수는 없다.

### [확인] 다른 비트의 양자화본에 같은 목록을 쓰는 것

- **anik-jha 카드·provenance**: 다른 양자화본에 적용하는 것에 대한 서술이 없다.
- **"Half the Experts, All the Code"(arXiv 2607.16721 v1, 2026-07-18, 프리프린트, HTML 본문의 §3.1, §3.3, §4, §5.5, §5.6, §6에서 관련 부분 읽음)**
  - 프로파일링은 "expert-usage hooks로 모델을 올려서" 하며 "모델이 메모리에 들어가야 한다"(§6)고 적었다.
  - 내보내기는 "가지치기한 모델을 GGUF로 변환하고 양자화", "가지치기한 체크포인트는 그에 맞는 imatrix로 양자화"(§3.3, §5.5)다. 즉 **가지치기 → 양자화** 순서이고, 양자화된 GGUF를 자르는 방식이 아니다.
  - §5.5에 "50%로 가지치기한 Qwen 특화 모델을 여러 정밀도로 양자화"라는 표현이 있어 한 목록을 여러 비트에 쓴 것으로 읽히지만, 명시하지는 않았다. 기준 간 비교는 모두 Q8_0에서 했다.
  - 다른 정밀도로 매긴 점수가 옮겨 가는지는 다루지 않았다.
  - MTP 헤드는 가지치기 출력에서 뺐다(§4).
  - 대상 모델은 Qwen3.6-35B-A3B와 Gemma-4이고 Qwen4가 아니다.
- **MoEXBench(arXiv 2608.21693 v1, 2026-08-22, 프리프린트, 부록 A.2·표 7, 5절 Finding 5, 부록 B.1·표 9 읽음)**
  - Qwen3.6-35B-A3B를 30% 가지치기하면서, 4비트 대리 모델로 매긴 점수(전문가·라우터까지 4비트로 묶은 "Packed MoE" 변형)를 BF16 체크포인트에 적용한 뒤 Q4_K_M으로 내보냈다.
  - GSM8K / MMLU-R / MuSR: BF16 REAP 0.8825 / 0.8111 / 0.4312, Packed-MoE 4비트 점수 0.8779 / 0.8131 / 0.4299, 가지치기 안 한 Q4_K_M 0.8916 / 0.8625 / 0.4365.
  - 결론: "BF16 REAP remains the default pruning path".
  - **같은 목록을 Q2·Q3에 적용한 결과는 없다.** Finding 5: 약 75~80% 압축에서 "Q4 기반 가지치기+양자화는 양자화만 한 PPL 근처에 머물지만 IQ1_M은 PPL을 크게 올린다", "손실은 더해지는 식이 아니다". 코드는 "공개 예정"이다.
- **REAP 이슈 #32**: 같은 목록을 양자화 수준 사이에 다시 쓰는지는 서술이 없다.

### [추정] 판단

- **기술적으로는** anik-jha 목록을 UD-Q3_K_XL, UD-Q2_K_XL에 적용할 수 있을 가능성이 높다.
  - GGUF의 `*_exps` 텐서는 전문가 축이 가장 바깥이라 전문가 하나가 연속된 바이트 덩어리다(yanyu03 `prune_gguf.py`가 이 가정으로 `nbytes // 256`씩 자르고, anik-jha가 UD-Q4_K_XL에서 881개 텐서를 바이트 일치로 확인함).
  - 이 성질은 양자화 형식과 무관하다.
  - 확인할 것이 세 가지 있다. 대상 파일의 전문가 텐서 이름(묶인 `ffn_gate_up_exps`를 쓰는지, `--fuse-gate-up-exps` 옵션이 있음), MTP 블록(`blk.40`)을 빼거나 같은 수로 자르는 처리, 그리고 `expert_count`와 블록 수·`nextn_predict_layers` 메타데이터의 수정이다. anik-jha는 블록 40을 뺐는데 메타데이터를 어떻게 고쳤는지는 공개하지 않았다.
- **품질 면에서는** 근거가 없다. 목록은 UD-Q4_K_XL 위에서 매긴 것이다. 낮은 비트 파일에서는 전문가 출력의 노름 자체가 달라지므로 같은 목록이 그 파일에 최적이라는 보장은 없다. 다만 가지치기는 "어느 전문가를 남기느냐"만 정하고 남은 가중치는 그 파일의 것을 그대로 쓰므로, 목록이 크게 어긋날 이유도 뚜렷하지 않다.
- 우리 쪽에서 정할 수 있는 가장 싼 확인 방법은 다음과 같다(실행은 지휘·사용자 결정).
  - (1) anik-jha 공개 파일(UD-Q4_K_XL + 목록)을 작은 시험으로 잰다.
  - (2) 같은 목록으로 UD-Q3_K_XL을 잘라 같은 200문항으로 잰다.
  - 두 결과의 차이가 "목록 재사용"과 "비트 차이"를 함께 담는다는 한계가 있다.

## 지휘에게 드리는 정리 (가)/(나) 선택에 쓰일 사실

| 항목 | (가) 원본 BF16을 받아 직접 REAP | (나) 공개 목록으로 GGUF 자르기 |
|---|---|---|
| 받을 파일 | `Qwen/Qwen4-35B-A3B` safetensors 33개, 113.6GB(+ 코드 저장소, 보정 데이터) | 이미 있거나 받을 Unsloth GGUF + `selections/qwen4-reap50.json`(60.9kB) |
| 코드 | tmiland 브랜치 + 수십 줄(추정), 또는 main에서 약 300~450줄(추정). transformers 5.26 환경 | GGUF 자르기 스크립트(gguf-py 기반, yanyu03 `prune_gguf.py`가 참고 구현). 줄 수 추정 100~250 |
| 메모리 위험 | 높음(3절). 표본 수 축소나 `--skip_ple` 같은 타협이 필요할 가능성 | 낮음(텐서 단위 복사) |
| 보정 데이터 | 우리가 고른다(평가 문항과 분리 가능, KMMLU를 고려한 구성 가능) | 남이 고른 것(코딩 52%, 대화 30%, 함수 호출 17%, 한국어 없음). 바꿀 수 없음 |
| 결과물 | HF 체크포인트 → 변환(`--no-mtp`, `--no-ple`) → **직접 양자화 필요**(지시서 범위 확인 필요) | 재양자화 없음 |
| 미확인 | 실제로 메모리에 들어가는지, tmiland 코드가 CUDA·transformers 5.26에서 도는지 | Q4에서 매긴 목록이 Q3·Q2에서도 맞는지 |

---

## 확인하지 못한 것

- tmiland 브랜치의 전체 diff: 비교 화면이 "taking too long"으로 렌더링되지 않았다. 커밋 `74f81ad`, `79dfea3`, `1bdc17a`와 브랜치의 `layerwise_prune.py`, `prune.py`, `pyproject.toml`만 따로 열었다. `observer.py`, `layerwise_observer.py`의 전체 파일, `ccba20d`, `32e68bb`, `f6007b8`, `3c1f07d`의 diff는 열지 않았다.
- `Qwen4MoeForCausalLM`을 `AutoModelForCausalLM`으로 올릴 때 `model.config`가 텍스트 설정인지, `model.language_model.*` 키를 어떻게 대응시키는지(`modeling_qwen4_moe.py`는 앞쪽 100,000자만 읽었고 `Qwen4MoeForCausalLM` 정의는 그 뒤에 있음).
- REAP `src/reap/pruning_metrics.py`(점수 계산식, 재정규화 구현)는 열지 않았다.
- llama.cpp `nextn_flags`의 정의, 즉 MTP 블록이 없는 GGUF를 `nextn_predict_layers` 메타데이터와 함께 어떻게 다루는지. anik-jha가 "수정 없는 llama.cpp에서 돌았다"고 한 것만 확인했다.
- Unsloth UD-Q3_K_XL, UD-Q2_K_XL 파일 안의 전문가 텐서 이름(묶인 `gate_up_exps` 여부).
- llm-compressor의 Qwen4 처리. `reap/base.py`와 MoE 지원 문서만 읽었다.
- transformers 5.26.0 정식 배포 여부. mchen04가 `transformers==5.26.0`으로 고정했다는 것만 확인했다.
- anik-jha가 점수를 모은 도구(카드·provenance에 없음).

## 읽은 범위

| 자료 | 읽은 범위 | 방식 |
|---|---|---|
| github.com/CerebrasResearch/reap README·커밋·PR 목록·이슈 목록·포크 목록 | 페이지 전체 | 요약 도구 경유 |
| reap main `src/reap/model_util.py`, `observer.py`, `prune.py`, `layerwise_observer.py`, `layerwise_prune.py`, `pyproject.toml` | 파일 전체 | 요약 도구 경유(raw) |
| reap PR #25(설명 + diff), #26, #29, 이슈 #11, #32 | 페이지 전체 | 요약 도구 경유 |
| tmiland/reap 저장소 첫 화면, 브랜치 목록, compare(커밋 목록만), 커밋 `74f81ad`(페이지 + .diff), `79dfea3`, `1bdc17a`, 브랜치의 `layerwise_prune.py`, `prune.py`, `pyproject.toml` | 위 범위 | 요약 도구 경유 |
| transformers `models/qwen4_moe/` 폴더 목록, `modular_qwen4_moe.py`, `configuration_qwen4_moe.py` 전체, `modeling_qwen4_moe.py` 앞 100,000자(클래스 목록) | 위 범위 | 요약 도구 경유 |
| transformers `models/qwen4_exp/modeling_qwen4_exp.py` | 전체(두 번에 나눠 읽음) | 요약 도구 경유 |
| transformers `qwen3_moe/modeling_qwen3_moe.py`(v4.55.0), `qwen3_5_moe/modeling_qwen3_5_moe.py`(main) | MoE 블록 부분 | 요약 도구 경유 |
| HF `Qwen/Qwen4-35B-A3B` 파일 목록, `config.json`, `model.safetensors.index.json`(전체, 두 번에 나눠) | 위 범위 | 요약 도구 경유 |
| llama.cpp PR #33626 페이지와 diff, `conversion/qwen4exp.py`, `conversion/qwen.py`, `conversion/base.py`(전체, 두 번에 나눠), `src/models/qwen4exp.cpp`, `convert_hf_to_gguf.py`(명령행 옵션) | 위 범위 | 요약 도구 경유 |
| HF `anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF` 카드, 파일 목록, `selections/qwen4-reap50.json`, `eval/provenance.json`; `anik-jha/Qwen4-35B-A3B-16GB-GGUF`(같은 카드로 열림) | 전체 | 요약 도구 경유 |
| HF `mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX` 카드, 파일 목록, `reproduce.py` | 전체 | 요약 도구 경유 |
| HF `tmiland/Qwen4-35B-A3B-REAP-GGUF`, `chuurbz/Qwen4-35B-A3B-REAP128-IQ3_XXS` 카드 | 전체 | 요약 도구 경유 |
| GitHub `yanyu03/qwen4-224-expert-prune` README, `scripts/prune_gguf.py` | 전체 | 요약 도구 경유 |
| GitHub `anik-jha/moep` README | 전체 | 요약 도구 경유 |
| arXiv 2607.16721 (Half the Experts) abs + HTML v1 | 초록, §3.1, §3.3, §4, §5.5, §5.6, §6 관련 부분 | 요약 도구 경유, 프리프린트 |
| arXiv 2608.21693 (MoEXBench) abs + HTML v1 | 초록, 부록 A.2·표 7, §5 Finding 5, 부록 B.1·표 9, §4 | 요약 도구 경유, 프리프린트 |
| agentengineering.io Qwen4 16GB 글 | 전체 | 요약 도구 경유 |
| llm-compressor `modifiers/pruning/` 폴더 목록, `reap/base.py`, "add moe support" 문서, Qwen3.8 REAP 예시 문서, HF `Qwen/Qwen3.8-2.4T-A95B` config.json | 위 범위 | 요약 도구 경유 |

## 로그 (검색어와 연 링크)

검색어:
- `modeling_qwen4_moe.py transformers Qwen4MoeForConditionalGeneration` (standard): 직접 결과 없음
- `"qwen4_mlx" reap github` (standard): 찾지 못함
- `Qwen4-35B-A3B REAP expert pruning code github qwen4_moe` (extended)
- `tmiland reap fork qwen4 layerwise github` (standard): 찾지 못함, 포크 목록에서 찾음
- `llm-compressor REAPPruningModifier Qwen4 OR qwen3_5_moe fused experts support` (standard)
- `llm-compressor "LinearExperts2D"` (standard)
- `REAP expert selection computed on Q4 GGUF applied to Q2 Q3 quant same keep list prune gguf llama.cpp` (standard)

연 링크(모두 열림, 예외는 표시):
- https://github.com/CerebrasResearch/reap
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/src/reap/model_util.py
- https://github.com/CerebrasResearch/reap/commits/main
- https://github.com/CerebrasResearch/reap/pulls?q=is%3Apr
- https://github.com/CerebrasResearch/reap/issues?q=is%3Aissue
- https://github.com/CerebrasResearch/reap/pull/25
- https://github.com/CerebrasResearch/reap/pull/25.diff (리디렉트) → https://patch-diff.githubusercontent.com/raw/CerebrasResearch/reap/pull/25.diff
- https://github.com/CerebrasResearch/reap/pull/26
- https://github.com/CerebrasResearch/reap/pull/29
- https://github.com/CerebrasResearch/reap/issues/11
- https://github.com/CerebrasResearch/reap/issues/32
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/pyproject.toml
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/src/reap/observer.py
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/src/reap/prune.py
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/src/reap/layerwise_observer.py
- https://raw.githubusercontent.com/CerebrasResearch/reap/main/src/reap/layerwise_prune.py
- https://github.com/CerebrasResearch/reap/forks
- https://github.com/tmiland/reap
- https://github.com/tmiland/reap/branches/all
- https://github.com/tmiland/reap/compare/main...qwen4-moe-support (커밋 목록만, diff는 렌더링 안 됨)
- https://github.com/tmiland/reap/commit/74f81ad
- https://github.com/tmiland/reap/commit/74f81ad.diff
- https://github.com/tmiland/reap/commit/79dfea3
- https://github.com/tmiland/reap/commit/1bdc17a
- https://raw.githubusercontent.com/tmiland/reap/qwen4-moe-support/src/reap/layerwise_prune.py
- https://raw.githubusercontent.com/tmiland/reap/qwen4-moe-support/src/reap/prune.py
- https://raw.githubusercontent.com/tmiland/reap/qwen4-moe-support/pyproject.toml
- https://github.com/huggingface/transformers/tree/main/src/transformers/models/qwen4_moe
- https://github.com/huggingface/transformers/tree/main/src/transformers/models/qwen4_exp
- https://raw.githubusercontent.com/huggingface/transformers/main/src/transformers/models/qwen4_moe/modular_qwen4_moe.py
- https://raw.githubusercontent.com/huggingface/transformers/main/src/transformers/models/qwen4_moe/configuration_qwen4_moe.py
- https://raw.githubusercontent.com/huggingface/transformers/main/src/transformers/models/qwen4_moe/modeling_qwen4_moe.py (앞 100,000자)
- https://raw.githubusercontent.com/huggingface/transformers/main/src/transformers/models/qwen4_exp/modeling_qwen4_exp.py
- https://raw.githubusercontent.com/huggingface/transformers/v4.55.0/src/transformers/models/qwen3_moe/modeling_qwen3_moe.py
- https://raw.githubusercontent.com/huggingface/transformers/main/src/transformers/models/qwen3_5_moe/modeling_qwen3_5_moe.py
- https://huggingface.co/Qwen/Qwen4-35B-A3B/tree/main
- https://huggingface.co/Qwen/Qwen4-35B-A3B/raw/main/config.json
- https://huggingface.co/Qwen/Qwen4-35B-A3B/raw/main/model.safetensors.index.json
- https://github.com/ggml-org/llama.cpp/pull/33626
- https://patch-diff.githubusercontent.com/raw/ggml-org/llama.cpp/pull/33626.diff
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/conversion/qwen4exp.py
- https://github.com/ggml-org/llama.cpp/tree/master/conversion (부분 목록)
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/conversion/qwen.py
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/conversion/base.py
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/src/models/qwen4exp.cpp
- https://raw.githubusercontent.com/ggml-org/llama.cpp/master/convert_hf_to_gguf.py
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF/tree/main
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF/tree/main/selections
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF/tree/main/eval
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF/raw/main/eval/provenance.json
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF/raw/main/selections/qwen4-reap50.json
- https://huggingface.co/anik-jha/Qwen4-35B-A3B-16GB-GGUF (DFlash 카드 내용으로 열림)
- https://huggingface.co/mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX
- https://huggingface.co/mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX/tree/main
- https://huggingface.co/mchen04/Qwen4-35B-A3B-REAP128-4bit-MLX/raw/main/reproduce.py
- https://huggingface.co/tmiland/Qwen4-35B-A3B-REAP-GGUF
- https://huggingface.co/chuurbz/Qwen4-35B-A3B-REAP128-IQ3_XXS
- https://github.com/yanyu03/qwen4-224-expert-prune
- https://raw.githubusercontent.com/yanyu03/qwen4-224-expert-prune/main/scripts/prune_gguf.py
- https://github.com/anik-jha/moep
- https://arxiv.org/abs/2607.16721
- https://arxiv.org/html/2607.16721v1
- https://arxiv.org/abs/2608.21693
- https://arxiv.org/html/2608.21693v1
- https://www.agentengineering.io/topics/articles/running-35b-moe-on-16gb-gpu-reap-llama-cpp
- https://docs.vllm.ai/projects/llm-compressor/en/latest/key-models/qwen3.8/2.4t-a95b/reap-example/
- https://github.com/vllm-project/llm-compressor/tree/main/src/llmcompressor/modifiers/pruning
- https://github.com/vllm-project/llm-compressor/tree/main/src/llmcompressor/modifiers/pruning/reap
- https://raw.githubusercontent.com/vllm-project/llm-compressor/main/src/llmcompressor/modifiers/pruning/reap/base.py
- https://docs.vllm.ai/projects/llm-compressor/en/latest/developer-tutorials/add-moe-support/
- https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B/raw/main/config.json

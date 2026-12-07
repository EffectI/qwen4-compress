# 2번기에서 직접 만든 8비트 양자화본을 같은 조건으로 평가하기

작성: 2026-12-07. 1번기(`spark-7c0b`)에서 Unsloth 공개 Q8_0을 평가한 내역과, 2번기(`spark2`)에서 직접 양자화한 모델을 같은 조건으로 평가하는 절차를 적었다.
2번기의 작업 폴더는 1번기와 같은 경로 `/home/data/qwen4-compression`이다. 아래 명령은 모두 그 폴더에서 실행한다.

## 1. Unsloth 공개 Q8_0의 평가 결과 (1번기, 검증 통과)

실행 ID `quant_Q8_0`. 원본은 BF16을 두 번 잰 평균이다(`baseline_BF16_run1`, `_run2`).

| 벤치마크 | 문항 수 | 지표 | Unsloth Q8_0 | 원본 BF16 | 유지율 (95% 신뢰구간) |
|---|---:|---|---:|---:|---|
| MMLU-Pro (영어 객관식) | 300 | 정답률 | 0.7733 | 0.7817 | 0.9893 [0.9449, 1.0352] |
| GSM8K (수학 문장제) | 300 | 정답률 | 0.9567 | 0.9617 | 0.9948 [0.9776, 1.0105] |
| KMMLU (한국어 객관식) | 300 | 정답률 | 0.7267 | 0.7233 | 1.0046 [0.9561, 1.0541] |
| HumanEval (파이썬 코드) | 164 | 테스트 통과율 | 0.9146 | 0.9451 | 0.9677 [0.9359, 0.9967] |
| **평균 (4개 벤치마크를 같은 비중으로)** | 1,064 | | **0.8428** | **0.8529** | **0.9881 [0.9705, 1.0055]** |

- 판정: 유지율 0.9881로 지시서 기준(0.90 이상) 충족. 확증 판정(98.33% 구간 [0.9664, 1.0093]의 하한이 0.90 초과)도 합격.
- 답을 찾지 못해 오답으로 센 문항: MMLU-Pro 1건. 빈 응답 0건. 출력 한도(4,096토큰)에 닿은 요청 0건.
- 그 밖의 측정값: 최대 메모리 사용 76.2GB(78,077MiB), 서버 프로세스 메모리 30.1GB, 슬롯당 25.77 tok/s, GPU 최고 72°C, 평가 소요 3,513초(약 59분).
- 평가한 파일: `Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf`(38.23GB, 본체, 가중치당 평균 8.52비트)와 `-00002-of-00002.gguf`(21.76GB, N-gram 테이블 Q8_0). 합계 59.99GB.
- 근거 파일: `results/raw/quant_Q8_0/`(응답 원문, `run.json`, `scores.json`), `results/retention/quant_Q8_0.json`, 검증 기록 `results/verify/quant_Q8_0.md`.

## 2. 평가에 쓴 데이터

| 벤치마크 | 출처 (Hugging Face, test 분할) | 전체 | 뽑은 수 |
|---|---|---:|---:|
| MMLU-Pro | `TIGER-Lab/MMLU-Pro` | 12,032 | 300 |
| GSM8K | `openai/gsm8k` (main) | 1,319 | 300 |
| KMMLU | `HAERAE-HUB/KMMLU` | 35,030 | 300 |
| HumanEval | `openai/openai_humaneval` | 164 | 164 (전부) |

- 시드 20261205로 한 번 뽑아 고정했다. 모든 모델이 같은 1,064문항을 푼다.
- 문항 원문은 `data/eval/*.jsonl`, 문항 ID와 데이터셋 리비전은 `results/eval_items.json`에 있다. 2번기에 그대로 보냈으므로 다시 뽑지 않는다.

## 3. 평가 조건 (모든 구성에 같음)

| 항목 | 값 |
|---|---|
| 모델 서버 | llama.cpp `llama-server`, 커밋 `a105b1924` |
| 추론(thinking) | 끔 (`--reasoning off`) |
| 동시 요청 | 4 (`-np 4`) |
| 컨텍스트 | 슬롯당 32,768 (서버에는 전체 131,072) |
| temperature, 시드 | 0, 1234 |
| 최대 출력 | 4,096토큰 |
| 프롬프트 | 예시 없이 문제만 (0-shot), 채팅 형식 |
| 평가 도구 | lm-evaluation-harness 0.4.13 |
| 채점 | 채점 규칙 v3 (`scripts/57_score.py`). HumanEval은 Docker 격리 실행, 문항당 3.0초 |
| 서버 | 측정마다 새로 띄움 |

서버 실행 인자 원문:

```
llama-server -m <본체 첫 파일> -ngl 999 -fa on --jinja -c 131072 -np 4 -ot per_layer_token_embd=CPU --reasoning off --seed 1234 --temp 0 --host 127.0.0.1 --port 8090 --metrics
```

이 조건은 스크립트에 고정돼 있어서 아래 명령을 그대로 쓰면 같은 조건이 된다. 판정 규칙의 근거는 `EVAL_CRITERIA.md`에 있다.

## 4. 직접 만든 양자화본을 같은 조건으로 평가하는 명령

### 4.1 파일을 둘 곳

```bash
cd /home/data/qwen4-compression
mkdir -p models/Qwen4-35B-A3B-GGUF/my-Q8_0
# 만든 파일을 이 폴더에 둔다. 예: models/Qwen4-35B-A3B-GGUF/my-Q8_0/Qwen4-35B-A3B-myQ8_0.gguf
```

- 폴더는 반드시 `models/Qwen4-35B-A3B-GGUF/` 아래여야 한다(해시 기록 스크립트가 이 경로를 기준으로 삼는다).
- **파일 이름은 Unsloth 파일 이름(`Qwen4-35B-A3B-Q8_0-0000N-of-00002.gguf`)과 다르게 짓는다.** 이름이 같으면 실행 기록에 Unsloth 파일의 해시가 적힌다.
- 그 폴더에는 평가할 모델의 `.gguf`만 둔다.

### 4.2 해시 기록 (측정 전 필수)

```bash
.venv/bin/python scripts/11_verify_hashes.py models/Qwen4-35B-A3B-GGUF/my-Q8_0
```

- 공개된 해시가 없는 파일이므로 끝에 `NO`가 찍히고 종료 코드가 1로 나온다. 이 경우에는 정상이다. `results/model_hashes.tsv`에 줄이 추가되면 된다.
- 이 기록이 없으면 측정이 "모델 해시 기록 없음"으로 시작하지 않는다.

### 4.3 측정 (약 1시간, tmux에서)

```bash
tmux new -d -s q4m_myQ8 'NOTE="직접 양자화한 Q8_0 (2번기)" scripts/71_measure.sh quant_myQ8_0 models/Qwen4-35B-A3B-GGUF/my-Q8_0/<본체 첫 파일>.gguf 2>&1 | tee -a logs/quant_myQ8_0_pipeline.log'
```

- 진행 보기: `tmux attach -t q4m_myQ8` (나올 때는 `Ctrl-b` 뒤 `d`), 또는 `tail -f logs/quant_myQ8_0_pipeline.log`.
- 끝나면 `results/raw/quant_myQ8_0/`에 응답 원문과 점수가 남는다. 로그 마지막 줄이 `끝 (FAIL=0)`이면 정상이다.
- 같은 실행 ID(`quant_myQ8_0`)로는 다시 잴 수 없다. 다시 재려면 `quant_myQ8_0_r2`처럼 새 이름을 쓴다.
- 서버가 올라가지 않거나 GPU가 90°C로 60초 이어지면 스크립트가 스스로 멈춘다.

### 4.4 원본 대비 유지율 (Unsloth Q8_0과 같은 표를 얻는다)

```bash
.venv/bin/python scripts/58_retention.py --config quant_myQ8_0 --out results/retention/quant_myQ8_0.json
```

- 벤치마크별 점수, 유지율, 95% 구간, 판정이 출력된다. 위 1절의 표와 같은 칸을 비교하면 된다.
- 원본 점수는 1번기에서 잰 BF16 결과(`results/raw/baseline_BF16_run1`, `_run2`)를 쓴다. 2번기에 함께 보냈다.

### 4.5 Unsloth Q8_0과 직접 대조

```bash
.venv/bin/python scripts/56_compare_runs.py quant_Q8_0 quant_myQ8_0
```

- 두 모델이 같은 문항을 풀었으므로, 벤치마크마다 "한쪽만 맞힌 문항 수"로 두 모델의 정답률이 다른지 검정한다(McNemar 정확 검정, Holm 보정, 유의수준 0.05).
- 기각이 없으면 "두 양자화본의 정답률이 다르다는 증거가 없다"는 뜻이다. 같다는 증명은 아니다.

## 5. 2번기에 준비된 것 (양자화용)

| 항목 | 2번기 경로 |
|---|---|
| 원본 모델 BF16 GGUF 3개 (112.81GB, Unsloth가 GGUF로 변환한 원본. 해시 일치 확인) | `models/Qwen4-35B-A3B-GGUF/BF16/` |
| 양자화 도구 `llama-quantize` (llama.cpp 커밋 `a105b1924`, 2번기에서 빌드) | `tools/llama.cpp/build/bin/llama-quantize` |
| 모델 서버 `llama-server`, 평가 환경 `.venv`, 평가 문항, 채점용 Docker 이미지 | 같은 폴더, Docker 이미지 `spark-llm-sandbox:latest` |

`llama-quantize --help`가 보여 주는 사용법(원문):

```
llama-quantize [옵션] model-f32.gguf [model-quant.gguf] type [nthreads]
   7  or  Q8_0
  --keep-split   generate quantized model in the same shards as input
  --dry-run      calculate and show the final quantization size without performing quantization
  --tensor-type tensor_name=ggml_type   quantize this tensor to this ggml_type
```

- 양자화는 실행하지 않았다. `--help`가 뜨는 것까지만 확인했다. 이 도구로 Qwen4의 BF16 3개 조각이 그대로 입력으로 받아지는지는 확인하지 않았다.
- Qwen 공식 원본 체크포인트(safetensors)는 1번기에 없어서 보내지 않았다.
- Unsloth Q8_0 파일(59.99GB)과 퍼플렉시티 측정 자료(`data/ppl/`, 69GB)는 요청 범위가 아니어서 보내지 않았다.

## 6. 결과를 읽을 때 주의할 점

- **같은 모델도 잴 때마다 조금 다르다.** 동시 요청 4에서는 실행마다 응답 문장이 달라진다. 원본 BF16을 두 번 쟀을 때 평균이 0.8495와 0.8564로 0.7%p 달랐다. 직접 만든 Q8_0의 평균이 0.8428에서 이 정도 벗어나는 것은 차이로 보기 어렵다. 4.5의 검정으로 판단한다.
- **장비가 다르다.** Unsloth Q8_0은 1번기에서, 직접 만든 것은 2번기에서 잰다. 같은 기종이지만 장비가 달라서 생기는 차이가 있는지는 확인하지 않았다. 확인하려면 2번기에서 Unsloth Q8_0도 한 번 재면 된다(파일 59.99GB는 2번기에 보내지 않았다).
- **속도(tok/s)와 메모리는 장비 상태에 따라 달라진다.** 2번기에서 다른 모델 서버가 떠 있으면 값이 달라지고, 메모리가 부족하면 서버가 올라가지 않는다.
- **2번기의 결과는 GitHub에 올라가지 않는다.** 측정 스크립트는 끝날 때 커밋과 푸시를 하는데, 2번기 사본은 푸시 주소를 막아 두었다. 결과는 2번기에 커밋으로만 남는다. 1번기 저장소에 합치려면 `results/raw/quant_myQ8_0/`와 `results/retention/quant_myQ8_0.json`을 1번기로 가져온다.
- 이 실험의 판정 순서(`EVAL_CRITERIA.md` 7장)에 없는 구성이므로, 직접 만든 양자화본의 결과는 "참고(확증 아님)"로 적는다.

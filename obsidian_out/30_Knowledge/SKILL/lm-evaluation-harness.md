---
subject: lm-evaluation-harness
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - 평가
created: 2026-12-06
link: https://github.com/EleutherAI/lm-evaluation-harness
project: "[[Qwen4_compression]]"
---

# lm-evaluation-harness

## 1. 설치 (`scripts/21_setup_python.sh`)
- `python3 -m venv .venv` 뒤 `pip install "lm-eval[api]==0.4.13"`. 설치된 버전은 `results/python_env.txt`.

## 2. 떠 있는 서버를 평가하는 명령 (`scripts/50_run_eval.sh`)
```
OPENAI_API_KEY=none .venv/bin/lm_eval --model local-chat-completions \
  --model_args "model=<이름>,base_url=http://127.0.0.1:8090/v1/chat/completions,num_concurrent=4,max_retries=3,timeout=3600,seed=1234" \
  --apply_chat_template --include_path scripts/lm_eval_tasks \
  --tasks q4_mmlu_pro,q4_gsm8k,q4_kmmlu,q4_humaneval --seed 1234 \
  --log_samples --use_cache <출력>/cache/lm --output_path <출력>
```
- `--log_samples`로 문항별 응답 원문이 남는다. 채점은 이 원문을 `scripts/57_score.py`로 따로 한다.
- `--use_cache`가 있어 끊긴 실행을 이어서 돌릴 수 있다. `--limit N`은 태스크당 앞 N문항.

## 3. 직접 만든 태스크 (`scripts/lm_eval_tasks/*.yaml`)
- 고정 추출한 문항 파일을 `dataset_path: json`으로 읽는다. `output_type: generate_until`, `num_fewshot: 0`, `max_gen_toks: 4096`, `temperature: 0.0`.
- 문항은 `scripts/30_prepare_eval_items.py`가 시드 20261205로 뽑는다. 데이터셋: `TIGER-Lab/MMLU-Pro`, `openai/gsm8k`, `openai/openai_humaneval`, `HAERAE-HUB/KMMLU` (모두 test 분할, 리비전은 `results/eval_items.json`).

## 4. 배운 점
- 정답 추출은 응답 원문과 대조해야 한다. [[Issue_MMLU-Pro 굵은 글씨 정답 추출 실패]], [[Issue_HumanEval 보조 함수 누락 채점 오류]]

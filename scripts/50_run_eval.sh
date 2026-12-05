#!/usr/bin/env bash
# 떠 있는 llama-server 에 대해 4개 벤치마크를 돌린다 (lm-eval → OpenAI 호환 주소).
#
#   scripts/50_run_eval.sh <구성 이름> [문항 수 제한]
#
# 결과: results/raw/<구성 이름>/ (lm-eval 원본 출력과 문항별 응답, HumanEval 채점 결과)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"                     # 태스크가 data/eval/*.jsonl 을 상대 경로로 읽음
NAME="${1:?구성 이름}"; LIMIT="${2:-}"
PORT="${PORT:-8090}"; NP="${NP:-1}"; SEED="${SEED:-1234}"
TASKS="${TASKS:-q4_mmlu_pro,q4_gsm8k,q4_kmmlu,q4_humaneval}"
OUT="results/raw/$NAME"; mkdir -p "$OUT"

ARGS=(--model local-chat-completions
      --model_args "model=$NAME,base_url=http://127.0.0.1:$PORT/v1/chat/completions,num_concurrent=$NP,max_retries=3,timeout=3600,seed=$SEED"
      --apply_chat_template
      --include_path scripts/lm_eval_tasks
      --tasks "$TASKS"
      --seed "$SEED"
      --log_samples
      --output_path "$OUT")
[ -n "$LIMIT" ] && ARGS+=(--limit "$LIMIT")

START=$(date +%s)
OPENAI_API_KEY=none .venv/bin/lm_eval "${ARGS[@]}" 2>&1 | tee "$OUT/lm_eval_$(date +%Y%m%d_%H%M%S).log"
echo "lm-eval 소요: $(( $(date +%s) - START ))초" | tee -a "$OUT/elapsed.txt"

# HumanEval: 가장 최근 응답 파일을 격리 컨테이너에서 채점
if [[ ",$TASKS," == *",q4_humaneval,"* ]]; then
  SAMPLES="$(ls -t "$OUT"/*/samples_q4_humaneval_*.jsonl | head -1)"
  .venv/bin/python scripts/score_humaneval.py "$SAMPLES" "$OUT/humaneval_scored.json"
fi

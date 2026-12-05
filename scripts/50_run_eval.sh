#!/usr/bin/env bash
# 떠 있는 llama-server 에 대해 4개 벤치마크를 돌린다 (lm-eval → OpenAI 호환 주소).
#
#   scripts/50_run_eval.sh <실행 ID> [문항 수 제한]
#   RESUME=1 scripts/50_run_eval.sh <실행 ID> [문항 수 제한]     # 끊긴 실행을 이어서 (끝난 문항은 다시 묻지 않음)
#
# 결과: results/raw/<실행 ID>/ (실행 기록 run.json, lm-eval 원본 출력과 문항별 응답, HumanEval 채점 결과)
# 이미 있는 실행 ID 는 덮어쓰지 않는다. 다시 재려면 새 ID 를 쓴다.
# 평가 뒤 자동 점검(scripts/55_run_record.py)이 기준을 넘으면 종료 코드 3 으로 끝난다.
# 기준선 측정 뒤에는 이 파일과 scripts/lm_eval_tasks/, score_humaneval.py 를 고치지 않는다 (고치면 전 구성을 다시 재야 함).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"                     # 태스크가 data/eval/*.jsonl 을 상대 경로로 읽음
NAME="${1:?구성 이름}"; LIMIT="${2:-}"
PORT="${PORT:-8090}"; NP="${NP:-1}"; SEED="${SEED:-1234}"
TASKS="${TASKS:-q4_mmlu_pro,q4_gsm8k,q4_kmmlu,q4_humaneval}"
OUT="results/raw/$NAME"
if [ -e "$OUT" ] && [ "${RESUME:-0}" != 1 ]; then
  echo "이미 있는 실행 ID: $NAME. 덮어쓰지 않는다. 다시 재려면 새 ID, 끊긴 실행을 이으려면 RESUME=1" >&2; exit 4
fi
mkdir -p "$OUT"
.venv/bin/python scripts/55_run_record.py start "$NAME" "$LIMIT"     # 실행 기록 + 실행 전 점검 (슬롯당 컨텍스트, 모델 해시)

ARGS=(--model local-chat-completions
      --model_args "model=$NAME,base_url=http://127.0.0.1:$PORT/v1/chat/completions,num_concurrent=$NP,max_retries=3,timeout=3600,seed=$SEED"
      --apply_chat_template
      --include_path scripts/lm_eval_tasks
      --tasks "$TASKS"
      --seed "$SEED"
      --log_samples
      --use_cache "$OUT/cache/lm"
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

# 자동 점검: 빈 응답·추출 실패 비율, 출력 상한 도달 수, 속도·메모리·온도 집계. 기준을 넘으면 여기서 실패한다
.venv/bin/python scripts/55_run_record.py finish "$NAME"

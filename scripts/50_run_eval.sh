#!/usr/bin/env bash
# 떠 있는 llama-server 에 대해 4개 벤치마크를 돌린다 (lm-eval → OpenAI 호환 주소).
#
#   scripts/50_run_eval.sh <실행 ID> [문항 수 제한]
#   RESUME=1 scripts/50_run_eval.sh <실행 ID> [문항 수 제한]     # 끊긴 실행을 이어서 (끝난 문항은 다시 묻지 않음)
#
# 결과: results/raw/<실행 ID>/ (실행 기록 run.json, lm-eval 원본 출력과 문항별 응답, HumanEval 채점 결과)
# 이미 있는 실행 ID 는 덮어쓰지 않는다. 다시 재려면 새 ID 를 쓴다.
# 점수는 scripts/57_score.py 가 만든 scores.json 에서만 읽는다 (채점 규칙과 근거: EVAL_CRITERIA.md 4장).
# 이 파일과 scripts/lm_eval_tasks/ 는 프롬프트와 생성 설정을 정한다. 고치면 기준선을 포함한 전 구성을 다시 재야 한다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"                     # 태스크가 data/eval/*.jsonl 을 상대 경로로 읽음
NAME="${1:?구성 이름}"; LIMIT="${2:-}"
PORT="${PORT:-8090}"; NP="${NP:-1}"; SEED="${SEED:-1234}"
TASKS="${TASKS:-q4_mmlu_pro,q4_gsm8k,q4_kmmlu,q4_humaneval}"
[ "$NP" = 4 ] || [ "${ALLOW_NP:-}" = 1 ] || { echo "동시 요청 수 NP=$NP (고정 설정은 4). scripts/71_measure.sh 로 실행한다" >&2; exit 3; }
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

# 채점: 저장된 응답 원문을 scripts/57_score.py 로 채점한다 (HumanEval 은 격리 컨테이너에서 실행). 결과는 scores.json
.venv/bin/python scripts/57_score.py "$NAME"

# 실행 기록 마무리: 점수와 실패 문항 수, 출력 상한 도달 수, 속도·메모리·온도 집계
.venv/bin/python scripts/55_run_record.py finish "$NAME"

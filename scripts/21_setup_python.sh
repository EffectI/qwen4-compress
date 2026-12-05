#!/usr/bin/env bash
# 평가용 파이썬 환경(.venv)을 만들고 lm-eval 을 설치한다. 설치된 버전을 results/python_env.txt 에 기록한다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LM_EVAL_VERSION="${LM_EVAL_VERSION:-0.4.13}"

[ -d "$ROOT/.venv" ] || python3 -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install -q --upgrade pip
"$ROOT/.venv/bin/pip" install -q "lm-eval[api]==$LM_EVAL_VERSION"
mkdir -p "$ROOT/results"
{
  "$ROOT/.venv/bin/python" --version
  "$ROOT/.venv/bin/pip" freeze
} > "$ROOT/results/python_env.txt"
grep -i -E "^(lm.eval|datasets|openai|transformers|torch|numpy|huggingface.hub|tiktoken|aiohttp|tenacity)==" "$ROOT/results/python_env.txt" || true

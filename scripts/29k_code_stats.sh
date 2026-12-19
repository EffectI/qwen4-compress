#!/usr/bin/env bash
# 코드 글(파이썬 표준 라이브러리, scripts/20c_build_code_calib.py)의 전문가 사용 통계 (2026-12-19).
# 영어·한국어 통계와 같은 모델(UD-Q4_K_XL), 같은 토큰 수(1,048,576), 같은 조각 길이(2048).
#   tmux new -d -s q4p_code_stats 'scripts/29k_code_stats.sh'
set -euo pipefail
cd /home/data/qwen4-compression
scripts/24_expert_usage.sh code_py results/expert_usage/code_py_UD-Q4_K_XL.json 1048576 code_py:txt:calib/data/code_py_calib.txt
.venv/bin/python -I scripts/27_expert_usage_analyze.py results/expert_usage/code_py_UD-Q4_K_XL.json \
  --sel results/expert_usage/selections/wsum_pool_K224.json --sel results/expert_usage/selections/reap_pool_K192.json \
  --sel results/expert_usage/selections/reap_pool_K160.json --sel results/expert_usage/selections/reap_pool_K128.json \
  --out-prefix results/expert_usage/code_py_UD-Q4_K_XL
echo "끝 $(date '+%F %T')"

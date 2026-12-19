#!/usr/bin/env bash
# 수학·코드 문답 글의 전문가 사용 통계 (2026-12-19). scripts/20d_build_codemath_calib.py 로 만든 글 4개를 한 번 모델 로드로.
# 영어·한국어·코드(표준 라이브러리) 통계와 같은 모델(UD-Q4_K_XL), 같은 토큰 수(묶음마다 1,048,576), 같은 조각 길이(2048).
#   일반 글(txt): 파일 전체를 토큰화해 2048 토큰씩 자름.
#   채팅 꼴(jsonl): 줄 하나(대화 하나) = 시퀀스 하나, 특수 토큰 해석, 2048 토큰에서 자름. 합계가 1,048,576 을 넘기 전까지.
#   tmux new -d -s q4p_codemath_stats 'scripts/29l_codemath_stats.sh'
set -euo pipefail
cd /home/data/qwen4-compression
scripts/24_expert_usage.sh codemath results/expert_usage/codemath_UD-Q4_K_XL.json 1048576 \
  codeqa:txt:calib/data/codeqa_calib.txt codeqa_chat:jsonl:calib/data/codeqa_chat_calib.jsonl \
  math_orca:txt:calib/data/math_orca_calib.txt math_orca_chat:jsonl:calib/data/math_orca_chat_calib.jsonl
for g in codeqa codeqa_chat math_orca math_orca_chat; do
  .venv/bin/python -I scripts/27_expert_usage_analyze.py results/expert_usage/codemath_UD-Q4_K_XL.json --group $g \
    --sel results/expert_usage/selections/wsum_pool_K224.json --sel results/expert_usage/selections/reap_pool_K192.json \
    --out-prefix results/expert_usage/codemath_${g}_UD-Q4_K_XL
done
echo "끝 $(date '+%F %T')"

#!/usr/bin/env bash
# 논문 모델 만들기 마무리 (2026-12-21): 재표집 통계(scripts/29t_resample_stats.sh)가 끝나고 점검을 통과한 뒤
#   R1~R3 선택 목록 → R1~R3 모델 → 표(dropped_share, jaccard) → 14개 모델의 기록 확인.
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
PY=.venv/bin/python
$PY -I scripts/29w_check_resample_stats.py
$PY -I scripts/29n_select_paper.py rlists
scripts/29o_build_paper.sh R1 R2 R3
$PY -I scripts/29n_select_paper.py tables
$PY -I scripts/29z_check_paper_records.py

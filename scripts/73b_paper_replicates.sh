#!/usr/bin/env bash
# 논문 통제 실험의 추가 측정 5회 (PAPER_PROTOCOL.md 8장 2026-12-22 변경 기록, 사용자 승인).
#
#   tmux new -d -s q4m_paper_rep 'scripts/73b_paper_replicates.sh 2>&1 | tee -a logs/paper_chain.log'
#
# 순서와 실행 ID는 변경 기록에 적은 그대로다. A5를 맨 앞과 맨 뒤에 둔다.
# 모델 파일, 고정 설정, 채점은 첫 실행과 같다. 한 실행이 실패하면 뒤 실행은 돌리지 않는다(73_paper_chain.sh 의 규칙).
set -uo pipefail
cd "$(dirname "$0")/.."
A5=P5_Q2_K192_reap_pool5c
exec scripts/73_paper_chain.sh \
  "paper_K192_A5_run3 $A5" \
  "paper_K192_Le_run2 PP_Q2_K192_Le" \
  "paper_K192_Lk_run2 PP_Q2_K192_Lk" \
  "paper_K192_Dk35_run2 PP_Q2_K192_Dk35" \
  "paper_K192_A5_run4 $A5"

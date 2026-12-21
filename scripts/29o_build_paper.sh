#!/usr/bin/env bash
# 논문 통제 실험(PAPER_PROTOCOL.md 3장) 모델 만들기 (2026-12-21).
# 기존 P5 구성과 같은 절차: scripts/29m_build_pruned_multi.sh (25_prune_gguf.py --drop-mtp → 테이블 하드 링크
#   → 29f_record_pruned.py → 29g_check_pruned.py) 를 그대로 부르고, 뒤에 29q_paper_provenance.py 로
#   provenance.json 에 통계 파일 해시를 덧붙인다. GPU 를 쓰지 않는다.
#
#   scripts/29o_build_paper.sh Le Lk Lc Lq Lcq Lm Se Sk Sc Sq Sm      (선택 목록 paper_<이름>_K192 가 있어야 함)
#   scripts/29o_build_paper.sh R1 R2 R3
# 모델: models/pruned/PP_Q2_K192_<이름>/PP_Q2_K192_<이름>.gguf. 로그: logs/multi/build.log (29m), logs/paper_build.log
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
for n in "$@"; do
  c=PP_Q2_K192_$n
  if [ -f "models/pruned/$c/provenance.json" ] && grep -q '"paper"' "models/pruned/$c/provenance.json"; then
    echo "[$(date '+%F %T')] $c: 이미 있음, 건너뜀" | tee -a logs/paper_build.log; continue
  fi
  scripts/29m_build_pruned_multi.sh "$c:paper_${n}_K192" || { echo "만들기 실패: $c" | tee -a logs/paper_build.log; exit 1; }
  .venv/bin/python -I scripts/29q_paper_provenance.py "$c" "$n" 2>&1 | tee -a logs/paper_build.log
  [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "provenance 보강 실패: $c" | tee -a logs/paper_build.log; exit 1; }
done
echo "[$(date '+%F %T')] 끝: $*" | tee -a logs/paper_build.log

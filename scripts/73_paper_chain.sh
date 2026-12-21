#!/usr/bin/env bash
# 논문용 보정 분야 통제 실험(PAPER_PROTOCOL.md)의 전체 문항 측정을 사전 등록한 순서로 차례로 돌린다.
#
#   tmux new -d -s q4m_paper_chain 'scripts/73_paper_chain.sh 2>&1 | tee -a logs/paper_chain.log'
#
# 구성마다 scripts/71_measure.sh 를 한 번 부른다 (고정 설정 그대로, 전체 1,064문항, 1회).
# 이미 scores.json 이 있는 실행 ID는 건너뛴다. 한 구성이 실패하면 뒤 구성은 돌리지 않고 끝낸다 (다시 시도하지 않음).
# 인자를 주면 그 줄들만 돌린다:  scripts/73_paper_chain.sh "paper_K192_Le PP_Q2_K192_Le" …
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
say() { echo "[$(date '+%F %T')] $*"; }
unset LIMIT RESUME   # 전체 문항, 새 실행만. 환경에서 물려받지 않는다
A5=P5_Q2_K192_reap_pool5c
PLAN=(
  "paper_K192_A5_run1 $A5"
  "paper_K192_Le PP_Q2_K192_Le" "paper_K192_Lk PP_Q2_K192_Lk" "paper_K192_Lc PP_Q2_K192_Lc"
  "paper_K192_Lq PP_Q2_K192_Lq" "paper_K192_Lcq PP_Q2_K192_Lcq" "paper_K192_Lm PP_Q2_K192_Lm"
  "paper_K192_Dk15 PP_Q2_K192_Dk15" "paper_K192_Dk25 PP_Q2_K192_Dk25" "paper_K192_Dk35 PP_Q2_K192_Dk35"
  "paper_K192_Se PP_Q2_K192_Se" "paper_K192_Sk PP_Q2_K192_Sk" "paper_K192_Sc PP_Q2_K192_Sc"
  "paper_K192_Sq PP_Q2_K192_Sq" "paper_K192_Sm PP_Q2_K192_Sm"
  "paper_K192_R1 PP_Q2_K192_R1" "paper_K192_R2 PP_Q2_K192_R2" "paper_K192_R3 PP_Q2_K192_R3"
  "paper_K192_A5_run2 $A5"
  "paper_K128_A5 P5_Q2_K128_reap_pool5c" "paper_K160_A5 P5_Q2_K160_reap_pool5c" "paper_K224_A5 P5_Q2_K224_reap_pool5c"
)
[ "$#" -gt 0 ] && PLAN=("$@")
for line in "${PLAN[@]}"; do
  set -- $line; ID="$1"; C="$2"; D="models/pruned/$C"
  [ -f "results/raw/$ID/scores.json" ] && { say "이미 끝남: $ID → 건너뜀"; continue; }
  [ -e "results/raw/$ID" ] && { say "끊긴 실행이 있음: $ID → 멈춤 (지휘가 확인)"; exit 1; }
  [ -f "$D/$C.gguf" ] || { say "모델 없음: $D/$C.gguf → 멈춤"; exit 1; }
  # .gguf 는 바이트 대조·기록보다 먼저 생기므로, 만들기가 끝났다는 표시(provenance.json)까지 확인한다
  [ -f "$D/provenance.json" ] || { say "만들기가 끝나지 않음(provenance.json 없음): $D → 멈춤"; exit 1; }
  case "$C" in PP_*) grep -q '"paper"' "$D/provenance.json" || { say "provenance.json 에 paper 항목 없음: $D → 멈춤"; exit 1; };; esac
  say "== 측정 $ID ($C)"
  PLE="$D/Qwen4-35B-A3B-engram-IQ4_NL.gguf" \
    NOTE="논문 통제 실험(PAPER_PROTOCOL.md): $C, UD-Q2_K_XL 바탕, 선택 목록은 $D/provenance.json (확증 판정 대상 아님)" \
    scripts/71_measure.sh "$ID" "$D/$C.gguf" 1 2>&1 | tee -a "logs/${ID}_pipeline.log"
  rc=${PIPESTATUS[0]}
  if [ "$rc" -ne 0 ] || [ ! -f "results/raw/$ID/scores.json" ]; then
    say "실패: $ID (종료 코드 $rc) → 뒤 구성은 돌리지 않음"; exit 1
  fi
  say "끝: $ID"
done
say "== 차례 끝"

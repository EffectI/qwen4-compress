#!/usr/bin/env bash
# 구성 하나를 측정한다. 접속이 끊겨도 돌도록 tmux 안에서 실행한다.
#
#   tmux new -d -s q4m_<구성> 'scripts/71_measure.sh <구성 이름> <본체 첫 조각.gguf> [횟수] 2>&1 | tee -a logs/<구성>_pipeline.log'
#
#   횟수 1 (기본)  실행 ID = <구성 이름>
#   횟수 2 이상    실행 ID = <구성 이름>_run1, _run2 …  끝나면 scripts/56_compare_runs.py 로 대조
#   PLE=<N-gram 테이블 파일> 을 주면 40_serve.sh 에 넘겨 --ple 로 지정한다 (조각 파일이 아닌 단일 본체 GGUF 용, 2026-12-16). 그 밖의 서버 인자는 같다.
#   LIMIT=50 을 주면 벤치마크당 앞 50문항만 (작은 시험). 실행 ID 에 _trial50 처럼 표시해서 쓴다.
#
# 고정 설정: 추론 off, 동시 4, 그 밖은 40_serve.sh / 50_run_eval.sh 기본값. 여기서 바꾸지 않는다.
# 실행마다 서버를 새로 띄운다. 같은 서버에서 이어서 재면 앞 실행의 상태가 남아 응답이 달라진다 (2026-12-05 확인).
#
# 자동으로 멈추는 경우 (다시 시도하지 않고 로그를 올린 뒤 끝낸다):
#   서버가 올라가지 않음 / GPU 90°C 이상 60초 연속 / 평가 오류 / 시작 전 점검 실패(슬롯당 컨텍스트 불일치, 모델 해시 기록 없음)
# 실행마다 results/ledger.csv 에 한 줄을 추가한다. NOTE="무엇을 바꾼 구성인지" 를 주면 가설 칸에 들어간다.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
CONFIG="${1:?구성 이름}"; MODEL="${2:?본체 첫 조각 gguf}"; RUNS="${3:-1}"
LIMIT="${LIMIT:-}"
THINK=off; NP=4
TEMP_LIMIT=90; TEMP_SAMPLES=12        # 5초 간격 12회 = 60초 연속
say() { echo "[$(date '+%F %T')] $*"; }

publish() {
  git add -A results logs scripts 2>/dev/null
  git commit -q -m "$1

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q && say "커밋·푸시: $1"
}
LEDGER=results/ledger.csv
[ -f "$LEDGER" ] || echo "run_id,started,hypothesis,command,items,mean_score,failed_items,outcome,evidence,decision,decision_reason" > "$LEDGER"
ledger() {   # ledger <실행 ID> <결과>
  .venv/bin/python - "$1" "$2" "${NOTE:-}" "scripts/71_measure.sh $CONFIG $MODEL $RUNS${LIMIT:+ (LIMIT=$LIMIT)}${PLE:+ (PLE=$PLE)}" <<'PY' >> "$LEDGER"
import csv, json, sys, os
rid, outcome, note, cmd = sys.argv[1:5]
p = f"results/raw/{rid}/run.json"
d = json.load(open(p)) if os.path.exists(p) else {}
b = d.get("benchmarks", {})
csv.writer(sys.stdout).writerow([rid, d.get("started_at", ""), note, cmd, sum(v["n"] for v in b.values()) if b else "",
    f"{d['mean_score']:.4f}" if d.get("mean_score") is not None else "",
    sum(v["empty"] + v["no_match"] for v in b.values()) if b else "", outcome, f"results/raw/{rid}/", "", ""])
PY
}
GUARD=""
cleanup() { scripts/40_serve.sh stop >/dev/null 2>&1; [ -n "$GUARD" ] && kill "$GUARD" 2>/dev/null; GUARD=""; }

[ -f "$MODEL" ] || { say "모델 없음: $MODEL → 중단"; exit 1; }
[ -z "${PLE:-}" ] || [ -f "$PLE" ] || { say "테이블 없음: $PLE → 중단"; exit 1; }
say "== 측정 $CONFIG (추론 $THINK, 동시 $NP, 횟수 $RUNS${LIMIT:+, 문항 제한 $LIMIT})"
IDS=()
FAIL=0
for i in $(seq "$RUNS"); do
  id="$CONFIG"; [ "$RUNS" -gt 1 ] && id="${CONFIG}_run$i"
  [ -e "results/raw/$id" ] && { say "이미 있는 실행 ID: $id → 중단 (새 ID 로 다시 지정)"; FAIL=1; break; }
  say "서버 구동 ($id)"
  scripts/40_serve.sh stop >/dev/null 2>&1
  if ! THINK="$THINK" NP="$NP" scripts/40_serve.sh start "$id" "$MODEL" ${PLE:+"$PLE"}; then
    say "서버 구동 실패 → 중단 (다시 시도하지 않음)"; free -m
    FAIL=1; break
  fi
  rm -f logs/run/overheat
  ( n=0; while sleep 5; do
      t=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader 2>/dev/null | head -1)
      if [ "${t:-0}" -ge "$TEMP_LIMIT" ] 2>/dev/null; then n=$((n+1)); else n=0; fi
      if [ $n -ge $TEMP_SAMPLES ]; then echo "[$(date '+%F %T')] GPU ${t}°C 가 60초 연속 → 중단"; touch logs/run/overheat
        pkill -f "lm_eval"; scripts/40_serve.sh stop >/dev/null 2>&1; exit; fi
    done ) &
  GUARD=$!
  say "== 평가 $id"
  NP="$NP" scripts/50_run_eval.sh "$id" $LIMIT > "logs/eval_$id.log" 2>&1; rc=$?
  tr '\r' '\n' < "logs/eval_$id.log" | grep -E "점수=|평균=|소요|실패|중단" | tail -12
  cleanup
  if [ $rc -ne 0 ] || [ -f logs/run/overheat ]; then say "실패: $id (종료 코드 $rc)"; ledger "$id" "실패(종료 코드 $rc)"; FAIL=1; break; fi
  ledger "$id" "측정 완료"
  IDS+=("$id")
  publish "측정: $id 결과"
done
cleanup
if [ $FAIL -eq 0 ] && [ "${#IDS[@]}" -ge 2 ]; then
  say "== 두 실행 대조: ${IDS[0]} / ${IDS[1]}"
  .venv/bin/python scripts/56_compare_runs.py "${IDS[0]}" "${IDS[1]}" | grep -v '^{' || { say "두 실행 사이에 유의한 차이 → 보고 필요"; FAIL=2; }
fi
[ $FAIL -eq 0 ] || publish "측정: $CONFIG 실패 또는 중단 (로그 포함)"
say "끝 (FAIL=$FAIL)"
exit $FAIL

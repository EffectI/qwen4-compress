#!/usr/bin/env bash
# 0단계 3~4번: 4비트 GGUF 로 벤치마크당 10문항 시험. 접속이 끊겨도 돌도록 tmux 안에서 실행한다.
#
#   tmux new -d -s q4pilot 'scripts/60_pilot.sh 2>&1 | tee -a logs/pilot_pipeline.log'
#
# 순서: 다운로드 완료 대기(끊겼으면 이어받기) → 해시 확인 → 조건 4가지로 10문항씩 → 서버 종료 → 커밋·푸시
#   A  추론 끔, 동시 1     기본 조건, 소요 시간 측정
#   B  추론 끔, 동시 1     A 와 같은 조건을 다시 (재현되는지)
#   C  추론 끔, 동시 4     속도와, A 와 응답이 같은지
#   D  추론 켬, 동시 1     추론을 켰을 때의 소요 시간과 정답 추출
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
QUANT=UD-Q4_K_XL
DIR="models/Qwen4-35B-A3B-GGUF/$QUANT"
MODEL="$DIR/Qwen4-35B-A3B-$QUANT-00001-of-00002.gguf"
TABLE="$DIR/Qwen4-35B-A3B-$QUANT-00002-of-00002.gguf"
LIMIT=10
say() { echo "[$(date '+%F %T')] $*"; }

publish() {   # 결과를 커밋하고 올린다
  git add -A results logs scripts env_check.md 2>/dev/null
  git commit -q -m "$1

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q && say "커밋·푸시: $1"
}

say "다운로드 완료 대기"
while [ ! -f "$MODEL" ] || [ ! -f "$TABLE" ]; do
  if ! pgrep -f "hf download unsloth/Qwen4-35B-A3B-GGUF" >/dev/null; then
    say "다운로드 프로세스가 없음 → 이어받기"
    scripts/10_download_gguf.sh "$QUANT" >> logs/download_$QUANT.log 2>&1 || { say "다운로드 실패"; publish "0단계: 4비트 GGUF 다운로드 실패 (로그)"; exit 1; }
  fi
  sleep 20
done
while pgrep -f "hf download unsloth/Qwen4-35B-A3B-GGUF" >/dev/null; do sleep 5; done
say "다운로드 끝. 해시 확인"
.venv/bin/python scripts/11_verify_hashes.py "$DIR" || { say "해시 불일치 → 중단"; publish "0단계: 4비트 GGUF 해시 불일치로 중단"; exit 1; }

run() {   # run <이름> <추론 on/off> <동시 요청 수>
  local name="$1" think="$2" np="$3"
  say "== $name (추론 $think, 동시 $np)"
  scripts/40_serve.sh stop >/dev/null 2>&1
  if ! THINK="$think" NP="$np" scripts/40_serve.sh start "$name" "$MODEL"; then
    say "서버 구동 실패: $name"; return 1
  fi
  NP="$np" scripts/50_run_eval.sh "$name" "$LIMIT" > "logs/eval_$name.log" 2>&1
  local rc=$?
  tail -25 "logs/eval_$name.log"
  scripts/40_serve.sh stop
  [ $rc -eq 0 ] || say "평가 실패: $name (exit $rc)"
  return $rc
}

FAIL=0
run pilot_A_think-off_np1 off 1 || FAIL=1
if [ $FAIL -eq 0 ]; then
  run pilot_B_think-off_np1 off 1 || FAIL=1
  run pilot_C_think-off_np4 off 4 || FAIL=1
  run pilot_D_think-on_np1  on  1 || FAIL=1
fi
scripts/40_serve.sh stop >/dev/null 2>&1
if [ $FAIL -eq 0 ]; then
  publish "0단계: 4비트 GGUF 10문항 시험 결과 (조건 4가지)"
else
  publish "0단계: 4비트 GGUF 10문항 시험 — 일부 실패 (로그 포함)"
fi
say "끝 (FAIL=$FAIL)"

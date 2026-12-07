#!/usr/bin/env bash
# 1번기에 있는 저장소·도구·평가 자료·원본 모델(BF16 GGUF)을 2번기(spark2)의 같은 절대 경로로 보낸다.
# 인터넷에서 아무것도 받지 않는다. 2번기의 기존 파일은 지우지 않는다 (rsync --delete 쓰지 않음).
# 사용: scripts/13_send_to_spark2.sh <단계>
#   small  저장소 본체·.venv·llama.cpp(build 포함)·평가 문항 rsync (디스크 부하 작음)
#   image  HumanEval 채점 이미지 spark-llm-sandbox:latest 를 docker save | docker load (2번기에 같은 이름 있으면 중단)
#   model  BF16 GGUF 3개 rsync (106GB). 1번기 측정(q4ppl, q4m_*, llama-server/llama-perplexity)이 끝날 때까지 기다린 뒤 시작
#   build  2번기에서 llama-quantize 빌드 (scripts/14_spark2_build_quantize.sh 를 2번기에서 실행)
#   nopush 2번기 사본의 push 주소만 막는다 (fetch 주소 유지)
#   check  2번기에서 읽기 전용 점검 (--help, --version, lm_eval, docker, git, BF16 sha256 대조)
#   all    small → nopush → build → image → model → check
# 긴 전송은 tmux 에서: tmux new -d -s q4xfer 'scripts/13_send_to_spark2.sh model 2>&1 | tee -a logs/send_spark2.log'
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${SPARK2_HOST:-spark2}"
DEST="$ROOT"              # 같은 절대 경로 (.venv, CMakeCache 에 절대 경로가 들어 있음)
IMAGE="spark-llm-sandbox:latest"
BF16_DIR="models/Qwen4-35B-A3B-GGUF/BF16"
cd "$ROOT"

log() { echo "[$(date '+%F %T')] $*"; }

# 첫 전송 전 안전 확인: 2번기에 대상 폴더가 이미 있는데 이 스크립트로 만든 사본이 아니면 멈춘다.
guard_remote() {
  if ssh "$HOST" "test -e '$DEST'"; then
    if ! ssh "$HOST" "test -f '$DEST/scripts/13_send_to_spark2.sh'"; then
      log "중단: 2번기에 $DEST 가 이미 있고 이 스크립트로 만든 사본이 아님"; exit 3
    fi
  fi
  ssh "$HOST" "mkdir -p '$DEST'"
}

step_small() {
  guard_remote
  log "small: 저장소 본체 전송 시작"
  local t0=$SECONDS
  rsync -aR --info=stats1 \
    --exclude='__pycache__/' \
    --exclude='logs/run/*.pid' \
    --exclude='results/raw/*/cache/' \
    .git scripts results logs research \
    EVAL_CRITERIA.md CLAUDE.md REPORT.md env_check.md .gitignore .claude \
    data/eval .venv tools/llama.cpp tools/obsidian_push.sh \
    "$HOST:$DEST/"
  log "small: 끝 ($((SECONDS - t0))초)"
}

step_nopush() {
  ssh "$HOST" "git -C '$DEST' remote set-url --push origin DISABLED_on_spark2 && git -C '$DEST' remote -v"
}

step_build() {
  local t0=$SECONDS
  log "build: 2번기에서 llama-quantize 빌드"
  ssh "$HOST" "bash '$DEST/scripts/14_spark2_build_quantize.sh'"
  log "build: 끝 ($((SECONDS - t0))초)"
}

step_image() {
  if ssh "$HOST" "docker image inspect '$IMAGE' >/dev/null 2>&1"; then
    log "중단: 2번기에 $IMAGE 가 이미 있음 (덮어쓰지 않음)"; exit 4
  fi
  local t0=$SECONDS
  log "image: $IMAGE 전송 ($(docker image inspect -f '{{.Id}}' "$IMAGE"))"
  docker save "$IMAGE" | ssh "$HOST" docker load
  ssh "$HOST" "docker image inspect -f '{{.Id}}' '$IMAGE'"
  log "image: 끝 ($((SECONDS - t0))초)"
}

# 측정 중 판단: tmux 세션 이름(q4ppl, q4m_* 등)은 작업이 끝나도 빈 셸로 남을 수 있으므로 보지 않고,
# 실제 측정 프로세스(llama-server, llama-perplexity, lm_eval)가 있는지로 판단한다.
measuring() {
  # 명령줄 맨 앞(실행 파일 자리, 또는 python 다음 자리)만 본다. 패턴 문자열을 품은 셸이 자기 자신에 걸리지 않게 한다.
  pgrep -f '^[^ ]*(llama-server|llama-perplexity|lm_eval)( |$)' >/dev/null && return 0
  pgrep -f '^[^ ]*python[0-9.]* [^ ]*lm_eval( |$)' >/dev/null && return 0
  pgrep -f '^[^ ]*python[0-9.]* -m lm_eval( |$)' >/dev/null && return 0
  return 1
}

step_model() {
  while measuring; do
    log "model: 1번기 측정 중 (q4ppl/q4m_* 또는 llama-server/perplexity). 60초 뒤 다시 확인"
    sleep 60
  done
  guard_remote
  ssh "$HOST" "mkdir -p '$DEST/$BF16_DIR'"
  local t0=$SECONDS
  log "model: BF16 전송 시작"
  rsync -a --info=progress2 --no-inc-recursive "$BF16_DIR/" "$HOST:$DEST/$BF16_DIR/"
  log "model: 끝 ($((SECONDS - t0))초)"
}

step_check() {
  log "check: 2번기 읽기 전용 점검"
  ssh "$HOST" "cd '$DEST' && set -x
    tools/llama.cpp/build/bin/llama-quantize --help 2>&1 | head -120
    tools/llama.cpp/build/bin/llama-server --version 2>&1
    .venv/bin/lm_eval --help >/dev/null 2>&1; echo lm_eval_help_exit=\$?
    .venv/bin/python -c 'import lm_eval, datasets, numpy; print(lm_eval.__version__)'
    docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --entrypoint python3 '$IMAGE' -c \"print('ok')\"
    git status -sb | head
    git log --oneline -1
    git remote -v"
  log "check: BF16 sha256 (2번기에서 계산) 대조"
  local bad=0 checked=0
  while IFS=$'\t' read -r rel size sha _; do
    case "$rel" in BF16/*) ;; *) continue ;; esac
    local f="models/Qwen4-35B-A3B-GGUF/$rel"
    local rs rh
    rs=$(ssh -n "$HOST" "stat -c %s '$DEST/$f'")
    rh=$(ssh -n "$HOST" "sha256sum '$DEST/$f'" | cut -d' ' -f1)
    if [ "$rs" = "$size" ] && [ "$rh" = "$sha" ]; then r=일치; else r=불일치; bad=1; fi
    printf '%s\t%s\t%s\t%s\n' "$rel" "$rs" "$rh" "$r"; checked=$((checked + 1))
  done < results/model_hashes.tsv
  local n; n=$(grep -c $'^BF16/' results/model_hashes.tsv)
  [ "$checked" -eq "$n" ] || { log "check: 대조한 파일 수 $checked / $n"; exit 6; }
  [ $bad -eq 0 ] || { log "check: 해시 불일치 있음"; exit 5; }
}

case "${1:-}" in
  small) step_small ;;
  image) step_image ;;
  model) step_model ;;
  build) step_build ;;
  nopush) step_nopush ;;
  check) step_check ;;
  all) step_small; step_nopush; step_build; step_image; step_model; step_check ;;
  *) echo "사용: $0 {small|image|model|build|nopush|check|all}" >&2; exit 2 ;;
esac

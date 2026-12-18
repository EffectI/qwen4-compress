#!/usr/bin/env bash
# 저비트 양자화 + 가지치기 조합 (2026-12-18 지휘 지시). 1차 선별에서 고른 선택 목록을 저비트 바탕에 그대로 적용한다.
#
#   scripts/29e_lowbit_pruned.sh check   테이블 동일성: UD-Q4_K_XL 둘째 조각 ↔ UD-Q2_K_XL/UD-IQ2_XXS/UD-IQ1_S 둘째 조각(전체 cmp),
#                                         둘째 조각 ↔ 단일 테이블(헤더 192B 뒤 cmp)  → logs/lowbit/table_check.log
#   scripts/29e_lowbit_pruned.sh dry     저비트 바탕 8개 구성의 25_prune_gguf.py --dry-run (블록 크기 검사)
#   scripts/29e_lowbit_pruned.sh build   10개 구성 폴더 만들기: 본체(자르기 또는 기존 선별본 하드 링크) + 테이블 하드 링크
#                                         + 해시 재계산·출처 기록 (29f_record_pruned.py)
#   scripts/29e_lowbit_pruned.sh kld     새로 만든 8개의 KL 발산 (영어·한국어, 78_kld_run.sh). 결과가 있으면 건너뜀
#   scripts/29e_lowbit_pruned.sh table   results/ppl_screen/table_lowbit.md (79b_kld_table_lowbit.py)
#   scripts/29e_lowbit_pruned.sh smoke   P_Q2_K192 서버 기동 시험 (평가 없음) → logs/lowbit/smoke_P_Q2_K192.txt
#
# 순서: check → dry → build (파일과 해시를 전부 끝낸 뒤) → kld (tmux q4p_lowbit) → table → smoke
# 멈추는 경우: 단계 하나가 실패하면 뒤로 가지 않는다 (다시 시도하지 않는다).
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
PY=.venv/bin/python
D=models/Qwen4-35B-A3B-GGUF
P=models/pruned
SEL=results/expert_usage/selections
TABLE_SRC=$P/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf
TNAME=Qwen4-35B-A3B-engram-IQ4_NL.gguf
L=logs/lowbit; mkdir -p $L
say() { echo "[$(date '+%F %T')] $*"; }
first() { echo "$D/$1/Qwen4-35B-A3B-$1-00001-of-00002.gguf"; }
second() { echo "$D/$1/Qwen4-35B-A3B-$1-00002-of-00002.gguf"; }

# 구성 이름 바탕 선택목록
CONFIGS="P_Q4_K160:UD-Q4_K_XL:reap_pool_K160
P_Q4_K128:UD-Q4_K_XL:reap_pool_K128
P_Q2_K224:UD-Q2_K_XL:wsum_pool_K224
P_Q2_K192:UD-Q2_K_XL:reap_pool_K192
P_Q2_K160:UD-Q2_K_XL:reap_pool_K160
P_Q2_K128:UD-Q2_K_XL:reap_pool_K128
P_IQ2XXS_K224:UD-IQ2_XXS:wsum_pool_K224
P_IQ2XXS_K192:UD-IQ2_XXS:reap_pool_K192
P_IQ1S_K224:UD-IQ1_S:wsum_pool_K224
P_IQ1S_K192:UD-IQ1_S:reap_pool_K192"
NEW="P_Q2_K224 P_Q2_K192 P_Q2_K160 P_Q2_K128 P_IQ2XXS_K224 P_IQ2XXS_K192 P_IQ1S_K224 P_IQ1S_K192"

stage_check() {
  {
    say "테이블 조각 inode·링크 수"
    for q in UD-Q4_K_XL UD-Q2_K_XL UD-IQ2_XXS UD-IQ1_S; do stat -c '%i %h %s %n' "$(second $q)"; done
    stat -c '%i %h %s %n' $TABLE_SRC
    for q in UD-Q2_K_XL UD-IQ2_XXS UD-IQ1_S; do
      say "전체 cmp: UD-Q4_K_XL 둘째 조각 ↔ $q 둘째 조각"
      cmp "$(second UD-Q4_K_XL)" "$(second $q)" && echo "같음" || return 1
    done
    say "헤더(앞 192B) 차이: UD-Q2_K_XL 둘째 조각 ↔ 단일 테이블 (cmp -l: 오프셋 8진 값)"
    cmp -l <(head -c 192 "$(second UD-Q2_K_XL)") <(head -c 192 $TABLE_SRC)
    say "헤더 뒤 cmp (-i 192): UD-Q2_K_XL 둘째 조각 ↔ 단일 테이블"
    cmp -i 192 "$(second UD-Q2_K_XL)" $TABLE_SRC && echo "같음" || return 1
  } 2>&1 | tee $L/table_check.log
  return "${PIPESTATUS[0]}"
}

stage_dry() {
  for row in $CONFIGS; do
    IFS=: read -r c q s <<< "$row"
    [ "$q" = UD-Q4_K_XL ] && continue
    say "dry-run $c ($q, $s)"
    $PY -I scripts/25_prune_gguf.py --src "$(first $q)" --sel $SEL/$s.json --out /dev/null --drop-mtp --dry-run 2>&1 | grep -v '^KV' || return 1
  done 2>&1 | tee $L/dry_run.log
  return "${PIPESTATUS[0]}"
}

stage_build() {
  for row in $CONFIGS; do
    IFS=: read -r c q s <<< "$row"
    out=$P/$c/$c.gguf
    if [ -f "$P/$c/provenance.json" ]; then say "$c: 있음, 건너뜀"; continue; fi
    mkdir -p $P/$c
    if [ "$q" = UD-Q4_K_XL ]; then
      src=$P/screen/${s}_UD-Q4_K_XL.gguf
      say "$c: 하드 링크 ← $src"
      [ -e "$out" ] || ln "$src" "$out" || return 1
      cp $P/screen/kept/${s}_UD-Q4_K_XL.json $P/$c/kept_experts.json || return 1
      link=(--linked-from "$src")
    else
      say "$c: 자르기 ($q, $s)"
      $PY -I scripts/25_prune_gguf.py --src "$(first $q)" --sel $SEL/$s.json --out "$out.part" --drop-mtp \
          --kept-json $P/$c/kept_experts.json > $L/prune_$c.log 2>&1 || { say "자르기 실패: $c ($L/prune_$c.log)"; rm -f "$out.part"; return 1; }
      tail -2 $L/prune_$c.log
      mv "$out.part" "$out" || return 1
      link=()
    fi
    [ -e "$P/$c/$TNAME" ] || ln $TABLE_SRC "$P/$c/$TNAME" || return 1
    $PY -I scripts/29f_record_pruned.py "$c" "$(first $q)" $SEL/$s.json "$out" "$P/$c/$TNAME" "${link[@]}" || { say "기록 실패: $c"; return 1; }
  done 2>&1 | tee -a $L/build.log
  return "${PIPESTATUS[0]}"
}

stage_kld() {
  say "시작 전 메모리 (Dirty·Writeback 은 기록만 한다)"; grep -E '^(MemAvailable|Cached|Dirty|Writeback):' /proc/meminfo; free -g | head -2
  for c in $NEW; do
    for lang in en ko; do
      if [ -f results/ppl_screen/$lang/$c.json ]; then say "$lang/$c 있음, 건너뜀"; continue; fi
      scripts/78_kld_run.sh quant $lang "$c" "$P/$c/$c.gguf" "$P/$c/$TNAME" || { say "KL 실패: $lang/$c → 중단"; return 1; }
    done
  done
}

stage_table() { $PY -I scripts/79b_kld_table_lowbit.py; }

stage_smoke() {
  # LOG_VERBOSITY=5 를 주면 서버 로그 단계만 올려 다시 띄운다 (기본 단계에서는 print_info: n_expert 줄이 찍히지 않음).
  # LLAMA_ARG_LOG_VERBOSITY 는 40_serve.sh 한 번의 환경에만 넣고 셸에 남기지 않는다.
  local V=${LOG_VERBOSITY:-} c=P_Q2_K192
  local NAME=smoke_P_Q2_K192${V:+_v} OUT=$L/smoke_P_Q2_K192${V:+_v}.txt
  if tmux ls 2>/dev/null | grep -q '^q4m_' || pgrep -f 'llama.cpp/build/bin/llama-(server|perplexity)' >/dev/null; then
    say "측정 또는 서버가 돌고 있어 시작하지 않는다"; return 1
  fi
  env | grep -q '^LLAMA_ARG_' && { say "LLAMA_ARG_ 변수가 환경에 있음 → 중단"; env | grep '^LLAMA_ARG_'; return 1; }
  trap 'scripts/40_serve.sh stop' RETURN
  { echo "# $(date '+%F %T') $NAME"; echo "## 기동 전 free -m"; free -m | head -2; } > $OUT
  if [ -n "$V" ]; then SERVE_ENV=(env LLAMA_ARG_LOG_VERBOSITY="$V"); else SERVE_ENV=(); fi
  "${SERVE_ENV[@]}" env NP=4 THINK=off scripts/40_serve.sh start $NAME "$P/$c/$c.gguf" "$P/$c/$TNAME" >> $OUT 2>&1 || { echo "기동 실패" >> $OUT; cat $OUT; return 1; }
  sleep 10
  local pid log; pid=$(cat logs/run/server.pid); log=$(cat logs/run/server_log)
  {
    echo "## 서버 로그: $log"
    echo "## 로그의 슬롯·전문가 수"; grep -E "n_slots = |n_ctx_slot|n_expert|expert_count|n_layer |per_layer_token_embd|--ple|ple:" "$log" | head -30
    echo "## 기동 뒤 free -m"; free -m | head -2
    echo "## 서버 RSS"; grep -E 'VmRSS|VmHWM' "/proc/$pid/status"
    echo "## /props"; curl -s -m 5 http://127.0.0.1:8090/props | $PY -c \
      'import sys,json;d=json.load(sys.stdin);print({k:d.get(k) for k in ["model_path","total_slots","build_info"]})'
    echo "## 요청 (max_tokens 64)"; curl -s -m 120 http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' \
      -d '{"messages":[{"role":"user","content":"대한민국의 수도는 어디인가요?"}],"max_tokens":64}'; echo
    echo "## 요청 뒤 free -m"; free -m | head -2
    grep VmHWM "/proc/$pid/status"
  } >> $OUT 2>&1
  cat $OUT
}

stage_precheck() {  # 55_run_record.py start 의 모델 해시 조회(폴더의 *.gguf 를 파일 이름 끝으로 model_hashes.tsv 와 맞춤)를 똑같이 흉내 낸다. 쓰는 것 없음
  $PY -I - $CONFIGS <<'PY'
import csv, sys
from pathlib import Path
ROOT = Path("/home/data/qwen4-compression")
known = {r["file"]: r for r in csv.DictReader((ROOT / "results/model_hashes.tsv").open(), delimiter="\t")}
for row in sys.argv[1:]:
    c = row.split(":")[0]
    folder = ROOT / "models/pruned" / c
    files = []
    for p in sorted(folder.glob("*.gguf")):
        rel = next((k for k in known if k.endswith("/" + p.name) or k == p.name), None)
        files.append((p.name, p.stat().st_size, rel, known[rel]["sha256"][:12] if rel else None, known[rel]["matches_published"] if rel else None,
                      rel is not None and int(known[rel]["size_bytes"]) == p.stat().st_size))
    ok = files and all(f[3] for f in files)
    print(c, "해시 조회 통과" if ok else "해시 기록 없음 → 시작 거부", files)
    for ex in (c, c + "_trial50"):
        print("   실행 ID", ex, "이미 있음" if (ROOT / "results/raw" / ex).exists() else "없음")
PY
}

case "${1:-}" in
  check|dry|build|kld|table|smoke|precheck) stage_$1 ;;
  *) sed -n '2,16p' "$0"; exit 2 ;;
esac

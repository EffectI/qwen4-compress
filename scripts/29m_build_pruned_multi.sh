#!/usr/bin/env bash
# 분야를 늘린 선택 목록(scripts/29h_select_experts_multi.py)으로 UD-Q2_K_XL 바탕 가지치기본을 만든다 (2026-12-19).
# 방식은 scripts/29e_lowbit_pruned.sh build 와 같다: 25_prune_gguf.py --drop-mtp (재양자화 없음, 바이트 복사)
#   → 기존 단일 테이블 하드 링크 → 29f_record_pruned.py (sha256 재계산, provenance.json, pruned_builds.tsv, model_hashes.tsv)
#   → 29g_check_pruned.py (남긴 번호의 바이트가 바탕과 같은지, 전문가 아닌 텐서가 같은지).
#
#   scripts/29m_build_pruned_multi.sh <구성 이름>:<선택 목록 이름> ...
#   예: scripts/29m_build_pruned_multi.sh P3_Q2_K224_reap_pool3:reap_pool3_K224
#
# 이미 provenance.json 이 있는 구성은 건너뛴다. 한 구성이 실패하면 멈춘다(다시 시도하지 않음). 로그: logs/multi/
# GPU 를 쓰지 않는다. 다 만든 뒤에 생성 점검(29j_gen_probe.sh)을 시작한다.
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
PY=.venv/bin/python
Q=UD-Q2_K_XL
BASE=models/Qwen4-35B-A3B-GGUF/$Q/Qwen4-35B-A3B-$Q-00001-of-00002.gguf
TABLE_SRC=models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf
TNAME=Qwen4-35B-A3B-engram-IQ4_NL.gguf
SEL=results/expert_usage/selections
L=logs/multi; mkdir -p $L
say() { echo "[$(date '+%F %T')] $*"; }
{
  say "디스크 가용"; df -h /home/data | tail -1
  for spec in "$@"; do
    IFS=: read -r c s <<< "$spec"
    P=models/pruned/$c; out=$P/$c.gguf
    if [ -f "$P/provenance.json" ]; then say "$c: 있음, 건너뜀"; continue; fi
    [ -f "$SEL/$s.json" ] || { say "선택 목록 없음: $s"; exit 1; }
    mkdir -p "$P"
    say "$c: 자르기 ($Q, $s)"
    $PY -I scripts/25_prune_gguf.py --src "$BASE" --sel "$SEL/$s.json" --out "$out.part" --drop-mtp \
        --kept-json "$P/kept_experts.json" > "$L/prune_$c.log" 2>&1 || { say "자르기 실패: $c ($L/prune_$c.log)"; rm -f "$out.part"; exit 1; }
    tail -2 "$L/prune_$c.log"
    mv "$out.part" "$out" || exit 1
    [ -e "$P/$TNAME" ] || ln "$TABLE_SRC" "$P/$TNAME" || exit 1
    $PY -I scripts/29f_record_pruned.py "$c" "$BASE" "$SEL/$s.json" "$out" "$P/$TNAME" || { say "기록 실패: $c"; exit 1; }
    $PY -I scripts/29g_check_pruned.py "$P" || { say "바이트 대조 실패: $c"; exit 1; }
  done
  say "끝"; grep -E '^(Dirty|Writeback|MemAvailable):' /proc/meminfo
} 2>&1 | tee -a $L/build.log
exit "${PIPESTATUS[0]}"

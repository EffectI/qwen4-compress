#!/usr/bin/env bash
# 가지치기 1차 선별 파이프라인 (2026-12-17 지휘 지시: A 한국어 통계, B 선택 목록, C KL 발산 선별, D 선택 수 9/10, E 저비트 라우팅).
# 단계마다 산출물이 이미 있으면 건너뛰므로, 중간에 끊기면 같은 명령으로 다시 돌리면 끝난 것 뒤부터 잇는다.
#
#   scripts/29c_screen_pipeline.sh stats    A(한국어 1M 토큰, UD-Q4_K_XL) + E 통계(UD-Q2_K_XL·UD-Q4_K_XL 영어/한국어 각 204,800 토큰)
#   scripts/29c_screen_pipeline.sh select   B 선택 목록과 표 (29_select_experts.py), E 비교 (29d_lowbit_routing.py)
#   scripts/29c_screen_pipeline.sh base     C 기준 로짓 (가지치기 전 UD-Q4_K_XL, 영어·한국어)
#   scripts/29c_screen_pipeline.sh refs     C 잣대: UD-Q4_K_XL 자기 대조, UD-Q3/Q2_K_XL, UD-IQ2_XXS, UD-IQ1_S, 공개본 REAP128
#   scripts/29c_screen_pipeline.sh pruned   C 가지치기본 만들기(selections/manifest.json 의 build 목록) + KL 발산
#   scripts/29c_screen_pipeline.sh used     D 가장 좋은 K192·K160 에 expert_used_count 9, 10
#   scripts/29c_screen_pipeline.sh table    결과 표 (79_kld_table.py)
#   scripts/29c_screen_pipeline.sh all      위 순서대로 전부
#
# tmux 안에서 실행한다: tmux new -d -s q4p_screen 'scripts/29c_screen_pipeline.sh all 2>&1 | tee -a logs/screen_pipeline.log'
# 멈추는 경우: 단계 하나가 실패하면 뒤 단계로 가지 않는다 (다시 시도하지 않는다).
set -uo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
PY=.venv/bin/python
D=models/Qwen4-35B-A3B-GGUF
Q4=$D/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
Q2=$D/UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf
TABLE=models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf   # 표 데이터는 UD-Q4_K_XL 둘째 조각과 바이트 동일 (헤더 192B 뒤 cmp 일치)
PUB=models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf
EU=results/expert_usage
SCR=models/pruned/screen
EN_TRAIN=data/ppl/wikitext-2-raw/wiki.train.raw
KO_CALIB=calib/data/ko_web_calib.txt
say() { echo "[$(date '+%F %T')] $*"; }

stage_stats() {
  if [ ! -f $EU/ko_web_UD-Q4_K_XL.json ]; then
    say "A: 한국어 통계 1,048,576 토큰 (UD-Q4_K_XL)"
    scripts/24_expert_usage.sh ko_web $EU/ko_web_UD-Q4_K_XL.json 1048576 ko_web:txt:$KO_CALIB || return 1
    [ -f $EU/ko_web_UD-Q4_K_XL.json ] || { say "A 실패: 출력 없음"; return 1; }
  else say "A: 있음, 건너뜀"; fi
  mkdir -p $EU/lowbit
  if [ ! -f $EU/lowbit/en_ko_204800_UD-Q2_K_XL.json ]; then
    say "E: UD-Q2_K_XL 영어·한국어 각 204,800 토큰"
    MODEL=$Q2 scripts/24_expert_usage.sh lowbit_Q2 $EU/lowbit/en_ko_204800_UD-Q2_K_XL.json 204800 \
      wikitext2_train:txt:$EN_TRAIN ko_web:txt:$KO_CALIB || return 1
  else say "E(Q2): 있음, 건너뜀"; fi
  if [ ! -f $EU/lowbit/en_ko_204800_UD-Q4_K_XL.json ]; then
    say "E: UD-Q4_K_XL 같은 204,800 토큰 (같은 토큰에서 비교하기 위한 대조)"
    MODEL=$Q4 scripts/24_expert_usage.sh lowbit_Q4 $EU/lowbit/en_ko_204800_UD-Q4_K_XL.json 204800 \
      wikitext2_train:txt:$EN_TRAIN ko_web:txt:$KO_CALIB || return 1
  else say "E(Q4): 있음, 건너뜀"; fi
}

stage_select() {
  say "A: 한국어 통계 요약 (27_expert_usage_analyze.py, 영어 때와 같은 검증)"
  $PY -I scripts/27_expert_usage_analyze.py $EU/ko_web_UD-Q4_K_XL.json \
      --sel research/sources/anik-jha_REAP128/selections/qwen4-reap50.json > /dev/null || return 1
  say "B: 선택 목록"
  $PY -I scripts/29_select_experts.py || return 1
  say "E: 저비트 라우팅 비교와 크기 표"
  $PY -I scripts/29d_lowbit_routing.py || return 1
}

kld() {  # kld <base|quant> <이름> <모델> [표 파일]  (영어·한국어 둘 다, 결과가 있으면 건너뜀)
  local mode=$1 name=$2 model=$3 ple=${4:-}
  for lang in en ko; do
    if [ -f results/ppl_screen/$lang/$name.json ]; then say "  $lang/$name 있음, 건너뜀"; continue; fi
    scripts/78_kld_run.sh "$mode" "$lang" "$name" "$model" $ple || return 1
  done
}

stage_base() { kld base Q4base "$Q4"; }

stage_refs() {
  kld quant UD-Q4_K_XL_self "$Q4" || return 1
  for q in UD-Q3_K_XL UD-Q2_K_XL UD-IQ2_XXS UD-IQ1_S; do
    kld quant "$q" "$D/$q/Qwen4-35B-A3B-$q-00001-of-00002.gguf" || return 1
  done
  kld quant pub_REAP128_UD-Q4_K_XL "$PUB" "$TABLE" || return 1
}

make_pruned() {  # make_pruned <이름>
  local n=$1 out=$SCR/${1}_UD-Q4_K_XL.gguf
  [ -f "$out" ] && [ -f "$SCR/kept/${n}_UD-Q4_K_XL.json" ] && return 0
  mkdir -p $SCR/kept
  say "가지치기본 만들기: $n"
  $PY -I scripts/25_prune_gguf.py --src "$Q4" --sel $EU/selections/$n.json --out "$out.part" --drop-mtp \
      --kept-json $SCR/kept/${n}_UD-Q4_K_XL.json > logs/screen_prune_$n.log 2>&1 || { say "자르기 실패: $n (logs/screen_prune_$n.log)"; rm -f "$out.part"; return 1; }
  mv "$out.part" "$out"
}

stage_pruned() {
  local names; names=$($PY -I -c "import json;print(' '.join(json.load(open('$EU/selections/manifest.json'))['build']))") || return 1
  for n in $names; do
    make_pruned "$n" || return 1
    kld quant "$n" "$SCR/${n}_UD-Q4_K_XL.gguf" "$TABLE" || return 1
  done
}

stage_used() {
  $PY -I scripts/79_kld_table.py || return 1
  local best; best=$($PY -I -c "import json;d=json.load(open('results/ppl_screen/best_by_K.json'));print(d['192'], d['160'])") || return 1
  for n in $best; do
    for u in 9 10; do
      local out=$SCR/${n}_used${u}_UD-Q4_K_XL.gguf
      if [ ! -f "$out" ]; then
        say "D: $n expert_used_count 8 → $u"
        $PY -I scripts/29b_set_expert_used.py "$SCR/${n}_UD-Q4_K_XL.gguf" "$out" "$u" >> logs/screen_used.log 2>&1 || { say "D 사본 실패 (logs/screen_used.log)"; return 1; }
      fi
      kld quant "${n}_used$u" "$out" "$TABLE" || return 1
    done
  done
}

stage_table() { $PY -I scripts/79_kld_table.py; }

case "${1:-}" in
  stats) stage_stats ;;
  select) stage_select ;;
  base) stage_base ;;
  refs) stage_refs ;;
  pruned) stage_pruned ;;
  used) stage_used ;;
  table) stage_table ;;
  all)
    scripts/90_monitor.sh >/dev/null 2>&1 || true
    for s in stats select base refs pruned used table; do
      say "== 단계 $s"
      stage_$s || { say "단계 $s 실패 → 중단"; exit 1; }
    done
    say "== 끝" ;;
  *) sed -n '2,16p' "$0"; exit 2 ;;
esac

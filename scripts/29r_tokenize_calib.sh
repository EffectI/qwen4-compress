#!/usr/bin/env bash
# 논문 재표집용: 원래 통계에 쓴 보정 글 5개를 llama-moe-stats 와 같은 방식으로 토큰화한다 (2026-12-21, GPU 안 씀).
# 출력: calib/data/resample/<분야>.bin (txt, int32 토큰 열) 또는 <분야>.tok.jsonl (jsonl, 문서별 토큰 수). Git 제외 폴더.
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
M=models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
T=tools/moe-stats/bin/llama-tokdump
O=calib/data/resample; mkdir -p $O
$T $M txt   data/ppl/wikitext-2-raw/wiki.train.raw   $O/e.bin           2>/dev/null | sed 's/^/e /'
$T $M txt   calib/data/ko_web_calib.txt              $O/k.bin           2>/dev/null | sed 's/^/k /'
$T $M txt   calib/data/code_py_calib.txt             $O/c.bin           2>/dev/null | sed 's/^/c /'
$T $M jsonl calib/data/codeqa_chat_calib.jsonl       $O/qc.tok.jsonl    2>/dev/null | sed 's/^/qc /'
$T $M jsonl calib/data/math_orca_chat_calib.jsonl    $O/mc.tok.jsonl    2>/dev/null | sed 's/^/mc /'
sha256sum $O/*

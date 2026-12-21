#!/usr/bin/env bash
# llama-moe-stats-ids 동등성 시험 (2026-12-21). 원래 llama-moe-stats 의 txt 입력(WikiText-2 train 앞 4조각 = 8,192토큰)과
# llama-moe-stats-ids 의 ids 입력(같은 4조각의 토큰 ID, scripts/29r_tokenize_calib.sh 의 e.bin)으로 통계를 내고 층별 배열을 대조한다.
# 모델·인자는 scripts/24_expert_usage.sh 와 같다. GPU 사용 (몇 분). 결과: logs/paper_ids_equiv/
set -euo pipefail
ROOT=/home/data/qwen4-compression; cd "$ROOT"
if pgrep -f '(^|/)llama-server( |$)' >/dev/null || tmux ls 2>/dev/null | grep -q '^q4m_'; then
  echo "다른 llama-server 또는 측정 세션이 있다. 시작하지 않음" >&2; exit 1
fi
O=logs/paper_ids_equiv; mkdir -p $O
M=models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
ARGS=(-m "$M" -ngl 999 -fa on -ot per_layer_token_embd=CPU -c 2048 -b 2048 -ub 512)
.venv/bin/python -I -c "
import numpy as np, json
t = np.fromfile('calib/data/resample/e.bin', dtype='<i4')
with open('$O/e4.ids.jsonl', 'w') as f:
    for c in range(4):
        f.write(json.dumps({'id': f'tok[{c*2048}:{(c+1)*2048})', 'ids': t[c*2048:(c+1)*2048].tolist()}) + '\n')
"
tools/moe-stats/bin/llama-moe-stats --ms-input e:txt:data/ppl/wikitext-2-raw/wiki.train.raw --ms-out $O/txt.json \
  --ms-max-tokens 8192 --ms-chunk 2048 "${ARGS[@]}" > $O/txt.log 2>&1
tools/moe-stats/bin/llama-moe-stats-ids --ms-input e:ids:$O/e4.ids.jsonl --ms-out $O/ids.json \
  --ms-max-tokens 8192 --ms-chunk 2048 "${ARGS[@]}" > $O/ids.log 2>&1
.venv/bin/python -I -c "
import json
a = json.load(open('$O/txt.json')); b = json.load(open('$O/ids.json'))
ga, gb = a['groups'][0], b['groups'][0]
print('seq ids same:', ga['sequence_ids'] == gb['sequence_ids'], 'n_tokens', ga['n_tokens'], gb['n_tokens'], 'n_seq', ga['n_sequences'], gb['n_sequences'])
same = ga['layers'] == gb['layers']
print('layers identical (count, weight_sum, reap_sum, out_norm_sum, tokens, both halves):', same)
if not same:
    import numpy as np
    for k in ('count', 'weight_sum', 'reap_sum'):
        d = max(float(np.max(np.abs(np.array(x['half0'][k]) - np.array(y['half0'][k])))) for x, y in zip(ga['layers'], gb['layers']))
        print(k, 'max abs diff half0', d)
print('checks', a['checks'], b['checks'])
" | tee $O/result.txt

#!/usr/bin/env python3
"""가지치기본 점검 (2026-12-18): KV(expert_count, block_count, nextn_predict_layers)와, 모든 층의 전문가 텐서에서
남긴 번호의 바이트가 바탕 파일의 같은 번호 바이트와 같은지, 전문가가 아닌 텐서가 바탕과 같은지 확인한다.

  .venv/bin/python -I scripts/29g_check_pruned.py models/pruned/<구성>   (provenance.json·kept_experts.json 을 읽는다)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools/llama.cpp/gguf-py"))
import gguf  # noqa: E402

EXP = re.compile(r"^blk\.(\d+)\.(ffn_(gate|up|down|gate_up)_exps\.(weight|bias|scale)|ffn_gate_inp\.weight|exp_probs_b\.bias)$")

folder = Path(sys.argv[1]).resolve()
prov = json.loads((folder / "provenance.json").read_text())
kept = json.loads((folder / "kept_experts.json").read_text())["kept"]
rb, rp = gguf.GGUFReader(str(ROOT / prov["base_file"])), gguf.GGUFReader(str(ROOT / prov["body_file"]))
arch = rp.fields["general.architecture"].contents()
kv = {k: rp.fields[f"{arch}.{k}"].contents() for k in ("expert_count", "expert_used_count", "block_count", "nextn_predict_layers")}
E = int(rb.fields[f"{arch}.expert_count"].contents())
tb = {t.name: t for t in rb.tensors}
bad = n_exp = n_other = 0
for t in rp.tensors:
    u = tb[t.name]
    m = EXP.match(t.name)
    a = rp.data[t.data_offset:t.data_offset + int(t.n_bytes)]
    b = rb.data[u.data_offset:u.data_offset + int(u.n_bytes)]
    if m:
        K = len(kept[m.group(1)])
        per = int(u.n_bytes) // E
        ok = t.tensor_type == u.tensor_type and int(t.n_bytes) == per * K and \
            (a.reshape(K, per) == b.reshape(E, per)[kept[m.group(1)]]).all()
        n_exp += 1
    else:
        ok = t.tensor_type == u.tensor_type and list(t.shape) == list(u.shape) and (a == b).all()
        n_other += 1
    if not ok:
        bad += 1
        print("다름:", t.name)
print(f"{prov['config']}: KV {kv}, 전문가 텐서 {n_exp}개·그 밖 {n_other}개 대조, 불일치 {bad}개")
sys.exit(1 if bad else 0)

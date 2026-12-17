#!/usr/bin/env python3
"""양자화본 첫 조각(본체)에서 전문가 축 텐서가 차지하는 바이트와 비율, 층마다 전문가 K개만 남길 때의 예상 파일 크기.
헤더만 읽는다. 본체 텐서가 여러 조각에 걸친 경우(BF16)도 합치고 N-gram 테이블(per_layer_token_embd)만 뺀다. 예상 크기는 25_prune_gguf.py 와 같은 규칙(--drop-mtp: blk.40 제외, 분할 KV 제거)으로 계산한다.

사용: .venv/bin/python -I scripts/28_expert_bytes.py [--out results/expert_usage/expert_bytes_by_quant.json] [양자화 이름 ...]
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "llama.cpp" / "gguf-py"))
import gguf  # noqa: E402

EXP_RE = re.compile(r"^blk\.(\d+)\.(ffn_(gate|up|down|gate_up)_exps\.(weight|bias|scale)|ffn_gate_inp\.weight|exp_probs_b\.bias)$")
SPLIT_KEYS = {"split.no", "split.count", "split.tensors.count"}
KS = (256, 224, 192, 160, 128)

ap = argparse.ArgumentParser()
ap.add_argument("quants", nargs="*")
ap.add_argument("--out", default=str(ROOT / "results/expert_usage/expert_bytes_by_quant.json"))
a = ap.parse_args()
base = ROOT / "models/Qwen4-35B-A3B-GGUF"
quants = a.quants or sorted(p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith("."))

res = {}
for q in quants:
    files = sorted((base / q).glob("*.gguf"))
    if not files:
        continue
    f0 = files[0]
    r = gguf.GGUFReader(str(f0))
    arch = r.fields["general.architecture"].contents()
    E = int(r.fields[f"{arch}.expert_count"].contents())
    bc = int(r.fields[f"{arch}.block_count"].contents())
    nn = int(r.fields[f"{arch}.nextn_predict_layers"].contents()) if f"{arch}.nextn_predict_layers" in r.fields else 0
    nl = bc - nn
    align = int(r.fields["general.alignment"].contents()) if "general.alignment" in r.fields else 32
    pad = lambda n: (align - n % align) % align  # noqa: E731
    # 본체 텐서가 여러 조각에 걸친 경우(BF16)를 위해 모든 조각을 읽고, N-gram 테이블(per_layer_token_embd)만 뺀다
    tensors = list(r.tensors) + [t for fx in files[1:] for t in gguf.GGUFReader(str(fx)).tensors]
    table = [t for t in tensors if t.name.startswith("per_layer_token_embd")]
    tensors = [t for t in tensors if not t.name.startswith("per_layer_token_embd")]
    tot = exp_main = exp_mtp = mtp_other = other = 0
    for t in tensors:
        n = int(t.n_bytes)
        tot += n
        m = re.match(r"^blk\.(\d+)\.", t.name)
        il = int(m.group(1)) if m else None
        if EXP_RE.match(t.name):
            if il is not None and il >= nl:
                exp_mtp += n
            else:
                exp_main += n
        elif il is not None and il >= nl:
            mtp_other += n
        else:
            other += n
    # 헤더 길이 (25_prune_gguf.py 와 같은 규칙: 분할 KV 제거, MTP 텐서 정보 제거; 배열 KV 는 원소 하나 줄어듦)
    hdr = 4 + 4 + 8 + 8
    for name, f in r.fields.items():
        if name.startswith("GGUF.") or name in SPLIT_KEYS:
            continue
        nbytes = sum(int(p.nbytes) for p in f.parts)
        if nn and f.types[0] == gguf.GGUFValueType.ARRAY and len(f.data) == bc:
            nbytes -= int(f.parts[f.data[-1]].nbytes)
        hdr += nbytes
    pred = {}
    for K in KS:
        h = hdr
        data = 0
        for t in tensors:
            m = re.match(r"^blk\.(\d+)\.", t.name)
            il = int(m.group(1)) if m else None
            if il is not None and il >= nl:
                continue
            n = int(t.n_bytes)
            if EXP_RE.match(t.name):
                n = n // E * K
            h += 8 + len(t.name.encode()) + 4 + 8 * len(t.shape) + 4 + 8
            data += n + pad(n)
        pred[str(K)] = h + pad(h) + data
    sizes = [p.stat().st_size for p in files]
    res[q] = {"first_shard": str(f0.relative_to(ROOT)), "first_shard_bytes": sizes[0], "all_shards_bytes": sum(sizes),
              "model_tensor_bytes_excl_table": tot, "table_bytes": sum(int(t.n_bytes) for t in table),
              "model_tensor_shards": sorted({fx.name for fx in files if any(not t.name.startswith("per_layer_token_embd") for t in gguf.GGUFReader(str(fx)).tensors)}), "expert_bytes_layers_0_%d" % (nl - 1): exp_main,
              "expert_bytes_mtp": exp_mtp, "mtp_other_bytes": mtp_other, "other_bytes": other,
              "expert_share_of_model_tensor_bytes": exp_main / tot,
              "expert_share_incl_mtp": (exp_main + exp_mtp) / tot,
              "pred_pruned_file_bytes_drop_mtp": pred}
    print(f"{q:12s} 본체 {tot/1e9:6.2f}GB 전문가(0..{nl-1}) {exp_main/1e9:6.2f}GB ({100*exp_main/tot:5.2f}%) "
          f"MTP {(exp_mtp+mtp_other)/1e9:.2f}GB | 예상 K=" + " ".join(f"{K}:{pred[str(K)]/1e9:.2f}" for K in KS))

Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print("썼다:", a.out)

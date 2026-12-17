#!/usr/bin/env python3
"""GGUF 파일(본체 + 선택적으로 테이블 등 추가 파일)의 헤더를 읽어 구조 값과 텐서 형식별 비율, 가중치당 평균 비트를 출력한다.
--write 를 주면 results/model_header_info.json 에 80_summary.py 와 같은 형식으로 한 항목을 더한다
(키: 첫 파일의 sha256, results/model_hashes.tsv 에서 찾는다. 이미 있으면 덮어쓰지 않는다).

사용: .venv/bin/python -I scripts/17_gguf_header_info.py <본체.gguf> [<추가.gguf> ...] [--write]
  파일 순서는 55_run_record.py 가 기록하는 순서(폴더 안 이름순)와 같게 준다.
  측정 중에는 실행하지 않는다 (파일 전체를 읽지는 않지만 CPU·디스크를 쓴다).
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "llama.cpp" / "gguf-py"))
import gguf  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--write", action="store_true")
a = ap.parse_args()


def field(r, name):
    f = r.fields.get(name)
    return None if f is None else f.contents()


tb = tn = 0
first_bpw = None
meta = {}
per_file = []
for i, fn in enumerate(a.files):
    p = Path(fn).resolve()
    r = gguf.GGUFReader(str(p))
    arch = field(r, "general.architecture")
    by_type = defaultdict(lambda: [0, 0, 0])  # 텐서 수, 가중치 수, 비트
    for t in r.tensors:
        e = by_type[t.tensor_type.name]
        e[0] += 1
        e[1] += int(t.n_elements)
        e[2] += int(t.n_bytes) * 8
    b = sum(v[2] for v in by_type.values())
    n = sum(v[1] for v in by_type.values())
    info = {"file": str(p.relative_to(ROOT)) if ROOT in p.parents else str(p), "architecture": arch,
            "n_tensors": len(r.tensors), "n_weights": n, "tensor_bytes": b // 8, "bpw": round(b / n, 4),
            "by_type": {k: {"tensors": v[0], "weights": v[1], "weight_share": round(v[1] / n, 4),
                            "bits_share": round(v[2] / b, 4)}
                        for k, v in sorted(by_type.items(), key=lambda kv: -kv[1][1])}}
    for key in ("block_count", "expert_count", "expert_used_count", "expert_shared_count",
                "context_length", "embedding_length"):
        info[key] = field(r, f"{arch}.{key}") if arch else None
    for key in ("split.no", "split.count", "general.name", "general.file_type"):
        info[key] = field(r, key)
    names = [t.name for t in r.tensors]
    info["per_layer_token_embd_tensors"] = [x for x in names if "per_layer_token_embd" in x]
    info["blocks_present"] = sorted({int(x.split(".")[1]) for x in names if x.startswith("blk.")})
    per_file.append(info)
    if i == 0:
        first_bpw = b / n
        meta = {"expert_count": info["expert_count"], "expert_used_count": info["expert_used_count"]}
    tb += b
    tn += n

for info in per_file:
    bp = info.pop("blocks_present")
    info["blocks_present"] = f"{len(bp)}개 ({bp[0]}..{bp[-1]})" if bp else "없음"
print(json.dumps(per_file, ensure_ascii=False, indent=1))
entry = {"files": [i["file"] for i in per_file], "bpw_first_shard": round(first_bpw, 4),
         "bpw_all_shards": round(tb / tn, 4), "n_weights_all_shards": tn,
         "expert_count": meta.get("expert_count"), "expert_used_count": meta.get("expert_used_count")}
print("요약 (model_header_info.json 형식):", json.dumps(entry, ensure_ascii=False))

if a.write:
    name = Path(a.files[0]).name
    sha = None
    for row in csv.DictReader((ROOT / "results" / "model_hashes.tsv").open(), delimiter="\t"):
        if row["file"].endswith("/" + name) or row["file"] == name:
            sha = row["sha256"]
    if not sha:
        sys.exit(f"model_hashes.tsv 에 {name} 의 해시가 없다 (11_verify_hashes.py 를 먼저 실행)")
    cache_p = ROOT / "results" / "model_header_info.json"
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    if sha in cache:
        print(f"이미 있음: {sha} → 덮어쓰지 않음")
    else:
        cache[sha] = entry
        cache_p.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"추가함: {cache_p.relative_to(ROOT)} [{sha}]")

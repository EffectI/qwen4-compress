#!/usr/bin/env python3
"""논문 모델 14개(PP_Q2_K192_<이름>)의 기록 확인 (2026-12-21). 아무것도 고치지 않는다.
- results/model_hashes.tsv 에 기존 P5 구성과 같은 형식의 줄이 정확히 하나 있는지 (pruned/<구성>/<구성>.gguf, 바이트, sha256, 자체 생성)
- results/pruned_builds.tsv 줄, provenance.json(29f 키 + paper 키), 테이블 하드 링크, 크기가 디스크와 같은지
- 기록된 sha256 이 provenance.json·kept_experts.json 의 값과 같은지 (디스크 재계산은 29f 가 이미 함)
결과: results/paper/models.json, models.md
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["Le", "Lk", "Lc", "Lq", "Lcq", "Lm", "Se", "Sk", "Sc", "Sq", "Sm", "R1", "R2", "R3"]
H = list(csv.DictReader((ROOT / "results/model_hashes.tsv").open(), delimiter="\t"))
B = list(csv.DictReader((ROOT / "results/pruned_builds.tsv").open(), delimiter="\t"))
REF = "P5_Q2_K192_reap_pool5c"
ref_h = [r for r in H if r["file"] == f"pruned/{REF}/{REF}.gguf"][0]
tab = ROOT / "models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf"
out, bad = {}, []
for n in NAMES:
    c = f"PP_Q2_K192_{n}"
    D = ROOT / "models/pruned" / c
    g = D / f"{c}.gguf"
    hs = [r for r in H if r["file"] == f"pruned/{c}/{c}.gguf"]
    bs = [r for r in B if r["config"] == c]
    if not g.exists() or len(hs) != 1 or len(bs) != 1:
        bad.append(f"{c}: gguf {g.exists()}, model_hashes 줄 {len(hs)}, pruned_builds 줄 {len(bs)}")
        continue
    prov = json.loads((D / "provenance.json").read_text())
    kj = json.loads((D / "kept_experts.json").read_text())
    h, b = hs[0], bs[0]
    t = D / "Qwen4-35B-A3B-engram-IQ4_NL.gguf"
    ok = {
        "hash_row_format_like_P5": list(h) == list(ref_h) and h["matches_published"] == ref_h["matches_published"],
        "size_matches_disk": int(h["size_bytes"]) == g.stat().st_size == prov["body_bytes"] == int(b["result_bytes"]),
        "sha_consistent": h["sha256"] == prov["body_sha256"] == kj["sha256"] == b["result_sha256"],
        "table_hardlink": t.exists() and t.stat().st_ino == tab.stat().st_ino,
        "provenance_paper": prov.get("paper", {}).get("name") == n,
        "selection_sha_consistent": prov["selection_sha256"] == b["selection_sha256"] == prov.get("paper", {}).get("selection_sha256"),
        "expert_count": prov["expert_count"] == [256, 192],
    }
    if not all(ok.values()):
        bad.append(f"{c}: {ok}")
    out[n] = {"config": c, "path": str(g.relative_to(ROOT)), "bytes": g.stat().st_size, "sha256": h["sha256"],
              "selection_file": prov["selection_file"], "selection_sha256": prov["selection_sha256"],
              "table_file": prov["table_file"], "total_bytes": prov["total_bytes"], "checks": ok}
(ROOT / "results/paper").mkdir(parents=True, exist_ok=True)
(ROOT / "results/paper/models.json").write_text(json.dumps({"ok": not bad, "problems": bad, "models": out}, ensure_ascii=False, indent=1) + "\n")
M = ["# 논문 통제 실험 모델 14개 (PP_Q2_K192_<이름>)\n", "| 이름 | 본체 바이트 | 본체 sha256 | 선택 목록 | 선택 목록 sha256 | 기록 점검 |", "|---|---|---|---|---|---|"]
M += [f"| {n} | {v['bytes']} | {v['sha256']} | {v['selection_file']} | {v['selection_sha256']} | {'통과' if all(v['checks'].values()) else '실패'} |"
      for n, v in out.items()]
(ROOT / "results/paper/models.md").write_text("\n".join(M) + "\n")
print("\n".join(M))
if bad:
    print("문제:", *bad, sep="\n")
    sys.exit(1)
print(f"14개 기록 확인 통과 (model_hashes.tsv 형식은 {REF} 줄과 같음)")

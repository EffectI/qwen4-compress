#!/usr/bin/env python3
"""논문 통제 실험 모델의 provenance.json 에 선택 목록이 쓴 통계 파일의 해시를 덧붙인다 (2026-12-21).
scripts/29f_record_pruned.py 가 쓴 키는 바꾸지 않고, 키 "paper" 하나만 더한다. 그 전에 선택 목록 해시와 통계 파일 해시를
디스크에서 다시 계산해 기록값과 대조한다.

  .venv/bin/python -I scripts/29q_paper_provenance.py <구성 이름> <논문 이름(Le, Sk, R1 …)>
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


cfg, name = sys.argv[1], sys.argv[2]
pp = ROOT / "models/pruned" / cfg / "provenance.json"
prov = json.loads(pp.read_text())
sel = ROOT / prov["selection_file"]
if sha(sel) != prov["selection_sha256"]:
    sys.exit(f"선택 목록 해시 불일치: {sel}")
doc = json.loads(sel.read_text())
stats = {}
for g, f in doc["stats_files"].items():
    h = sha(ROOT / f["path"])
    if h != f["sha256"]:
        sys.exit(f"통계 파일 해시가 선택 목록 기록과 다름: {f['path']}")
    stats[g] = {"path": f["path"], "group": f["group"], "sha256": h, "n_tokens": f["n_tokens"], "n_sequences": f["n_sequences"]}
kj = json.loads((ROOT / "models/pruned" / cfg / "kept_experts.json").read_text())["kept"]
if any(sorted(kj[str(il)]) != sorted(doc["keep"][str(il)]) for il in range(doc["n_layer"])):
    sys.exit("kept_experts.json 이 선택 목록과 다름")
new = {"name": name, "run_id": f"paper_K192_{name}", "protocol": "PAPER_PROTOCOL.md",
       "protocol_sha256": sha(ROOT / "PAPER_PROTOCOL.md"),
       "selection_file": prov["selection_file"], "selection_sha256": prov["selection_sha256"],
       "criterion": doc["criterion"], "K": doc["K"], "domains": doc["domains"], "stats_files": stats,
       "kept_experts_match_selection": True}
for k in ("resample_set", "sample_manifest", "sample_manifest_sha256"):
    if k in doc:
        new[k] = doc[k]
if "paper" in prov and prov["paper"] != new:
    sys.exit("provenance.json 에 다른 paper 기록이 이미 있음")
prov["paper"] = new
pp.write_text(json.dumps(prov, ensure_ascii=False, indent=1) + "\n")
print(f"{cfg}: provenance.paper 기록 (통계 파일 {len(stats)}개 해시 대조 일치)")

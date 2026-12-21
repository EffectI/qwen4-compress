#!/usr/bin/env python3
"""재표집 통계 점검 (2026-12-21): results/expert_usage/resample/R<i>_{txt,chat}_UD-Q4_K_XL.json 의 묶음마다
시퀀스 ID 순서·시퀀스 수·토큰 수가 calib/resample/R<i>.json 의 표본 정의와 같은지, 도구 점검값(bad_ids, mismatched)이 0인지,
모델과 조각 길이가 원래 통계와 같은지 확인한다. 결과는 results/expert_usage/resample/check.json.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RS = ROOT / "results/expert_usage/resample"
REF = json.loads((ROOT / "results/expert_usage/wikitext2_train_UD-Q4_K_XL.json").read_text())
out, bad = {}, []
for i in (1, 2, 3):
    man = json.loads((ROOT / f"calib/resample/R{i}.json").read_text())
    for kind, doms in (("txt", ("e", "k", "c")), ("chat", ("qc", "mc"))):
        p = RS / f"R{i}_{kind}_UD-Q4_K_XL.json"
        d = json.loads(p.read_text())
        for k in ("model", "chunk", "n_ctx", "n_batch", "n_ubatch", "n_layer", "n_expert", "n_expert_used", "add_bos"):
            if d[k] != REF[k]:
                bad.append(f"{p.name}: {k} {d[k]} ≠ 원래 {REF[k]}")
        if d["checks"]["bad_ids"] or d["checks"]["mismatched_token_counts"]:
            bad.append(f"{p.name}: checks {d['checks']}")
        for g in doms:
            grp = next(x for x in d["groups"] if x["label"] == g)
            m = man["domains"][g]
            r = {"file": str(p.relative_to(ROOT)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                 "n_sequences": grp["n_sequences"], "n_tokens": grp["n_tokens"], "seconds": grp["seconds"],
                 "ids_match_manifest": grp["sequence_ids"] == m["unit_ids"],
                 "n_tokens_match_manifest": grp["n_tokens"] == m["n_tokens"],
                 "layer_tokens_ok": all(L["half0"]["tokens"] + L["half1"]["tokens"] == grp["n_tokens"] for L in grp["layers"]),
                 "checks": d["checks"]}
            if not (r["ids_match_manifest"] and r["n_tokens_match_manifest"] and r["layer_tokens_ok"]):
                bad.append(f"R{i} {g}: {r}")
            out[f"R{i}_{g}"] = r
(RS / "check.json").write_text(json.dumps({"ok": not bad, "problems": bad, "groups": out}, ensure_ascii=False, indent=1) + "\n")
for k, r in out.items():
    print(k, r["n_sequences"], r["n_tokens"], f"{r['seconds']:.0f}s", r["ids_match_manifest"], r["n_tokens_match_manifest"], r["layer_tokens_ok"])
if bad:
    print("문제:", *bad, sep="\n")
    sys.exit(1)
print("점검 통과")

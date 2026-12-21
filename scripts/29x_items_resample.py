#!/usr/bin/env python3
"""calib/items.json 에 논문 재표집 표본 R1~R3 (calib/resample/R<i>.json) 항목을 더한다 (2026-12-21). 기존 키는 바꾸지 않는다.
표본은 이미 평가 문항과 겹침 검사를 마친 보정 묶음(bundles)의 부분 집합이다. 여기서 확인하는 것:
  - 채팅 꼴 단위(문서 ID)가 모두 해당 묶음의 doc_ids 안에 있는지
  - 표본의 원본 파일 sha256 이 묶음 기록과 같은지 (wikitext2_train 포함)
  - 단위 ID 와 원문이 평가 문항 파일과 무관한지: 표본 입력 경로에 data/eval/, eval_items 가 없음
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "calib/items.json"
d = json.loads(P.read_text())
B = {b["name"]: b for b in d["bundles"]}
entries, bad = [], []
for i in (1, 2, 3):
    mp = ROOT / f"calib/resample/R{i}.json"
    m = json.loads(mp.read_text())
    import hashlib
    e = {"name": f"paper_R{i}", "use": "논문 재표집 통계 (PAPER_PROTOCOL.md 3장 R1~R3). 통계 수집에만 사용",
         "manifest": str(mp.relative_to(ROOT)), "manifest_sha256": hashlib.sha256(mp.read_bytes()).hexdigest(),
         "shuffle": m["shuffle"], "domains": {}}
    for g, x in m["domains"].items():
        b = B[x["calib_bundle"]]
        if b["sha256"] != x["source_sha256"]:
            bad.append(f"R{i} {g}: 원본 해시가 묶음 기록과 다름")
        if x["format"] == "jsonl":
            miss = set(x["unit_ids"]) - set(b["doc_ids"])
            if miss:
                bad.append(f"R{i} {g}: 묶음에 없는 문서 {len(miss)}개")
        if "data/eval/" in x["tool_input"] or "eval_items" in x["tool_input"]:
            bad.append(f"R{i} {g}: 평가 문항 경로")
        e["domains"][g] = {"calib_bundle": x["calib_bundle"], "source_file": x["source_file"], "unit": x["unit"],
                           "n_units": x["n_units"], "n_tokens": x["n_tokens"],
                           "unit_ids": "manifest 의 domains.<분야>.unit_ids",
                           "overlap_check": f"묶음 {x['calib_bundle']} 의 overlap_check 를 그대로 따름 (부분 집합, 새 글 없음)"}
    entries.append(e)
if bad:
    sys.exit("\n".join(bad))
old = d.get("paper_resample")
if old is not None and old != entries:
    sys.exit("items.json 에 다른 paper_resample 기록이 이미 있음")
d["paper_resample"] = entries
d["updated"] = "2026-12-21"
P.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
print("calib/items.json: paper_resample 3벌 기록, 묶음 대조 통과")

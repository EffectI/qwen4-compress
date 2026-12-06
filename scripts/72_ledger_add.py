#!/usr/bin/env python3
"""실행 장부(results/ledger.csv)에 이미 끝난 실행의 줄을 추가한다. 파이프라인(71_measure.sh)이 장부를 쓰기 전에 잰 실행용.

  72_ledger_add.py <실행 ID> "<가설>" "<명령>" "<결과>" ["<결정>" "<결정 이유>"]

점수와 실패 문항 수는 results/raw/<실행 ID>/scores.json 에서 읽는다. 같은 실행 ID 가 이미 있으면 추가하지 않는다.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "results" / "ledger.csv"
HEADER = ["run_id", "started", "hypothesis", "command", "items", "mean_score", "failed_items", "outcome", "evidence",
          "decision", "decision_reason"]

if len(sys.argv) not in (5, 7):
    sys.exit(__doc__)
rid, note, cmd, outcome = sys.argv[1:5]
decision, reason = (sys.argv[5:7] if len(sys.argv) == 7 else ("", ""))
rows = list(csv.reader(LEDGER.open(encoding="utf-8"))) if LEDGER.exists() else [HEADER]
if any(r and r[0] == rid for r in rows[1:]):
    sys.exit(f"이미 장부에 있음: {rid}")
run = json.loads((ROOT / "results/raw" / rid / "run.json").read_text())
sc = json.loads((ROOT / "results/raw" / rid / "scores.json").read_text())
b = sc["benchmarks"]
rows.append([rid, run.get("started_at", ""), note, cmd, sum(v["n"] for v in b.values()), f"{sc['mean_score']:.4f}",
             sum(v["empty"] + v["no_match"] for v in b.values()), outcome, f"results/raw/{rid}/", decision, reason])
with LEDGER.open("w", encoding="utf-8", newline="") as f:
    csv.writer(f).writerows(rows)
print(f"장부에 추가: {rid}")

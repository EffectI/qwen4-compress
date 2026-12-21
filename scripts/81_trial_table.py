#!/usr/bin/env python3
"""가지치기 작은 시험(벤치마크당 앞 50문항, 모두 200문항)의 표를 REPORT.md 용 markdown 으로 출력한다. 원본은 읽기만 한다.

  .venv/bin/python scripts/81_trial_table.py > /tmp/표.md

작은 시험은 선별용이다(EVAL_CRITERIA.md 2.6). q4-verify 검증을 거치지 않았고 합격 판정에 쓰지 않는다.
그래서 results/summary.csv 에는 넣지 않고 이 표로만 보고한다.

값의 출처 (직접 계산하지 않는다)
  유지율·95% 구간·벤치마크별 점수·작은 시험 기각 여부  results/trial50/<구성>.json (= 58_retention.py --limit 50 --level 0.95 출력)
  파일 크기·최대 메모리·출력 상한 도달                  results/raw/<구성>_trial50/run.json
  바탕 양자화본·선택 목록                               models/pruned/<구성>/provenance.json (없으면 '기록 없음')
  장부의 결정                                           results/ledger.csv 의 decision 칸
비교 줄(가지치기 없는 UD-Q2_K_XL, 공개 가지치기본)은 전체 측정 실행의 같은 200문항을 58_retention.py --limit 50 --level 0.95 로
임시 폴더에 다시 계산한 값이다(시드 고정이라 같은 입력이면 같은 값).
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv" / "bin" / "python")
BENCH = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")
BENCH_KO = {"mmlu_pro": "MMLU-Pro", "gsm8k": "GSM8K", "kmmlu": "KMMLU", "humaneval": "HumanEval"}

# (구성, 차수). 순서는 장부(시작 시각) 순서가 아니라 차수 안에서 크기가 큰 것부터.
ROUNDS = [
    ("1차 (영어 위키 + 한국어 웹 통계, 2026-12-18)", [
        "P_Q4_K160", "P_Q4_K128", "P_Q2_K224", "P_Q2_K192", "P_Q2_K160", "P_Q2_K128",
        "P_IQ2XXS_K224", "P_IQ2XXS_K192", "P_IQ1S_K224", "P_IQ1S_K192"]),
    ("재시도 (코드·수학을 더한 통계, 2026-12-19)", [
        "P5_Q2_K224_reap_max5c", "P5_Q2_K224_reap_pool5c", "P5_Q2_K192_reap_pool5c", "P3_Q2_K192_reap_pool3",
        "P5_Q2_K160_reap_pool5c", "P5_Q2_K128_reap_pool5c"]),
]
REFS = [("UD-Q2_K_XL, 가지치기 없음 (전체 측정 quant_UD-Q2_K_XL 의 같은 200문항)", "quant_UD-Q2_K_XL"),
        ("공개 가지치기본 REAP128 + UD-Q4_K_XL (전체 측정 combo_REAP128_UD-Q4_K_XL 의 같은 200문항)", "combo_REAP128_UD-Q4_K_XL")]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def ledger():
    with open(ROOT / "results" / "ledger.csv", encoding="utf-8") as fh:
        return {r["run_id"]: r for r in csv.DictReader(fh)}


def base_and_list(cfg):
    p = ROOT / "models" / "pruned" / cfg / "provenance.json"
    if not p.exists():
        return "기록 없음", "기록 없음"
    d = load(p)
    base = Path(d.get("base_file") or "").parent.name or "기록 없음"
    sel = Path(d.get("selection_file") or "").stem or "기록 없음"
    return base, sel


def fmt_row(name, ret, rec, base, sel, decision, full_run=False):
    p = ret["primary"]
    size = sum(f["size_bytes"] for f in rec["model_files"]) / 1e9 if rec else None
    cells = [name, base, sel,
             f"{size:.2f}" if size is not None else "측정 안 함",
             (str(rec["memory_mib"]["system_used_max"]) + (" (전체 측정)" if full_run else "")) if rec else "측정 안 함",
             f"{p['retention']:.3f} [{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}]"]
    cells += [f"{p['per_benchmark'][b]['config']:.2f}" for b in BENCH]
    cells.append("200문항 값 없음" if full_run else (str(rec["speed"]["hit_max_gen_toks"]) if rec else "측정 안 함"))
    cells.append(decision)
    return "| " + " | ".join(cells) + " |"


def main():
    led = ledger()
    head = ("| 구성 | 바탕 | 선택 목록 | 합계 GB | 최대 메모리 MiB | 유지율 [95%] | MMLU-Pro | GSM8K | KMMLU | HumanEval "
            "| 출력 상한 도달 | 결정 (장부) |")
    sep = "|" + "---|" * 12
    base_scores = None
    out = []
    for title, cfgs in ROUNDS:
        out += [f"**{title}**", "", head, sep]
        for c in cfgs:
            rf = ROOT / "results" / "trial50" / f"{c}.json"
            rid = f"{c}_trial50"
            if not rf.exists():
                out.append(f"| {c} | | | | | 결과 파일 없음 | | | | | | |")
                continue
            ret = load(rf)
            if ret.get("limit") != 50 or ret["config_runs"] != [rid]:
                sys.exit(f"{rf}: limit·실행 ID 가 기대와 다름")
            bs = {b: ret["primary"]["per_benchmark"][b]["baseline"] for b in BENCH}
            if base_scores is None:
                base_scores = bs
            elif bs != base_scores:
                sys.exit("작은 시험마다 기준선 200문항 점수가 다름")
            rp = ROOT / "results" / "raw" / rid / "run.json"
            rec = load(rp) if rp.exists() else None
            base, sel = base_and_list(c)
            dec = led.get(rid, {}).get("decision", "") or "장부에 없음"
            tr = "상한 < 0.90" if ret.get("trial_rejected") else "상한 ≥ 0.90"
            out.append(fmt_row(c, ret, rec, base, sel, f"{dec}; {tr}"))
        out.append("")
    # 비교 줄
    out += ["**비교 (같은 200문항, 전체 측정 실행에서 다시 계산)**", "", head, sep]
    with tempfile.TemporaryDirectory() as td:
        for name, rid in REFS:
            o = Path(td) / "r.json"
            subprocess.run([PY, str(ROOT / "scripts" / "58_retention.py"), "--config", rid, "--limit", "50",
                            "--level", "0.95", "--out", str(o)], check=True, capture_output=True)
            ret = load(o)
            rec = load(ROOT / "results" / "raw" / rid / "run.json")
            bs = {b: ret["primary"]["per_benchmark"][b]["baseline"] for b in BENCH}
            if base_scores is not None and bs != base_scores:
                sys.exit("비교 줄의 기준선 200문항 점수가 작은 시험과 다름")
            out.append(fmt_row(name, ret, rec, "", "", "비교용", full_run=True))
    out.append("")
    if base_scores:
        out.append("기준선(BF16 두 실행 평균)의 같은 200문항 점수: "
                   + ", ".join(f"{BENCH_KO[b]} {base_scores[b]:.2f}" for b in BENCH) + ".")
    print("\n".join(out))


if __name__ == "__main__":
    main()

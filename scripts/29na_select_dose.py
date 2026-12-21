#!/usr/bin/env python3
"""논문 통제 실험의 용량-반응 구성 Dk15, Dk25, Dk35 의 선택 목록 (PAPER_PROTOCOL.md 3장·8장, 2026-12-21 추가).

5분야 구성(A5)과 한국어 빼기(Lk) 사이를 한 숫자 λ로 잇는다. 평가 문항은 쓰지 않는다.
  점수(λ) = (e + c + q + m 의 reap_sum 점유율 합 + λ × 한국어 점유율) ÷ (4 + λ), 층마다 상위 192개, 동점은 번호가 작은 쪽.
  λ = 1 이면 A5, λ = 0 이면 Lk 와 같은 목록이다 (아래에서 대조하고 다르면 멈춘다).
  λ 후보: 10^(−j/100), j = 0 … 400. 목표(한국어 글의 버린 reap_sum 점유율, 40층 평균 15 / 25 / 35 %)에 가장 가까운 λ 를 고른다.
  같은 거리면 λ 가 큰 쪽.

  .venv/bin/python -I scripts/29na_select_dose.py

출력: results/expert_usage/selections/paper_Dk<목표>_K192.json, results/paper/dose_dropped_share.{json,md}
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sel29n", ROOT / "scripts/29n_select_paper.py")
N = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(N)

OTHERS = ["e", "c", "qc", "mc"]
TARGETS = (15, 25, 35)
GRID = [10 ** (-j / 100) for j in range(0, 401)]
DEFIN = ("reap_pool_wk: 층마다 (e, c, q, m 의 reap_sum 점유율 합 + λ × 한국어 점유율) ÷ (4 + λ) → 상위 K, 동점은 번호가 작은 쪽. "
         "λ=1 은 A5(reap_pool 5분야), λ=0 은 Lk 와 같다. λ 는 10^(−j/100), j=0…400 가운데 한국어 글의 버린 reap_sum 점유율"
         "(40층 평균)이 목표에 가장 가까운 값(같은 거리면 큰 λ). PAPER_PROTOCOL.md 3장")


def select(sh, lam):
    return {il: sorted(N.H.top((sum(sh[g]["r"][il] for g in OTHERS) + lam * sh["k"]["r"][il]) / (4 + lam), N.K))
            for il in range(40)}


def main():
    sh, files = N.load_set(N.MAIN)
    a5 = N.read_keep(N.SEL / "reap_pool5c_K192.json")
    lk = N.read_keep(N.SEL / "paper_Lk_K192.json")
    if any(set(select(sh, 1.0)[il]) != a5[il] or set(select(sh, 0.0)[il]) != lk[il] for il in range(40)):
        sys.exit("λ=1 이 A5 와, 또는 λ=0 이 Lk 와 다름. 멈춤")
    kshare = {lam: N.dropped(sh, select(sh, lam))["k"]["r_mean"] for lam in GRID}
    lists = {"A5": N.dropped(sh, a5), "Lk": N.dropped(sh, lk)}
    lam_of = {"A5": 1.0, "Lk": 0.0}
    for t in TARGETS:
        lam = min(GRID, key=lambda x: (abs(kshare[x] - t), -x))
        keep = select(sh, lam)
        name = f"Dk{t}"
        doc = {"criterion": "reap_pool_wk", "K": N.K, "n_layer": 40, "n_expert_before": 256, "domains": N.DOMS,
               "definition": DEFIN, "lambda_k": lam, "target_dropped_k_r_mean_pct": t,
               "achieved_dropped_k_r_mean_pct": kshare[lam], "stats_files": {g: files[g] for g in N.DOMS},
               "keep": {str(il): keep[il] for il in range(40)}}
        p = N.SEL / f"paper_{name}_K{N.K}.json"
        if p.exists():
            if json.loads(p.read_text())["keep"] != doc["keep"]:
                sys.exit(f"이미 있는 목록과 내용이 다름, 멈춤: {p}")
            print(f"있음(같은 내용): {N.rel(p)}")
        else:
            p.write_text(json.dumps(doc, ensure_ascii=False) + "\n")
            print(f"썼다: {N.rel(p)} sha256 {N.sha(p)}  λ={lam:.6g}  한국어 버린 몫 {kshare[lam]:.2f}%")
        lists[name] = N.dropped(sh, {il: set(v) for il, v in keep.items()})
        lam_of[name] = lam
    order = ["A5", "Dk15", "Dk25", "Dk35", "Lk"]
    out = {"lists": {n: {d: {k: lists[n][d][k] for k in ("w_mean", "w_max", "r_mean", "r_max")} for d in lists[n]} for n in order},
           "lambda_k": {n: lam_of[n] for n in order}, "definition": DEFIN,
           "jaccard_vs_A5": {n: N.jstats(a5, N.read_keep(N.SEL / f"paper_{n}_K{N.K}.json"))["mean"] for n in order[1:]},
           "unit": "percent; mean/max over 40 layers of the per-layer share of the dropped experts (1,048,576-token statistics, UD-Q4_K_XL)"}
    N.OUT.mkdir(parents=True, exist_ok=True)
    (N.OUT / "dose_dropped_share.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    pd = list(N.PUBNAME.values())
    T = ["# 용량-반응 구성의 버려지는 reap_sum 점유율 (K192, 단위 %, 층 평균)\n",
         "| 목록 | λ(한국어 비중) | " + " | ".join(pd) + " | A5와의 Jaccard |", "|---" * (3 + len(pd)) + "|"]
    for n in order:
        j = "1.000" if n == "A5" else f"{out['jaccard_vs_A5'][n]:.3f}"
        T.append(f"| {n} | {lam_of[n]:.6g} | " + " | ".join(f"{out['lists'][n][d]['r_mean']:.2f}" for d in pd) + f" | {j} |")
    (N.OUT / "dose_dropped_share.md").write_text("\n".join(T) + "\n")
    print("\n".join(T))


if __name__ == "__main__":
    main()

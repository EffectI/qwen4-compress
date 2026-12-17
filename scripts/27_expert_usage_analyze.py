#!/usr/bin/env python3
"""llama-moe-stats 출력(JSON)을 층별로 요약한다.

사용: .venv/bin/python -I scripts/27_expert_usage_analyze.py <통계.json> [--group LABEL] [--sel <선택.json> ...]
        [--out-prefix results/expert_usage/<이름>]
출력: <out-prefix>_summary.json, <out-prefix>_summary.md

층별 값
- unused: 한 번도 선택되지 않은 전문가 수
- topN_count / topN_weight / topN_reap: 그 지표로 줄 세운 상위 N개(N = 128, 160, 192, 224)가 지표 합에서 차지하는 비율
  (count = 선택 횟수, weight = 선택 뒤 정규화한 라우터 가중치 합, reap = Σ 가중치 × ||전문가 출력||)
- droppable_w{0.1,1}: 가중치 합이 작은 쪽부터 뺄 때, 빠진 가중치가 전체의 0.1% / 1% 이하로 유지되는 최대 개수
- 선택 목록마다: 그 목록이 버린 전문가가 count / weight / reap 합에서 차지하는 비율
- 선택 목록마다 jacc_{count,reapsum,reapmean}: 이 데이터에서 같은 개수를 그 지표 상위로 골랐을 때의 집합과 목록의 Jaccard
  (reapmean = reap 합 / 선택 횟수, REAP 논문의 기준. reapsum 은 빈도까지 곱한 값)
- split_half: 시퀀스 짝/홀 두 절반 사이 전문가 순위의 Spearman 상관(reap, count)과 상위 128 집합의 Jaccard (통계가 충분한지 보는 값)
"""
import argparse
import json
from pathlib import Path

import numpy as np

NS = (128, 160, 192, 224)


def rankdata(x):
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x))
    xs = x[order]
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return ranks


def spearman(a, b):
    ra, rb = rankdata(a), rankdata(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def topn_share(v, n):
    s = v.sum()
    return float(np.sort(v)[::-1][:n].sum() / s) if s > 0 else float("nan")


def droppable(v, frac):
    s = v.sum()
    c = np.cumsum(np.sort(v)) / s
    return int((c <= frac).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("--group")
    ap.add_argument("--sel", action="append", default=[])
    ap.add_argument("--out-prefix")
    a = ap.parse_args()

    d = json.loads(Path(a.stats).read_text())
    groups = d["groups"]
    g = next(x for x in groups if x["label"] == a.group) if a.group else groups[0]
    E = d["n_expert"]
    sels = {}
    for sp in a.sel:
        sd = json.loads(Path(sp).read_text())
        keep = sd.get("keep", sd)
        sels[Path(sp).stem] = {int(k): set(int(x) for x in v) for k, v in keep.items()}

    rows = []
    for L in g["layers"]:
        il = L["layer"]
        h0, h1 = L["half0"], L["half1"]
        tok = h0["tokens"] + h1["tokens"]
        m = {k: np.array(h0[k]) + np.array(h1[k]) for k in ("count", "weight_sum", "reap_sum", "out_norm_sum")}
        row = {"layer": il, "tokens": tok, "selections": float(m["count"].sum()),
               "unused": int((m["count"] == 0).sum()),
               "used_lt_10": int((m["count"] < 10).sum())}
        for n in NS:
            row[f"top{n}_count"] = topn_share(m["count"], n)
            row[f"top{n}_weight"] = topn_share(m["weight_sum"], n)
            row[f"top{n}_reap"] = topn_share(m["reap_sum"], n)
        row["droppable_w0.1"] = droppable(m["weight_sum"], 0.001)
        row["droppable_w1"] = droppable(m["weight_sum"], 0.01)
        row["droppable_reap1"] = droppable(m["reap_sum"], 0.01)
        for name, s in sels.items():
            keep = s[il]
            drop = np.array([e not in keep for e in range(E)])
            row[f"{name}_dropped_n"] = int(drop.sum())
            for k, key in (("count", "count"), ("weight", "weight_sum"), ("reap", "reap_sum")):
                row[f"{name}_dropped_{k}"] = float(m[key][drop].sum() / m[key].sum())
            row[f"{name}_dropped_unused"] = int(((m["count"] == 0) & drop).sum())
            # 이 데이터에서 같은 개수를 지표별로 골랐을 때와 겹치는 정도 (Jaccard)
            nk = len(keep)
            rmean = np.where(m["count"] > 0, m["reap_sum"] / np.maximum(m["count"], 1), -1.0)
            for k, v in (("count", m["count"]), ("reapsum", m["reap_sum"]), ("reapmean", rmean)):
                top = set(np.argsort(-v, kind="mergesort")[:nk].tolist())
                row[f"{name}_jacc_{k}"] = len(top & keep) / len(top | keep)
        row["split_spearman_reap"] = spearman(h0["reap_sum"], h1["reap_sum"])
        row["split_spearman_count"] = spearman(h0["count"], h1["count"])
        t0 = set(np.argsort(-np.array(h0["reap_sum"]), kind="mergesort")[:128].tolist())
        t1 = set(np.argsort(-np.array(h1["reap_sum"]), kind="mergesort")[:128].tolist())
        row["split_jaccard_top128_reap"] = len(t0 & t1) / len(t0 | t1)
        rows.append(row)

    def stat(key):
        v = np.array([r[key] for r in rows], dtype=float)
        return {"mean": float(np.nanmean(v)), "min": float(np.nanmin(v)), "max": float(np.nanmax(v))}

    keys = [k for k in rows[0] if k not in ("layer",)]
    summary = {"stats_file": a.stats, "group": g["label"], "n_tokens": g["n_tokens"], "n_sequences": g["n_sequences"],
               "seconds": g["seconds"], "n_layer": len(rows), "n_expert": E,
               "unused_total": int(sum(r["unused"] for r in rows)),
               "layers_with_unused": int(sum(1 for r in rows if r["unused"] > 0)),
               "over_layers": {k: stat(k) for k in keys}, "per_layer": rows}
    out_prefix = Path(a.out_prefix) if a.out_prefix else Path(a.stats).with_suffix("")
    Path(str(out_prefix) + "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n")

    pct = lambda x: f"{100 * x:.2f}"  # noqa: E731
    lines = []
    lines.append(f"# 전문가 사용 통계 요약: {g['label']}\n")
    lines.append(f"- 통계 파일: `{a.stats}` (묶음 `{g['label']}`)")
    lines.append(f"- 토큰 {g['n_tokens']:,}개, 시퀀스 {g['n_sequences']}개 (길이 {d['chunk']}), 처리 {g['seconds']:.0f}초")
    lines.append(f"- 모델: `{d['model']}`, 층 {d['n_layer']}개 × 전문가 {E}개, 토큰당 {d['n_expert_used']}개 선택")
    lines.append(f"- 한 번도 선택되지 않은 전문가: 전체 {summary['unused_total']}개 / {len(rows) * E}개, 그런 층 {summary['layers_with_unused']}개")
    lines.append("- 비율은 모두 % 이다. count = 선택 횟수, weight = 선택 뒤 정규화한 라우터 가중치 합, reap = Σ 가중치 × ||전문가 출력||.")
    lines.append("- 상위 N 점유율은 그 지표로 줄 세운 상위 N개의 점유율이다. 버린 점유율은 선택 목록이 뺀 전문가들의 점유율이다.")
    lines.append("- 뺄 수 있는 수(w0.1 / w1 / reap1): 작은 쪽부터 뺄 때 빠진 가중치(또는 reap)가 0.1% / 1% / 1% 이하인 최대 개수.\n")
    lines.append("## 전체 요약 (층 40개의 평균 / 최소 / 최대)\n")
    lines.append("| 값 | 평균 | 최소 | 최대 |\n|---|---|---|---|")
    show = ["unused", "used_lt_10"] + [f"top{n}_{k}" for n in NS for k in ("count", "weight", "reap")] + \
        ["droppable_w0.1", "droppable_w1", "droppable_reap1"] + \
        [f"{n}_dropped_{k}" for n in sels for k in ("count", "weight", "reap")] + \
        [f"{n}_jacc_{k}" for n in sels for k in ("count", "reapsum", "reapmean")] + \
        ["split_spearman_reap", "split_spearman_count", "split_jaccard_top128_reap"]
    for k in show:
        s = summary["over_layers"][k]
        is_share = k.startswith("top") or "_dropped_" in k and not k.endswith(("_n", "_unused"))
        f = (lambda x: pct(x)) if is_share else (lambda x: f"{x:.4g}")
        lines.append(f"| {k} | {f(s['mean'])} | {f(s['min'])} | {f(s['max'])} |")
    lines.append("")
    lines.append("## 층별\n")
    hdr = ["층", "미사용", "<10회"] + [f"상위{n} count" for n in NS] + [f"상위{n} weight" for n in NS] + \
        ["뺄수 w0.1", "뺄수 w1"]
    for n in sels:
        hdr += [f"{n} 버린 count", f"{n} 버린 weight", f"{n} 버린 reap"]
    hdr += ["절반 Spearman(reap)", "절반 Jaccard128"]
    lines.append("| " + " | ".join(hdr) + " |")
    lines.append("|" + "---|" * len(hdr))
    for r in rows:
        cells = [str(r["layer"]), str(r["unused"]), str(r["used_lt_10"])] + \
            [pct(r[f"top{n}_count"]) for n in NS] + [pct(r[f"top{n}_weight"]) for n in NS] + \
            [str(r["droppable_w0.1"]), str(r["droppable_w1"])]
        for n in sels:
            cells += [pct(r[f"{n}_dropped_count"]), pct(r[f"{n}_dropped_weight"]), pct(r[f"{n}_dropped_reap"])]
        cells += [f"{r['split_spearman_reap']:.4f}", f"{r['split_jaccard_top128_reap']:.3f}"]
        lines.append("| " + " | ".join(cells) + " |")
    Path(str(out_prefix) + "_summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()

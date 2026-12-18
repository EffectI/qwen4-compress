#!/usr/bin/env python3
"""E: 저비트 바탕에 가지치기를 적용할 때의 예상 크기와, 저비트(UD-Q2_K_XL) 라우팅이 UD-Q4_K_XL 라우팅과 얼마나 같은지.

사용: .venv/bin/python -I scripts/29d_lowbit_routing.py
입력:
  results/expert_usage/expert_bytes_by_quant.json                     (28_expert_bytes.py, --drop-mtp 기준 예상 본체 크기)
  results/expert_usage/lowbit/en_ko_204800_UD-Q2_K_XL.json            (영어·한국어 각 204,800 토큰 = 2048 × 100 시퀀스)
  results/expert_usage/lowbit/en_ko_204800_UD-Q4_K_XL.json            (같은 토큰, UD-Q4_K_XL)
  results/expert_usage/{wikitext2_train,ko_web}_UD-Q4_K_XL.json       (UD-Q4_K_XL 1,048,576 토큰, 선택 목록을 만든 통계)
  results/expert_usage/selections/wsum_pool_K*.json                     (선택 목록)
출력: results/expert_usage/lowbit_routing.{json,md}
비교 값 (층마다 계산해 40층의 평균/최소):
  Spearman: 가중치 합(weight_sum) 순위 상관
  Jaccard K: 가중치 합 상위 K 집합의 Jaccard
  sel_dropped_w_q2: UD-Q4_K_XL 통계로 만든 선택 목록(wsum_pool)이 버린 전문가의, UD-Q2_K_XL 라우팅에서의 가중치 점유율
  (같은 204,800 토큰의 Q4 값과 나란히 적는다)
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EU = ROOT / "results/expert_usage"
KS = (224, 192, 160, 128)
TABLE_BYTES = 11520258240
LABEL = {"en": "wikitext2_train", "ko": "ko_web"}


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
    return float(np.corrcoef(ra, rb)[0, 1]) if ra.std() and rb.std() else float("nan")


def top(v, k):
    return set(np.argsort(-np.asarray(v), kind="mergesort")[:k].tolist())


def jac(a, b):
    return len(a & b) / len(a | b)


def wsum(path, label):
    d = json.loads(Path(path).read_text())
    g = next(x for x in d["groups"] if x["label"] == label)
    out = []
    for L in g["layers"]:
        w = np.array(L["half0"]["weight_sum"]) + np.array(L["half1"]["weight_sum"])
        out.append(w / w.sum())
    return out, g["n_tokens"], d["checks"]


def stat(v):
    v = np.asarray(v, dtype=float)
    return {"mean": float(v.mean()), "min": float(v.min()), "max": float(v.max())}


def main():
    res = {"sizes": {}, "routing": {}}
    eb = json.loads((EU / "expert_bytes_by_quant.json").read_text())
    for q in ("UD-Q4_K_XL", "UD-Q3_K_XL", "UD-Q2_K_XL", "UD-IQ2_XXS", "UD-IQ1_S"):
        pred = eb[q]["pred_pruned_file_bytes_drop_mtp"]
        res["sizes"][q] = {"unpruned_total_bytes": eb[q]["first_shard_bytes"] + TABLE_BYTES,
                           **{f"K{K}_total_bytes": pred[str(K)] + TABLE_BYTES for K in (256,) + KS}}
    sels = {K: {int(k): set(v) for k, v in json.loads((EU / f"selections/wsum_pool_K{K}.json").read_text())["keep"].items()} for K in KS}
    for lang in ("en", "ko"):
        q2, n2, c2 = wsum(EU / "lowbit/en_ko_204800_UD-Q2_K_XL.json", LABEL[lang])
        q4s, n4s, c4s = wsum(EU / "lowbit/en_ko_204800_UD-Q4_K_XL.json", LABEL[lang])
        full = EU / ("wikitext2_train_UD-Q4_K_XL.json" if lang == "en" else "ko_web_UD-Q4_K_XL.json")
        q4f, n4f, _ = wsum(full, LABEL[lang])
        R = {"tokens": {"q2": n2, "q4_same": n4s, "q4_full": n4f}, "tool_checks": {"q2": c2, "q4_same": c4s}}
        for tag, ref in (("q2_vs_q4same", q4s), ("q2_vs_q4full", q4f), ("q4same_vs_q4full", q4f)):
            a = q2 if tag.startswith("q2") else q4s
            R[tag] = {"spearman": stat([spearman(a[i], ref[i]) for i in range(len(a))])}
            for K in KS:
                R[tag][f"jaccard_K{K}"] = stat([jac(top(a[i], K), top(ref[i], K)) for i in range(len(a))])
        for K in KS:
            for tag, w in (("q2", q2), ("q4_same", q4s)):
                v = []
                for i in range(len(w)):
                    m = np.ones(len(w[i]), dtype=bool)
                    m[list(sels[K][i])] = False
                    v.append(float(w[i][m].sum()))
                R[f"sel_wsum_pool_K{K}_dropped_w_{tag}"] = stat(v)
        res["routing"][lang] = R
    (EU / "lowbit_routing.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")

    G = lambda b: f"{b / 1e9:.2f}"  # noqa: E731
    L = ["# 저비트 바탕 가지치기: 예상 크기와 라우팅 비교\n",
         "## 예상 합계 크기 (GB = 10^9 B, 본체(--drop-mtp 기준 예상) + N-gram 테이블 11.52 GB)\n",
         "예상 본체 크기는 28_expert_bytes.py 가 헤더에서 계산한 값이다 (파일을 만들어 잰 값이 아니다).\n",
         "| 바탕 | 원본(가지치기 없음, MTP 포함) | K256(MTP만 뺌) | K224 | K192 | K160 | K128 |", "|---|---|---|---|---|---|---|"]
    for q, s in res["sizes"].items():
        L.append(f"| {q} | {G(s['unpruned_total_bytes'])} | " + " | ".join(G(s[f'K{K}_total_bytes']) for K in (256,) + KS) + " |")
    L += ["\n## 라우팅 비교 (가중치 합 기준, 40층 평균 / 최소)\n",
          "q2_vs_q4same: 같은 204,800 토큰에서 UD-Q2_K_XL 대 UD-Q4_K_XL. q2_vs_q4full: UD-Q2_K_XL 204,800 토큰 대 UD-Q4_K_XL 1,048,576 토큰(선택 목록을 만든 통계). "
          "q4same_vs_q4full: 같은 UD-Q4_K_XL 끼리 토큰 수만 다른 대조(표본 잡음의 크기).\n",
          "| 언어 | 비교 | Spearman | J K224 | J K192 | J K160 | J K128 |", "|---|---|---|---|---|---|---|"]
    for lang, R in res["routing"].items():
        for tag in ("q2_vs_q4same", "q2_vs_q4full", "q4same_vs_q4full"):
            x = R[tag]
            L.append(f"| {lang} | {tag} | {x['spearman']['mean']:.4f} / {x['spearman']['min']:.4f} | " +
                     " | ".join(f"{x[f'jaccard_K{K}']['mean']:.3f} / {x[f'jaccard_K{K}']['min']:.3f}" for K in KS) + " |")
    L += ["\n## UD-Q4_K_XL 통계로 만든 선택 목록(wsum_pool)이 버리는 가중치 점유율: 저비트 라우팅에서 (층 평균 / 최대, %)\n",
          "| 언어 | K | UD-Q2_K_XL 라우팅 | UD-Q4_K_XL 라우팅(같은 토큰) |", "|---|---|---|---|"]
    for lang, R in res["routing"].items():
        for K in KS:
            a, b = R[f"sel_wsum_pool_K{K}_dropped_w_q2"], R[f"sel_wsum_pool_K{K}_dropped_w_q4_same"]
            L.append(f"| {lang} | {K} | {100 * a['mean']:.2f} / {100 * a['max']:.2f} | {100 * b['mean']:.2f} / {100 * b['max']:.2f} |")
    (EU / "lowbit_routing.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

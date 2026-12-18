#!/usr/bin/env python3
"""영어(e)·한국어(k) 전문가 사용 통계로 (A) 두 언어 비교, (B) 기준별 선택 목록과 빠지는 점유율 표를 만든다.

사용: .venv/bin/python -I scripts/29_select_experts.py
입력 (평가 문항은 쓰지 않는다. 보정용 통계만):
  e: results/expert_usage/wikitext2_train_UD-Q4_K_XL.json  (WikiText-2 train 앞 1,048,576 토큰)
  k: results/expert_usage/ko_web_UD-Q4_K_XL.json         (FineWeb-2 kor_Hang test 의 calib 부분 앞 1,048,576 토큰)
  공개 목록: research/sources/anik-jha_REAP128/selections/qwen4-reap50.json
출력:
  results/expert_usage/en_ko_compare.{json,md}            A: 검증, 언어 간 Jaccard, 한국어 쪽에서만 많이 쓰이는 전문가, 공개 목록이 버린 점유율
  results/expert_usage/selections/<기준>_K<수>.json       B: 선택 목록 (층별 오름차순 번호)
  results/expert_usage/selections/manifest.json           만들 목록(build), 중복으로 생략한 것(duplicate_of), 기준 간 Jaccard
  results/expert_usage/selections_dropped_share.md        B: 목록별 빠지는 가중치·reap 점유율 (영어/한국어, 층 평균·최대)

기준 (층마다 점수 → 상위 K. 묶음 값은 층 안에서 합이 1이 되게 정규화한 점유율. 동점은 번호가 작은 쪽):
  wsum_pool  : 가중치 합 점유율의 묶음(e,k) 평균
  wsum_max   : 가중치 합 점유율의 묶음 최댓값
  reap_pool  : reap_sum 점유율의 묶음 평균
  reap_max   : reap_sum 점유율의 묶음 최댓값
  reapmean_pool (대조, K=128만): reap_sum ÷ count (count 0 이면 0) 을 층 안에서 합 1로 정규화한 값의 묶음 평균
  wsum_en_only  (대조, K=192만): 영어 가중치 합 점유율만
중복: 같은 K에서 앞서 만들기로 한 목록과 전체 Jaccard(40층의 교집합 합 ÷ 합집합 합)가 0.98 이상이면 만들지 않는다.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EU = ROOT / "results/expert_usage"
SEL = EU / "selections"
FILES = {"e": EU / "wikitext2_train_UD-Q4_K_XL.json", "k": EU / "ko_web_UD-Q4_K_XL.json"}
PUB = ROOT / "research/sources/anik-jha_REAP128/selections/qwen4-reap50.json"
KS = (224, 192, 160, 128)
DUP_J = 0.98
MAIN = ("wsum_pool", "wsum_max", "reap_pool", "reap_max")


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


def load(path, label=None):
    d = json.loads(Path(path).read_text())
    g = next(x for x in d["groups"] if x["label"] == label) if label else d["groups"][0]
    out = {"meta": d, "group": g, "layers": []}
    for L in g["layers"]:
        h0, h1 = L["half0"], L["half1"]
        m = {k: np.array(h0[k], dtype=float) + np.array(h1[k], dtype=float) for k in ("count", "weight_sum", "reap_sum")}
        m["tokens"] = h0["tokens"] + h1["tokens"]
        m["h0"], m["h1"] = h0, h1
        out["layers"].append(m)
    return out


def norm(v):
    s = v.sum()
    return v / s if s > 0 else v


def top(score, k):
    return set(np.argsort(-score, kind="mergesort")[:k].tolist())


def jac(a, b):
    return len(a & b) / len(a | b)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stat(v):
    v = np.asarray(v, dtype=float)
    return {"mean": float(v.mean()), "min": float(v.min()), "max": float(v.max())}


def main():
    S = {g: load(p) for g, p in FILES.items()}
    nL = len(S["e"]["layers"])
    E = S["e"]["meta"]["n_expert"]
    used = S["e"]["meta"]["n_expert_used"]
    sh = {g: {"w": [norm(L["weight_sum"]) for L in S[g]["layers"]],
              "r": [norm(L["reap_sum"]) for L in S[g]["layers"]],
              "rm": [norm(np.where(L["count"] > 0, L["reap_sum"] / np.maximum(L["count"], 1), 0.0)) for L in S[g]["layers"]]}
          for g in S}

    # ---------- A: 검증 ----------
    A = {"files": {g: {"path": str(p.relative_to(ROOT)), "sha256": sha(p)} for g, p in FILES.items()}, "validation": {}}
    for g in S:
        meta, grp = S[g]["meta"], S[g]["group"]
        dev = [abs(L["count"].sum() - used * L["tokens"]) for L in S[g]["layers"]]
        tok_ok = all(L["tokens"] == grp["n_tokens"] for L in S[g]["layers"])
        spw = [spearman(L["h0"]["weight_sum"], L["h1"]["weight_sum"]) for L in S[g]["layers"]]
        spr = [spearman(L["h0"]["reap_sum"], L["h1"]["reap_sum"]) for L in S[g]["layers"]]
        jh = {K: [jac(top(np.array(L["h0"]["weight_sum"]), K), top(np.array(L["h1"]["weight_sum"]), K)) for L in S[g]["layers"]] for K in KS}
        A["validation"][g] = {
            "label": grp["label"], "n_tokens": grp["n_tokens"], "n_sequences": grp["n_sequences"], "source_tokens": grp.get("source_tokens"),
            "seconds": grp["seconds"], "tool_checks": meta["checks"],
            "count_sum_minus_8xtokens_max_abs": float(max(dev)), "layer_tokens_equal_n_tokens": tok_ok,
            "unused_experts_total": int(sum(int((L["count"] == 0).sum()) for L in S[g]["layers"])),
            "split_half_spearman_weight": stat(spw), "split_half_spearman_reap": stat(spr),
            "split_half_jaccard_topK_weight": {K: stat(v) for K, v in jh.items()}}

    # ---------- A: 영어 대 한국어 ----------
    per_layer = []
    pub = json.loads(PUB.read_text())
    pub_keep = {int(k): set(int(x) for x in v) for k, v in pub.get("keep", pub).items()}
    for il in range(nL):
        we, wk = sh["e"]["w"][il], sh["k"]["w"][il]
        re_, rk = sh["e"]["r"][il], sh["k"]["r"][il]
        row = {"layer": il, "spearman_weight": spearman(we, wk), "spearman_reap": spearman(re_, rk)}
        for K in KS:
            te, tk = top(we, K), top(wk, K)
            row[f"jacc_w_K{K}"] = jac(te, tk)
            row[f"jacc_r_K{K}"] = jac(top(re_, K), top(rk, K))
            row[f"ko_top_not_en_top_K{K}"] = len(tk - te)
            # 영어 상위 K 만 남기면 빠지는 한국어 가중치 점유율
            drop = np.array([e not in te for e in range(E)])
            row[f"ko_w_lost_by_en_top_K{K}"] = float(wk[drop].sum())
        # 한국어 쪽에서만 많이 쓰이는 전문가: 한국어 점유율이 균등값(1/256) 이상이고 영어 점유율의 4배 이상
        row["ko_heavy_en_light"] = int(((wk >= 1.0 / E) & (wk >= 4 * we)).sum())
        row["en_heavy_ko_light"] = int(((we >= 1.0 / E) & (we >= 4 * wk)).sum())
        dropped = np.array([e not in pub_keep[il] for e in range(E)])
        row["pub_dropped_w_ko"] = float(wk[dropped].sum())
        row["pub_dropped_w_en"] = float(we[dropped].sum())
        row["pub_dropped_r_ko"] = float(rk[dropped].sum())
        row["pub_dropped_r_en"] = float(re_[dropped].sum())
        per_layer.append(row)
    keys = [k for k in per_layer[0] if k != "layer"]
    A["en_vs_ko"] = {"over_layers": {k: stat([r[k] for r in per_layer]) for k in keys}, "per_layer": per_layer}
    (EU / "en_ko_compare.json").write_text(json.dumps(A, ensure_ascii=False, indent=1) + "\n")

    # ---------- B: 선택 ----------
    crit = {
        "wsum_pool": (lambda il: (sh["e"]["w"][il] + sh["k"]["w"][il]) / 2, KS),
        "wsum_max": (lambda il: np.maximum(sh["e"]["w"][il], sh["k"]["w"][il]), KS),
        "reap_pool": (lambda il: (sh["e"]["r"][il] + sh["k"]["r"][il]) / 2, KS),
        "reap_max": (lambda il: np.maximum(sh["e"]["r"][il], sh["k"]["r"][il]), KS),
        "reapmean_pool": (lambda il: (sh["e"]["rm"][il] + sh["k"]["rm"][il]) / 2, (128,)),
        "wsum_en_only": (lambda il: sh["e"]["w"][il], (192,)),
    }
    SEL.mkdir(parents=True, exist_ok=True)
    sels = {}
    for name, (fn, ks) in crit.items():
        for K in ks:
            keep = {il: sorted(top(fn(il), K)) for il in range(nL)}
            sid = f"{name}_K{K}"
            sels[sid] = keep
            doc = {"criterion": name, "K": K, "n_layer": nL, "n_expert_before": E,
                   "definition": __doc__.split("기준 (")[1].split("중복:")[0].strip(),
                   "stats_files": A["files"], "keep": {str(il): keep[il] for il in range(nL)}}
            (SEL / f"{sid}.json").write_text(json.dumps(doc, ensure_ascii=False) + "\n")

    def overall_j(a, b):
        i = sum(len(set(sels[a][il]) & set(sels[b][il])) for il in range(nL))
        u = sum(len(set(sels[a][il]) | set(sels[b][il])) for il in range(nL))
        return i / u

    manifest = {"dup_threshold": DUP_J, "build": [], "duplicate_of": {}, "jaccard": {}}
    reps = {K: [] for K in KS}
    order = [f"{c}_K{K}" for K in (192, 160, 224, 128) for c in MAIN] + ["wsum_en_only_K192", "reapmean_pool_K128"]
    for sid in order:
        K = int(sid.rsplit("_K", 1)[1])
        dup = next((r for r in reps[K] if overall_j(sid, r) >= DUP_J), None)
        if dup:
            manifest["duplicate_of"][sid] = {"rep": dup, "jaccard": overall_j(sid, dup)}
        else:
            reps[K].append(sid)
            manifest["build"].append(sid)
    for K in KS:
        ids = [s for s in sels if s.endswith(f"_K{K}")]
        manifest["jaccard"][str(K)] = {a: {b: round(overall_j(a, b), 4) for b in ids} for a in ids}
    (SEL / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")

    # 빠지는 점유율
    def dropped(keep):
        out = {}
        masks = []
        for il in range(nL):
            m = np.ones(E, dtype=bool)
            m[list(keep[il])] = False
            masks.append(m)
        for g in ("e", "k"):
            for kind in ("w", "r"):
                v = [float(sh[g][kind][il][masks[il]].sum()) for il in range(nL)]
                out[f"{kind}_{g}"] = stat(v)
        return out
    drops = {sid: dropped(keep) for sid, keep in sels.items()}
    drops["public_REAP50_K128"] = dropped({il: sorted(pub_keep[il]) for il in range(nL)})
    manifest_drop = EU / "selections" / "dropped_share.json"
    manifest_drop.write_text(json.dumps(drops, ensure_ascii=False, indent=1) + "\n")

    # ---------- 표 ----------
    p = lambda x: f"{100 * x:.2f}"  # noqa: E731
    L = ["# 선택 목록별 빠지는 점유율 (UD-Q4_K_XL 라우팅 통계 기준)\n",
         "- w = 선택 뒤 정규화한 라우터 가중치 합의 점유율, r = reap_sum(Σ 가중치 × ‖전문가 출력‖) 점유율. 단위 %.",
         "- 영어 = WikiText-2 train 1,048,576 토큰, 한국어 = FineWeb-2 kor_Hang test(calib 부분) 1,048,576 토큰. 선택에 쓴 데이터와 같은 데이터에서 잰 값이다(표본 안 값).",
         f"- 중복 판정: 같은 K에서 전체 Jaccard ≥ {DUP_J} 이면 만들지 않음.\n",
         "| 목록 | 만듦 | w 영어 평균 | w 영어 최대 | w 한국어 평균 | w 한국어 최대 | r 영어 평균 | r 영어 최대 | r 한국어 평균 | r 한국어 최대 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for sid in sorted(drops, key=lambda s: (-int(s.rsplit("_K", 1)[1]), s)):
        d = drops[sid]
        built = "공개본" if sid.startswith("public") else ("예" if sid in manifest["build"] else f"아니오(= {manifest['duplicate_of'][sid]['rep']}, J {manifest['duplicate_of'][sid]['jaccard']:.3f})")
        L.append(f"| {sid} | {built} | " + " | ".join(f"{p(d[k]['mean'])} | {p(d[k]['max'])}" for k in ("w_e", "w_k", "r_e", "r_k")) + " |")
    L.append("\n## 기준 사이 전체 Jaccard\n")
    for K in KS:
        ids = list(manifest["jaccard"][str(K)])
        L.append(f"K={K}\n")
        L.append("| | " + " | ".join(ids) + " |")
        L.append("|---" * (len(ids) + 1) + "|")
        for a in ids:
            L.append(f"| {a} | " + " | ".join(f"{manifest['jaccard'][str(K)][a][b]:.3f}" for b in ids) + " |")
        L.append("")
    (EU / "selections_dropped_share.md").write_text("\n".join(L) + "\n")

    # A 표
    v = A["validation"]
    M = ["# 영어·한국어 전문가 사용 통계 비교 (UD-Q4_K_XL)\n", "## 검증\n",
         "| 항목 | 영어 | 한국어 |", "|---|---|---|"]
    for k, f in (("n_tokens", str), ("n_sequences", str), ("source_tokens", str), ("seconds", lambda x: f"{x:.0f}"),
                 ("count_sum_minus_8xtokens_max_abs", str), ("layer_tokens_equal_n_tokens", str), ("unused_experts_total", str)):
        M.append(f"| {k} | {f(v['e'][k])} | {f(v['k'][k])} |")
    for k in ("bad_ids", "max_abs_weight_sum_minus_1", "mismatched_token_counts"):
        M.append(f"| 도구 검사 {k} | {v['e']['tool_checks'][k]} | {v['k']['tool_checks'][k]} |")
    for k in ("split_half_spearman_weight", "split_half_spearman_reap"):
        M.append(f"| {k} (층 평균/최소) | {v['e'][k]['mean']:.4f} / {v['e'][k]['min']:.4f} | {v['k'][k]['mean']:.4f} / {v['k'][k]['min']:.4f} |")
    for K in KS:
        a, b = v["e"]["split_half_jaccard_topK_weight"][K], v["k"]["split_half_jaccard_topK_weight"][K]
        M.append(f"| 짝/홀 절반 상위{K}(w) Jaccard (평균/최소) | {a['mean']:.3f} / {a['min']:.3f} | {b['mean']:.3f} / {b['min']:.3f} |")
    o = A["en_vs_ko"]["over_layers"]
    M += ["\n## 영어 대 한국어 (층 40개의 평균 / 최소 / 최대)\n", "| 값 | 평균 | 최소 | 최대 |", "|---|---|---|---|"]
    for k in keys:
        s = o[k]
        f = (lambda x: f"{100 * x:.2f}%") if ("lost" in k or "pub_dropped" in k) else (lambda x: f"{x:.3f}")
        M.append(f"| {k} | {f(s['mean'])} | {f(s['min'])} | {f(s['max'])} |")
    M += ["\n- jacc_w_K / jacc_r_K: 영어 상위 K와 한국어 상위 K 집합의 Jaccard (가중치 합 / reap_sum 기준)",
          "- ko_top_not_en_top_K: 한국어 상위 K 가운데 영어 상위 K 에 없는 전문가 수",
          "- ko_w_lost_by_en_top_K: 영어 상위 K 만 남기면 빠지는 한국어 가중치 점유율",
          "- ko_heavy_en_light: 한국어 가중치 점유율 ≥ 1/256 이고 영어 점유율의 4배 이상인 전문가 수 (en_heavy_ko_light 는 반대)",
          "- pub_dropped_*: 공개 목록(anik-jha REAP50, 128개 유지)이 버린 128개의 점유율 (w=가중치, r=reap)\n",
          "## 층별\n",
          "| 층 | Spearman w | J w K128 | J w K160 | J w K192 | J w K224 | 한국어만 많이 | 공개목록 버린 w 한국어 | 공개목록 버린 w 영어 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in per_layer:
        M.append(f"| {r['layer']} | {r['spearman_weight']:.3f} | {r['jacc_w_K128']:.3f} | {r['jacc_w_K160']:.3f} | {r['jacc_w_K192']:.3f} | "
                 f"{r['jacc_w_K224']:.3f} | {r['ko_heavy_en_light']} | {p(r['pub_dropped_w_ko'])}% | {p(r['pub_dropped_w_en'])}% |")
    (EU / "en_ko_compare.md").write_text("\n".join(M) + "\n")
    print("\n".join(M[:40]))
    print("build:", manifest["build"])
    print("duplicate_of:", manifest["duplicate_of"])


if __name__ == "__main__":
    main()

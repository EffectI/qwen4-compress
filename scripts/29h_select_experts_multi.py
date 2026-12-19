#!/usr/bin/env python3
"""여러 분야(영어·한국어·코드·코드 문답·수학)의 전문가 사용 통계로 (A) 분야 간 비교, (B) 선택 목록과 분야별로 버려지는 점유율 표를
만든다 (2026-12-19). scripts/29_select_experts.py(영어+한국어)의 정의를 분야 수만 늘려 그대로 쓴다. 평가 문항은 쓰지 않는다.

  .venv/bin/python -I scripts/29h_select_experts_multi.py <묶음> [<묶음> ...] [--extra]
     묶음: 3 (e,k,c) | 5 (e,k,c,q,m) | 5c (e,k,c,qc,mc)
     --extra: 원인 좁히기용 목록도 만든다 (K240, 코드만 c, 코드 문답만 q/qc)
     --more-k: reap_pool<묶음>·reap_max<묶음> 의 K160, K128 도 만든다 (어디서 다시 무너지는지 보는 용도)

분야 (통계 파일 · 묶음 이름, 모두 UD-Q4_K_XL, 각 앞 1,048,576 토큰 · 2048 토큰 조각. 글이 모자라면 있는 만큼)
  e  : results/expert_usage/wikitext2_train_UD-Q4_K_XL.json   WikiText-2 train
  k  : results/expert_usage/ko_web_UD-Q4_K_XL.json            FineWeb-2 kor_Hang test (calib 부분)
  c  : results/expert_usage/code_py_UD-Q4_K_XL.json           파이썬 3.12 표준 라이브러리 (calib/data/code_py_calib.txt)
  q  : results/expert_usage/codemath_UD-Q4_K_XL.json [codeqa]         MBPP + CodeSearchNet, 일반 글
  qc : results/expert_usage/codemath_UD-Q4_K_XL.json [codeqa_chat]    같은 문서, 채팅 템플릿 꼴
  m  : results/expert_usage/codemath_UD-Q4_K_XL.json [math_orca]      orca-math, 일반 글
  mc : results/expert_usage/codemath_UD-Q4_K_XL.json [math_orca_chat] 같은 문서, 채팅 템플릿 꼴

기준 (층마다 점수 → 상위 K. 분야 값은 층 안에서 합이 1이 되게 정규화한 점유율. 동점은 번호가 작은 쪽)
  wsum_pool<묶음> : 가중치 합 점유율의 분야 평균        wsum_max<묶음> : 분야 최댓값
  reap_pool<묶음> : reap_sum 점유율의 분야 평균         reap_max<묶음> : 분야 최댓값
  (--extra) reap_pool<묶음>_K240, reap_only_<분야>_K224 (한 분야만)

출력
  results/expert_usage/domain_compare.{json,md}          분야 쌍별 층 순위 Spearman, 상위 K Jaccard, 기존 목록이 분야별로 버린 점유율
  results/expert_usage/selections/<기준>_K<수>.json     선택 목록 (기존 이름과 겹치지 않음: pool3, max5, pool5c …)
  results/expert_usage/selections/manifest_multi.json   만든 목록, 기존·새 목록 간 Jaccard
  results/expert_usage/selections_multi_dropped_share.md 목록별·분야별로 버려지는 w·r 점유율 (층 평균·최대, 표본 안 값)
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EU = ROOT / "results/expert_usage"
SEL = EU / "selections"
CM = EU / "codemath_UD-Q4_K_XL.json"
DOM = {
    "e": (EU / "wikitext2_train_UD-Q4_K_XL.json", None, "영어 위키"),
    "k": (EU / "ko_web_UD-Q4_K_XL.json", None, "한국어 웹"),
    "c": (EU / "code_py_UD-Q4_K_XL.json", None, "코드(표준 라이브러리)"),
    "q": (CM, "codeqa", "코드 문답(일반 글)"),
    "qc": (CM, "codeqa_chat", "코드 문답(채팅 꼴)"),
    "m": (CM, "math_orca", "수학(일반 글)"),
    "mc": (CM, "math_orca_chat", "수학(채팅 꼴)"),
}
SETS = {"3": ["e", "k", "c"], "5": ["e", "k", "c", "q", "m"], "5c": ["e", "k", "c", "qc", "mc"]}
KS = (224, 192)
OLD = ["wsum_pool_K224", "reap_pool_K192", "reap_pool_K160", "reap_pool_K128"]
PUB = ROOT / "research/sources/anik-jha_REAP128/selections/qwen4-reap50.json"
JK = (128, 160, 192, 224)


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


def norm(v):
    s = v.sum()
    return v / s if s > 0 else v


def top(score, k):
    return set(np.argsort(-score, kind="mergesort")[:k].tolist())


def jac(a, b):
    return len(a & b) / len(a | b)


def stat(v):
    v = np.asarray(v, dtype=float)
    return {"mean": float(v.mean()), "min": float(v.min()), "max": float(v.max())}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(path, label):
    d = json.loads(Path(path).read_text())
    g = next(x for x in d["groups"] if x["label"] == label) if label else d["groups"][0]
    layers = []
    for L in g["layers"]:
        h0, h1 = L["half0"], L["half1"]
        m = {k: np.array(h0[k], dtype=float) + np.array(h1[k], dtype=float) for k in ("count", "weight_sum", "reap_sum")}
        m["tokens"] = h0["tokens"] + h1["tokens"]
        m["spw"] = spearman(h0["weight_sum"], h1["weight_sum"])
        layers.append(m)
    return {"meta": d, "group": g, "layers": layers}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    extra = "--extra" in sys.argv
    need = sorted({x for s in args for x in SETS[s]} | {"e", "k", "c"}, key=list(DOM).index)
    avail = [x for x in DOM if DOM[x][0].exists() and (DOM[x][1] is None or any(
        g["label"] == DOM[x][1] for g in json.loads(DOM[x][0].read_text())["groups"]))]
    miss = [x for x in need if x not in avail]
    if miss:
        sys.exit(f"통계 없음: {miss}")
    S = {g: load(DOM[g][0], DOM[g][1]) for g in avail}
    nL = len(S["e"]["layers"])
    E = S["e"]["meta"]["n_expert"]
    sh = {g: {"w": [norm(L["weight_sum"]) for L in S[g]["layers"]], "r": [norm(L["reap_sum"]) for L in S[g]["layers"]]} for g in S}
    files = {g: {"path": str(DOM[g][0].relative_to(ROOT)), "group": S[g]["group"]["label"], "sha256": sha(DOM[g][0]),
                 "n_tokens": S[g]["group"]["n_tokens"], "n_sequences": S[g]["group"]["n_sequences"],
                 "source_tokens": S[g]["group"].get("source_tokens"),
                 "split_half_spearman_weight": stat([L["spw"] for L in S[g]["layers"]]),
                 "tool_checks": S[g]["meta"].get("checks")} for g in S}

    # ---------- A: 분야 쌍 ----------
    pairs = [(a, b) for i, a in enumerate(avail) for b in avail[i + 1:]]
    A = {"files": files, "pairs": {}}
    for a, b in pairs:
        rows = []
        for il in range(nL):
            r = {"spearman_w": spearman(sh[a]["w"][il], sh[b]["w"][il]), "spearman_r": spearman(sh[a]["r"][il], sh[b]["r"][il])}
            for K in JK:
                r[f"jacc_w_K{K}"] = jac(top(sh[a]["w"][il], K), top(sh[b]["w"][il], K))
            rows.append(r)
        A["pairs"][f"{a}-{b}"] = {"over_layers": {k: stat([r[k] for r in rows]) for k in rows[0]}, "per_layer": rows}

    # 기존 목록이 버린 점유율 (분야별, 층 평균·최대) + 층별 값
    old = {}
    for sid in OLD:
        keep = {int(k): set(v) for k, v in json.loads((SEL / f"{sid}.json").read_text())["keep"].items()}
        old[sid] = keep
    pub = json.loads(PUB.read_text())
    old["public_REAP50_K128"] = {int(k): set(int(x) for x in v) for k, v in pub.get("keep", pub).items()}

    def dropped(keep):
        out = {}
        for g in avail:
            for kind in ("w", "r"):
                v = []
                for il in range(nL):
                    m = np.ones(E, dtype=bool)
                    m[list(keep[il])] = False
                    v.append(float(sh[g][kind][il][m].sum()))
                out[f"{kind}_{g}"] = {**stat(v), "per_layer": v}
        return out
    A["old_lists_dropped"] = {sid: dropped(k) for sid, k in old.items()}
    # 코드 글에서 많이 쓰이는데 영어·한국어에서 적게 쓰이는 전문가 (점유율 ≥ 1/256 이고 영어·한국어 최대의 4배 이상)
    A["code_heavy_ek_light"] = {g: stat([int(((sh[g]["w"][il] >= 1.0 / E) &
                                              (sh[g]["w"][il] >= 4 * np.maximum(sh["e"]["w"][il], sh["k"]["w"][il]))).sum())
                                         for il in range(nL)]) for g in avail if g not in ("e", "k")}
    (EU / "domain_compare.json").write_text(json.dumps(A, ensure_ascii=False, indent=1) + "\n")

    # ---------- B: 선택 ----------
    sels = {}
    for sname in args:
        doms = SETS[sname]
        crit = {
            f"wsum_pool{sname}": lambda il, d=doms: sum(sh[g]["w"][il] for g in d) / len(d),
            f"wsum_max{sname}": lambda il, d=doms: np.max([sh[g]["w"][il] for g in d], axis=0),
            f"reap_pool{sname}": lambda il, d=doms: sum(sh[g]["r"][il] for g in d) / len(d),
            f"reap_max{sname}": lambda il, d=doms: np.max([sh[g]["r"][il] for g in d], axis=0),
        }
        todo = [(c, K, fn, doms) for c, fn in crit.items() for K in KS]
        if extra:
            todo.append((f"reap_pool{sname}", 240, crit[f"reap_pool{sname}"], doms))
        if "--more-k" in sys.argv:
            todo += [(c, K, crit[c], doms) for c in (f"reap_pool{sname}", f"reap_max{sname}") for K in (160, 128)]
        for c, K, fn, d in todo:
            sels[f"{c}_K{K}"] = (c, K, {il: sorted(top(fn(il), K)) for il in range(nL)}, d)
    if extra:
        for g in avail:
            if g in ("e", "k"):
                continue
            sels[f"reap_only_{g}_K224"] = (f"reap_only_{g}", 224, {il: sorted(top(sh[g]["r"][il], 224)) for il in range(nL)}, [g])
    SEL.mkdir(parents=True, exist_ok=True)
    defin = __doc__.split("기준 (")[1].split("출력")[0].strip()
    for sid, (c, K, keep, d) in sels.items():
        doc = {"criterion": c, "K": K, "n_layer": nL, "n_expert_before": E, "domains": d,
               "definition": defin, "stats_files": {g: files[g] for g in d}, "keep": {str(il): keep[il] for il in range(nL)}}
        (SEL / f"{sid}.json").write_text(json.dumps(doc, ensure_ascii=False) + "\n")

    allk = {**{s: {il: set(v) for il, v in x[2].items()} for s, x in sels.items()}, **old}

    def overall_j(a, b):
        return sum(len(allk[a][il] & allk[b][il]) for il in range(nL)) / sum(len(allk[a][il] | allk[b][il]) for il in range(nL))
    man = {"built_lists": sorted(sels), "jaccard": {}}
    for K in (224, 192):
        ids = [s for s in allk if s.endswith(f"_K{K}")]
        man["jaccard"][str(K)] = {a: {b: round(overall_j(a, b), 4) for b in ids} for a in ids}
    drops = {sid: dropped({il: set(v) for il, v in x[2].items()}) for sid, x in sels.items()}
    man["dropped_share"] = {sid: {k: {kk: vv for kk, vv in v.items() if kk != "per_layer"} for k, v in d.items()}
                            for sid, d in {**drops, **A["old_lists_dropped"]}.items()}
    (SEL / "manifest_multi.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n")

    # ---------- 표 ----------
    p = lambda x: f"{100 * x:.2f}"  # noqa: E731
    M = ["# 분야별 전문가 사용 통계 비교 (UD-Q4_K_XL)\n", "## 통계 파일\n",
         "| 분야 | 파일 [묶음] | 토큰 | 시퀀스 | 원문 토큰 | 짝/홀 절반 Spearman w (평균/최소) |", "|---|---|---|---|---|---|"]
    for g in avail:
        f = files[g]
        M.append(f"| {g} {DOM[g][2]} | {f['path']} [{f['group']}] | {f['n_tokens']} | {f['n_sequences']} | {f['source_tokens']} | "
                 f"{f['split_half_spearman_weight']['mean']:.4f} / {f['split_half_spearman_weight']['min']:.4f} |")
    M += ["\n## 분야 쌍: 층별 전문가 순위 Spearman, 상위 K Jaccard (층 40개 평균 [최소, 최대])\n",
          "| 쌍 | Spearman w | Spearman r | J w K224 | J w K192 | J w K128 |", "|---|---|---|---|---|---|"]
    for k, v in A["pairs"].items():
        o = v["over_layers"]
        f3 = lambda s: f"{o[s]['mean']:.3f} [{o[s]['min']:.3f}, {o[s]['max']:.3f}]"  # noqa: E731
        M.append(f"| {k} | {f3('spearman_w')} | {f3('spearman_r')} | {f3('jacc_w_K224')} | {f3('jacc_w_K192')} | {f3('jacc_w_K128')} |")
    M += ["\n## 기존 목록이 버린 전문가의 분야별 점유율 (%, 층 평균 / 층 최대)\n",
          "| 목록 | " + " | ".join(f"w {g} 평균/최대" for g in avail) + " | " + " | ".join(f"r {g} 평균/최대" for g in avail) + " |",
          "|---" * (1 + 2 * len(avail)) + "|"]
    for sid, d in A["old_lists_dropped"].items():
        M.append(f"| {sid} | " + " | ".join(f"{p(d[f'w_{g}']['mean'])} / {p(d[f'w_{g}']['max'])}" for g in avail) + " | "
                 + " | ".join(f"{p(d[f'r_{g}']['mean'])} / {p(d[f'r_{g}']['max'])}" for g in avail) + " |")
    M += ["\n## 영어·한국어보다 코드·수학 글에서 4배 넘게 쓰이는 전문가 수 (층당, 점유율 ≥ 1/256)\n",
          "| 분야 | 층 평균 | 최소 | 최대 |", "|---|---|---|---|"]
    for g, s in A["code_heavy_ek_light"].items():
        M.append(f"| {g} {DOM[g][2]} | {s['mean']:.2f} | {s['min']:.0f} | {s['max']:.0f} |")
    if "c" in avail:
        M += ["\n## 층별: 코드(c) 대 영어(e)·한국어(k) Spearman w, 기존 목록이 버린 코드 w 점유율 (%)\n",
              "| 층 | c-e | c-k | e-k | wsum_pool_K224 버린 c | reap_pool_K192 버린 c | 같은 목록 버린 e | 같은 목록 버린 k |",
              "|---|---|---|---|---|---|---|---|"]
        ce, ck, ek = A["pairs"]["e-c"]["per_layer"], A["pairs"]["k-c"]["per_layer"], A["pairs"]["e-k"]["per_layer"]
        od = A["old_lists_dropped"]
        for il in range(nL):
            M.append(f"| {il} | {ce[il]['spearman_w']:.3f} | {ck[il]['spearman_w']:.3f} | {ek[il]['spearman_w']:.3f} | "
                     f"{p(od['wsum_pool_K224']['w_c']['per_layer'][il])} | {p(od['reap_pool_K192']['w_c']['per_layer'][il])} | "
                     f"{p(od['reap_pool_K192']['w_e']['per_layer'][il])} | {p(od['reap_pool_K192']['w_k']['per_layer'][il])} |")
    (EU / "domain_compare.md").write_text("\n".join(M) + "\n")

    T = ["# 선택 목록별·분야별로 버려지는 점유율 (UD-Q4_K_XL 통계, 선택에 쓴 데이터와 같은 데이터에서 잰 표본 안 값)\n",
         "- w = 가중치 합 점유율, r = reap_sum 점유율. 단위 %. 칸 = 층 평균 / 층 최대.\n",
         "| 목록 | " + " | ".join(f"w {g}" for g in avail) + " | " + " | ".join(f"r {g}" for g in avail) + " |",
         "|---" * (1 + 2 * len(avail)) + "|"]
    for sid, d in sorted(man["dropped_share"].items(), key=lambda kv: (-int(kv[0].rsplit("_K", 1)[1]), kv[0])):
        T.append(f"| {sid} | " + " | ".join(f"{p(d[f'w_{g}']['mean'])} / {p(d[f'w_{g}']['max'])}" for g in avail) + " | "
                 + " | ".join(f"{p(d[f'r_{g}']['mean'])} / {p(d[f'r_{g}']['max'])}" for g in avail) + " |")
    T.append("\n## 목록 사이 전체 Jaccard (40층 교집합 합 ÷ 합집합 합)\n")
    for K in ("224", "192"):
        ids = list(man["jaccard"][K])
        T += [f"K={K}\n", "| | " + " | ".join(ids) + " |", "|---" * (len(ids) + 1) + "|"]
        T += [f"| {a} | " + " | ".join(f"{man['jaccard'][K][a][b]:.3f}" for b in ids) + " |" for a in ids]
        T.append("")
    (EU / "selections_multi_dropped_share.md").write_text("\n".join(T) + "\n")
    print("\n".join(M[:40]))
    print("\n".join(T[:60]))


if __name__ == "__main__":
    main()

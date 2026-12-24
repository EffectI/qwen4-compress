#!/usr/bin/env python3
"""언어 가설 1단계 분석 (LANG_PROTOCOL.md 4장) (2026-12-24, 측정 전에 작성).

  .venv/bin/python -I scripts/86c_lang_step1_analyze.py --pack calib/data/lang_step1/raw_stats.json   # 원본 출력을 줄여 저장
  .venv/bin/python -I scripts/86c_lang_step1_analyze.py                                             # 분석

--pack 은 표본 정의(calib/lang_step1/samples.json)와 글 ID·토큰 수가 하나라도 다르거나 도구의 자체 검사가 어긋나면 멈춘다.
주 지표 S: 층마다 선택 횟수 상위 8개 전문가의 몫, 34~39번 층 평균. 주 비교: S(KW) − S(EW), 짝지은 글 단위 부트스트랩.
출력: results/lang/step1_counts.npz, results/lang/step1.json, results/lang/step1.md
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "calib/lang_step1/samples.json"
NPZ = ROOT / "results/lang/step1_counts.npz"
OUT = ROOT / "results/lang/step1"
SEL = {"A5": ROOT / "results/expert_usage/selections/reap_pool5c_K192.json",
       "Lk": ROOT / "results/expert_usage/selections/paper_Lk_K192.json"}
G = ("KW", "KN", "EW")
NAME = {"KW": "한국어 위키", "KN": "한국어 웹", "EW": "영어 위키"}
NL, NE, TOP = 40, 256, 8
LAST = list(range(34, 40))
B, SEED = 10_000, 20261224
FRAGMENT_PAIRS = (59, 62)  # EW 가 기사 중간에서 시작하는 조각인 짝 (LANG_PROTOCOL.md 7장, 결과를 보기 전에 정함)


def pack(raw):
    if NPZ.exists():
        sys.exit(f"이미 있음: {NPZ.relative_to(ROOT)} (덮어쓰지 않음)")
    d, man = json.loads(Path(raw).read_text()), json.loads(MAN.read_text())
    c = d["checks"]
    if c["bad_ids"] or c["mismatched_token_counts"] or c["max_abs_weight_sum_minus_1"] > 1e-5:
        sys.exit(f"도구 검사 실패: {c}")
    if (d["n_layer"], d["n_expert"], d["n_expert_used"]) != (NL, NE, TOP):
        sys.exit("모델 구조가 예상과 다름")
    by = {g["label"]: g for g in d["groups"]}
    want = {f"{g}_{r['i']:03d}": r for g in G for r in man["groups"][g]["docs"]}
    if set(by) != set(want) or len(by) != len(d["groups"]):
        sys.exit("측정한 글과 표본 정의가 다름")
    out = {}
    for g in G:
        rows = man["groups"][g]["docs"]
        cnt = np.zeros((len(rows), NL, NE), dtype=np.int32)
        reap = np.zeros((len(rows), NL, NE), dtype=np.float32)
        for k, r in enumerate(rows):
            x = by[f"{g}_{r['i']:03d}"]
            if x["sequence_ids"] != [r["doc_id"]] or x["n_tokens"] != r["n_tokens"]:
                sys.exit(f"{g} {k}: 글 ID 또는 토큰 수가 다름")
            for l in x["layers"]:
                cnt[k, l["layer"]] = np.array(l["half0"]["count"]) + np.array(l["half1"]["count"])
                reap[k, l["layer"]] = np.array(l["half0"]["reap_sum"]) + np.array(l["half1"]["reap_sum"])
            if not (cnt[k].sum(1) == TOP * r["n_tokens"]).all():
                sys.exit(f"{g} {k}: 선택 횟수 합이 토큰 수 × 8 이 아님")
        out[f"{g}_count"], out[f"{g}_reap"] = cnt, reap
    NPZ.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(NPZ, **out)
    print(f"저장: {NPZ.relative_to(ROOT)}", {g: out[f"{g}_count"].shape for g in G})


def top_share(v):
    """마지막 축이 전문가. 상위 8개의 몫."""
    return np.partition(v, NE - TOP, axis=-1)[..., NE - TOP:].sum(-1) / v.sum(-1)


def eff_n(v):
    p = v / v.sum(-1, keepdims=True)
    return np.exp(-(p * np.log(np.where(p > 0, p, 1.0))).sum(-1))


def ci(x):
    return [float(a) for a in np.percentile(x, [2.5, 97.5])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack")
    a = ap.parse_args()
    if a.pack:
        return pack(a.pack)
    man = json.loads(MAN.read_text())
    z = np.load(NPZ)
    cnt = {g: z[f"{g}_count"].astype(float) for g in G}
    reap = {g: z[f"{g}_reap"].astype(float) for g in G}
    n = len(cnt["KW"])
    if any(len(cnt[g]) != n for g in G) or not all(np.array_equal(cnt[g].sum(2), cnt["KW"].sum(2)) for g in G):
        sys.exit("세 묶음의 글 수나 길이가 짝이 맞지 않음")

    # 글을 짝째로 다시 뽑은 횟수표 (세 묶음에 같은 표를 쓴다)
    idx = np.random.default_rng(SEED).integers(0, n, size=(B, n))
    mult = np.zeros((B, n))
    np.add.at(mult, (np.arange(B)[:, None], idx), 1.0)

    metrics = {"top8_count": (cnt, top_share), "top8_reap": (reap, top_share), "eff_experts": (cnt, eff_n)}
    res = {"protocol": "LANG_PROTOCOL.md 4장", "n_docs": n, "n_tokens_per_group": man["groups"]["KW"]["n_tokens"],
           "bootstrap": {"B": B, "seed": SEED, "unit": "matched document triplet", "interval": "percentile 95%"}, "metrics": {}}
    for m, (src, f) in metrics.items():
        pt = {g: f(src[g].sum(0)) for g in G}                                   # [층]
        bs = {g: np.stack([f(mult @ src[g][:, il]) for il in range(NL)], 1) for g in G}  # [B, 층]
        res["metrics"][m] = {"per_layer": {g: pt[g].tolist() for g in G}}
        for scope, ls in (("layers34_39", LAST), ("layers0_39", list(range(NL)))):
            p = {g: float(pt[g][ls].mean()) for g in G}
            b = {g: bs[g][:, ls].mean(1) for g in G}
            res["metrics"][m][scope] = {
                "value": {g: {"point": p[g], "ci95": ci(b[g])} for g in G},
                "KW_minus_EW": {"point": p["KW"] - p["EW"], "ci95": ci(b["KW"] - b["EW"])},
                "KN_minus_KW": {"point": p["KN"] - p["KW"], "ci95": ci(b["KN"] - b["KW"])},
                "remaining_ratio": {"point": (p["KW"] - p["EW"]) / (p["KN"] - p["EW"]),
                                    "ci95": ci((b["KW"] - b["EW"]) / (b["KN"] - b["EW"]))}}

    main_ = res["metrics"]["top8_count"]["layers34_39"]["KW_minus_EW"]
    lo, hi = main_["ci95"]
    res["primary"] = {**main_, "result": "글 종류를 위키로 맞춰도 한국어에서 더 몰린다" if lo > 0 else
                      "예상과 반대다" if hi < 0 else "이 자료로는 가리지 못했다"}

    # 민감도 (LANG_PROTOCOL.md 7장): 조각이 든 두 짝을 뺀 값, 짝을 하나씩 뺄 때의 범위
    last = {g: cnt[g][:, LAST] for g in ("KW", "EW")}                            # [글, 층 6, 전문가]
    diff = lambda w: top_share(np.tensordot(w, last["KW"], 1)).mean(-1) - top_share(np.tensordot(w, last["EW"], 1)).mean(-1)  # noqa: E731
    kept = np.array([i for i in range(n) if i not in FRAGMENT_PAIRS])
    m2 = np.zeros((B, n))
    np.add.at(m2, (np.arange(B)[:, None], kept[np.random.default_rng(SEED).integers(0, len(kept), size=(B, len(kept)))]), 1.0)
    loo = [float(diff(np.where(np.arange(n) == i, 0.0, 1.0))) for i in range(n)]
    res["sensitivity"] = {
        "without_fragment_pairs": {"dropped": list(FRAGMENT_PAIRS), "point": float(diff(np.isin(np.arange(n), kept).astype(float))),
                                   "ci95": ci(np.concatenate([diff(x) for x in np.array_split(m2, 20)]))},
        "leave_one_pair_out": {"min": min(loo), "max": max(loo), "min_without": int(np.argmin(loo)), "max_without": int(np.argmax(loo))}}

    # D3 한쪽 절반에서 고른 상위 8개가 다른 절반에서 차지하는 몫
    def cross(v):
        h = [v[0::2].sum(0), v[1::2].sum(0)]
        s = []
        for x, y in (h, h[::-1]):
            t = np.argsort(-x, axis=1, kind="stable")[:, :TOP]
            s.append(np.take_along_axis(y, t, 1).sum(1) / y.sum(1))
        return (s[0] + s[1]) / 2
    res["D3_cross_half_top8"] = {g: {"layers34_39": float(cross(cnt[g])[LAST].mean()), "layers0_39": float(cross(cnt[g]).mean())} for g in G}

    # D4 상위 8개 가운데 겹치는 수 (무작위로 8개씩 고르면 평균 0.25개)
    top = {g: [set(np.argsort(-cnt[g].sum(0)[il], kind="stable")[:TOP].tolist()) for il in range(NL)] for g in G}
    res["D4_shared_top8"] = {}
    for x, y in (("KW", "KN"), ("KW", "EW"), ("KN", "EW")):
        s = [len(top[x][il] & top[y][il]) for il in range(NL)]
        res["D4_shared_top8"][f"{x}_{y}"] = {"layers34_39": float(np.mean([s[i] for i in LAST])), "layers0_39": float(np.mean(s)), "per_layer": s}

    # D5 기존 목록이 지운 전문가의 몫 (reap_sum)
    res["D5_dropped_share"] = {}
    for name, p in SEL.items():
        d = json.loads(p.read_text())
        keep = {int(k): v for k, v in d.get("keep", d).items()}
        if sorted(keep) != list(range(NL)) or any(len(set(v)) != 192 for v in keep.values()):
            sys.exit(f"{name}: 목록 형식이 다름")
        drop = np.ones((NL, NE), bool)
        for il, v in keep.items():
            drop[il, v] = False
        res["D5_dropped_share"][name] = {}
        for g in G:
            r = reap[g].sum(0)
            s = (r * drop).sum(1) / r.sum(1)
            res["D5_dropped_share"][name][g] = {"layers34_39": float(s[LAST].mean()), "layers0_39": float(s.mean())}

    OUT.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")

    f3 = lambda x: f"{x:.3f}"  # noqa: E731
    iv = lambda d: f"{d['point']:+.3f} [{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]"  # noqa: E731
    L = ["# 언어 가설 1단계 결과", "", "`scripts/86c_lang_step1_analyze.py`가 만든 파일이다. 설계와 판정 규칙은 `LANG_PROTOCOL.md`.", "",
         f"- 묶음마다 글 {n}개, {res['n_tokens_per_group']:,}토큰. 세 묶음의 글마다 길이가 같다.",
         f"- **주 비교** S(KW) − S(EW) = {iv(main_)} → {res['primary']['result']}", "",
         "| 지표 | 층 | " + " | ".join(NAME[g] for g in G) + " | 한국어 위키 − 영어 위키 | 한국어 웹 − 한국어 위키 | 남은 비율 |",
         "|---|---|---|---|---|---|---|---|"]
    lab = {"top8_count": "상위 8개 몫 (선택 횟수)", "top8_reap": "상위 8개 몫 (reap_sum)", "eff_experts": "고르게 쓰인 전문가 수"}
    for m in metrics:
        for scope, sl in (("layers34_39", "34~39"), ("layers0_39", "전체")):
            r = res["metrics"][m][scope]
            q = r["remaining_ratio"]
            L.append(f"| {lab[m]} | {sl} | " + " | ".join(f3(r["value"][g]["point"]) for g in G) +
                     f" | {iv(r['KW_minus_EW'])} | {iv(r['KN_minus_KW'])} | {q['point']:.2f} [{q['ci95'][0]:.2f}, {q['ci95'][1]:.2f}] |")
    sn, d3 = res["sensitivity"], res["D3_cross_half_top8"]
    L += ["", "민감도 (주 비교의 값):", "",
          f"- 영어 위키가 기사 중간에서 시작하는 두 짝({', '.join(map(str, FRAGMENT_PAIRS))}번)을 뺌: {iv(sn['without_fragment_pairs'])}",
          f"- 짝을 하나씩 뺄 때의 범위: {sn['leave_one_pair_out']['min']:+.3f} ~ {sn['leave_one_pair_out']['max']:+.3f}",
          f"- 절반에서 고른 상위 8개를 다른 절반에서 잰 차이(D3): {d3['KW']['layers34_39'] - d3['EW']['layers34_39']:+.3f}"]
    L += ["", "주 비교 말고는 모두 기술 통계다. 대괄호는 95% 구간이다.", "", "## 층별 상위 8개 몫 (선택 횟수)", "",
          "| 층 | " + " | ".join(NAME[g] for g in G) + " | 겹치는 수 KW·KN | 겹치는 수 KW·EW |", "|---|---|---|---|---|---|"]
    pl, sh = res["metrics"]["top8_count"]["per_layer"], res["D4_shared_top8"]
    for il in range(NL):
        L.append(f"| {il} | " + " | ".join(f3(pl[g][il]) for g in G) + f" | {sh['KW_KN']['per_layer'][il]} | {sh['KW_EW']['per_layer'][il]} |")
    L += ["", "## 그 밖의 기술 통계 (34~39번 층 평균 / 40개 층 평균)", "", "| 값 | " + " | ".join(NAME[g] for g in G) + " |", "|---|---|---|---|"]
    two = lambda d: f"{d['layers34_39']:.3f} / {d['layers0_39']:.3f}"  # noqa: E731
    L.append("| 절반에서 고른 상위 8개가 다른 절반에서 차지하는 몫 | " + " | ".join(two(res["D3_cross_half_top8"][g]) for g in G) + " |")
    for s in SEL:
        L.append(f"| {s} 목록이 지운 전문가의 몫 (reap_sum) | " + " | ".join(two(res["D5_dropped_share"][s][g]) for g in G) + " |")
    L += ["", "상위 8개 가운데 겹치는 수(무작위면 0.25개): " +
          ", ".join(f"{k.replace('_', '·')} {two(v)}" for k, v in sh.items()) + "."]
    OUT.with_suffix(".md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

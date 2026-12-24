#!/usr/bin/env python3
"""언어 가설 3단계 [사후] 분석: 결과를 본 뒤에 정한 계산만 모은다 (2026-12-24). 판정에 쓰지 않는다.

  1. 40개 층 평균의 상관(-0.72)이 토큰화·글자를 고려해도 남는가, 어느 층에서 나오는가
  2. 영어와 중국어를 빼면 마지막 여섯 층의 관계가 달라지는가
  3. 영어·중국어와 나머지 언어의 차이가 얼마나 뚜렷한가
  4. 토큰화를 고려하는 방법(순위 / 실제 값)에 따라 1의 결과가 달라지는가 (q4-verify 의 지적)
  5. 한국어 통계를 넣기 전(Lk)과 넣은 뒤(A5)에 언어마다 지운 몫이 어떻게 바뀌는가, 마지막 여섯 층과 40개 층에서
  .venv/bin/python -I scripts/87f_lang_step3_posthoc.py
출력: results/lang/step3_posthoc.{json,md}
"""
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("a", ROOT / "scripts/87c_lang_step3_analyze.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
OUT = ROOT / "results/lang/step3_posthoc"

man, z = json.loads(a.MAN.read_text()), np.load(a.NPZ)
L, info = man["order"], man["languages"]
types = json.loads(a.TYPES.read_text())["languages"]
C = z["count"].astype(float).sum(1)
x = np.array([info[c]["cc_share_pct"] for c in L])
tok = np.array([info[c]["tokens_vs_english"] for c in L])
nt = np.array([types[c]["exp_entropy"] for c in L])
nl = np.array([0.0 if info[c]["group"] == "Latn" else 1.0 for c in L])
lat, main2 = nl == 0, np.array([c in ("eng_Latn", "zho_Hans") for c in L])
PL = a.top_share(C)                                   # [언어, 층]
S6, S40, S34 = PL[:, 34:].mean(1), PL.mean(1), PL[:, :34].mean(1)
br = {c: b for b, cs in a.BRANCH.items() for c in cs}
names = sorted({br.get(c, c) for c in L})
mem = [np.array([br.get(c, c) == b for c in L]) for b in names]
covs = [tok, nt, nl]


def rho(u, v):
    return float(a.corr(a.ranks(u), a.ranks(v)))


res = {"note": "[사후] 결과를 본 뒤에 정한 계산. 판정에 쓰지 않는다", "metrics": {}}
for i, (name, S) in enumerate((("마지막 여섯 층 (34~39, 정해 둔 지표)", S6), ("40개 층 평균", S40), ("앞의 34개 층 평균 (0~33)", S34))):
    k = ~main2
    res["metrics"][name] = {
        "전체 30개": a.spearman_test(S, x, 100 + i), "토큰 수·종류, 글자를 고려": a.partial_test(S, x, covs, 110 + i),
        "로마자 16개": a.spearman_test(S[lat], x[lat], 120 + i), "로마자가 아닌 14개": a.spearman_test(S[~lat], x[~lat], 130 + i),
        "영어·중국어를 뺀 28개": a.spearman_test(S[k], x[k], 140 + i), "영어·중국어를 빼고 토큰화·글자를 고려": a.partial_test(S[k], x[k], [c[k] for c in covs], 150 + i),
        "어족 가지 18개": a.spearman_test(np.array([S[m].mean() for m in mem]), np.array([np.log10(x)[m].mean() for m in mem]), 160 + i),
        "토큰 종류 수와의 상관": {"rho": rho(S, nt), "n": 30}, "토큰 수와의 상관": {"rho": rho(S, tok), "n": 30}}
Z = np.column_stack([np.ones(30)] + [a.ranks(c) for c in covs])
res["per_layer"] = [{"layer": il, "rho_share": rho(PL[:, il], x), "rho_share_partial": float(a.corr(a.residual(a.ranks(PL[:, il]), Z), a.residual(a.ranks(x), Z))),
                     "rho_token_types": rho(PL[:, il], nt), "S_english": float(PL[L.index("eng_Latn"), il]), "S_chinese": float(PL[L.index("zho_Hans"), il]),
                     "S_korean": float(PL[L.index("kor_Hang"), il]), "S_median_other28": float(np.median(PL[~main2, il]))} for il in range(40)]
# 실제 값으로 본 편상관: log10(웹 비율), log(토큰 수), log(토큰 종류 수), 글자
lx, lt, ln = np.log10(x), np.log(tok), np.log(nt)


def value_partial(S, cov, keep, stream):
    y, u = S[keep], lx[keep]
    Zv = np.column_stack([np.ones(keep.sum())] + [c[keep] for c in cov])
    ey, ex, H = a.residual(y, Zv), a.residual(u, Zv), Zv @ np.linalg.pinv(Zv)
    r, g, k = float(a.corr(ey, ex)), np.random.default_rng([a.SEED, stream]), 0
    for _ in range(10):
        e = g.permuted(np.tile(ey, (10_000, 1)), axis=1)
        k += int((np.abs(a.corr(e - e @ H.T, ex)) >= abs(r) - 1e-12).sum())
    return {"r": r, "p": (1 + k) / 100_001, "n": int(keep.sum())}


allk = np.ones(30, bool)
no3 = np.array([c not in ("eng_Latn", "zho_Hans", "sag_Latn") for c in L])
res["mean40_by_method"] = {lab: {"순위": {"r": rho(S40, x), "p": a.spearman_test(S40, x, 170)["p"], "n": 30} if not cv else (lambda t: {"r": t["rho"], "p": t["p"], "n": 30})(a.partial_test(S40, x, rk, 171)),
                                 "실제 값": value_partial(S40, cv, allk, 172), "실제 값, 영어·중국어·상고어를 뺀 27개": value_partial(S40, cv, no3, 173)}
                           for lab, cv, rk in (("고려하지 않음", [], []), ("토큰 수", [lt], [tok]), ("토큰 수·종류, 글자", [lt, ln, nl], covs))}
loo = [rho(np.delete(S40, i), np.delete(x, i)) for i in range(30)]
res["mean40_leave_one_out"] = [min(loo), max(loo)]
res["mean40_negative_layers"] = int(sum(q["rho_share"] < 0 for q in res["per_layer"]))
R = z["reap"].astype(float).sum(1)
drop = {}
for n, path in a.SEL.items():
    keep = json.loads(path.read_text())["keep"]
    m = np.ones((40, 256), bool)
    for il in range(40):
        m[il, keep[str(il)]] = False
    drop[n] = (R * m).sum(2) / R.sum(2)
res["Lk_to_A5"] = {lab: {"n_increased": int((drop["A5"][:, sl].mean(1) > drop["Lk"][:, sl].mean(1)).sum()),
                         "increased": [c for i, c in enumerate(L) if drop["A5"][i, sl].mean() > drop["Lk"][i, sl].mean()],
                         "languages": {c: [float(drop["Lk"][i, sl].mean()), float(drop["A5"][i, sl].mean())] for i, c in enumerate(L)}}
                   for lab, sl in (("34~39번 층", slice(34, 40)), ("40개 층", slice(0, 40)))}
rest = np.sort(S6[~main2])
res["gap_last6"] = {"english": float(S6[L.index("eng_Latn")]), "chinese": float(S6[L.index("zho_Hans")]), "other28_min": float(rest[0]), "other28_median": float(np.median(rest)), "other28_max": float(rest[-1])}
OUT.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")

f = lambda t: f"{t['rho']:+.2f}" + (f" [{t['ci95'][0]:+.2f}, {t['ci95'][1]:+.2f}], p {t['p']:.4f}" if "p" in t else "")  # noqa: E731
M = ["# 언어 가설 3단계 [사후] 분석", "", "`scripts/87f_lang_step3_posthoc.py`가 만든 파일이다. **결과를 본 뒤에 정한 계산이라 판정에 쓰지 않는다.** p는 참고용이다.", "",
     "## 몰림과 웹 비율의 상관 (Spearman)", "", "| 무엇의 상관 | " + " | ".join(res["metrics"]) + " |", "|---" * (1 + len(res["metrics"])) + "|"]
for row in next(iter(res["metrics"].values())):
    M.append(f"| {row} | " + " | ".join(f(m[row]) for m in res["metrics"].values()) + " |")
M += ["", "## 층 묶음별 상관 (층마다 계산해 평균)", "", "| 층 | 웹 비율 | 웹 비율 (토큰화·글자 고려) | 토큰 종류 수 | S: 영어 | 중국어 | 한국어 | 나머지 28개 (층마다 구한 중앙값의 평균) |", "|---|---|---|---|---|---|---|---|"]
for lo, hi in ((0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 34), (34, 40)):
    p = res["per_layer"][lo:hi]
    av = lambda k: np.mean([q[k] for q in p])  # noqa: E731,B023
    M.append(f"| {lo}~{hi - 1} | {av('rho_share'):+.2f} | {av('rho_share_partial'):+.2f} | {av('rho_token_types'):+.2f} | {av('S_english'):.3f} | {av('S_chinese'):.3f} | {av('S_korean'):.3f} | {av('S_median_other28'):.3f} |")
gp = res["gap_last6"]
M += ["", f"마지막 여섯 층: 영어 {gp['english']:.3f}, 중국어 {gp['chinese']:.3f}, 나머지 28개는 {gp['other28_min']:.3f}~{gp['other28_max']:.3f} (언어별 평균값의 중앙값 {gp['other28_median']:.3f})."]
M += ["", "## 40개 층 평균의 상관은 토큰화를 고려하는 방법에 따라 다르다", "", "| 고려한 것 | " + " | ".join(next(iter(res["mean40_by_method"].values()))) + " |", "|---|---|---|---|"]
M += [f"| {lab} | " + " | ".join(f"{v['r']:+.2f} (p {v['p']:.4f})" for v in d.values()) + " |" for lab, d in res["mean40_by_method"].items()]
M += ["", f"언어를 하나씩 빼면 {res['mean40_leave_one_out'][0]:+.2f}~{res['mean40_leave_one_out'][1]:+.2f}. 40개 층 가운데 {res['mean40_negative_layers']}개 층에서 음수다.", "",
      "## 한국어 통계를 넣으면 다른 언어가 잃는 몫이 어떻게 바뀌는가 (Lk → A5)", "", "층마다 64개를 아무렇게나 지우면 평균 0.25다.", "",
      "| 언어 | 34~39번 층 Lk → A5 | 40개 층 Lk → A5 |", "|---|---|---|"]
t6, t40 = res["Lk_to_A5"]["34~39번 층"], res["Lk_to_A5"]["40개 층"]
M += [f"| {L[i]} | {t6['languages'][L[i]][0]:.3f} → {t6['languages'][L[i]][1]:.3f} | {t40['languages'][L[i]][0]:.3f} → {t40['languages'][L[i]][1]:.3f} |" for i in np.argsort(-x)]
M += ["", f"늘어난 언어: 34~39번 층 {t6['n_increased']}개, 40개 층 {t40['n_increased']}개 ({', '.join(t40['increased'])})."]
OUT.with_suffix(".md").write_text("\n".join(M) + "\n")
print("\n".join(M))

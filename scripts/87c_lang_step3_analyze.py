#!/usr/bin/env python3
"""언어 가설 3단계(사용량) 분석 (LANG_PROTOCOL.md 9장) (2026-12-24, 측정 전에 작성. 결과를 열기 전에 고친 것은 9.6).

  .venv/bin/python -I scripts/87c_lang_step3_analyze.py --pack calib/data/lang_step3/raw_{0,1,2}.json   # 원본 출력을 줄여 저장
  .venv/bin/python -I scripts/87c_lang_step3_analyze.py                                               # 분석

S = 층마다 선택 횟수 상위 8개 전문가의 몫을 34~39번 층에서 평균한 값 (1단계와 같은 지표).
x = 2025년 Common Crawl 에서 그 언어 페이지의 비율(대신값). 검정은 순서대로 하고, 기각되지 않으면 그 뒤는 검정하지 않은 것으로 적는다.
  T1 언어 30개에서 S 와 x 의 Spearman 상관
  T2 토큰 수 비율(영어 대비), 토큰 종류 수(calib/lang_step3/token_types.json), 글자(로마자 여부)를 함께 고려한 편상관 (순위)
  T3 로마자 언어 16개만의 Spearman 상관
출력: results/lang/step3_counts.npz, results/lang/step3.json, results/lang/step3.md
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "calib/lang_step3/samples.json"
TYPES = ROOT / "calib/lang_step3/token_types.json"
FW2 = ROOT / "calib/lang_step3/fineweb2_sizes.csv"
REF = ROOT / "results/expert_usage/wikitext2_train_UD-Q4_K_XL.json"
NPZ = ROOT / "results/lang/step3_counts.npz"
OUT = ROOT / "results/lang/step3"
SEL = {"A5": ROOT / "results/expert_usage/selections/reap_pool5c_K192.json",
       "Lk": ROOT / "results/expert_usage/selections/paper_Lk_K192.json"}
NL, NE, TOP = 40, 256, 8
LAST = list(range(34, 40))
NPERM, NBOOT, SEED, ALPHA = 100_000, 10_000, 20261224, 0.05
NAMED = ("eng_Latn", "zho_Hans", "jpn_Jpan", "kor_Hang", "lit_Latn")
# 가까운 언어를 하나로 묶을 때의 어족 가지 (18개. 여기 없는 13개 언어는 혼자다)
BRANCH = {"게르만": ("eng_Latn", "nob_Latn", "nno_Latn", "isl_Latn", "afr_Latn"),
          "슬라브": ("rus_Cyrl", "ukr_Cyrl", "srp_Cyrl", "pol_Latn", "ces_Latn", "slk_Latn"),
          "드라비다": ("mal_Mlym", "kan_Knda"), "타이카다이": ("tha_Thai", "lao_Laoo"), "오스트로네시아": ("zsm_Latn", "war_Latn")}


def pack(raws):
    if NPZ.exists():
        sys.exit(f"이미 있음: {NPZ.relative_to(ROOT)} (덮어쓰지 않음)")
    man, ref = json.loads(MAN.read_text()), json.loads(REF.read_text())
    order, F = man["order"], man["folds"]
    cnt = np.full((len(order), F, NL, NE), -1, dtype=np.int32)
    reap = np.zeros((len(order), F, NL, NE), dtype=np.float32)
    for raw in raws:
        d = json.loads(Path(raw).read_text())
        for k in ("arch", "model", "n_layer", "n_expert", "n_expert_used", "chunk", "n_ctx", "n_batch", "n_ubatch", "add_bos"):
            if d[k] != ref[k]:
                sys.exit(f"{raw}: {k} 가 기존 통계와 다름 ({d[k]} / {ref[k]})")
        c = d["checks"]
        if c["bad_ids"] or c["mismatched_token_counts"] or c["max_abs_weight_sum_minus_1"] > 1e-5 or len(set(c["seen"].values())) != 1:
            sys.exit(f"{raw}: 도구 검사 실패 {c}")
        for g in d["groups"]:
            lang, k = g["label"].rsplit("_", 1)
            i, k = order.index(lang), int(k)
            want = man["languages"][lang]["folds"][k]
            if cnt[i, k, 0, 0] != -1:
                sys.exit(f"{g['label']}: 두 번 나옴")
            if g["n_tokens"] != want["n_tokens"] or g["n_sequences"] != want["n_docs"]:
                sys.exit(f"{g['label']}: 글 수나 토큰 수가 표본 정의와 다름")
            if not g["path"].endswith(f"/{g['label']}.jsonl") or g["sequence_ids"] != [f"a{j:03d}" for j in range(k, man["source"]["n_articles"], F)]:
                sys.exit(f"{g['label']}: 입력 파일이나 글 번호가 표본 정의와 다름")
            if [x["layer"] for x in g["layers"]] != list(range(NL)):
                sys.exit(f"{g['label']}: 층 번호가 다름")
            for x in g["layers"]:
                cnt[i, k, x["layer"]] = np.array(x["half0"]["count"]) + np.array(x["half1"]["count"])
                reap[i, k, x["layer"]] = np.array(x["half0"]["reap_sum"]) + np.array(x["half1"]["reap_sum"])
            if not (cnt[i, k].sum(1) == TOP * g["n_tokens"]).all() or not (reap[i, k].sum(1) > 0).all():
                sys.exit(f"{g['label']}: 선택 횟수 합이 토큰 수 × 8 이 아니거나 reap_sum 이 비었음")
    if (cnt < 0).any():
        sys.exit("재지 않은 언어나 묶음이 있음")
    NPZ.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(NPZ, order=np.array(order), count=cnt, reap=reap)
    print(f"저장: {NPZ.relative_to(ROOT)} {cnt.shape}")


def top_share(v):
    return np.partition(v, NE - TOP, axis=-1)[..., NE - TOP:].sum(-1) / v.sum(-1)


def eff_n(v):
    p = v / v.sum(-1, keepdims=True)
    return np.exp(-(p * np.log(np.where(p > 0, p, 1.0))).sum(-1))


def ranks(a):
    """마지막 축의 평균 순위 (같은 값은 순위의 평균)."""
    a = np.asarray(a, float)
    return ((a[..., None, :] < a[..., :, None]).sum(-1) + (a[..., None, :] <= a[..., :, None]).sum(-1) + 1) / 2


def corr(a, b):
    a, b = a - a.mean(-1, keepdims=True), b - b.mean(-1, keepdims=True)
    d = np.sqrt((a * a).sum(-1) * (b * b).sum(-1))
    return np.where(d > 0, (a * b).sum(-1) / np.where(d > 0, d, 1), np.nan)


def residual(v, Z):
    return v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0]


def partial(y, x, covs):
    """y, x, 공변량을 순위로 바꾸고 공변량을 뺀 나머지끼리의 상관."""
    Z = np.column_stack([np.ones(len(y))] + [ranks(c) for c in covs])
    return float(corr(residual(ranks(y), Z), residual(ranks(x), Z)))


def spearman_test(y, x, stream):
    ry, rx = ranks(y), ranks(x)
    rho = float(corr(ry, rx))
    g = np.random.default_rng([SEED, stream])
    perm = np.concatenate([corr(g.permuted(np.tile(ry, (10_000, 1)), axis=1), rx) for _ in range(NPERM // 10_000)])
    n, b = len(y), []
    for _ in range(NBOOT // 1000):
        i = g.integers(0, n, size=(1000, n))
        b.append(corr(ranks(np.asarray(y)[i]), ranks(np.asarray(x)[i])))
    return {"n": n, "rho": rho, "p": float((1 + (np.abs(perm) >= abs(rho) - 1e-12).sum()) / (NPERM + 1)),
            "ci95": [float(v) for v in np.nanpercentile(np.concatenate(b), [2.5, 97.5])]}


def partial_test(y, x, covs, stream):
    """Freedman-Lane: 공변량으로 설명되고 남은 y 를 섞어 다시 편상관을 구한다."""
    Z = np.column_stack([np.ones(len(y))] + [ranks(c) for c in covs])
    ry, ex = ranks(y), residual(ranks(x), Z)
    ey, H = residual(ry, Z), Z @ np.linalg.pinv(Z)
    rho = float(corr(ey, ex))
    g = np.random.default_rng([SEED, stream])
    perm = []
    for _ in range(NPERM // 10_000):
        e = g.permuted(np.tile(ey, (10_000, 1)), axis=1)
        perm.append(corr(e - e @ H.T, ex))
    n, b = len(y), []
    for _ in range(NBOOT):
        i = g.integers(0, n, size=n)
        b.append(partial(np.asarray(y)[i], np.asarray(x)[i], [np.asarray(c)[i] for c in covs]))
    return {"n": n, "rho": rho, "p": float((1 + (np.abs(np.concatenate(perm)) >= abs(rho) - 1e-12).sum()) / (NPERM + 1)),
            "ci95": [float(v) for v in np.nanpercentile(b, [2.5, 97.5])]}


def conclusion(t):
    if t["T1"]["p"] >= ALPHA:
        return "웹 비율과 전문가 몰림의 관계를 보지 못했다"
    if t["T1"]["rho"] > 0:
        return "예상과 반대다: 웹 자료가 많은 언어일수록 전문가가 더 몰렸다"
    ok2 = t["T2"]["p"] < ALPHA and t["T2"]["rho"] < 0
    ok3 = ok2 and t["T3"]["p"] < ALPHA and t["T3"]["rho"] < 0
    s = "웹 자료가 적은 언어일수록 전문가가 더 몰렸다"
    if ok3:
        s += ". 토큰 수와 종류, 글자를 함께 고려해도, 로마자 언어끼리만 보아도 그렇다"
    elif ok2:
        s += ". 토큰 수와 종류, 글자를 함께 고려해도 남았지만, 로마자 언어끼리만 보면 확인하지 못했다"
    elif t["T2"]["p"] < ALPHA:
        s += ". 다만 토큰 수와 종류, 글자를 함께 고려하면 방향이 반대였다"
    else:
        s += ". 다만 토큰화나 글자의 영향과 나누지 못했다"
    if t["branch"]["p"] >= ALPHA:
        s += ". 가까운 언어를 하나로 묶으면 유의하지 않았다"
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", nargs="+")
    a = ap.parse_args()
    if a.pack:
        return pack(a.pack)
    man, z = json.loads(MAN.read_text()), np.load(NPZ)
    L = man["order"]
    if z["order"].tolist() != L or len(L) != 30:
        sys.exit("측정한 언어와 표본 정의가 다름")
    cnt, reap = z["count"].astype(float), z["reap"].astype(float)
    C, R, F = cnt.sum(1), reap.sum(1), cnt.shape[1]
    info = [man["languages"][c] for c in L]
    x = np.array([v["cc_share_pct"] for v in info])
    tok = np.array([v["tokens_vs_english"] for v in info])
    nonlatin = np.array([0.0 if v["group"] == "Latn" else 1.0 for v in info])
    latin = nonlatin == 0

    per_layer = top_share(C)                       # [언어, 층]
    S = per_layer[:, LAST].mean(1)
    jk = np.stack([top_share(C - cnt[:, k])[:, LAST].mean(1) for k in range(F)], 1)
    se = np.sqrt((F - 1) / F * ((jk - jk.mean(1, keepdims=True)) ** 2).sum(1))

    types = json.loads(TYPES.read_text(encoding="utf-8"))["languages"]
    ntype = np.array([types[c]["exp_entropy"] for c in L])
    lx = np.log10(x)
    br = {c: b for b, cs in BRANCH.items() for c in cs}
    names = sorted({br.get(c, c) for c in L})
    member = np.array([[br.get(c, c) == b for c in L] for b in names])
    if len(names) != 18:
        sys.exit("어족 가지 수가 18이 아님")
    tests = {"T1": spearman_test(S, x, 11), "T2": partial_test(S, x, [tok, ntype, nonlatin], 12), "T3": spearman_test(S[latin], x[latin], 13),
             "branch": spearman_test(np.array([S[m].mean() for m in member]), np.array([lx[m].mean() for m in member]), 15),
             "T2_first_version": partial_test(S, x, [tok, nonlatin], 16)}
    res = {"protocol": "LANG_PROTOCOL.md 9장", "settings": {"n_permutations": NPERM, "n_bootstrap": NBOOT, "seed": SEED, "alpha": ALPHA},
           "tests": tests, "conclusion": conclusion(tests)}

    # 민감도 (T1 의 rho 만 다시 계산)
    other = {"40개 층 평균 (선택 횟수)": per_layer.mean(1), "34~39번 층, reap_sum 기준": top_share(R)[:, LAST].mean(1),
             "34~39번 층, 고르게 쓰인 전문가 수 (부호 반대가 예상)": eff_n(C)[:, LAST].mean(1)}
    sp = lambda u, v: float(corr(ranks(u), ranks(v)))  # noqa: E731
    with open(FW2, encoding="utf-8") as f:   # samples.json 에는 에스토니아어의 크기가 빠져 있다 (FineWeb-2 의 코드는 ekk_Latn)
        ekk = next(float(r["utf8_gb"]) for r in csv.DictReader(f) if r["subset"] == "ekk_Latn")
    fw = np.array([ekk if c == "est_Latn" else v["fineweb2_utf8_gb"] or np.nan for c, v in zip(L, info)], float)
    h = ~np.isnan(fw)
    rnd = np.array([c not in NAMED for c in L])
    loo = [sp(np.delete(S, i), np.delete(x, i)) for i in range(30)]
    res["sensitivity"] = {**{k: sp(v, x) for k, v in other.items()},
                          f"FineWeb-2 크기를 대신값으로 ({int(h.sum())}개 언어)": sp(S[h], fw[h]),
                          "꼭 넣기로 한 다섯 언어를 뺀 25개만": sp(S[rnd], x[rnd]),
                          "로마자가 아닌 언어 14개만": sp(S[~latin], x[~latin]),
                          "언어를 하나씩 뺄 때 최소": min(loo), "언어를 하나씩 뺄 때 최대": max(loo)}
    res["covariates"] = {"S_vs_tokens": sp(S, tok), "share_vs_tokens": sp(x, tok), "S_vs_token_types": sp(S, ntype), "share_vs_token_types": sp(x, ntype),
                         "share_vs_tokens_latin": sp(x[latin], tok[latin]), "share_vs_token_types_latin": sp(x[latin], ntype[latin]), "S_vs_nonlatin": sp(S, nonlatin),
                         "S_mean_latin": float(S[latin].mean()), "S_mean_nonlatin": float(S[~latin].mean())}

    # 한국어의 위치: 한국어를 뺀 29개로 log10(웹 비율)에 직선을 맞추고 한국어 값의 95% 예측 구간과 비교
    ko, rest = L.index("kor_Hang"), np.array([c != "kor_Hang" for c in L])
    A = np.column_stack([np.ones(29), lx[rest]])
    v0 = np.array([1.0, lx[ko]])

    def korean(v):
        beta, *_ = np.linalg.lstsq(A, v[rest], rcond=None)
        e, pred = v[rest] - A @ beta, float(v0 @ beta)
        half = float(2.0518 * np.sqrt((e @ e) / 27 * (1 + v0 @ np.linalg.inv(A.T @ A) @ v0)))  # t(0.975, 27) = 2.0518
        return {"S": float(v[ko]), "rank_from_most_concentrated": int((v > v[ko]).sum() + 1), "rank_from_largest_share": int((x > x[ko]).sum() + 1),
                "predicted_from_share": pred, "prediction_interval95": [pred - half, pred + half]}
    res["korean"], res["korean_mean40"] = korean(S), korean(per_layer.mean(1))   # 34~39번 층은 한국어 결과를 보고 고른 범위라 40개 층도 함께 낸다

    # 상위 8개가 겹치는 수 (34~39번 층 평균)와, 기존 목록이 지운 전문가의 몫 (reap_sum)
    top = [[set(np.argsort(-C[i, il], kind="stable")[:TOP].tolist()) for il in LAST] for i in range(30)]
    ov = np.array([[np.mean([len(p & q) for p, q in zip(top[i], top[j])]) for j in range(30)] for i in range(30)])
    drop = {}
    for name, p in SEL.items():
        d = json.loads(p.read_text())["keep"]
        m = np.ones((NL, NE), bool)
        for il in range(NL):
            if len(set(d[str(il)])) != 192:
                sys.exit(f"{name}: 목록 형식이 다름")
            m[il, d[str(il)]] = False
        drop[name] = (R * m).sum(2) / R.sum(2)
    # 단계별 평균과, 기존 목록이 지운 몫과 웹 비율의 관계 (기술 통계. 결과를 열기 전에 추가)
    res["tier_mean_S"] = {t: {g: float(np.mean([S[i] for i in range(30) if (info[i]["tier"], info[i]["group"]) == (t, g)])) for g in ("Latn", "other")} for t in "HMLX"}
    # Lk 의 보정 글에는 영어와 코드뿐이고, A5 의 보정 글에는 한국어도 있다. 보정 글에 있던 언어는 뺀다.
    skip = {"Lk": ("eng_Latn",), "A5": ("eng_Latn", "kor_Hang")}
    res["dropped_vs_share"] = {}
    for name in SEL:
        m = np.array([c not in skip[name] for c in L])
        for lab, v in (("layers34_39", drop[name][:, LAST].mean(1)), ("mean40", drop[name].mean(1))):
            t = spearman_test(v[m], x[m], 14)
            res["dropped_vs_share"][f"{name}_{lab}"] = {"n": t["n"], "rho": t["rho"], "ci95": t["ci95"], "mean": float(v[m].mean()), "min": float(v[m].min()), "max": float(v[m].max())}
    res["languages"] = {}
    for i, c in enumerate(L):
        o = [(ov[i, j], L[j]) for j in range(30) if j != i]
        res["languages"][c] = {
            "tier": info[i]["tier"], "script": info[i]["script"], "cc_share_pct": float(x[i]), "tokens_vs_english": float(tok[i]), "token_types": float(ntype[i]),
            "n_tokens": info[i]["n_tokens"], "S": float(S[i]), "S_se_jackknife": float(se[i]), "top8_mean40": float(per_layer[i].mean()),
            "eff_experts": float(other["34~39번 층, 고르게 쓰인 전문가 수 (부호 반대가 예상)"][i]),
            "shared_top8_with_english": float(ov[i, L.index("eng_Latn")]), "shared_top8_with_korean": float(ov[i, ko]),
            "most_shared": max(o)[1], "most_shared_n": float(max(o)[0]),
            **{f"{n}_dropped_layers34_39": float(drop[n][i, LAST].mean()) for n in SEL}, **{f"{n}_dropped_mean40": float(drop[n][i].mean()) for n in SEL}}
    res["per_layer_top8"] = {c: per_layer[i].tolist() for i, c in enumerate(L)}
    OUT.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")

    q = lambda t: f"{t['rho']:+.2f} [{t['ci95'][0]:+.2f}, {t['ci95'][1]:+.2f}], p {t['p']:.5f}, 언어 {t['n']}개"  # noqa: E731
    seq, stop = [], False
    for k, name in (("T1", "전체 상관"), ("T2", "토큰 수·종류와 글자를 고려한 편상관"), ("T3", "로마자 언어만의 상관")):
        ok = tests[k]["p"] < ALPHA and tests[k]["rho"] < 0
        verdict = "기각되지 않음" if tests[k]["p"] >= ALPHA else "기각" if ok else "양수로 기각 (예상과 반대)"
        seq.append(f"| {k} {name} | {q(tests[k])} | {'검정하지 않음 (앞 검정에서 멈춤. 값은 참고)' if stop else verdict} |")
        stop = stop or not ok
    k, k40 = res["korean"], res["korean_mean40"]
    M = ["# 언어 가설 3단계(사용량) 결과", "", "`scripts/87c_lang_step3_analyze.py`가 만든 파일이다. 설계와 판정 규칙은 `LANG_PROTOCOL.md` 9장.", "",
         f"**결론: {res['conclusion']}.**", "", "| 검정 | Spearman 상관 [95% 구간] | 결과 |", "|---|---|---|", *seq, "",
         "판정은 p로 한다. 구간은 언어를 다시 뽑는 부트스트랩이라 p와 어긋날 수 있다.", "",
         f"가까운 언어를 묶은 어족 가지 18개의 상관: {q(tests['branch']).replace('언어 18개', '가지 18개')}. 처음 등록한 T2(토큰 종류 수를 넣지 않음): {q(tests['T2_first_version'])}.", "",
         f"한국어: 몰림은 30개 가운데 {k['rank_from_most_concentrated']}번째로 크고 웹 비율은 {k['rank_from_largest_share']}번째로 크다. S {k['S']:.3f}, "
         f"나머지 29개 언어의 추세로 예측한 값 {k['predicted_from_share']:.3f} (95% 예측 구간 {k['prediction_interval95'][0]:.3f}~{k['prediction_interval95'][1]:.3f}). "
         f"40개 층 평균으로는 {k40['rank_from_most_concentrated']}번째, S {k40['S']:.3f}, 예측 {k40['predicted_from_share']:.3f} ({k40['prediction_interval95'][0]:.3f}~{k40['prediction_interval95'][1]:.3f}).", "",
         "## 언어별 값 (웹 비율이 큰 순서)", "",
         "S = 34~39번 층 상위 8개 전문가의 몫. 지운 몫 = 기존 목록이 지운 전문가가 34~39번 층에서 맡던 reap_sum 몫.", "",
         "| 언어 | 단계 | 웹 비율 % | 토큰 수 (영어=1) | 토큰 종류 수 | S (표준오차) | 영어와 겹침 | 한국어와 겹침 | 가장 겹치는 언어 | A5가 지운 몫 | Lk가 지운 몫 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i in np.argsort(-x):
        r = res["languages"][L[i]]
        M.append(f"| {L[i]} | {r['tier']} | {r['cc_share_pct']:.4f} | {r['tokens_vs_english']:.2f} | {r['token_types']:.0f} | {r['S']:.3f} ({r['S_se_jackknife']:.3f}) | {r['shared_top8_with_english']:.1f} | "
                 f"{r['shared_top8_with_korean']:.1f} | {r['most_shared']} {r['most_shared_n']:.1f} | {r['A5_dropped_layers34_39']:.3f} | {r['Lk_dropped_layers34_39']:.3f} |")
    M += ["", "## 단계별 S의 평균 (기술 통계)", "", "| 단계 (웹 비율) | 로마자 | 그 밖 |", "|---|---|---|"]
    M += [f"| {t} ({lab}) | {res['tier_mean_S'][t]['Latn']:.3f} | {res['tier_mean_S'][t]['other']:.3f} |" for t, lab in (("H", ">1%"), ("M", "0.1~1%"), ("L", "0.01~0.1%"), ("X", "0.01% 아래"))]
    M += ["", "## 기존 목록이 지운 몫과 웹 비율 (기술 통계, 검정하지 않음)", "",
          "보정 글에 있던 언어는 뺐다(Lk: 영어. A5: 영어, 한국어).", "", "| 목록, 층 | 언어 수 | 지운 몫의 평균 (최소~최대) | 웹 비율과의 상관 [95% 구간] |", "|---|---|---|---|"]
    M += [f"| {k.replace('_layers34_39', ', 34~39번 층').replace('_mean40', ', 40개 층 평균')} | {v['n']} | {v['mean']:.3f} ({v['min']:.3f}~{v['max']:.3f}) | {v['rho']:+.2f} [{v['ci95'][0]:+.2f}, {v['ci95'][1]:+.2f}] |" for k, v in res["dropped_vs_share"].items()]
    M += ["", "## 민감도와 참고 값 (Spearman 상관, 검정하지 않음)", "", "| 바꾼 것 | 상관 |", "|---|---|"] + [f"| {n} | {v:+.2f} |" for n, v in res["sensitivity"].items()]
    cv = res["covariates"]
    M += [f"| S와 토큰 수 비율 | {cv['S_vs_tokens']:+.2f} |", f"| S와 토큰 종류 수 | {cv['S_vs_token_types']:+.2f} |",
          f"| 웹 비율과 토큰 수 비율 (로마자 언어만) | {cv['share_vs_tokens']:+.2f} ({cv['share_vs_tokens_latin']:+.2f}) |",
          f"| 웹 비율과 토큰 종류 수 (로마자 언어만) | {cv['share_vs_token_types']:+.2f} ({cv['share_vs_token_types_latin']:+.2f}) |", "",
          f"S의 평균: 로마자 언어 {cv['S_mean_latin']:.3f}, 그 밖 {cv['S_mean_nonlatin']:.3f}."]
    OUT.with_suffix(".md").write_text("\n".join(M) + "\n")
    print("\n".join(M))


if __name__ == "__main__":
    main()

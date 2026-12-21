#!/usr/bin/env python3
"""논문용 보정 분야 통제 실험의 구성 간 대조 (PAPER_PROTOCOL.md 5장). 아무것도 고치지 않고 results/paper/ 에만 쓴다.

  .venv/bin/python scripts/82_paper_contrasts.py [--out results/paper/contrasts.json]

사전 등록한 내용만 계산한다. 측정이 끝나지 않은 구성은 "미측정"으로 두고 넘어간다(주 대조는 넷이 모두 있어야 Holm 판정을 낸다).
  주 가설 P1~P4 : <빼기 구성> 대 A5(run1), 대응 벤치마크, 정확 McNemar(양측) + Holm, 전체 유의수준 0.05.
                  McNemar 정확 검정과 Holm 절차는 scripts/56_compare_runs.py(EVAL_CRITERIA.md 3장)와 같은 식이다.
                  효과 크기: 정확도 차이와 문항 단위 쌍체 부트스트랩 95% 구간(백분위수, 10,000회, 시드 20261206).
                  민감도: 비교 상대를 A5(run2)로 바꾼 같은 계산.
  S1 : 모든 구성 × 벤치마크의 A5(run1) 대비 차이, 95% 구간, 정확 p(보정 전)와 Holm 보정 p(부 대조 전체).
  S2 : 버린 reap_sum 점유율(대응 분야, 층 평균) 대 가지치기 없는 UD-Q2_K_XL(2회 문항별 평균) 대비 정확도 차이의 Spearman.
       벤치마크별(구성 15개)과 전체. 구간은 구성 단위 부트스트랩(백분위수, 10,000회).
  S3나: R1~R3 의 벤치마크별 점수와 범위. (S3가의 Jaccard 는 scripts/29n_select_paper.py 가 results/paper/jaccard.json 에 계산한다.)
  S4 : A5 두 실행의 문항 뒤집힘 수와 정확 p.
  S6 : 특이성. 주 대조의 빼기 구성마다 (대응 벤치마크의 하락) − (나머지 세 벤치마크 하락의 평균), 하락 = A5(run1) − 구성.
       구간은 벤치마크 안에서 문항을 다시 뽑는 쌍체·층화 부트스트랩(백분위수, 10,000회).
  S2b: 대응 분야를 선택에 쓰지 않은 구성만(벤치마크마다 5~6개)의 Spearman 과, 벤치마크별 평균을 뺀 뒤의 기울기
       (버린 점유율 1%p당 정확도 변화, %p). 기울기 구간은 x 를 고정하고 문항을 다시 뽑는 쌍체·층화 부트스트랩.
  D  : 용량-반응(A5, Dk15, Dk25, Dk35, Lk). x = 한국어 글의 버린 reap_sum 점유율(results/paper/dose_dropped_share.json),
       y = 벤치마크 정확도. 최소제곱 기울기(1%p당 %p)와 문항 단위 쌍체 부트스트랩 95% 구간. KMMLU 기울기가 가설 D
       (구간이 0을 포함하지 않으면 기각, 양측 0.05, 주 대조와 별도 묶음). 나머지 벤치마크와 (KMMLU − 나머지 평균)은 기술 통계.
  S5 : 8,000자를 넘는 응답 수, 출력 상한 도달 수(run.json), 빈 응답·추출 실패 수, KMMLU 응답의 한글 비율 중앙값.
"""
import argparse
import json
import sys
import zlib
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
ALPHA = 0.05
B = 10000
SEED = 20261206
BENCH = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")
A5 = ("paper_K192_A5_run1", "paper_K192_A5_run2")
Q2 = ("quant_UD-Q2_K_XL", "quant_UD-Q2_K_XL_run2")
CONFIGS = ["Le", "Lk", "Lc", "Lq", "Lcq", "Lm", "Se", "Sk", "Sc", "Sq", "Sm", "R1", "R2", "R3"]
PRIMARY = [("P1", "Lk", "kmmlu"), ("P2", "Lcq", "humaneval"), ("P3", "Lm", "gsm8k"), ("P4", "Le", "mmlu_pro")]
# 벤치마크의 대응 분야 (PAPER_PROTOCOL.md 2장, S2에서 HumanEval 은 q)
MATCH = {"mmlu_pro": "e", "kmmlu": "k", "humaneval": "q", "gsm8k": "m"}
CURVE = ["paper_K128_A5", "paper_K160_A5", "paper_K224_A5"]
DOSE = ["Dk15", "Dk25", "Dk35"]                 # 용량-반응 구성 (PAPER_PROTOCOL.md 3장, 2026-12-21 추가)
DOSE_ORDER = ["A5", "Dk15", "Dk25", "Dk35", "Lk"]
# 구성이 선택에 쓴 분야 (S2b 에서 "대응 분야를 쓰지 않은 구성"을 가르는 데 쓴다. R1~R3 와 A5 는 5분야 전부)
USED = {"A5": "ekcqm", "Le": "kcqm", "Lk": "ecqm", "Lc": "ekqm", "Lq": "ekcm", "Lcq": "ekm", "Lm": "ekcq",
        "Se": "e", "Sk": "k", "Sc": "c", "Sq": "q", "Sm": "m", "R1": "ekcqm", "R2": "ekcqm", "R3": "ekcqm"}


def rid(name):
    return f"paper_K192_{name}"


def exact_p(b, c):
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(run_id):
    """벤치마크별 (문항 ID 목록, 정오 배열). 실패 문항은 오답(0)으로 채점돼 있다. 없으면 None."""
    p = RAW / run_id / "scores.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())["benchmarks"]
    out = {}
    for b in BENCH:
        ids = sorted(d[b]["items"], key=int)
        out[b] = (ids, np.array([d[b]["items"][i]["correct"] for i in ids], dtype=float))
    return out


def holm(pvals):
    """{이름: p} → {이름: (보정 p, 기각 여부)}. 작은 p부터 (m-순위)배, 단조 증가로 맞춤."""
    order = sorted(pvals, key=pvals.get)
    m, out, prev, stopped = len(order), {}, 0.0, False
    for rank, k in enumerate(order):
        adj = max(prev, min(1.0, (m - rank) * pvals[k]))
        prev = adj
        rej = (not stopped) and pvals[k] < ALPHA / (m - rank)
        if not rej:
            stopped = True
        out[k] = (adj, rej)
    return out


def contrast(x, y, key):
    """y - x (같은 문항). 차이, 쌍체 부트스트랩 95% 구간, 한쪽만 정답 수, 정확 p.
    난수는 대조 이름(key)에서 정한 시드로 따로 만든다. 같은 대조는 언제 어디서 계산해도 구간이 같다."""
    rng = np.random.default_rng([SEED, zlib.crc32(key.encode())])
    (ix, vx), (iy, vy) = x, y
    if ix != iy:
        sys.exit("문항이 다름")
    d = vy - vx
    idx = rng.integers(0, len(d), size=(B, len(d)))
    boot = d[idx].mean(axis=1)
    only_x, only_y = int(((vx == 1) & (vy == 0)).sum()), int(((vx == 0) & (vy == 1)).sum())
    return {"n": len(d), "score_ref": float(vx.mean()), "score_cfg": float(vy.mean()), "diff": float(d.mean()),
            "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
            "only_ref_correct": only_x, "only_cfg_correct": only_y, "p_exact": exact_p(only_x, only_y)}


def spearman(x, y):
    def rank(v):
        v = np.asarray(v, dtype=float)
        o = np.argsort(v, kind="mergesort")
        r = np.empty(len(v))
        r[o] = np.arange(1, len(v) + 1)
        for u in np.unique(v):
            m = v == u
            r[m] = r[m].mean()
        return r
    rx, ry = rank(x), rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def slope(x, y):
    """y = a + b x 의 최소제곱 기울기 b."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    xc = x - x.mean()
    return float((xc * (y - y.mean())).sum() / (xc ** 2).sum())


def boot_idx(key, n):
    """대조 이름에서 정한 시드로 문항 번호를 다시 뽑는다 (B × n)."""
    return np.random.default_rng([SEED, zlib.crc32(key.encode())]).integers(0, n, size=(B, n))


def ci(v):
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def hangul_ratio(s):
    letters = [ch for ch in s if ch.isalpha()]
    return (sum("가" <= ch <= "힣" for ch in letters) / len(letters)) if letters else 0.0


def collapse(run_id):
    p = RAW / run_id
    sc = json.loads((p / "scores.json").read_text())["benchmarks"]
    out = {"over_8000_chars": {}, "empty": {}, "no_match": {}}
    for b in BENCH:
        rs = [json.loads(l)["resps"][0][0] for l in open(ROOT / sc[b]["samples"], encoding="utf-8")]
        out["over_8000_chars"][b] = sum(len(r) > 8000 for r in rs)
        out["empty"][b], out["no_match"][b] = sc[b].get("empty"), sc[b].get("no_match")
        if b == "kmmlu":
            out["kmmlu_hangul_ratio_median"] = float(np.median([hangul_ratio(r) for r in rs]))
    run = json.loads((p / "run.json").read_text())
    out["hit_max_gen_toks"] = (run.get("speed") or {}).get("hit_max_gen_toks")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/paper/contrasts.json")
    ap.add_argument("--final", action="store_true", help="모든 측정이 끝난 뒤의 최종 계산. 실패한 주 대조를 p=1 로 넣어 Holm 판정을 낸다")
    a = ap.parse_args()
    if not (ROOT / a.out).resolve().is_relative_to(ROOT / "results" / "paper") and not a.out.startswith("/tmp/"):
        sys.exit("--out 은 results/paper/ 아래(시험은 /tmp/ 아래)만")
    rng = np.random.default_rng(SEED)
    rep = {"alpha": ALPHA, "bootstrap": {"B": B, "seed": SEED, "interval": "percentile", "paired": True}, "missing": []}
    runs = {n: load(rid(n)) for n in CONFIGS}
    a5 = [load(r) for r in A5]
    q2 = [load(r) for r in Q2]
    rep["missing"] = [rid(n) for n in CONFIGS if runs[n] is None] + [r for r, v in zip(A5, a5) if v is None]

    # 주 가설
    for ref_i, key in ((0, "primary"), (1, "primary_sensitivity_vs_run2")):
        if a5[ref_i] is None:
            rep[key] = "미측정"
            continue
        res = {}
        for pid, cfg, bench in PRIMARY:
            if runs[cfg] is not None:
                res[pid] = {"config": cfg, "benchmark": bench, **contrast(a5[ref_i][bench], runs[cfg][bench], f"{A5[ref_i]}|{cfg}/{bench}")}
        # Holm 묶음은 항상 4개다. --final 에서 측정에 실패한 주 대조는 검정하지 못한 것으로 두고 p=1 로 넣는다
        if len(res) == len(PRIMARY) or a.final:
            ps = {pid: (res[pid]["p_exact"] if pid in res else 1.0) for pid, _, _ in PRIMARY}
            for pid, (adj, rej) in holm(ps).items():
                if pid in res:
                    res[pid]["p_holm"], res[pid]["reject"] = adj, rej
                    res[pid]["direction"] = "예상 방향(구성이 낮음)" if res[pid]["diff"] < 0 else "예상과 반대 또는 차이 0"
            for pid, cfg, bench in PRIMARY:
                res.setdefault(pid, {"config": cfg, "benchmark": bench, "status": "측정 실패 또는 미측정 (Holm 에는 p=1 로 포함)"})
        rep[key] = res

    # S1
    if a5[0] is not None:
        s1 = {f"{n}/{b}": contrast(a5[0][b], runs[n][b], f"{A5[0]}|{n}/{b}") for n in CONFIGS if runs[n] is not None for b in BENCH}
        prim = {f"{c}/{b}" for _, c, b in PRIMARY}
        sec = {k: v["p_exact"] for k, v in s1.items() if k not in prim}
        for k, (adj, _) in holm(sec).items():
            s1[k]["p_holm_secondary"] = adj
        rep["S1"] = s1

    # S2
    ds = ROOT / "results" / "paper" / "dropped_share.json"
    if ds.exists() and all(v is not None for v in q2):
        share = json.loads(ds.read_text())["lists"]  # {구성 이름: {분야: {"r_mean": %, ...}}}
        allruns = {"A5": a5[0], **runs}
        pts = []
        for n, r in allruns.items():
            if r is None:
                continue
            for b in BENCH:
                base = np.mean([q[b][1] for q in q2], axis=0)
                pts.append((n, b, share[n][MATCH[b]]["r_mean"], float(r[b][1].mean() - base.mean())))
        s2 = {"points": [{"config": n, "benchmark": b, "dropped_r_share_pct": x, "diff_vs_q2": y} for n, b, x, y in pts]}
        names = sorted({p[0] for p in pts})

        def rho(sel, bench=None):
            q = [p for p in pts if p[0] in sel and (bench is None or p[1] == bench)]
            return spearman([p[2] for p in q], [p[3] for p in q])
        for key, bench in [("all", None)] + [(b, b) for b in BENCH]:
            boot = []
            for _ in range(B):
                pick = rng.choice(names, size=len(names), replace=True)
                # 같은 구성이 여러 번 뽑히면 그 횟수만큼 넣는다
                q = [p for nm in pick for p in pts if p[0] == nm and (bench is None or p[1] == bench)]
                boot.append(spearman([p[2] for p in q], [p[3] for p in q]))
            boot = np.array(boot)
            n_nan = int(np.isnan(boot).sum())
            boot = boot[~np.isnan(boot)]
            s2[key] = {"n_configs": len(names), "spearman": rho(set(names), bench), "bootstrap_nan_dropped": n_nan,
                       "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))] if len(boot) else None}
        rep["S2"] = s2
    else:
        rep["S2"] = "미측정 또는 dropped_share.json 없음"

    # S6 특이성
    if a5[0] is not None:
        s6 = {}
        for pid, cfg, bench in PRIMARY:
            if runs[cfg] is None:
                continue
            drop, bdrop = {}, {}
            for b in BENCH:
                d = a5[0][b][1] - runs[cfg][b][1]
                drop[b] = float(d.mean())
                bdrop[b] = d[boot_idx(f"S6/{cfg}/{b}", len(d))].mean(axis=1)
            others = [b for b in BENCH if b != bench]
            sp = drop[bench] - float(np.mean([drop[b] for b in others]))
            bsp = bdrop[bench] - np.mean([bdrop[b] for b in others], axis=0)
            s6[pid] = {"config": cfg, "matched": bench, "drop": drop, "specificity": sp, "ci95": ci(bsp)}
        rep["S6"] = s6

    # S2b 대응 분야를 쓰지 않은 구성만
    if ds.exists() and all(v is not None for v in q2):
        share = json.loads(ds.read_text())["lists"]
        allruns = {"A5": a5[0], **runs}
        s2b, xs, cols = {}, [], []          # cols: 점마다 (벤치마크, 문항별 정오 − 기준)
        for b in BENCH:
            names = [n for n in USED if MATCH[b] not in USED[n] and allruns.get(n) is not None]
            base = np.mean([q[b][1] for q in q2], axis=0)
            x = [share[n][MATCH[b]]["r_mean"] for n in names]
            y = [float((allruns[n][b][1] - base).mean()) for n in names]
            s2b[b] = {"configs": names, "x_pct": x, "diff_vs_q2": y, "spearman": spearman(x, y) if len(names) > 2 else None}
            xm = float(np.mean(x)) if x else 0.0
            for n, xv in zip(names, x):
                xs.append(xv - xm)
                cols.append((b, allruns[n][b][1] - base))
        if len(xs) > 2:
            xs = np.array(xs)
            idx = {b: boot_idx(f"S2b/{b}", len(q2[0][b][1])) for b in BENCH}

            def pooled(means):      # 벤치마크 안에서 평균을 뺀 y 를 x 에 회귀 (단위: 1%p당 %p)
                y = np.array(means, dtype=float)
                for b in BENCH:
                    m = np.array([c[0] == b for c in cols])
                    if m.any():
                        y[m] -= y[m].mean()
                return float((xs * y).sum() / (xs ** 2).sum() * 100)
            est = pooled([c[1].mean() for c in cols])
            bm = np.stack([c[1][idx[c[0]]].mean(axis=1) for c in cols], axis=1)     # B × 점
            s2b["pooled_slope_pp_per_pct"] = {"n_points": len(xs), "slope": est, "ci95": ci([pooled(r) for r in bm])}
        rep["S2b"] = s2b

    # D 용량-반응
    dd = ROOT / "results" / "paper" / "dose_dropped_share.json"
    dose_runs = {"A5": a5[0], "Lk": runs["Lk"], **{n: load(rid(n)) for n in DOSE}}
    rep["missing"] += [rid(n) for n in DOSE if dose_runs[n] is None]
    if dd.exists() and all(dose_runs[n] is not None for n in DOSE_ORDER):
        x = [json.loads(dd.read_text())["lists"][n]["k"]["r_mean"] for n in DOSE_ORDER]
        dose = {"x_dropped_k_r_share_pct": dict(zip(DOSE_ORDER, x)), "benchmarks": {}}
        bs = {}
        for b in BENCH:
            m = np.stack([dose_runs[n][b][1] for n in DOSE_ORDER], axis=1)          # 문항 × 구성
            idx = boot_idx(f"D/{b}", len(m))
            bs[b] = np.array([slope(x, m[i].mean(axis=0)) for i in idx]) * 100
            dose["benchmarks"][b] = {"scores": dict(zip(DOSE_ORDER, map(float, m.mean(axis=0)))),
                                     "slope_pp_per_pct": slope(x, m.mean(axis=0)) * 100, "ci95": ci(bs[b])}
        k = dose["benchmarks"]["kmmlu"]
        dose["hypothesis_D"] = {"benchmark": "kmmlu", "slope_pp_per_pct": k["slope_pp_per_pct"], "ci95": k["ci95"],
                                "reject": bool(k["ci95"][1] < 0 or k["ci95"][0] > 0),
                                "direction": "예상 방향(음수)" if k["slope_pp_per_pct"] < 0 else "예상과 반대 또는 0"}
        oth = [b for b in BENCH if b != "kmmlu"]
        dose["kmmlu_minus_others"] = {"diff": k["slope_pp_per_pct"] - float(np.mean([dose["benchmarks"][b]["slope_pp_per_pct"] for b in oth])),
                                      "ci95": ci(bs["kmmlu"] - np.mean([bs[b] for b in oth], axis=0))}
        rep["D"] = dose
    else:
        rep["D"] = "미측정 또는 dose_dropped_share.json 없음"

    # S3 (나)
    rs = {n: runs[n] for n in ("R1", "R2", "R3") if runs[n] is not None}
    if rs:
        rep["S3b"] = {b: {"scores": {n: float(r[b][1].mean()) for n, r in rs.items()},
                          "range": float(max(r[b][1].mean() for r in rs.values()) - min(r[b][1].mean() for r in rs.values()))}
                      for b in BENCH}

    # S4
    if all(v is not None for v in a5):
        rep["S4"] = {b: contrast(a5[0][b], a5[1][b], f"S4/{b}") for b in BENCH}

    # S5, 전문가 수별 곡선
    rep["S5"] = {r: collapse(r) for r in [*A5, *map(rid, CONFIGS), *map(rid, DOSE), *CURVE] if (RAW / r / "scores.json").exists()}
    rep["curve"] = {r: {b: float(v[b][1].mean()) for b in BENCH} for r in CURVE if (v := load(r)) is not None}

    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(f"쓴 파일: {out}  (미측정 {len(rep['missing'])}개)")
    if isinstance(rep.get("primary"), dict):
        for pid, v in rep["primary"].items():
            if "diff" not in v:
                print(f"{pid} {v['config']:4s} {v['benchmark']:10s} {v['status']}")
                continue
            print(f"{pid} {v['config']:4s} {v['benchmark']:10s} A5={v['score_ref']:.4f} 구성={v['score_cfg']:.4f} "
                  f"차이={v['diff']:+.4f} [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}] 한쪽만 정답 "
                  f"{v['only_ref_correct']}/{v['only_cfg_correct']} 정확 p={v['p_exact']:.4g}"
                  + (f" Holm p={v['p_holm']:.4g}" + (f"  ← 기각, {v['direction']}" if v["reject"] else "") if "p_holm" in v else "  (Holm 판정은 넷이 모두 측정된 뒤)"))


if __name__ == "__main__":
    main()

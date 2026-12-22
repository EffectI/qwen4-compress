#!/usr/bin/env python3
"""논문 통제 실험의 사후 분석 X1~X6 (PAPER_PROTOCOL.md 8장, 2026-12-22 변경 기록). 아무것도 고치지 않고 results/paper/ 에만 쓴다.

  .venv/bin/python scripts/84_paper_posthoc.py [--out-dir results/paper]

**결과를 본 뒤에 정한 분석이다.** 검정은 하지 않는다(반복 측정 쌍의 정확 p 는 기술 통계로만 적는다).
유의하다는 주장에는 등록된 분석(scripts/82_paper_contrasts.py, results/paper/contrasts.json)만 쓴다.
등록된 채점(57_score.py, 규칙 v3)은 고치지 않는다. 이 스크립트는 저장된 응답 원문을 읽어 따로 센다.

  X1 응답 분류   텍스트 벤치마크 문항마다: 정답 / 답을 냈고 오답 / 등록된 식에는 안 걸리지만 다른 표기로 답을 적음 /
                 반복하다 끊김(응답 끝 240자가 40자 이하 주기로 되풀이) / 그 밖의 추출 실패. KMMLU 는 한자가 한글보다 많은 응답 수.
  X2 너그러운 추출 GSM8K: 끝의 임의 글자 없이 `The answer is \\$?(\\-?[0-9][0-9\\.\\,]*)` 의 첫 일치(정규화는 등록된 규칙과 같음).
                 KMMLU: 답 표지에 정答案, 正答案, 正答, 正답, 正确答案, 正確答案, 答案, 答(콜론 필수)을 더한 마지막 일치.
                        더한 표지는 등록된 식의 `정답` 자리에 들어간다(조사 은/는, 콜론은 선택). 콜론 필수는 `答`에만 건다.
                 MMLU-Pro: 등록된 식에 일치가 없을 때만 `\\boxed{}` 안의 글자(마지막 것).
  X3 비교 상대   A5 의 모든 실행의 문항별 평균을 비교 상대로, 두 번 잰 구성은 문항별 평균으로 P1~P4 의 차이, 특이성, 용량-반응.
                 A5 실행의 모든 쌍과 두 번 잰 구성의 쌍: 한쪽만 맞힌 문항 수, 정확 p, 정답 수.
  X4 용량-반응의 모양  인접 단계(A5 → Dk15 → Dk25 → Dk35 → Lk)의 KMMLU 차이, A5 를 뺀 네 점의 기울기.
  X5 MMLU-Pro 과목 분리  계산 과목(math, physics, chemistry, engineering)과 나머지로 나눈 Le, Lm 대 A5 의 차이.
  X6 특이성의 척도  하락을 (A5 − 구성) ÷ (A5 − 우연 수준)으로 바꾼 특이성. 우연 수준: MMLU-Pro 는 선택지 수 역수(문항별), KMMLU 0.25, 나머지 0.

X3, X4, X6 과 P1~P4 는 네 가지 조합으로 계산한다: 자료(first = 첫 실행만, mean = 있는 실행 전부의 문항별 평균) × 채점(reg = 등록된 규칙, wide = X2).
X5 는 첫 실행만 쓴다(추가 측정은 X1~X4, X6 에만 쓰기로 했다). 채점은 reg, wide 둘 다.
first/reg 의 점추정은 등록된 분석과 같아야 하고, 다르면 멈춘다.
검증 기록(results/verify/<실행 ID>.md)의 판정이 통과인 실행만 쓴다. 나머지는 빼고 runs_skipped 에 적는다.
구간은 문항 단위 쌍체 부트스트랩(벤치마크 안에서 층화), 백분위수 95%, 10,000회, 이름에서 정한 시드.
"""
import argparse
import glob
import json
import re
import sys
import zlib
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
B = 10000
SEED = 20261206
BENCH = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")
TEXT = ("mmlu_pro", "gsm8k", "kmmlu")
NAMES = ["Le", "Lk", "Lc", "Lq", "Lcq", "Lm", "Dk15", "Dk25", "Dk35", "Se", "Sk", "Sc", "Sq", "Sm", "R1", "R2", "R3"]
RUNS = {"A5": [f"paper_K192_A5_run{i}" for i in (1, 2, 3, 4)], **{n: [f"paper_K192_{n}", f"paper_K192_{n}_run2"] for n in NAMES}}
CURVE = ["paper_K128_A5", "paper_K160_A5", "paper_K224_A5"]
PRIMARY = [("P1", "Lk", "kmmlu"), ("P2", "Lcq", "humaneval"), ("P3", "Lm", "gsm8k"), ("P4", "Le", "mmlu_pro")]
DOSE_ORDER = ["A5", "Dk15", "Dk25", "Dk35", "Lk"]
QUANT = {"math", "physics", "chemistry", "engineering"}
COMBOS = [("first", "reg"), ("first", "wide"), ("mean", "reg"), ("mean", "wide")]
CLASSES = ("correct", "wrong_answered", "alt_notation", "loop", "other_fail")

# 등록된 식 (scripts/57_score.py 와 같은 식. 저장된 정오와 같은지 문항마다 확인한다)
MP_RE = re.compile(r"answer is \(?([ABCDEFGHIJ])\)?")
GSM_RE = re.compile(r"The answer is (\-?[0-9\.\,]+).")
KM_RE = re.compile(r"정답\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])")
# X2 의 식
GSM_WIDE = re.compile(r"The answer is \$?(\-?[0-9][0-9\.\,]*)")
KM_WIDE = re.compile(r"(?:정답|정答案|正答案|正答|正답|正确答案|正確答案|答案)\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])"
                     r"|答\s*(?:은|는)?\s*[:：]\s*\**\s*\(?([ABCD])(?![A-Za-z])")
MP_BOX = re.compile(r"\\boxed\{\s*(?:\\text\{)?\s*\(?([A-J])\)?(?![A-Za-z])")


def gnorm(s):
    for pat in [",", r"\$", r"(?s).*#### ", r"\.$"]:
        s = re.sub(pat, "", s)
    return s.lower()


def is_loop(resp, tail=240, maxp=40):
    t = resp.rstrip()
    return any(len(t) >= tail + p and t[-tail:] == t[-tail - p:-p] for p in range(1, maxp + 1))


def exact_p(b, c):
    n, k = b + c, min(b, c)
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def bidx(key, n):
    return np.random.default_rng([SEED, zlib.crc32(key.encode())]).integers(0, n, size=(B, n))


def ci(v):
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


SKIPPED = {}


def load_run(run):
    """실행 하나: 벤치마크별 문항 정오(reg, wide), 응답 분류, 문항 해시. 없거나 검증 통과 기록이 없으면 None."""
    if not (RAW / run / "scores.json").exists():
        if (RAW / run).exists():
            SKIPPED[run] = "scores.json 없음(측정 중이거나 끊김)"
        return None
    vr = ROOT / "results" / "verify" / f"{run}.md"
    if not vr.exists() or not re.search(r"^- \*\*판정: 통과(?: \(단서 있음\))?\*\*", vr.read_text(encoding="utf-8"), re.M):
        SKIPPED[run] = "검증 통과 기록 없음"
        return None
    sc = json.loads((RAW / run / "scores.json").read_text())["benchmarks"]
    out = {"reg": {}, "wide": {}, "cls": {}, "hash": {}, "extra": {}}
    for b in BENCH:
        f = glob.glob(str(RAW / run / run / f"samples_q4_{b}_*.jsonl"))
        if len(f) != 1:
            sys.exit(f"{run}/{b}: 응답 파일이 하나가 아님")
        rows = sorted((json.loads(line) for line in open(f[0], encoding="utf-8")), key=lambda r: r["doc_id"])
        items = sc[b]["items"]
        if [str(r["doc_id"]) for r in rows] != sorted(items, key=int):
            sys.exit(f"{run}/{b}: 문항 번호가 scores.json 과 다름")
        out["hash"][b] = [(r["doc_hash"], r["prompt_hash"], r["target_hash"]) for r in rows]
        reg = np.array([items[str(r["doc_id"])]["correct"] for r in rows], dtype=float)
        if b == "humaneval":
            out["reg"][b] = out["wide"][b] = reg
            continue
        wide, cls = [], Counter()
        ex = Counter()
        for r, c_reg in zip(rows, reg):
            resp = r["resps"][0][0] or ""
            if b == "mmlu_pro":
                tgt = r["doc"]["answer"]
                fr = MP_RE.findall(resp.replace("**", ""))
                ok = int(bool(fr) and fr[0] == tgt)
                fb = MP_BOX.findall(resp) if not fr else []
                alt, okw = bool(fb), (int(fb[-1] == tgt) if fb else ok)
            elif b == "gsm8k":
                tgt = gnorm(r["doc"]["answer"])
                fr, fw = GSM_RE.findall(resp), GSM_WIDE.findall(resp)
                ok = int(bool(fr) and gnorm(fr[0]) == tgt)
                okw = int(bool(fw) and gnorm(fw[0]) == tgt)
                alt = bool(fw) and not fr
                if fr and fw and gnorm(fr[0]) != gnorm(fw[0]):      # 끝자리를 다르게 읽은 문항
                    ex["misread"] += 1
                    ex["misread_right_answer_scored_wrong"] += int(okw and not ok)
                    ex["misread_wrong_answer_scored_right"] += int(ok and not okw)
            else:
                tgt = "ABCD"[int(r["doc"]["answer"]) - 1]
                fr = KM_RE.findall(resp)
                fw = [x or y for x, y in KM_WIDE.findall(resp)]
                ok = int(bool(fr) and fr[-1] == tgt)
                okw = int(bool(fw) and fw[-1] == tgt)
                alt = bool(fw) and not fr
                if sum("\u4e00" <= ch <= "\u9fff" for ch in resp) > sum("\uac00" <= ch <= "\ud7a3" for ch in resp):
                    ex["han_dominant"] += 1
            if ok != int(c_reg):
                sys.exit(f"{run}/{b} #{r['doc_id']}: 등록된 식으로 다시 채점한 값이 scores.json 과 다름")
            wide.append(okw)
            if ok:
                cls["correct"] += 1
            elif fr:
                cls["wrong_answered"] += 1
            elif alt:
                cls["alt_notation"] += 1
                ex["alt_notation_right"] += okw
            elif is_loop(resp):
                cls["loop"] += 1
            else:
                cls["other_fail"] += 1
        out["reg"][b], out["wide"][b] = reg, np.array(wide, dtype=float)
        out["cls"][b] = {k: cls[k] for k in CLASSES}
        out["extra"][b] = dict(ex)
        if b == "mmlu_pro":
            out["category"] = [r["doc"]["category"] for r in rows]
            out["chance"] = np.array([1 / len(r["doc"]["options"]) for r in rows])
    return out


def slopes(x, means):
    """means: (..., 점) → 최소제곱 기울기 (1%p당 %p)."""
    xc = np.asarray(x, dtype=float) - np.mean(x)
    m = np.asarray(means, dtype=float)
    return ((m - m.mean(axis=-1, keepdims=True)) * xc).sum(axis=-1) / (xc ** 2).sum() * 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="results/paper")
    a = ap.parse_args()
    out = (ROOT / a.out_dir).resolve()          # 절대 경로를 주면 그 경로가 된다
    if not out.is_relative_to(ROOT / "results" / "paper") and not out.is_relative_to("/tmp"):
        sys.exit("--out-dir 은 results/paper/ 아래(시험은 /tmp/ 아래)만")
    have = {n: [(r, d) for r in rs if (d := load_run(r)) is not None] for n, rs in RUNS.items()}
    curve = [(r, d) for r in CURVE if (d := load_run(r)) is not None]
    if not have["A5"] or have["A5"][0][0] != RUNS["A5"][0]:
        sys.exit("A5 run1 이 없음")
    for n, rs in have.items():
        if rs and rs[0][0] != RUNS[n][0]:
            sys.exit(f"{n}: 첫 실행({RUNS[n][0]})이 없는데 뒤 실행이 있음")
    ref = have["A5"][0][1]
    for n, rs in list(have.items()) + [("curve", curve)]:
        for r, d in rs:
            if d["hash"] != ref["hash"]:
                sys.exit(f"{r}: 문항·프롬프트·정답 해시가 A5 run1 과 다름")
    n_items = {b: len(ref["reg"][b]) for b in BENCH}
    chance = {"mmlu_pro": ref["chance"], "kmmlu": np.full(n_items["kmmlu"], 0.25),
              "gsm8k": np.zeros(n_items["gsm8k"]), "humaneval": np.zeros(n_items["humaneval"])}
    rep = {"note": "사후 분석(PAPER_PROTOCOL.md 8장 2026-12-22). 결과를 본 뒤에 정했다. 유의하다는 주장에 쓰지 않는다.",
           "bootstrap": {"B": B, "seed": SEED, "interval": "percentile 95%", "paired": True},
           "runs_used": {n: [r for r, _ in rs] for n, rs in have.items()},
           "runs_skipped": dict(SKIPPED),
           "extra_runs_complete": len(have["A5"]) == 4 and all(len(have[n]) == 2 for n in ("Le", "Lk", "Dk35")),
           "mmlu_pro_chance_mean": float(ref["chance"].mean())}

    def val(name, b, data, sc):
        rs = have[name][:1] if data == "first" else have[name]
        return np.mean([d[sc][b] for _, d in rs], axis=0)

    # X1
    rep["X1"] = {r: {"classes": d["cls"], "extra": d["extra"], "humaneval_correct": int(d["reg"]["humaneval"].sum())}
                 for rs in [*have.values(), curve] for r, d in rs}

    # X2 요약: 실행별 정답 수 (등록된 규칙 / 너그러운 추출)
    rep["X2"] = {r: {b: {"reg": int(d["reg"][b].sum()), "wide": int(d["wide"][b].sum())} for b in TEXT}
                 for rs in [*have.values(), curve] for r, d in rs}

    dd = ROOT / "results" / "paper" / "dose_dropped_share.json"
    if not dd.exists():
        sys.exit(f"{dd} 이 없음 (용량-반응의 가로축)")
    dose_x = [json.loads(dd.read_text())["lists"][n]["k"]["r_mean"] for n in DOSE_ORDER]
    qmask = np.array([c in QUANT for c in ref["category"]])
    rep["X5_subset_sizes"] = {"quant": int(qmask.sum()), "other": int((~qmask).sum())}

    for data, sc in COMBOS:
        key = f"{data}/{sc}"
        blk = {"primary": {}, "specificity": {}, "specificity_normalized": {}}
        idx = {b: bidx(f"X/{key}/{b}", n_items[b]) for b in BENCH}
        for pid, cfg, bench in PRIMARY:
            if not have[cfg]:
                continue
            d = val(cfg, bench, data, sc) - val("A5", bench, data, sc)
            blk["primary"][pid] = {"config": cfg, "benchmark": bench, "score_a5": float(val("A5", bench, data, sc).mean()),
                                   "score_cfg": float(val(cfg, bench, data, sc).mean()), "diff": float(d.mean()),
                                   "ci95": ci(d[idx[bench]].mean(axis=1))}
            # 특이성: (대응 벤치마크의 하락) − (나머지 세 벤치마크 하락의 평균). X6 은 하락을 (A5 − 우연)으로 나눈다
            drop, bdrop, nd, bnd = {}, {}, {}, {}
            for b in BENCH:
                va, vc = val("A5", b, data, sc), val(cfg, b, data, sc)
                drop[b] = float((va - vc).mean())
                am, cm, hm = va[idx[b]].mean(axis=1), vc[idx[b]].mean(axis=1), chance[b][idx[b]].mean(axis=1)
                bdrop[b] = am - cm
                if va.mean() - chance[b].mean() <= 0:
                    sys.exit(f"X6 {key} {b}: A5 가 우연 수준 이하라 척도를 맞출 수 없음")
                nd[b] = float((va.mean() - vc.mean()) / (va.mean() - chance[b].mean()))
                bnd[b] = (am - cm) / (am - hm)
            oth = [b for b in BENCH if b != bench]
            blk["specificity"][pid] = {"config": cfg, "matched": bench, "drop": drop,
                                       "specificity": drop[bench] - float(np.mean([drop[b] for b in oth])),
                                       "ci95": ci(bdrop[bench] - np.mean([bdrop[b] for b in oth], axis=0))}
            blk["specificity_normalized"][pid] = {"config": cfg, "matched": bench, "normalized_drop": nd,
                                                  "specificity": nd[bench] - float(np.mean([nd[b] for b in oth])),
                                                  "ci95": ci(bnd[bench] - np.mean([bnd[b] for b in oth], axis=0))}
        # 용량-반응 (X3 의 D, X4)
        if all(have[n] for n in DOSE_ORDER):
            dose = {"x_dropped_k_share_pct": dict(zip(DOSE_ORDER, dose_x)), "benchmarks": {}}
            for b in BENCH:
                m = np.stack([val(n, b, data, sc) for n in DOSE_ORDER], axis=1)       # 문항 × 구성
                bm = m[idx[b]].mean(axis=1)                                            # B × 구성
                e = {"scores": dict(zip(DOSE_ORDER, map(float, m.mean(axis=0)))),
                     "slope5_pp_per_pct": float(slopes(dose_x, m.mean(axis=0))), "slope5_ci95": ci(slopes(dose_x, bm))}
                if b == "kmmlu":
                    e["slope4_without_A5_pp_per_pct"] = float(slopes(dose_x[1:], m.mean(axis=0)[1:]))
                    e["slope4_ci95"] = ci(slopes(dose_x[1:], bm[:, 1:]))
                    e["steps"] = {f"{DOSE_ORDER[j]}→{DOSE_ORDER[j + 1]}": {"diff": float(m.mean(axis=0)[j + 1] - m.mean(axis=0)[j]),
                                                                           "ci95": ci(bm[:, j + 1] - bm[:, j])} for j in range(4)}
                dose["benchmarks"][b] = e
            blk["dose"] = dose
        # X5 MMLU-Pro 과목 분리. 첫 실행만 쓴다(추가 측정은 X1~X4, X6 에만 쓴다)
        x5 = {}
        for cfg in ("Le", "Lm"):
            if not have[cfg] or data != "first":
                continue
            d = val(cfg, "mmlu_pro", data, sc) - val("A5", "mmlu_pro", data, sc)
            for nm, mask in (("quant", qmask), ("other", ~qmask)):
                ds = d[mask]
                x5[f"{cfg}/{nm}"] = {"n": int(mask.sum()), "score_a5": float(val("A5", "mmlu_pro", data, sc)[mask].mean()),
                                     "score_cfg": float(val(cfg, "mmlu_pro", data, sc)[mask].mean()), "diff": float(ds.mean()),
                                     "ci95": ci(ds[bidx(f"X5/{key}/{cfg}/{nm}", len(ds))].mean(axis=1))}
        if data == "first":
            blk["X5"] = x5
        rep[key] = blk

    # 등록된 분석과의 대조 (first/reg 의 점추정은 같아야 한다)
    cj = ROOT / "results" / "paper" / "contrasts.json"
    if cj.exists():
        c = json.loads(cj.read_text())
        for pid, v in c["primary"].items():
            if abs(v["diff"] - rep["first/reg"]["primary"][pid]["diff"]) > 1e-12:
                sys.exit(f"{pid}: first/reg 의 차이가 등록된 분석과 다름")
        if "dose" in rep["first/reg"] and abs(c["D"]["hypothesis_D"]["slope_pp_per_pct"] - rep["first/reg"]["dose"]["benchmarks"]["kmmlu"]["slope5_pp_per_pct"]) > 1e-9:
            sys.exit("가설 D: first/reg 의 기울기가 등록된 분석과 다름")
        for pid, v in c["S6"].items():
            if abs(v["specificity"] - rep["first/reg"]["specificity"][pid]["specificity"]) > 1e-12:
                sys.exit(f"S6 {pid}: first/reg 의 특이성이 등록된 분석과 다름")
        rep["anchor_check"] = "first/reg 의 P1~P4 차이, S6, 가설 D 기울기의 점추정이 results/paper/contrasts.json 과 같음"

    # X3 반복 측정 쌍
    pairs = {}
    for n, rs in have.items():
        if len(rs) < 2:
            continue
        e = {"runs": [r for r, _ in rs],
             "correct_counts": {sc: {b: [int(d[sc][b].sum()) for _, d in rs] for b in BENCH} for sc in ("reg", "wide")}, "pairs": {}}
        e["correct_range"] = {sc: {b: [min(v), max(v)] for b, v in e["correct_counts"][sc].items()} for sc in ("reg", "wide")}
        for (ra, da), (rb, db) in combinations(rs, 2):
            e["pairs"][f"{ra}|{rb}"] = {sc: {b: {"only_a": int(((da[sc][b] == 1) & (db[sc][b] == 0)).sum()),
                                                 "only_b": int(((da[sc][b] == 0) & (db[sc][b] == 1)).sum())} for b in BENCH} for sc in ("reg", "wide")}
            for sc in ("reg", "wide"):
                for b in BENCH:
                    q = e["pairs"][f"{ra}|{rb}"][sc][b]
                    q["p_exact"] = exact_p(q["only_a"], q["only_b"])
        pairs[n] = e
    rep["X3_replicates"] = pairs

    out.mkdir(parents=True, exist_ok=True)
    (out / "posthoc.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    (out / "posthoc.md").write_text(markdown(rep))
    print(f"쓴 파일: {out / 'posthoc.json'}, {out / 'posthoc.md'}  (추가 측정 5회가 모두 있음: {rep['extra_runs_complete']})")
    print(rep.get("anchor_check", "등록된 분석 파일이 없어 대조하지 않음"))


def markdown(rep):
    short = lambda r: r.replace("paper_K192_", "").replace("paper_", "")
    pc = lambda v: f"{v * 100:+.1f}"
    L = ["# 논문 통제 실험의 사후 분석 (X1~X6)", "",
         "`scripts/84_paper_posthoc.py`가 만든다. **결과를 본 뒤에 정한 분석이고 유의하다는 주장에 쓰지 않는다**(`PAPER_PROTOCOL.md` 8장, 2026-12-22).",
         "등록된 분석의 결과는 `results/paper/contrasts.json`에 있다. 구간은 문항 단위 쌍체 부트스트랩 95%다.",
         f"추가 측정 5회가 모두 들어갔는가: {'예' if rep['extra_runs_complete'] else '아니오(있는 실행만 썼다)'}. " + rep.get("anchor_check", ""), "",
         "자료: first = 구성마다 첫 실행(A5는 run1), mean = 있는 실행 전부의 문항별 평균. 채점: reg = 등록된 규칙 v3, wide = 형식에 너그러운 추출(X2).", "",
         "## X1, X2. 응답 분류와 너그러운 추출 (정답 수)", "",
         "KMMLU 분류는 정답 / 답을 냈고 오답 / 다른 표기로 답(그중 정답) / 반복하다 끊김 / 그 밖의 추출 실패 순이다.", "",
         "| 실행 | MMLU-Pro reg / wide | GSM8K reg / wide | GSM8K 끝자리 오독 (정답→오답 / 오답→정답) | KMMLU reg / wide | KMMLU 분류 | KMMLU 한자 우세 | HumanEval |",
         "|---|---|---|---|---|---|---|---|"]
    for r, x in rep["X1"].items():
        x2, k, g = rep["X2"][r], x["classes"]["kmmlu"], x["extra"]["gsm8k"]
        L.append(f"| {short(r)} | {x2['mmlu_pro']['reg']} / {x2['mmlu_pro']['wide']} | {x2['gsm8k']['reg']} / {x2['gsm8k']['wide']} | "
                 f"{g.get('misread_right_answer_scored_wrong', 0)} / {g.get('misread_wrong_answer_scored_right', 0)} | {x2['kmmlu']['reg']} / {x2['kmmlu']['wide']} | "
                 f"{k['correct']} / {k['wrong_answered']} / {k['alt_notation']} ({x['extra']['kmmlu'].get('alt_notation_right', 0)}) / {k['loop']} / {k['other_fail']} | "
                 f"{x['extra']['kmmlu'].get('han_dominant', 0)} | {x['humaneval_correct']} |")
    L += ["", "## X3. 주 대조의 차이 (구성 − A5, %p)", "", "| 대조 | " + " | ".join(f"{d}/{s}" for d, s in COMBOS) + " |", "|---|---|---|---|---|"]
    for pid, cfg, bench in PRIMARY:
        cells = []
        for d, s in COMBOS:
            v = rep[f"{d}/{s}"]["primary"].get(pid)
            cells.append(f"{pc(v['diff'])} [{pc(v['ci95'][0])}, {pc(v['ci95'][1])}]" if v else "-")
        L.append(f"| {pid} {cfg} / {bench} | " + " | ".join(cells) + " |")
    for title, k in (("특이성 (대응 벤치마크의 하락 − 나머지 세 벤치마크 하락의 평균, %p)", "specificity"),
                     ("X6. 척도를 맞춘 특이성 (하락 ÷ (A5 − 우연 수준)의 차이, 단위 없음 × 100)", "specificity_normalized")):
        L += ["", f"## {title}", "", "| 대조 | " + " | ".join(f"{d}/{s}" for d, s in COMBOS) + " |", "|---|---|---|---|---|"]
        for pid, cfg, bench in PRIMARY:
            cells = []
            for d, s in COMBOS:
                v = rep[f"{d}/{s}"][k].get(pid)
                cells.append(f"{pc(v['specificity'])} [{pc(v['ci95'][0])}, {pc(v['ci95'][1])}]" if v else "-")
            L.append(f"| {pid} {cfg} / {bench} | " + " | ".join(cells) + " |")
    L += ["", "## X3, X4. 용량-반응 (KMMLU)", "", "| 자료/채점 | 다섯 점의 정확도 (A5, Dk15, Dk25, Dk35, Lk) | 다섯 점 기울기 (1%p당 %p) | A5를 뺀 네 점 기울기 | 인접 단계 차이 (%p) |", "|---|---|---|---|---|"]
    for d, s in COMBOS:
        if "dose" not in rep[f"{d}/{s}"]:
            continue
        k = rep[f"{d}/{s}"]["dose"]["benchmarks"]["kmmlu"]
        steps = ", ".join(f"{pc(v['diff'])} [{pc(v['ci95'][0])}, {pc(v['ci95'][1])}]" for v in k["steps"].values())
        L.append(f"| {d}/{s} | {', '.join(f'{v:.4f}' for v in k['scores'].values())} | {k['slope5_pp_per_pct']:+.3f} [{k['slope5_ci95'][0]:+.3f}, {k['slope5_ci95'][1]:+.3f}] | "
                 f"{k['slope4_without_A5_pp_per_pct']:+.3f} [{k['slope4_ci95'][0]:+.3f}, {k['slope4_ci95'][1]:+.3f}] | {steps} |")
    L += ["", f"## X5. MMLU-Pro 과목 분리 (계산 과목 {rep['X5_subset_sizes']['quant']}문항, 나머지 {rep['X5_subset_sizes']['other']}문항. 구성 − A5, %p)", "",
          "첫 실행만 쓴다(A5는 run1). 추가 측정은 넣지 않는다.", "",
          "| 구성 / 과목 | A5 정확도 | 구성 정확도 | first/reg | first/wide |", "|---|---|---|---|---|"]
    for k in ("Le/quant", "Le/other", "Lm/quant", "Lm/other"):
        cells = []
        for s in ("reg", "wide"):
            v = rep[f"first/{s}"]["X5"].get(k)
            cells.append(f"{pc(v['diff'])} [{pc(v['ci95'][0])}, {pc(v['ci95'][1])}]" if v else "-")
        v = rep["first/reg"]["X5"].get(k)
        L.append(f"| {k} | {v['score_a5']:.4f} | {v['score_cfg']:.4f} | " + " | ".join(cells) + " |" if v else f"| {k} | - | - | - | - |")
    for s, nm in (("reg", "등록된 채점"), ("wide", "너그러운 추출")):
        L += ["", f"## X3. 같은 구성을 다시 잰 실행들 ({nm})", "", "| 구성 | 벤치마크 | 실행별 정답 수 (범위) | 쌍마다 한쪽만 맞힌 문항 수 (정확 p) |", "|---|---|---|---|"]
        for n, e in rep["X3_replicates"].items():
            for b in BENCH:
                ps = "; ".join(f"{short(k.split('|')[0])}·{short(k.split('|')[1])} {v[s][b]['only_a']}/{v[s][b]['only_b']} ({v[s][b]['p_exact']:.4f})" for k, v in e["pairs"].items())
                lo, hi = e["correct_range"][s][b]
                L.append(f"| {n} | {b} | {', '.join(map(str, e['correct_counts'][s][b]))} ({lo}~{hi}) | {ps} |")
    if rep["runs_skipped"]:
        L += ["", "## 넣지 않은 실행", ""] + [f"- `{r}`: {why}" for r, why in rep["runs_skipped"].items()]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

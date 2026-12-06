#!/usr/bin/env python3
"""기준선 대비 유지율과 신뢰구간, 판정. 규칙과 근거는 EVAL_CRITERIA.md 2장.

  58_retention.py --config <실행 ID> [<실행 ID> ...] [--level 0.95] [--limit N] [--out 파일.json]

  --config   판정할 구성의 실행 ID. 여러 개면 같은 구성을 여러 번 잰 것으로 보고 문항별 평균을 쓴다.
  --baseline 기준선 실행 ID들 (기본: baseline_BF16_run1 baseline_BF16_run2). 문항별 평균을 쓴다.
  --level    확증 판정에 쓰는 양측 신뢰수준. 기본값은 계열 3개에 단측 0.025 를 같은 비중으로 나눈 1 - 0.05/3
             (EVAL_CRITERIA.md 2.5). 지시서가 요구한 95% 구간은 항상 함께 계산한다.
  --limit    벤치마크마다 앞 N문항만 (작은 시험).

계산 (모두 scores.json 의 문항별 정오에서):
  유지율 R = (구성의 벤치마크 4개 평균 정확도) / (기준선의 벤치마크 4개 평균 정확도)
  신뢰구간 = 쌍체 부트스트랩의 백분위수 구간. 벤치마크마다 문항을 복원추출하고, 같은 표본을 구성과 기준선에 함께 쓴다.
            10,000회, 시드 고정.
  지시서 기준 = 점추정 R >= 0.90 이면 충족 (업무지시서 1장).
  확증 판정   = 확증 수준 구간의 하한 > 0.90 이면 합격, 상한 < 0.90 이면 불합격, 그 밖은 판정 불가.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MARGIN = 0.90
B = 10000
SEED = 20261206
BENCH = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")
FLOOR_PER_BENCH = 0.80          # 업무지시서 1장: 개별 벤치마크가 80% 아래면 따로 표시
FAMILIES = 3                    # EVAL_CRITERIA.md 2.5
CONFIRMATORY_LEVEL = 1 - 0.05 / FAMILIES


def load(run_ids, key, limit, fail_as=None):
    """벤치마크별 문항 점수 배열(여러 실행의 평균)과 실패 수."""
    per_run, fails = [], {}
    for rid in run_ids:
        p = ROOT / "results" / "raw" / rid / "scores.json"
        if not p.exists():
            sys.exit(f"채점 결과 없음: {p} (scripts/57_score.py {rid} 를 먼저 실행)")
        d = json.loads(p.read_text())["benchmarks"]
        run = {}
        for b in BENCH:
            ids = sorted(d[b]["items"], key=int)
            if limit:
                ids = ids[:limit]
            vals = []
            for i in ids:
                it = d[b]["items"][i]
                v = it[key]
                if fail_as is not None and it["failure"]:
                    v = fail_as
                vals.append(v)
                if it["failure"]:
                    fails[b] = fails.get(b, 0) + 1
            run[b] = (ids, np.array(vals, dtype=float))
        per_run.append(run)
    out = {}
    for b in BENCH:
        ids0 = per_run[0][b][0]
        if any(r[b][0] != ids0 for r in per_run):
            sys.exit(f"{b}: 실행마다 문항이 다름")
        out[b] = (ids0, np.mean([r[b][1] for r in per_run], axis=0))
    return out, fails


def analyse(cfg, base, level):
    for b in BENCH:
        if cfg[b][0] != base[b][0]:
            sys.exit(f"{b}: 구성과 기준선의 문항이 다름")
    c = {b: cfg[b][1] for b in BENCH}
    s = {b: base[b][1] for b in BENCH}
    point = np.mean([c[b].mean() for b in BENCH]) / np.mean([s[b].mean() for b in BENCH])
    rng = np.random.default_rng(SEED)
    cm, sm = np.zeros((B, len(BENCH))), np.zeros((B, len(BENCH)))
    for j, b in enumerate(BENCH):
        n = len(c[b])
        idx = rng.integers(0, n, size=(B, n))
        cm[:, j] = c[b][idx].mean(axis=1)
        sm[:, j] = s[b][idx].mean(axis=1)
    ratio = cm.mean(axis=1) / sm.mean(axis=1)
    a = (1 - level) / 2
    lo, hi = np.quantile(ratio, [a, 1 - a])
    lo95, hi95 = np.quantile(ratio, [0.025, 0.975])
    verdict = "합격" if lo > MARGIN else ("불합격" if hi < MARGIN else "판정 불가")
    per = {}
    for j, b in enumerate(BENCH):
        r = cm[:, j] / sm[:, j]
        l95, h95 = np.quantile(r, [0.025, 0.975])
        pt = c[b].mean() / s[b].mean()
        per[b] = {"n": len(c[b]), "config": float(c[b].mean()), "baseline": float(s[b].mean()),
                  "retention": float(pt), "ci95": [float(l95), float(h95)], "below_80": bool(pt < FLOOR_PER_BENCH)}
    return {"retention": float(point), "ci": [float(lo), float(hi)], "level": level, "verdict": verdict,
            "ci95": [float(lo95), float(hi95)], "point_criterion_met": bool(point >= MARGIN),
            "config_mean": float(np.mean([c[b].mean() for b in BENCH])),
            "baseline_mean": float(np.mean([s[b].mean() for b in BENCH])), "per_benchmark": per}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", nargs="+", required=True)
    ap.add_argument("--baseline", nargs="+", default=["baseline_BF16_run1", "baseline_BF16_run2"])
    ap.add_argument("--level", type=float, default=CONFIRMATORY_LEVEL)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()

    cfg, cfails = load(a.config, "correct", a.limit)
    base, bfails = load(a.baseline, "correct", a.limit)
    res = {"config_runs": a.config, "baseline_runs": a.baseline, "limit": a.limit or None,
           "margin": MARGIN, "bootstrap": {"B": B, "seed": SEED, "interval": "percentile", "paired": True,
                                           "stratified_by_benchmark": True},
           "primary": analyse(cfg, base, a.level),
           "failures_counted_wrong": {"config": cfails, "baseline": bfails}}
    # 민감도 분석 1: 추출 규칙을 "마지막 일치"로 바꿨을 때
    c2, _ = load(a.config, "correct_last_match", a.limit)
    b2, _ = load(a.baseline, "correct_last_match", a.limit)
    res["sensitivity_last_match"] = analyse(c2, b2, a.level)
    # 민감도 분석 3: MMLU-Pro 에서 '**' 를 지우지 않는 lm-eval 필터 그대로일 때
    c4, _ = load(a.config, "correct_no_strip", a.limit)
    b4, _ = load(a.baseline, "correct_no_strip", a.limit)
    res["sensitivity_no_strip"] = analyse(c4, b4, a.level)
    # 민감도 분석 2: 기준선의 실패 문항을 정답으로 본 경우 (구성에 가장 불리한 가정)
    b3, _ = load(a.baseline, "correct", a.limit, fail_as=1.0)
    res["sensitivity_baseline_failures_correct"] = analyse(cfg, b3, a.level)

    p = res["primary"]
    print(f"구성 {'+'.join(a.config)}  vs  기준선 {'+'.join(a.baseline)}" + (f"  (벤치마크당 앞 {a.limit}문항)" if a.limit else ""))
    print(f"평균 정확도: 구성 {p['config_mean']:.4f}, 기준선 {p['baseline_mean']:.4f}")
    print(f"유지율 {p['retention']:.4f}  95% 신뢰구간 [{p['ci95'][0]:.4f}, {p['ci95'][1]:.4f}]  "
          f"지시서 기준(점추정 >= {MARGIN}): {'충족' if p['point_criterion_met'] else '미충족'}")
    print(f"확증 판정: {p['level']*100:.2f}% 신뢰구간 [{p['ci'][0]:.4f}, {p['ci'][1]:.4f}]  → {p['verdict']}")
    for b, v in p["per_benchmark"].items():
        flag = "  ← 80% 미만" if v["below_80"] else ""
        print(f"  {b:10s} 구성 {v['config']:.4f} 기준선 {v['baseline']:.4f} 유지율 {v['retention']:.4f} "
              f"95% [{v['ci95'][0]:.4f}, {v['ci95'][1]:.4f}]{flag}")
    for k, name in (("sensitivity_last_match", "민감도(마지막 일치)"), ("sensitivity_no_strip", "민감도(굵은 글씨 표시를 지우지 않음)"), ("sensitivity_baseline_failures_correct", "민감도(기준선 실패=정답)")):
        s = res[k]
        print(f"{name}: 유지율 {s['retention']:.4f} [{s['ci'][0]:.4f}, {s['ci'][1]:.4f}] → {s['verdict']}")
    print(f"오답으로 센 실패 응답 수(실행을 합친 값): 구성 {cfails}, 기준선 {bfails}")
    if a.limit:
        res["trial_rejected"] = bool(p["ci95"][1] < MARGIN)
        print("작은 시험 판정 (95% 구간 상한 < 0.90 이면 기각): " + ("기각" if res["trial_rejected"] else "기각 아님")
              + "  ※ 작은 시험에서는 위 '확증 판정'을 쓰지 않는다")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

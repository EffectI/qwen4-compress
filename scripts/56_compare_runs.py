#!/usr/bin/env python3
"""같은 구성을 두 번 측정한 결과를 대조한다 (재현성 확인). 아무것도 고치지 않는다.

  56_compare_runs.py <실행 ID A> <실행 ID B>

규칙과 근거는 EVAL_CRITERIA.md 3장.
  - 두 실행은 같은 문항을 풀었으므로 쌍체 이진 자료다. 벤치마크마다 McNemar 검정을 한다.
    불일치 문항(한쪽만 맞힌 문항) 수 b, c 에 대해 귀무가설 "두 실행의 정답률이 같다"를 검정한다.
    판정에는 정확 검정(불일치 문항 b+c 개가 확률 0.5 의 이항분포를 따른다는 양측 검정)의 p 값을 쓴다.
    Dietterich(1998) 3.1절의 연속성 보정 통계량 (|b-c|-1)^2/(b+c) 도 함께 적는다 (자유도 1 카이제곱, 기준 3.841).
  - 벤치마크 4개를 검정하므로 Holm 절차로 보정한다. 전체 유의수준은 양측 0.05.
  - 하나라도 기각되면 두 실행이 체계적으로 다르다는 뜻이므로 종료 코드 5 로 끝난다.
응답 원문이 실행마다 달라지는 것 자체는 문제로 보지 않는다. 그 흔들림은 문항별 점수의 분산에 들어가
신뢰구간에 반영된다 (EVAL_CRITERIA.md 2.4).
"""
import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALPHA = 0.05
BENCH = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")


def exact_p(b, c):
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(run_id):
    p = ROOT / "results" / "raw" / run_id / "scores.json"
    if not p.exists():
        sys.exit(f"채점 결과 없음: {p} (scripts/57_score.py {run_id} 를 먼저 실행)")
    return json.loads(p.read_text())["benchmarks"]


def responses(run_id, bench_entry):
    return {str(json.loads(l)["doc_id"]): json.loads(l)["resps"][0][0] for l in open(ROOT / bench_entry["samples"], encoding="utf-8")}


def main(a, b):
    A, B = load(a), load(b)
    rep = {"a": a, "b": b, "alpha": ALPHA, "benchmarks": {}}
    for t in BENCH:
        x, y = A[t]["items"], B[t]["items"]
        if set(x) != set(y):
            sys.exit(f"{t}: 두 실행의 문항이 다름")
        only_a = sum(1 for i in x if x[i]["correct"] and not y[i]["correct"])
        only_b = sum(1 for i in x if y[i]["correct"] and not x[i]["correct"])
        ra, rb = responses(a, A[t]), responses(b, B[t])
        n = only_a + only_b
        rep["benchmarks"][t] = {
            "n": len(x), "score_a": A[t]["score"], "score_b": B[t]["score"], "diff": B[t]["score"] - A[t]["score"],
            "only_a_correct": only_a, "only_b_correct": only_b,
            "p_exact": exact_p(only_a, only_b),
            "chi2_corrected": ((abs(only_a - only_b) - 1) ** 2 / n) if n else 0.0,
            "responses_differ": sum(1 for i in x if ra[i] != rb[i])}
    # Holm: p 값을 작은 것부터 alpha/(m-순위+1) 과 비교하고, 처음 기각되지 않는 곳에서 멈춘다
    order = sorted(BENCH, key=lambda t: rep["benchmarks"][t]["p_exact"])
    stopped = False
    for rank, t in enumerate(order):
        thr = ALPHA / (len(order) - rank)
        r = rep["benchmarks"][t]
        r["holm_threshold"] = thr
        r["reject"] = (not stopped) and r["p_exact"] < thr
        if not r["reject"]:
            stopped = True
    for t in BENCH:
        r = rep["benchmarks"][t]
        print(f"{t:10s} n={r['n']:4d}  A={r['score_a']:.4f}  B={r['score_b']:.4f}  차이={r['diff']:+.4f}  "
              f"한쪽만 정답 {r['only_a_correct']}/{r['only_b_correct']}  정확 p={r['p_exact']:.4f} "
              f"(Holm 기준 {r['holm_threshold']:.4f})  보정 카이제곱={r['chi2_corrected']:.3f}  응답 다름={r['responses_differ']}"
              + ("  ← 기각" if r["reject"] else ""))
    ma = sum(rep["benchmarks"][t]["score_a"] for t in BENCH) / len(BENCH)
    mb = sum(rep["benchmarks"][t]["score_b"] for t in BENCH) / len(BENCH)
    rep.update({"mean_a": ma, "mean_b": mb, "mean_diff": mb - ma})
    print(f"평균        A={ma:.4f}  B={mb:.4f}  차이={mb - ma:+.4f}")
    bad = [t for t in BENCH if rep["benchmarks"][t]["reject"]]
    rep["verdict"] = "유의한 차이 있음" if bad else "유의한 차이 없음"
    print(json.dumps(rep, ensure_ascii=False))
    print(rep["verdict"] + (": " + ", ".join(bad) if bad else ""))
    sys.exit(5 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

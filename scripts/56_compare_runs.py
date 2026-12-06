#!/usr/bin/env python3
"""같은 구성을 두 번 측정한 결과를 대조한다 (재현성 확인). 아무것도 고치지 않는다.

  56_compare_runs.py <실행 ID A> <실행 ID B>

벤치마크별 점수 차이, 응답 원문이 달라진 문항 수, 정오가 뒤바뀐 문항 수를 낸다.
허용 범위 (CLAUDE.md "수치 기준"): 평균 점수 차이 1.0%p 이하, 벤치마크별 3.0%p 이하. 넘으면 종료 코드 5.
동시 4로 돌리면 temperature 0, 고정 시드, 새로 띄운 서버여도 응답 원문이 실행마다 달라진다
(기준선 BF16 2회 실측: 평균 차이 0.6%p, 벤치마크별 최대 2.7%p). 그래서 완전 일치를 요구하지 않는다.
벤치마크별 허용치는 처음에 2.0%p 였고, 기준선 실측 뒤 2026-12-06 사용자 결정으로 3.0%p 로 넓혔다.
"""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOL_MEAN, TOL_BENCH = 0.010, 0.030


def load(run_id):
    out = ROOT / "results" / "raw" / run_id
    res = {}
    for task in ("mmlu_pro", "gsm8k", "kmmlu", "humaneval"):
        files = sorted(glob.glob(str(out / "*" / f"samples_q4_{task}_*.jsonl")))
        if not files:
            continue
        rows = {json.loads(l)["doc_id"]: json.loads(l) for l in open(files[-1])}
        if task == "humaneval":
            items = json.loads((out / "humaneval_scored.json").read_text())["items"]
            ok = {i: bool(v["passed"]) for i, (_, v) in enumerate(sorted(items.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[-1])))}
            ids = sorted(rows)
            ok = {d: ok[i] for i, d in enumerate(ids)}
        else:
            ok = {d: bool(r["exact_match"]) for d, r in rows.items()}
        res[task] = {"resp": {d: r["resps"][0][0] for d, r in rows.items()}, "ok": ok,
                     "hash": {d: r.get("prompt_hash") for d, r in rows.items()}}
    return res


def main(a, b):
    A, B = load(a), load(b)
    report, bad = {"a": a, "b": b, "benchmarks": {}}, []
    for task in A:
        if task not in B:
            bad.append(f"{task}: {b} 에 결과 없음"); continue
        x, y = A[task], B[task]
        ids = sorted(set(x["ok"]) & set(y["ok"]))
        same_items = set(x["ok"]) == set(y["ok"]) and all(x["hash"][d] == y["hash"][d] for d in ids)
        sa, sb = sum(x["ok"].values()) / len(x["ok"]), sum(y["ok"].values()) / len(y["ok"])
        r = {"n": len(ids), "score_a": sa, "score_b": sb, "diff": sb - sa, "same_items_and_prompts": same_items,
             "responses_differ": sum(1 for d in ids if x["resp"][d] != y["resp"][d]),
             "correctness_flipped": [d for d in ids if x["ok"][d] != y["ok"][d]]}
        report["benchmarks"][task] = r
        if not same_items:
            bad.append(f"{task}: 문항 또는 프롬프트가 다름")
        if abs(r["diff"]) > TOL_BENCH:
            bad.append(f"{task}: 점수 차이 {r['diff']:+.4f} (허용 ±{TOL_BENCH})")
        print(f"{task:10s} n={r['n']:4d}  A={sa:.4f}  B={sb:.4f}  차이={r['diff']:+.4f}  "
              f"응답 다름={r['responses_differ']}  정오 뒤바뀜={len(r['correctness_flipped'])}")
    bs = report["benchmarks"]
    if bs:
        ma, mb = sum(r["score_a"] for r in bs.values()) / len(bs), sum(r["score_b"] for r in bs.values()) / len(bs)
        report.update({"mean_a": ma, "mean_b": mb, "mean_diff": mb - ma})
        print(f"평균        A={ma:.4f}  B={mb:.4f}  차이={mb - ma:+.4f}")
        if abs(mb - ma) > TOL_MEAN:
            bad.append(f"평균 점수 차이 {mb - ma:+.4f} (허용 ±{TOL_MEAN})")
    report["violations"] = bad
    report["verdict"] = "허용 범위 밖" if bad else "허용 범위 안"
    print(json.dumps(report, ensure_ascii=False))
    print(report["verdict"] + (": " + "; ".join(bad) if bad else ""))
    sys.exit(5 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

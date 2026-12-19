#!/usr/bin/env python3
"""참고용 느슨한 겹침 검사 (2026-12-19). 판정·제외에는 scripts/20_calib_overlap.py(영어 n=50)만 쓴다.
같은 정규화로 영어 평가 문항(gsm8k question, humaneval prompt, mmlu_pro question)의 n=30 글자 n-gram 을
보정 후보 문서와 대조하고, 문항마다 가장 많이 공유한 문서와 공유 n-gram 비율을 적는다 (<출력.tsv>).
<출력>.docs.tsv 에는 n=30 n-gram 을 하나라도 공유한 (문서, 문항, 공유 수) 전부를 적는다.
scripts/20d_build_codemath_calib.py 는 보수적으로 이 문서들도 뺀다 (2026-12-19: orca-math 에 GSM8K 와 같은 틀에
숫자만 다른 문제가 있어서. 예: gsm8k/test/84 ↔ orca_math/train/049885).
  .venv/bin/python -I scripts/20e_loose_overlap.py <후보.jsonl> <출력.tsv>
"""
import json
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module  # noqa: E402

ov = import_module("20_calib_overlap")
N = 30
G = None


def scan(doc):
    did, text = doc
    d = ov.norm(text)
    hit = Counter()
    for i in range(len(d) - N + 1):
        for iid in G.get(d[i:i + N], ()):
            hit[iid] += 1
    return [(iid, did, c) for iid, c in hit.items()]


def main():
    global G
    items = [x for x in ov.load_eval() if x[1] in ("gsm8k", "humaneval", "mmlu_pro")]
    G, total = {}, {}
    for iid, _b, _n, q, _f in items:
        grams = {q[i:i + N] for i in range(len(q) - N + 1)}
        total[iid] = len(grams)
        for g in grams:
            G.setdefault(g, set()).add(iid)
    docs = ov.iter_jsonl(sys.argv[1])
    best, allhits = {}, []
    with Pool(16) as p:
        for part in p.imap(scan, docs, chunksize=256):
            for iid, did, c in part:
                allhits.append((did, iid, c))
                if c > best.get(iid, (0, ""))[0]:
                    best[iid] = (c, did)
    rows = sorted(((iid, did, c, total[iid], c / total[iid]) for iid, (c, did) in best.items()), key=lambda r: -r[4])
    with open(sys.argv[2], "w") as f:
        f.write("eval_item_id\tbest_doc\tshared_ngrams_n30\titem_ngrams\tfrac\n")
        for r in rows:
            f.write("\t".join(map(str, r[:4])) + f"\t{r[4]:.3f}\n")
    with open(Path(sys.argv[2]).with_suffix(".docs.tsv"), "w") as f:
        f.write("doc_id\teval_item_id\tshared_ngrams_n30\n")
        for r in sorted(allhits):
            f.write("\t".join(map(str, r)) + "\n")
    print(sys.argv[1], "docs with any n30 hit:", len({r[0] for r in allhits}), "items with any n30 hit:", len(rows), "frac>=0.5:", sum(r[4] >= 0.5 for r in rows),
          "top:", [(r[0], r[1], round(r[4], 3)) for r in rows[:5]])


if __name__ == "__main__":
    main()

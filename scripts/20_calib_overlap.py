#!/usr/bin/env python3
"""보정 텍스트와 평가 문항의 겹침 검사 (2026-12-17).

평가 문항(data/eval/*.jsonl)은 읽기만 한다. 보정 문서가 평가 문항의 글을 담고 있으면 그 문서를 통째로 뺀다.

정규화: NFKC → casefold → 공백·문장부호·기호·밑줄 제거 (정규식 [\\W_]+ 삭제, 글자와 숫자만 남김).

검사 대상 필드:
  kmmlu     question, A, B, C, D
  mmlu_pro  question, options[*]
  gsm8k     question
  humaneval prompt

기준 (둘 중 하나라도 걸리면 겹침):
  (a) 부분 문자열: 정규화한 질문 본문(question / humaneval 은 prompt)이 정규화한 문서 안에 통째로 있음.
      단 정규화 길이가 SUBSTR_MIN(20)자 미만인 질문은 너무 흔한 문구라 (a)에서 뺀다(건수를 따로 적음).
  (b) 글자 n-gram 공유: 정규화한 필드의 연속 n글자가 정규화한 문서에 있음.
      KMMLU(한국어) n = 30, MMLU-Pro·GSM8K·HumanEval(영어) n = 50.
      필드 길이가 n 미만이면 (b)에서 검사할 n-gram 이 없다.

입력 형식:
  fineweb2 : parquet (열 id, text)  → 문서 ID = id 열
  wikitext : wiki.*.raw             → 맨 윗단 제목 줄(' = 제목 = ')마다 문서 하나. 문서 ID = 'wikitext2_train/<순번>:<제목>'
  jsonl    : 줄마다 {"doc_id": ..., "text": ...} → 줄 하나가 문서 하나 (2026-12-19 추가: 파이썬 표준 라이브러리 코드 후보,
             생성 점검 프롬프트. 입력 형식만 추가했고 정규화·기준·평가 문항 필드는 그대로)

출력: TSV (doc_id, eval_item_id, criterion, n, matched_ngrams, longest_run_chars, phrase) 와 요약 JSON.
겹침이 0건이어도 머리줄만 있는 TSV 를 쓴다.

사용:
  .venv/bin/python -I scripts/20_calib_overlap.py fineweb2 calib/data/fineweb2_kor_Hang_test/000_00000.parquet \
      calib/overlap_fineweb2_kor.tsv
  .venv/bin/python -I scripts/20_calib_overlap.py wikitext data/ppl/wikitext-2-raw/wiki.train.raw \
      calib/overlap_wikitext2_train.tsv
"""
import json
import re
import sys
import time
import unicodedata
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "data" / "eval"
SUBSTR_MIN = 20
N_KO = 30
N_EN = 50
_NONWORD = re.compile(r"[\W_]+")


def norm(s: str) -> str:
    return _NONWORD.sub("", unicodedata.normalize("NFKC", s).casefold())


def load_eval():
    """반환: [(item_id, bench, n, question_norm, [field_norm, ...])]"""
    items = []
    for bench, n in (("kmmlu", N_KO), ("mmlu_pro", N_EN), ("gsm8k", N_EN), ("humaneval", N_EN)):
        with open(EVAL / f"{bench}.jsonl", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if bench == "kmmlu":
                    q, fields = d["question"], [d["question"], d["A"], d["B"], d["C"], d["D"]]
                elif bench == "mmlu_pro":
                    q, fields = d["question"], [d["question"], *d["options"]]
                elif bench == "gsm8k":
                    q, fields = d["question"], [d["question"]]
                else:
                    q, fields = d["prompt"], [d["prompt"]]
                items.append((d["item_id"], bench, n, norm(q), [norm(x) for x in fields]))
    return items


def build_index(items):
    """n 별로 n-gram → 평가 문항 ID 집합."""
    idx = {N_KO: {}, N_EN: {}}
    for iid, _b, n, _q, fields in items:
        for fld in fields:
            for i in range(len(fld) - n + 1):
                idx[n].setdefault(fld[i:i + n], set()).add(iid)
    return idx


# 작업 프로세스 전역 (fork 로 물려받음)
G_ITEMS = None
G_IDX = None


def scan(doc):
    doc_id, text = doc
    d = norm(text)
    hits = {}  # (iid, crit, n) -> list of positions
    for iid, _b, _n, q, _f in G_ITEMS:
        if len(q) >= SUBSTR_MIN:
            p = d.find(q)
            if p >= 0:
                hits[(iid, "a_substring", len(q))] = [(p, p + len(q))]
    for n, table in G_IDX.items():
        for i in range(len(d) - n + 1):
            ids = table.get(d[i:i + n])
            if ids:
                for iid in ids:
                    hits.setdefault((iid, "b_ngram", n), []).append((i, i + n))
    out = []
    for (iid, crit, n), spans in hits.items():
        # 이어지는 구간을 합쳐 가장 긴 구간을 구절로 적는다
        spans.sort()
        runs, (s0, e0) = [], spans[0]
        for s, e in spans[1:]:
            if s <= e0:
                e0 = max(e0, e)
            else:
                runs.append((s0, e0))
                s0, e0 = s, e
        runs.append((s0, e0))
        s, e = max(runs, key=lambda r: r[1] - r[0])
        out.append((doc_id, iid, crit, n, len(spans), e - s, d[s:e][:300]))
    return out


def iter_fineweb(path):
    import pyarrow.parquet as pq
    t = pq.read_table(path, columns=["id", "text"])
    return list(zip(t.column("id").to_pylist(), t.column("text").to_pylist()))


TITLE = re.compile(r"^ = [^=].* = $")


def iter_wikitext(path, prefix="wikitext2_train"):
    docs, cur, title, k = [], [], None, 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if TITLE.match(line.rstrip("\n")):
                if cur and (title is not None or "".join(cur).strip()):
                    docs.append((f"{prefix}/{k:04d}:{title}", "".join(cur)))
                    k += 1
                title, cur = line.strip(" =\n"), [line]
            else:
                cur.append(line)
    if cur:
        docs.append((f"{prefix}/{k:04d}:{title}", "".join(cur)))
    return docs


def iter_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [(d["doc_id"], d["text"]) for d in map(json.loads, f) if d]


def main():
    global G_ITEMS, G_IDX
    kind, src, out_tsv = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    t0 = time.time()
    G_ITEMS = load_eval()
    G_IDX = build_index(G_ITEMS)
    docs = {"fineweb2": iter_fineweb, "wikitext": iter_wikitext, "jsonl": iter_jsonl}[kind](src)
    with Pool(16) as pool:
        res = [r for part in pool.imap(scan, docs, chunksize=64) for r in part]
    res.sort()
    out_tsv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_tsv, "w", encoding="utf-8") as f:
        f.write("doc_id\teval_item_id\tcriterion\tn\tmatched_ngrams\tlongest_run_chars\tphrase_normalized\n")
        for r in res:
            f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    short_q = sum(1 for _i, _b, _n, q, _f in G_ITEMS if len(q) < SUBSTR_MIN)
    summary = {
        "kind": kind,
        "source": str(src.relative_to(ROOT)) if src.is_absolute() and ROOT in src.parents else str(src),
        "docs": len(docs),
        "eval_items": len(G_ITEMS),
        "eval_items_question_shorter_than_substr_min": short_q,
        "ngram_index_sizes": {str(k): len(v) for k, v in G_IDX.items()},
        "criteria": {
            "normalize": "NFKC, casefold, remove [\\W_]+",
            "a_substring": f"normalized question (humaneval: prompt) contained in normalized doc, question length >= {SUBSTR_MIN}",
            "b_ngram": f"shared normalized char n-gram; kmmlu n={N_KO}, mmlu_pro/gsm8k/humaneval n={N_EN}; fields: kmmlu question+A-D, mmlu_pro question+options, gsm8k question, humaneval prompt",
        },
        "overlap_rows": len(res),
        "overlap_docs": sorted({r[0] for r in res}),
        "overlap_eval_items": sorted({r[1] for r in res}),
        "by_criterion": {c: len({r[0] for r in res if r[2] == c}) for c in ("a_substring", "b_ngram")},
        "seconds": round(time.time() - t0, 1),
    }
    with open(out_tsv.with_suffix(".summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "overlap_docs"}, ensure_ascii=False, indent=1))
    print("overlap_docs:", len(summary["overlap_docs"]))


if __name__ == "__main__":
    main()

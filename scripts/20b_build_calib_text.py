#!/usr/bin/env python3
"""보정 텍스트 만들기와 calib/items.json 기록 (2026-12-17).

입력: calib/data/fineweb2_kor_Hang_test/000_00000.parquet (scripts/19_download_calib.sh),
      calib/overlap_fineweb2_kor.tsv, calib/overlap_wikitext2_train.tsv (scripts/20_calib_overlap.py)

걸러내는 순서 (앞에서 걸린 문서는 뒤 기준에 세지 않음):
  1. 평가 문항과 겹친 문서 (overlap tsv 의 doc_id) → 문서 통째로 제외
  2. 글자 수 < MIN_CHARS(200)
  3. 한글 비율 < MIN_HANGUL(0.30). 한글 비율 = (한글 음절 U+AC00–D7A3 + 호환 자모 U+3131–318E) / 공백 아닌 글자 수
나누기: sha256(문서 ID)의 앞 8자리(16진) 정수 % 10 == 0 → heldout(약 10%), 나머지 → calib(약 90%).
순서: parquet 의 행 순서 그대로. 문서 사이는 빈 줄 하나("\n\n"), 문서 끝의 공백·줄바꿈은 지움.

출력: calib/data/ko_web_calib.txt, calib/data/ko_web_heldout.txt, calib/items.json
사용: .venv/bin/python -I scripts/20b_build_calib_text.py
"""
import csv
import datetime
import hashlib
import json
import re
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
PARQ = ROOT / "calib/data/fineweb2_kor_Hang_test/000_00000.parquet"
OV_FW = ROOT / "calib/overlap_fineweb2_kor.tsv"
OV_WT = ROOT / "calib/overlap_wikitext2_train.tsv"
SOURCES = ROOT / "calib/sources.tsv"
OUT_CAL = ROOT / "calib/data/ko_web_calib.txt"
OUT_HELD = ROOT / "calib/data/ko_web_heldout.txt"
ITEMS = ROOT / "calib/items.json"
MIN_CHARS = 200
MIN_HANGUL = 0.30
HELDOUT_MOD = 10
_HANGUL = re.compile(r"[가-힣ㄱ-ㆎ]")
_WS = re.compile(r"\s")


def hangul_ratio(s):
    n = len(_WS.sub("", s))
    return len(_HANGUL.findall(s)) / n if n else 0.0


def split_of(doc_id):
    return "heldout" if int(hashlib.sha256(doc_id.encode()).hexdigest()[:8], 16) % HELDOUT_MOD == 0 else "calib"


def overlap_docs(path):
    with open(path, encoding="utf-8") as f:
        return {r["doc_id"] for r in csv.DictReader(f, delimiter="\t")}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    t = pq.read_table(PARQ, columns=["id", "text"])
    ids, texts = t.column("id").to_pylist(), t.column("text").to_pylist()
    ov = overlap_docs(OV_FW)
    drop = {"overlap": 0, "short": 0, "low_hangul": 0}
    keep = {"calib": [], "heldout": []}
    for i, x in zip(ids, texts):
        if i in ov:
            drop["overlap"] += 1
        elif len(x) < MIN_CHARS:
            drop["short"] += 1
        elif hangul_ratio(x) < MIN_HANGUL:
            drop["low_hangul"] += 1
        else:
            keep[split_of(i)].append((i, x.strip()))
    stats = {}
    for name, out in (("calib", OUT_CAL), ("heldout", OUT_HELD)):
        body = "\n\n".join(x for _i, x in keep[name]) + "\n"
        out.write_text(body, encoding="utf-8")
        stats[name] = {
            "path": str(out.relative_to(ROOT)),
            "docs": len(keep[name]),
            "chars": len(body),
            "bytes": out.stat().st_size,
            "sha256": sha256_file(out),
        }
    with open(SOURCES, encoding="utf-8") as f:
        src = list(csv.DictReader(f, delimiter="\t"))
    fw_ov = json.loads(OV_FW.with_suffix(".summary.json").read_text(encoding="utf-8"))
    wt_ov = json.loads(OV_WT.with_suffix(".summary.json").read_text(encoding="utf-8"))
    method = {
        "script": "scripts/20_calib_overlap.py",
        "normalize": fw_ov["criteria"]["normalize"],
        "a_substring": fw_ov["criteria"]["a_substring"],
        "b_ngram": fw_ov["criteria"]["b_ngram"],
        "eval_files": ["data/eval/kmmlu.jsonl", "data/eval/mmlu_pro.jsonl", "data/eval/gsm8k.jsonl",
                       "data/eval/humaneval.jsonl"],
        "eval_items": fw_ov["eval_items"],
        "action": "overlapping documents are excluded whole",
    }
    fw_source = {
        "dataset": "HuggingFaceFW/fineweb-2",
        "config": "kor_Hang",
        "split": "test",
        "revision": src[0]["revision"],
        "files": [{k: r[k] for k in ("path", "bytes", "sha256", "match")} for r in src],
        "license": "odc-by",
        "approved": "2026-12-17 user approval (kor_Hang test split only)",
    }
    filt = {
        "source_docs": len(ids),
        "excluded_overlap": drop["overlap"],
        "excluded_short_lt_chars": [MIN_CHARS, drop["short"]],
        "excluded_low_hangul_lt_ratio": [MIN_HANGUL, drop["low_hangul"]],
        "hangul_ratio_def": "(U+AC00-D7A3 + U+3131-318E) / non-whitespace chars",
        "split_rule": f"int(sha256(doc_id)[:8], 16) % {HELDOUT_MOD} == 0 -> heldout, else calib",
        "order": "parquet row order; documents joined by one blank line",
        "script": "scripts/20b_build_calib_text.py",
    }
    overlap_fw = {"result_tsv": str(OV_FW.relative_to(ROOT)), "docs_checked": fw_ov["docs"],
                  "overlap_docs": len(fw_ov["overlap_docs"]), "overlap_rows": fw_ov["overlap_rows"]}
    items = {
        "created": datetime.date.today().isoformat(),
        "note": "Calibration (router usage statistics) data only. Never used for training. "
                "Evaluation items (data/eval/, results/eval_items.json) are not part of any bundle.",
        "overlap_method": method,
        "bundles": [
            {
                "name": "ko_web_calib",
                "use": "calib (expert usage statistics)",
                **stats["calib"],
                "source": fw_source,
                "filter": filt,
                "overlap_check": overlap_fw,
                "doc_ids": [i for i, _x in keep["calib"]],
            },
            {
                "name": "ko_web_heldout",
                "use": "heldout (KL divergence comparison of pruning candidates; not used for statistics)",
                **stats["heldout"],
                "source": fw_source,
                "filter": filt,
                "overlap_check": overlap_fw,
                "doc_ids": [i for i, _x in keep["heldout"]],
            },
            {
                "name": "wikitext2_train",
                "use": "calib (expert usage statistics; first 1,048,576 tokens, "
                       "logs/expert_usage_wikitext2_train_20261217_134017.log)",
                "path": "data/ppl/wikitext-2-raw/wiki.train.raw",
                "bytes": (ROOT / "data/ppl/wikitext-2-raw/wiki.train.raw").stat().st_size,
                "sha256": sha256_file(ROOT / "data/ppl/wikitext-2-raw/wiki.train.raw"),
                "source": {"dataset": "WikiText-2 raw (wikitext-2-raw-v1)", "split": "train",
                           "download": "https://huggingface.co/datasets/ggml-org/ci/resolve/main/wikitext-2-raw-v1.zip",
                           "script": "scripts/13_download_wikitext2.sh", "license": "CC BY-SA 3.0"},
                "related": "wiki.test.raw (same dataset, test split) is used for perplexity / KL auxiliary metrics, "
                           "not for statistics",
                "doc_id_rule": "one document per top-level heading line ' = Title = '; id = wikitext2_train/<index>:<title>",
                "overlap_check": {"result_tsv": str(OV_WT.relative_to(ROOT)), "docs_checked": wt_ov["docs"],
                                  "overlap_docs": len(wt_ov["overlap_docs"]),
                                  "overlap_rows": wt_ov["overlap_rows"],
                                  "note": "checked after use (statistics already collected 2026-12-17)"},
                "doc_ids": [d for d in _wikitext_ids()],
            },
        ],
    }
    ITEMS.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"drop": drop, "stats": stats}, ensure_ascii=False, indent=1))


def _wikitext_ids():
    title = re.compile(r"^ = [^=].* = $")
    k, out = 0, []
    # scripts/20_calib_overlap.py 의 iter_wikitext 와 같은 번호 (첫 제목 앞의 빈 줄은 문서로 세지 않음)
    with open(ROOT / "data/ppl/wikitext-2-raw/wiki.train.raw", encoding="utf-8") as f:
        for line in f:
            if title.match(line.rstrip("\n")):
                out.append(f"wikitext2_train/{k:04d}:{line.strip(' =' + chr(10))}")
                k += 1
    return out


if __name__ == "__main__":
    main()

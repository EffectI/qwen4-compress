#!/usr/bin/env python3
"""언어 가설 1단계 표본 만들기 (LANG_PROTOCOL.md 3장) (2026-12-24). GPU 안 씀.

세 묶음을 글 단위로 길이를 맞춰 만든다. 새로 받는 파일은 없다.
  KW  한국어 위키: FineWeb-2 kor_Hang test 의 ko.wikipedia.org / ko.m.wikipedia.org 문서
  KN  한국어 웹  : 같은 파일에서 주소(호스트)에 wiki 가 없는 문서
  EW  영어 위키  : WikiText-2 train 문서
KW 글 i 의 길이 L_i = min(토큰 수, 2048). KN, EW 는 시드로 섞은 순서에서 아직 쓰지 않았고 토큰 수가 L_i 이상인 첫 글을 골라 앞 L_i 토큰만 쓴다.
토큰화는 기존 통계와 같은 도구(llama-tokdump: common_tokenize)로 한다.

  .venv/bin/python -I scripts/86_lang_step1_samples.py

출력
  calib/lang_step1/samples.json              글 ID·길이·원본 해시 (Git 올림)
  calib/data/lang_step1/<묶음>_<번호>.jsonl  수집 도구 입력 {"id", "ids"} 한 줄 (Git 제외)
"""
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlparse

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
PARQ = ROOT / "calib/data/fineweb2_kor_Hang_test/000_00000.parquet"
WIKI = ROOT / "data/ppl/wikitext-2-raw/wiki.train.raw"
MODEL = ROOT / "models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
TOKDUMP = ROOT / "tools/moe-stats/bin/llama-tokdump"
OVERLAP = {"fineweb2_kor": ROOT / "calib/overlap_fineweb2_kor.tsv", "wikitext2_train": ROOT / "calib/overlap_wikitext2_train.tsv"}
OUT = ROOT / "calib/data/lang_step1"
MAN = ROOT / "calib/lang_step1/samples.json"
CHUNK, SEED = 2048, 20261224
MIN_CHARS, MIN_HANGUL, HELDOUT_MOD = 200, 0.30, 10  # scripts/20b_build_calib_text.py 와 같은 값
WIKI_HOSTS = ("ko.wikipedia.org", "ko.m.wikipedia.org")
NAMESPACES = ("특수", "토론", "사용자", "사용자토론", "위키백과", "위키백과토론", "분류", "분류토론", "파일", "파일토론",
              "틀", "틀토론", "도움말", "도움말토론", "포털", "포털토론", "미디어위키", "모듈")
_HANGUL, _WS = re.compile(r"[가-힣ㄱ-ㆎ]"), re.compile(r"\s")
_TITLE = re.compile(r"^ = [^=].* = $")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 24):
            h.update(b)
    return h.hexdigest()


def hangul_ratio(s):
    n = len(_WS.sub("", s))
    return len(_HANGUL.findall(s)) / n if n else 0.0


def heldout(doc_id):
    return int(hashlib.sha256(doc_id.encode()).hexdigest()[:8], 16) % HELDOUT_MOD == 0


def overlap_ids(p):
    with open(p, encoding="utf-8") as f:
        return {r["doc_id"] for r in csv.DictReader(f, delimiter="\t")}


def korean():
    t = pq.read_table(PARQ, columns=["id", "text", "url"]).to_pydict()
    ov = overlap_ids(OVERLAP["fineweb2_kor"])
    kw, kn, seen = [], [], set()
    n = {"docs": len(t["id"]), "wiki_pages": 0, "wiki_filtered": 0, "wiki_namespace": 0, "wiki_duplicate_title": 0}
    for i, x, u in zip(t["id"], t["text"], t["url"]):
        host = urlparse(u).netloc.lower()
        wiki = host in WIKI_HOSTS
        n["wiki_pages"] += wiki
        if i in ov or len(x) < MIN_CHARS or hangul_ratio(x) < MIN_HANGUL or heldout(i):
            n["wiki_filtered"] += wiki
            continue
        if wiki:
            title = unquote(urlparse(u).path).removeprefix("/wiki/")
            if ":" in title and title.split(":", 1)[0].replace("_", "") in NAMESPACES:
                n["wiki_namespace"] += 1
            elif title in seen:
                n["wiki_duplicate_title"] += 1
            else:
                seen.add(title)
                kw.append({"id": i, "text": x.strip(), "url": u, "title": title})
        elif "wiki" not in host:
            kn.append({"id": i, "text": x.strip(), "url": u})
    n["kw"], n["kn_candidates"] = len(kw), len(kn)
    return kw, kn, n


def english():
    ov = overlap_ids(OVERLAP["wikitext2_train"])
    docs, cur = [], None
    with open(WIKI, encoding="utf-8") as f:
        for line in f:
            if _TITLE.match(line.rstrip("\n")):
                cur = {"id": f"wikitext2_train/{len(docs):04d}:{line.strip(' =' + chr(10))}", "lines": []}
                docs.append(cur)
            if cur is not None:
                cur["lines"].append(line)
    out = [{"id": d["id"], "text": "".join(d["lines"]).strip()} for d in docs]
    return [d for d in out if d["id"] not in ov]


def count_tokens(docs, name):
    src, dst = OUT / f"_{name}.jsonl", OUT / f"_{name}.tok.jsonl"
    src.write_text("".join(json.dumps({"id": d["id"], "text": d["text"]}, ensure_ascii=False) + "\n" for d in docs), encoding="utf-8")
    subprocess.run([TOKDUMP, MODEL, "jsonl", src, dst], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rows = [json.loads(x) for x in dst.read_text(encoding="utf-8").splitlines()]
    if [r["id"] for r in rows] != [d["id"] for d in docs]:
        sys.exit(f"{name}: 토큰 수 파일의 글 순서가 다름")
    src.unlink(); dst.unlink()
    return [r["n_tok"] for r in rows]


def tokenize(tag, text):
    a, b = OUT / f"_{tag}.txt", OUT / f"_{tag}.bin"
    a.write_text(text, encoding="utf-8")
    subprocess.run([TOKDUMP, MODEL, "txt", a, b], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ids = np.fromfile(b, dtype="<i4").tolist()
    a.unlink(); b.unlink()
    return ids


def match(lengths, ntok, stream):
    order = np.random.default_rng([SEED, stream]).permutation(len(ntok)).tolist()
    pick = []
    for L in lengths:
        j = next((j for j in order if ntok[j] >= L), None)
        if j is None:
            sys.exit(f"길이 {L} 이상인 글이 모자람")
        order.remove(j)
        pick.append(j)
    return pick


def main():
    if MAN.exists():
        sys.exit(f"이미 있음: {MAN.relative_to(ROOT)} (덮어쓰지 않음)")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    MAN.parent.mkdir(parents=True, exist_ok=True)
    kw, kn, counts = korean()
    ew = english()
    counts["ew_candidates"] = len(ew)
    L = [min(n, CHUNK) for n in count_tokens(kw, "KW")]
    pick = {"KW": list(range(len(kw))),
            "KN": match(L, count_tokens(kn, "KN"), 1),
            "EW": match(L, count_tokens(ew, "EW"), 2)}
    pool = {"KW": kw, "KN": kn, "EW": ew}
    groups = {}
    for g, js in pick.items():
        rows = []
        with ThreadPoolExecutor(8) as ex:
            toks = list(ex.map(lambda t: tokenize(f"{g}_{t[0]:03d}", pool[g][t[1]]["text"]), enumerate(js)))
        for i, j in enumerate(js):
            d = pool[g][j]
            ids = toks[i][:L[i]]
            if len(ids) != L[i]:
                sys.exit(f"{g} {i}: 토큰 {len(ids)}개, 필요 {L[i]}개")
            p = OUT / f"{g}_{i:03d}.jsonl"
            p.write_text(json.dumps({"id": d["id"], "ids": ids}) + "\n", encoding="utf-8")
            rows.append({"i": i, "doc_id": d["id"], **({"url": d["url"]} if "url" in d else {}),
                         "n_tokens": len(ids), "input_sha256": sha(p)})
        if len({r["doc_id"] for r in rows}) != len(rows):
            sys.exit(f"{g}: 같은 글이 두 번 들어감")
        groups[g] = {"n_docs": len(rows), "n_tokens": sum(r["n_tokens"] for r in rows), "docs": rows}
    MAN.write_text(json.dumps({
        "protocol": "LANG_PROTOCOL.md 3장", "script": "scripts/86_lang_step1_samples.py", "seed": SEED, "chunk": CHUNK,
        "use": "expert usage statistics only; not used for training or for choosing which experts to prune",
        "eval_items_used": False,
        "sources": {str(p.relative_to(ROOT)): sha(p) for p in (PARQ, WIKI)},
        "overlap_check": "subset of documents already checked against evaluation items: calib/overlap_fineweb2_kor.*, calib/overlap_wikitext2_train.*",
        "counts": counts, "groups": groups}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False))
    print({g: (v["n_docs"], v["n_tokens"]) for g, v in groups.items()})


if __name__ == "__main__":
    main()

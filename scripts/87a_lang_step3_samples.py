#!/usr/bin/env python3
"""언어 가설 3단계(사용량) 표본 만들기: 언어 30개 고르기와 FLORES-200 글 묶기 (LANG_PROTOCOL.md 9장) (2026-12-24). GPU 안 씀.

입력
  calib/lang_step3/cc_languages_2025.csv     Common Crawl 언어 통계의 2025년 수집분 (출처·해시: calib/lang_step3/sources.json)
  calib/lang_step3/fineweb2_sizes.csv        FineWeb-2 카드의 언어별 크기 표
  calib/data/flores200/                      FLORES-200 (scripts/87_download_flores200.sh)
고르는 규칙은 main() 앞의 상수에 있다. 전문가 사용량은 쓰지 않는다.

  .venv/bin/python -I scripts/87a_lang_step3_samples.py

출력
  calib/lang_step3/samples.json                 언어 목록과 대신값(proxy), 글 묶음, 토큰 수, 입력 해시 (Git 올림)
  calib/data/lang_step3/<언어>_<묶음>.jsonl     측정 도구 입력 {"id", "text"} (Git 제외)
"""
import csv
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "calib/lang_step3"
OUT = ROOT / "calib/data/lang_step3"
MAN = D / "samples.json"
MODEL = ROOT / "models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
TOKDUMP = ROOT / "tools/moe-stats/bin/llama-tokdump"
SEED, FOLDS = 20261224, 10

# 웹 비율 단계: Lai 외 2023(arXiv 2304.05613)이 Common Crawl 비율로 나눈 기준 (>1%, >0.1%, >0.01%, 그 아래)
TIERS = (("H", 1.0), ("M", 0.1), ("L", 0.01), ("X", 0.0))
# 칸(글자 × 단계)마다 뽑을 수. 합 30
QUOTA = {("Latn", "H"): 4, ("Latn", "M"): 4, ("Latn", "L"): 4, ("Latn", "X"): 4,
         ("other", "H"): 3, ("other", "M"): 4, ("other", "L"): 4, ("other", "X"): 3}
NAMED = ("eng_Latn", "zho_Hans", "jpn_Jpan", "kor_Hang", "lit_Latn")  # 사용자에게 먼저 말한 다섯 언어는 꼭 넣는다
# Common Crawl(ISO 639-3 거대언어 코드) → FLORES-200 의 표준 변이. 코드가 같은 언어는 그대로 잇는다.
MACRO = {"ara": "arb_Arab", "zho": "zho_Hans", "fas": "pes_Arab", "nor": "nob_Latn", "msa": "zsm_Latn", "aze": "azj_Latn",
         "sqi": "als_Latn", "lav": "lvs_Latn", "mon": "khk_Cyrl", "uzb": "uzn_Latn", "swa": "swh_Latn", "nep": "npi_Deva",
         "ori": "ory_Orya", "pus": "pbt_Arab", "mlg": "plt_Latn", "orm": "gaz_Latn", "kur": "kmr_Latn", "yid": "ydd_Hebr",
         "que": "quy_Latn", "aym": "ayr_Latn"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cc_share():
    """2025년 수집 전체에서 언어마다 페이지 수의 비율(%)."""
    pages, total = {}, 0
    with open(D / "cc_languages_2025.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n = int(r["pages"])
            total += n
            pages[r["primary_language"]] = pages.get(r["primary_language"], 0) + n
    return {k: 100 * v / total for k, v in pages.items() if not k.startswith("<")}


def flores_dir():
    hits = sorted((ROOT / "calib/data/flores200").rglob("eng_Latn.dev"))
    if len(hits) != 1:
        sys.exit(f"FLORES-200 dev 폴더를 하나로 정할 수 없음: {hits}")
    return hits[0].parent


def tier(share):
    return next(t for t, lo in TIERS if share > lo)


def choose(share, codes):
    by_iso = {}
    for c in codes:
        by_iso.setdefault(c[:3], []).append(c)
    cand = {}
    for iso, s in share.items():
        c = MACRO.get(iso) or (by_iso[iso][0] if len(by_iso.get(iso, [])) == 1 else None)  # 문자가 둘 이상이면 뺀다
        if c in codes and s > 0:
            cand[c] = {"cc_code": iso, "cc_share_pct": s, "tier": tier(s), "script": c[4:], "group": "Latn" if c.endswith("Latn") else "other"}
    rng = np.random.default_rng([SEED, 3])
    picked = []
    for (g, t), k in QUOTA.items():
        pool = sorted(c for c, v in cand.items() if (v["group"], v["tier"]) == (g, t))
        fixed = [c for c in NAMED if c in pool]
        rest = [c for c in pool if c not in fixed]
        need = k - len(fixed)
        if need > len(rest):
            sys.exit(f"칸 {g}/{t}: 후보 {len(pool)}개로 {k}개를 채울 수 없음")
        picked += fixed + [rest[i] for i in sorted(rng.permutation(len(rest))[:need].tolist())]
    if missing := set(NAMED) - set(picked):
        sys.exit(f"꼭 넣을 언어가 빠짐: {missing}")
    return picked, cand


def main():
    if MAN.exists():
        sys.exit(f"이미 있음: {MAN.relative_to(ROOT)} (덮어쓰지 않음)")
    dev = flores_dir()
    codes = {p.stem: p for p in dev.glob("*.dev")}
    share = cc_share()
    picked, cand = choose(share, set(codes))
    if len(picked) != 30 or len(set(picked)) != 30:
        sys.exit(f"언어 수가 30이 아님: {len(picked)}")

    # 글 = 메타데이터에서 URL 이 같은 연속된 문장. 모든 언어에서 같은 줄 번호가 같은 문장이다.
    with open(dev.parent / "metadata_dev.tsv", encoding="utf-8") as f:
        urls = [r["URL"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)]
    arts = []
    for i, u in enumerate(urls):
        if arts and urls[i - 1] == u:
            arts[-1].append(i)
        else:
            arts.append([i])

    OUT.mkdir(parents=True, exist_ok=True)
    if any(OUT.iterdir()):
        sys.exit(f"{OUT.relative_to(ROOT)} 가 비어 있지 않음")

    def build(c):
        lines = codes[c].read_text(encoding="utf-8").split("\n")
        if lines[-1] == "":
            lines.pop()
        if len(lines) != len(urls) or any(not x.strip() for x in lines):
            sys.exit(f"{c}: 줄 수 {len(lines)} ≠ {len(urls)} 이거나 빈 줄이 있음")
        docs = [json.dumps({"id": f"a{j:03d}", "text": "\n".join(lines[i].strip() for i in a)}, ensure_ascii=False) + "\n" for j, a in enumerate(arts)]
        one, t = OUT / f"_{c}.jsonl", OUT / f"_{c}.tok"   # 토큰 수는 언어마다 한 번에 센다
        one.write_text("".join(docs), encoding="utf-8")
        subprocess.run([TOKDUMP, MODEL, "jsonl", one, t], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ntok = [json.loads(x)["n_tok"] for x in t.read_text().splitlines()]
        one.unlink(); t.unlink()
        if len(ntok) != len(docs):
            sys.exit(f"{c}: 토큰을 센 글 수가 다름")
        folds = []
        for k in range(FOLDS):
            p = OUT / f"{c}_{k}.jsonl"
            p.write_text("".join(docs[k::FOLDS]), encoding="utf-8")
            n = ntok[k::FOLDS]
            folds.append({"n_docs": len(n), "n_tokens": sum(n), "max_tokens": max(n), "input_sha256": sha(p)})
        return {"chars": sum(len(x.strip()) for x in lines), "n_tokens": sum(f["n_tokens"] for f in folds), "source_sha256": sha(codes[c]), "folds": folds}

    with ThreadPoolExecutor(8) as ex:
        built = dict(zip(picked, ex.map(build, picked)))
    if worst := [c for c in picked if max(f["max_tokens"] for f in built[c]["folds"]) > 2048]:
        sys.exit(f"2,048토큰을 넘는 글이 있음: {worst}")

    with open(D / "fineweb2_sizes.csv", encoding="utf-8") as f:
        fw = {r["subset"]: float(r["utf8_gb"]) for r in csv.DictReader(f)}
    fw_code = {"zho_Hans": "cmn_Hani", "pes_Arab": "fas_Arab", "azj_Latn": "azj_Latn", "als_Latn": "als_Latn"}
    # 측정 순서는 시드로 섞는다 (웹 비율과 순서가 나란하지 않게)
    order = [picked[i] for i in np.random.default_rng([SEED, 4]).permutation(30)]
    langs = {c: {**cand[c], "fineweb2_utf8_gb": fw.get(fw_code.get(c, c)), "tokens_vs_english": built[c]["n_tokens"] / built["eng_Latn"]["n_tokens"],
                 **built[c]} for c in order}
    MAN.write_text(json.dumps({
        "protocol": "LANG_PROTOCOL.md 9장", "script": "scripts/87a_lang_step3_samples.py", "seed": SEED, "folds": FOLDS,
        "use": "expert usage statistics only; not used for training or for choosing which experts to prune", "eval_items_used": False,
        "source": {"dataset": "FLORES-200 dev", "n_sentences": len(urls), "n_articles": len(arts), "doc": "consecutive sentences with the same URL, joined by newline"},
        "proxy_sources": json.loads((D / "sources.json").read_text(encoding="utf-8")),
        "candidates": {c: {k: v[k] for k in ("cc_share_pct", "tier", "group")} for c, v in sorted(cand.items())},
        "quota": {f"{g}/{t}": k for (g, t), k in QUOTA.items()}, "order": order, "languages": langs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"글 {len(arts)}개, 문장 {len(urls)}개, 후보 언어 {len(cand)}개, 전체 {sum(v['n_tokens'] for v in langs.values()):,}토큰")
    for c in sorted(langs, key=lambda c: -langs[c]["cc_share_pct"]):
        v = langs[c]
        print(f"{c}  {v['tier']}  웹 {v['cc_share_pct']:.4f}%  토큰 {v['n_tokens']:,} (영어의 {v['tokens_vs_english']:.2f}배)")


if __name__ == "__main__":
    main()

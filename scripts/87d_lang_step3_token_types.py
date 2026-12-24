#!/usr/bin/env python3
"""언어 가설 3단계: 언어마다 토큰이 얼마나 다양한지 센다 (LANG_PROTOCOL.md 9.6) (2026-12-24, 결과를 열기 전에 추가). GPU 안 씀.

토큰 종류 수 = exp(토큰 번호 분포의 엔트로피). 같은 토큰 몇 개만 되풀이해서 쓰는 언어일수록 작다.
전문가는 토큰마다 고르므로, 토큰 종류가 적으면 자료의 양과 관계없이 전문가가 몰려 보일 수 있다. T2 의 공변량으로 쓴다.
입력은 측정에 쓴 글 281개(calib/data/lang_step3/<언어>_<묶음>.jsonl)이고, 글 번호 순서대로 빈 줄로 이어 한 번에 토큰으로 바꾼다.

  .venv/bin/python -I scripts/87d_lang_step3_token_types.py
출력: calib/lang_step3/token_types.json
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "calib/lang_step3/samples.json"
IN = ROOT / "calib/data/lang_step3"
OUT = ROOT / "calib/lang_step3/token_types.json"
MODEL = ROOT / "models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
TOKDUMP = ROOT / "tools/moe-stats/bin/llama-tokdump"


def main():
    if OUT.exists():
        sys.exit(f"이미 있음: {OUT.relative_to(ROOT)} (덮어쓰지 않음)")
    man = json.loads(MAN.read_text(encoding="utf-8"))

    def count(c):
        docs = {}
        for k in range(man["folds"]):
            for line in (IN / f"{c}_{k}.jsonl").read_text(encoding="utf-8").splitlines():
                d = json.loads(line)
                docs[d["id"]] = d["text"]
        if len(docs) != man["source"]["n_articles"]:
            sys.exit(f"{c}: 글 수가 다름 {len(docs)}")
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "in.txt", Path(t) / "out"
            src.write_text("\n\n".join(docs[i] for i in sorted(docs)), encoding="utf-8")
            subprocess.run([TOKDUMP, MODEL, "txt", src, dst], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ids = np.fromfile(dst, dtype=np.int32)
        if abs(len(ids) - man["languages"][c]["n_tokens"]) > 2 * len(docs):   # 글 사이의 빈 줄만큼만 다를 수 있다
            sys.exit(f"{c}: 토큰 수가 표본 정의와 다름 ({len(ids)} / {man['languages'][c]['n_tokens']})")
        n = np.unique(ids, return_counts=True)[1]
        p = n / n.sum()
        return {"n_tokens_joined": int(n.sum()), "n_distinct": int(len(n)), "exp_entropy": float(np.exp(-(p * np.log(p)).sum()))}

    with ThreadPoolExecutor(4) as ex:
        res = dict(zip(man["order"], ex.map(count, man["order"])))
    OUT.write_text(json.dumps({"script": "scripts/87d_lang_step3_token_types.py", "definition": "exp(entropy) of the token-id distribution over all 281 articles", "languages": res},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for c in sorted(res, key=lambda c: res[c]["exp_entropy"]):
        print(f"{c}  종류 수 {res[c]['exp_entropy']:.0f}  (서로 다른 토큰 {res[c]['n_distinct']:,}개, 전체 {res[c]['n_tokens_joined']:,})")


if __name__ == "__main__":
    main()

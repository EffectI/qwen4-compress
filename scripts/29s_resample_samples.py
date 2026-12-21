#!/usr/bin/env python3
"""논문 재표집 표본 R1~R3 정의 (PAPER_PROTOCOL.md 3장, 8장 변경 기록 2번째 줄) (2026-12-21). GPU 안 씀.

분야마다 원래 통계에 쓴 보정 글 전체(보류분 heldout 제외)를 원래 통계와 같은 수집 단위로 나눈다.
  일반 글 e, k, c : 파일 전체를 llama-moe-stats 와 같은 방식으로 토큰화(scripts/29r_tokenize_calib.sh)하고 2,048토큰 조각으로
                    자른다 (끝의 2,048 미만 나머지는 원래 도구처럼 버림). 단위 ID = 원래 도구의 시퀀스 ID 꼴 tok[a:b).
  채팅 꼴 qc, mc  : jsonl 줄(대화) 하나 = 단위 하나. 토큰 수는 원래 도구처럼 2,048에서 자른 값. 토큰이 0인 줄은 원래 도구처럼 뺀다.
섞기: numpy.random.default_rng(1).permutation(단위 수) 한 번. 섞은 순서의 앞에서부터 R1, R2, R3 에 262,144토큰씩 차례로 채운다.
  조각 단위는 128개씩 정확히 262,144토큰. 문서 단위는 원래 도구(--ms-max-tokens)와 같은 규칙: 다음 문서를 넣으면 262,144를 넘으면
  그 벌을 닫고, 그 문서부터 다음 벌을 채운다. 세 벌은 서로 겹치지 않는다. 평가 문항은 쓰지 않는다.

  .venv/bin/python -I scripts/29s_resample_samples.py

출력
  calib/resample/R<i>.json                  벌마다 분야별 단위 ID·토큰 수·원본 파일 해시 (Git 올림)
  calib/data/resample/R<i>_<qc|mc>.jsonl    채팅 꼴 분야의 원래 줄을 섞은 순서대로 (수집 도구 입력, Git 제외)
  calib/data/resample/R<i>_<e|k|c>.ids.jsonl 일반 글 분야의 조각 토큰 ID (줄마다 {"id": "tok[a:b)", "ids": [...]}, Git 제외)
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TOK = ROOT / "calib/data/resample"
MAN = ROOT / "calib/resample"
CHUNK, NTOK, SEED = 2048, 262144, 1
SRC = {
    "e": ("txt", "data/ppl/wikitext-2-raw/wiki.train.raw", "wikitext2_train", 2505800),
    "k": ("txt", "calib/data/ko_web_calib.txt", "ko_web_calib", 23659742),
    "c": ("txt", "calib/data/code_py_calib.txt", "code_py_calib", 2267977),
    "qc": ("jsonl", "calib/data/codeqa_chat_calib.jsonl", "codeqa_chat_calib", None),
    "mc": ("jsonl", "calib/data/math_orca_chat_calib.jsonl", "math_orca_chat_calib", None),
}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


def main():
    MAN.mkdir(parents=True, exist_ok=True)
    sets = {i: {} for i in (1, 2, 3)}
    for g, (fmt, path, bundle, nsrc) in SRC.items():
        if fmt == "txt":
            toks = np.fromfile(TOK / f"{g}.bin", dtype="<i4")
            if len(toks) != nsrc:
                sys.exit(f"{g}: 토큰 수 {len(toks)} ≠ 원래 통계 source_tokens {nsrc}")
            nu = len(toks) // CHUNK
            units = [(f"tok[{c * CHUNK}:{(c + 1) * CHUNK})", CHUNK, c) for c in range(nu)]
        else:
            rows = [json.loads(x) for x in (TOK / f"{g}.tok.jsonl").read_text().splitlines()]
            units = [(r["id"], min(r["n_tok"], CHUNK), r["line"]) for r in rows if r["n_tok"] > 0]
            if len({u[0] for u in units}) != len(units):
                sys.exit(f"{g}: 문서 ID 중복")
        perm = np.random.default_rng(SEED).permutation(len(units))
        pos, avail = 0, sum(units[j][1] for j in perm)
        for i in (1, 2, 3):
            tot, pick = 0, []
            while pos < len(perm) and tot + units[perm[pos]][1] <= NTOK:
                pick.append(int(perm[pos])); tot += units[perm[pos]][1]; pos += 1
            # 단위가 바닥나서 멈췄으면(다음 단위가 안 들어가서 멈춘 것이 아니면) 글이 모자란 것
            if (pos >= len(perm) and tot != NTOK) or (fmt == "txt" and tot != NTOK):
                sys.exit(f"{g}: 글이 모자라 R{i} 을 채우지 못함 (합 {tot}, 단위 {len(units)}, 전체 {avail}) — 멈춤")
            sets[i][g] = {"format": fmt, "pick": pick, "units": units, "tokens": tot}
        print(f"{g}: 단위 {len(units)}, 전체 {avail} 토큰, 세 벌에 쓴 단위 {pos}")

    for i in (1, 2, 3):
        doc = {"set": f"R{i}", "protocol": "PAPER_PROTOCOL.md 3장 R1~R3, 8장 (2026-12-21)", "created": "2026-12-21",
               "script": "scripts/29s_resample_samples.py", "tokenizer": "tools/moe-stats/bin/llama-tokdump (scripts/moe_stats/tokdump.cpp): "
               "llama-moe-stats 와 같은 common_tokenize 인자 (txt: add_special=false, parse_special=false; jsonl: true, true)",
               "tokenizer_model": "models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf (vocab)",
               "shuffle": f"numpy.random.default_rng({SEED}).permutation(n_units), once per domain; R1, R2, R3 filled in order",
               "target_tokens": NTOK, "chunk": CHUNK, "eval_items_used": False,
               "overlap_check": "subset of calib bundles already checked against evaluation items (calib/items.json bundles, calib/overlap_*)",
               "domains": {}}
        for g, s in sets[i].items():
            fmt, path, bundle, _ = SRC[g]
            ids = [s["units"][j][0] for j in s["pick"]]
            ntk = [s["units"][j][1] for j in s["pick"]]
            other = [x for x in (1, 2, 3) if x != i]
            for o in other:
                assert not set(s["pick"]) & set(sets[o][g]["pick"])
            d = {"format": fmt, "source_file": path, "source_sha256": sha(ROOT / path), "calib_bundle": bundle,
                 "unit": "2048-token chunk of the whole-file tokenization" if fmt == "txt" else "one jsonl line (conversation), truncated at 2048 tokens",
                 "n_units_total": len(s["units"]), "n_units": len(ids), "n_tokens": s["tokens"],
                 "unit_ids": ids, "unit_tokens": ntk}
            if fmt == "jsonl":
                d["source_lines"] = [s["units"][j][2] for j in s["pick"]]
                lines = (ROOT / path).read_text().split("\n")
                out = TOK / f"R{i}_{g}.jsonl"
                out.write_text("".join(lines[ln - 1] + "\n" for ln in d["source_lines"]))
                for ln, uid in zip(d["source_lines"], ids):
                    j = json.loads(lines[ln - 1])
                    assert (j["id"] if isinstance(j.get("id"), str) else None) == uid, (g, ln)
                d["tool_input"] = str(out.relative_to(ROOT)); d["tool_input_sha256"] = sha(out)
            else:
                toks = np.fromfile(TOK / f"{g}.bin", dtype="<i4")
                out = TOK / f"R{i}_{g}.ids.jsonl"
                with out.open("w") as f:
                    for j in s["pick"]:
                        c = s["units"][j][2]
                        f.write(json.dumps({"id": s["units"][j][0], "ids": toks[c * CHUNK:(c + 1) * CHUNK].tolist()}) + "\n")
                d["tool_input"] = str(out.relative_to(ROOT)); d["tool_input_sha256"] = sha(out)
                d["token_file"] = f"calib/data/resample/{g}.bin"; d["token_file_sha256"] = sha(TOK / f"{g}.bin")
            doc["domains"][g] = d
        p = MAN / f"R{i}.json"
        p.write_text(json.dumps(doc, ensure_ascii=False) + "\n")
        print(f"R{i}: " + ", ".join(f"{g} {d['n_units']}단위 {d['n_tokens']}토큰" for g, d in doc["domains"].items()) + f"  sha256 {sha(p)}")


if __name__ == "__main__":
    main()

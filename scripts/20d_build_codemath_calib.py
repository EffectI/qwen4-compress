#!/usr/bin/env python3
"""수학·코드 문답 보정 글 만들기 (2026-12-19, 사용자 승인으로 받은 3종: scripts/19b_download_calib_code_math.sh,
calib/downloads_20261219.tsv).

  .venv/bin/python -I scripts/20d_build_codemath_calib.py candidates
      → calib/data/cand_orca_math.jsonl, cand_mbpp.jsonl, cand_codesearchnet.jsonl  (겹침 검사 입력, 쓰는 필드 전부)
  .venv/bin/python -I scripts/20_calib_overlap.py jsonl calib/data/cand_<이름>.jsonl calib/overlap_<이름>.tsv   (셋 다)
  .venv/bin/python -I scripts/20d_build_codemath_calib.py build
      → calib/data/math_orca_{calib,heldout}.txt        수학, 일반 글: "문제\\n\\n풀이", 문서 사이 빈 줄 하나
        calib/data/math_orca_chat_calib.jsonl           수학, 채팅 꼴: 같은 문서를 모델 채팅 템플릿(user=문제, assistant=풀이)으로
        calib/data/codeqa_{calib,heldout}.txt           코드 문답, 일반 글: MBPP "문제\\n\\n코드" + CodeSearchNet 함수 원문
        calib/data/codeqa_chat_calib.jsonl              코드 문답, 채팅 꼴 (아래)
        calib/items.json·calib/sources.tsv 에 항목 추가 (같은 이름은 바꿔 씀)

문서와 ID
  orca_math : train parquet 의 행 하나 = 문서. ID = orca_math/train/<행 번호 6자리>.  글 = question + "\\n\\n" + answer
  mbpp      : full/{train,validation,test,prompt} 의 문제 하나 = 문서 (sanitized 는 full 의 부분집합이라 쓰지 않음).
              MBPP 는 이 실험의 평가 벤치마크가 아니므로 네 분할을 모두 후보로 둔다. ID = mbpp/full/<분할>/<task_id>.
              글 = text + "\\n\\n" + code (\\r\\n → \\n). 채팅 꼴 user = text + " Your code should pass this test:\\n" + test_list[0]
  codesearchnet : python test parquet 의 함수 하나 = 문서. ID = func_code_url. 글 = whole_func_string.
              채팅 꼴은 textwrap.dedent 한 함수가 ast.parse 되고 첫 문장이 docstring 인 것만: user = HumanEval 꼴 지시문 +
              ```python (def 줄부터 docstring 끝까지)```, assistant = ```python (함수 전체)```. 조건에 안 맞으면 채팅 꼴에서만 뺀다.
  채팅 꼴의 assistant: MBPP·CodeSearchNet 모두 "```python\\n<코드>\\n```". 수학은 풀이 원문.
  채팅 템플릿: UD-Q4_K_XL GGUF 의 tokenizer.chat_template 을 jinja2 로 enable_thinking=False 로 렌더링
              (= "<|im_start|>system\\nReasoning effort is set to off.<|im_end|>\\n<|im_start|>user\\n…<|im_end|>\\n
                 <|im_start|>assistant\\n<think></think>…<|im_end|>\\n"). 서버(--reasoning off)의 /apply-template 결과와 대조는
              생성 점검 때 따로 기록한다.
고르기
  1. 겹침 검사(scripts/20_calib_overlap.py)에 걸린 문서는 통째로 뺀다. 더해서 보수적으로, 참고 검사
     scripts/20e_loose_overlap.py(영어 문항 n=30)에서 n-gram 을 하나라도 공유한 문서(calib/overlap_loose_n30_<이름>.docs.tsv)도 뺀다.
  2. heldout: int(sha256(ID)[:8],16) % 10 == 0 (ko_web·code_py 와 같은 규칙), 나머지 calib.
  3. 순서·양: 각 데이터의 calib 문서를 random.Random(1234).shuffle.
     수학은 앞에서부터 글자 수 합이 MATH_CHARS(4,500,000자, 약 1.3M 토큰 추정 → 통계는 앞 1,048,576 토큰)를 넘을 때까지.
     코드 문답은 MBPP calib 전부 + CodeSearchNet 을 앞에서부터 합계가 CODE_CHARS(4,500,000자)를 넘을 때까지 → 합쳐서 다시 shuffle(1234).
     heldout 은 같은 방식으로 HELD_CHARS(600,000자)까지.
  4. 채팅 꼴 jsonl 은 calib 일반 글과 같은 문서·같은 순서 (코드 문답은 채팅 꼴 조건에 맞는 것만).
"""
import ast
import csv
import warnings
import datetime
import hashlib
import json
import random
import sys
import textwrap
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "calib/data"
ORCA = D / "orca_math/data/train-00000-of-00001.parquet"
MBPP = {s: D / f"mbpp/full/{s}-00000-of-00001.parquet" for s in ("train", "validation", "test", "prompt")}
CSN = D / "codesearchnet_python/python/test-00000-of-00001.parquet"
GGUF = ROOT / "models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
DL = ROOT / "calib/downloads_20261219.tsv"
ITEMS = ROOT / "calib/items.json"
SOURCES = ROOT / "calib/sources.tsv"
SEED = 1234
HELDOUT_MOD = 10
MATH_CHARS = CODE_CHARS = 4_500_000
HELD_CHARS = 600_000
CODE_HEAD = ("Complete the following Python function. Reply with the complete function "
             "(the signature, the body and any imports it needs) in a single ```python code block.\n\n")


def split_of(doc_id):
    return "heldout" if int(hashlib.sha256(doc_id.encode()).hexdigest()[:8], 16) % HELDOUT_MOD == 0 else "calib"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_orca():
    t = pq.read_table(ORCA, columns=["question", "answer"])
    out = []
    for i, (q, a) in enumerate(zip(t.column("question").to_pylist(), t.column("answer").to_pylist())):
        q, a = (q or "").strip(), (a or "").strip()
        out.append({"doc_id": f"orca_math/train/{i:06d}", "q": q, "a": a, "text": q + "\n\n" + a})
    return out


def load_mbpp():
    out = []
    for s, p in MBPP.items():
        for r in pq.read_table(p).to_pylist():
            code = r["code"].replace("\r\n", "\n").replace("\r", "\n").strip()
            text = r["text"].strip()
            out.append({"doc_id": f"mbpp/full/{s}/{r['task_id']}", "q": f"{text} Your code should pass this test:\n{r['test_list'][0]}",
                        "a": f"```python\n{code}\n```", "text": text + "\n\n" + code,
                        "check_text": text + "\n\n" + code + "\n\n" + "\n".join(r["test_list"])})
    return out


def csn_chat(src):
    warnings.simplefilter("ignore", SyntaxWarning)
    try:
        f = textwrap.dedent(src)
        tree = ast.parse(f)
    except (SyntaxError, ValueError):
        return None
    if not tree.body or not isinstance(tree.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    fn = tree.body[0]
    if not fn.body or not (isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant)
                           and isinstance(fn.body[0].value.value, str)):
        return None
    lines = f.splitlines()
    head = "\n".join(lines[:fn.body[0].end_lineno]).rstrip()
    return CODE_HEAD + f"```python\n{head}\n```", f"```python\n{f.strip()}\n```"


def load_csn():
    t = pq.read_table(CSN, columns=["func_code_url", "whole_func_string"])
    out = []
    for u, w in zip(t.column("func_code_url").to_pylist(), t.column("whole_func_string").to_pylist()):
        d = {"doc_id": u, "text": w.strip()}
        c = csn_chat(w)
        if c:
            d["q"], d["a"] = c
        out.append(d)
    return out


LOADERS = {"orca_math": load_orca, "mbpp": load_mbpp, "codesearchnet": load_csn}


def cmd_candidates():
    for name, fn in LOADERS.items():
        docs = fn()
        ids = [d["doc_id"] for d in docs]
        assert len(ids) == len(set(ids)), f"{name}: 중복 ID"
        with open(D / f"cand_{name}.jsonl", "w", encoding="utf-8") as f:
            for d in docs:
                # 검사 글 = 보정에 쓰는 모든 필드 (채팅 꼴 user/assistant 포함)
                txt = "\n\n".join(x for x in (d.get("check_text", d["text"]), d.get("q"), d.get("a")) if x)
                f.write(json.dumps({"doc_id": d["doc_id"], "text": txt}, ensure_ascii=False) + "\n")
        print(name, len(docs))


def chat_renderer():
    sys.path.insert(0, str(ROOT / "tools/llama.cpp/gguf-py"))
    import gguf
    import jinja2
    from jinja2.ext import Extension

    class Gen(Extension):  # HF 의 {% generation %} 태그: 렌더링에는 영향 없음
        tags = {"generation"}

        def parse(self, parser):
            next(parser.stream)
            body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
            return jinja2.nodes.Scope(body)

    tpl_src = gguf.GGUFReader(str(GGUF)).fields["tokenizer.chat_template"].contents()
    env = jinja2.Environment(extensions=[Gen, "jinja2.ext.loopcontrols"])

    def rx(m):
        raise RuntimeError(m)
    env.globals["raise_exception"] = rx
    tpl = env.from_string(tpl_src)

    def render(q, a):
        return tpl.render(messages=[{"role": "user", "content": q}, {"role": "assistant", "content": a}],
                          add_generation_prompt=False, enable_thinking=False)
    return render, hashlib.sha256(tpl_src.encode()).hexdigest()


def take(docs, limit):
    out, n = [], 0
    for d in docs:
        if n >= limit:
            break
        out.append(d)
        n += len(d["text"])
    return out


def write_txt(path, docs):
    body = "\n\n".join(d["text"] for d in docs) + "\n"
    path.write_text(body, encoding="utf-8")
    return {"path": str(path.relative_to(ROOT)), "docs": len(docs), "chars": len(body), "bytes": path.stat().st_size,
            "sha256": sha256_file(path)}


def write_chat(path, docs, render):
    with open(path, "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps({"id": d["doc_id"], "text": render(d["q"], d["a"])}, ensure_ascii=False) + "\n")
    return {"path": str(path.relative_to(ROOT)), "docs": len(docs), "bytes": path.stat().st_size, "sha256": sha256_file(path)}


def cmd_build():
    render, tpl_sha = chat_renderer()
    dl = {r["local_path"]: r for r in csv.DictReader(open(DL, encoding="utf-8"), delimiter="\t")}
    data, ov = {}, {}
    for name, fn in LOADERS.items():
        docs = fn()
        tsv = ROOT / f"calib/overlap_{name}.tsv"
        s = json.loads(tsv.with_suffix(".summary.json").read_text(encoding="utf-8"))
        assert s["docs"] == len(docs), (name, s["docs"], len(docs))
        bad = {r["doc_id"] for r in csv.DictReader(open(tsv, encoding="utf-8"), delimiter="\t")}
        ltsv = ROOT / f"calib/overlap_loose_n30_{name}.docs.tsv"
        loose = {r["doc_id"] for r in csv.DictReader(open(ltsv, encoding="utf-8"), delimiter="\t")}
        bad |= loose
        ov[name] = {"result_tsv": str(tsv.relative_to(ROOT)), "docs_checked": s["docs"], "overlap_docs": len(s["overlap_docs"]),
                    "overlap_rows": s["overlap_rows"], "overlap_eval_items": s["overlap_eval_items"],
                    "by_criterion": s["by_criterion"],
                    "extra_conservative_exclusion": {"script": "scripts/20e_loose_overlap.py", "rule": "any shared normalized 30-char n-gram with gsm8k question / humaneval prompt / mmlu_pro question",
                                                     "result_tsv": str(ltsv.relative_to(ROOT)), "docs_excluded": len(loose)}}
        keep = [d for d in docs if d["doc_id"] not in bad]
        sp = {"calib": [d for d in keep if split_of(d["doc_id"]) == "calib"],
              "heldout": [d for d in keep if split_of(d["doc_id"]) == "heldout"]}
        for v in sp.values():
            random.Random(SEED).shuffle(v)
        data[name] = {"all": len(docs), "excluded_overlap": len(docs) - len(keep), **sp}
    import warnings  # noqa: E401  (ast.parse 의 SyntaxWarning 은 CodeSearchNet 원문의 이스케이프 때문, 무시)

    out = {}
    # 수학
    m_cal = take(data["orca_math"]["calib"], MATH_CHARS)
    m_held = take(data["orca_math"]["heldout"], HELD_CHARS)
    out["math_orca_calib"] = write_txt(D / "math_orca_calib.txt", m_cal)
    out["math_orca_heldout"] = write_txt(D / "math_orca_heldout.txt", m_held)
    out["math_orca_chat_calib"] = write_chat(D / "math_orca_chat_calib.jsonl", m_cal, render)
    # 코드 문답
    mb = data["mbpp"]["calib"]
    rest = CODE_CHARS - sum(len(d["text"]) for d in mb)
    c_cal = mb + take(data["codesearchnet"]["calib"], rest)
    random.Random(SEED).shuffle(c_cal)
    mbh = data["mbpp"]["heldout"]
    c_held = mbh + take(data["codesearchnet"]["heldout"], HELD_CHARS - sum(len(d["text"]) for d in mbh))
    random.Random(SEED).shuffle(c_held)
    out["codeqa_calib"] = write_txt(D / "codeqa_calib.txt", c_cal)
    out["codeqa_heldout"] = write_txt(D / "codeqa_heldout.txt", c_held)
    c_chat = [d for d in c_cal if "q" in d]
    out["codeqa_chat_calib"] = write_chat(D / "codeqa_chat_calib.jsonl", c_chat, render)
    members = {"math_orca_calib": m_cal, "math_orca_heldout": m_held, "math_orca_chat_calib": m_cal,
               "codeqa_calib": c_cal, "codeqa_heldout": c_held, "codeqa_chat_calib": c_chat}

    def src_of(prefix):
        return [{"repo": r["repo"], "revision": r["revision"], "path": r["path"], "local_path": lp, "bytes": r["bytes"],
                 "sha256": r["sha256"], "match": r["match"], "license": r["license"]}
                for lp, r in dl.items() if lp.startswith(prefix)]
    sources = {"math": src_of("calib/data/orca_math/"),
               "code": src_of("calib/data/mbpp/full/") + src_of("calib/data/codesearchnet_python/")}
    filt = {"split_rule": f"int(sha256(doc_id)[:8], 16) % {HELDOUT_MOD} == 0 -> heldout, else calib",
            "order": f"random.Random({SEED}).shuffle of calib (or heldout) docs; see script docstring for amounts",
            "script": "scripts/20d_build_codemath_calib.py",
            "candidates": {k: {"all": v["all"], "excluded_overlap": v["excluded_overlap"], "calib_pool": len(v["calib"]),
                               "heldout_pool": len(v["heldout"])} for k, v in data.items()}}
    use = {"math_orca_calib": "calib (expert usage statistics; first 1,048,576 tokens), plain text",
           "math_orca_chat_calib": "calib (expert usage statistics; first 1,048,576 tokens), chat template user=question assistant=answer",
           "math_orca_heldout": "heldout (generation / KL checks; not used for statistics)",
           "codeqa_calib": "calib (expert usage statistics; first 1,048,576 tokens), plain text MBPP + CodeSearchNet",
           "codeqa_chat_calib": "calib (expert usage statistics; first 1,048,576 tokens), chat template",
           "codeqa_heldout": "heldout (generation / KL checks; not used for statistics)"}
    items = json.loads(ITEMS.read_text(encoding="utf-8"))
    new = []
    for name, st in out.items():
        kind = "math" if name.startswith("math") else "code"
        b = {"name": name, "use": use[name], **st, "source": {"files": sources[kind], "approved": "2026-12-19 user approval (via coordinator)"},
             "filter": filt,
             "overlap_check": {k: v for k, v in ov.items() if (k == "orca_math") == (kind == "math")}}
        if "chat" in name:
            b["chat_template"] = {"from": str(GGUF.relative_to(ROOT)) + " tokenizer.chat_template", "sha256": tpl_sha,
                                  "enable_thinking": False, "add_generation_prompt": False}
        b["doc_ids"] = [d["doc_id"] for d in members[name]]
        new.append(b)
    items["bundles"] = [b for b in items["bundles"] if b["name"] not in out] + new
    items["updated"] = datetime.date.today().isoformat()
    ITEMS.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    with open(SOURCES, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    cols = list(rows[0].keys())
    have = {r["local_path"] for r in rows}
    for lp, r in dl.items():
        if lp.startswith(("calib/data/orca_math/", "calib/data/mbpp/", "calib/data/codesearchnet_python/")) and lp not in have:
            rows.append({c: r.get(c, "") for c in cols})
    with open(SOURCES, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"out": out, "data": {k: {kk: (vv if isinstance(vv, int) else len(vv)) for kk, vv in v.items()} for k, v in data.items()},
                      "overlap": {k: {kk: vv for kk, vv in v.items() if kk != "overlap_eval_items"} for k, v in ov.items()},
                      "chat_template_sha256": tpl_sha, "codeqa_chat_dropped_no_docstring": len(c_cal) - len(c_chat)},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"candidates": cmd_candidates, "build": cmd_build}[sys.argv[1]]()

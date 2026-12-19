#!/usr/bin/env python3
"""생성 점검 (2026-12-19): 떠 있는 llama-server 에 직접 쓴 프롬프트 20개를 보내고 응답 원문과 지표를 남긴다.
평가 문항이 아니다 (scripts/gen_probe_prompts.jsonl, scripts/20_calib_overlap.py 겹침 0건 → results/gen_probe/prompts_overlap.tsv).
판정 기준이 아니라 가지치기 후보를 고르는 선별 지표다.

  .venv/bin/python -I scripts/29i_gen_probe.py run <구성 이름>        → results/gen_probe/<구성>.jsonl (있으면 거부)
  .venv/bin/python -I scripts/29i_gen_probe.py table <구성> [<구성> ...] → 표 (markdown) 를 표준 출력으로
  .venv/bin/python -I scripts/29i_gen_probe.py json <구성> ...          → 요약 값 JSON
  PROBE_SET=n 을 주면 보충 프롬프트 scripts/gen_probe_prompts_n.jsonl (산수 5개, 지시문을 GSM8K 평가와 같은 "The answer is N."
  꼴로 바꾼 것. 2026-12-19 추가: "<number>" 꼴로는 K160 의 "The answer is N." 실패가 드러나지 않아서) 를 쓰고
  결과는 results/gen_probe/<구성>__n.jsonl. 표는 table-n.

요청: /v1/chat/completions, 대화 1턴, temperature 0, seed 1234, max_tokens 4096, stop ["<|endoftext|>"],
      동시 4 (lm-eval local-chat-completions 와 같은 값). 서버는 scripts/40_serve.sh (추론 off, -np 4) 로 띄운다.

지표 (응답 본문 content 기준)
  chars, completion_tokens, finish_reason == "length"
  반복: 공백 아닌 줄(strip) 기준 같은 줄이 연속 4번 이상(max_run ≥ 4) 또는 한 줄이 8번 이상(max_count ≥ 8, 길이 4자 이상 줄),
        또는 끝 600자가 주기 1~200자로 그대로 되풀이(tail_loop) → repeat = 셋 중 하나
  code : 첫 ```python 블록이 닫혔는지(closed), 블록 내용이 ast.parse 되는지(parse_ok), 요구한 함수 이름을 def 하는지(def_ok)
         ※ 생성된 코드는 실행하지 않는다
  arith: 응답 끝이 "The answer is <숫자>." 형식인지(format_ok), 숫자가 맞는지(correct), "<number>"·"N" 같은 자리 글자를 그대로 썼는지(placeholder)
  ko_mcq: 한글 비율 ((U+AC00–D7A3 + U+3131–318E) / 공백 아닌 글자), "정답: X" 추출(KMMLU 와 같은 정규식) 과 정답 일치
"""
import ast
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import os  # noqa: E402
SET = os.environ.get("PROBE_SET", "")
PROMPTS = ROOT / ("scripts/gen_probe_prompts_n.jsonl" if SET == "n" else "scripts/gen_probe_prompts.jsonl")
SUFFIX = "__n" if SET == "n" else ""
OUT = ROOT / "results/gen_probe"
URL = "http://127.0.0.1:8090"
_HANGUL = re.compile(r"[가-힣ㄱ-ㆎ]")
_WS = re.compile(r"\s")
KO_RE = re.compile(r"정답\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])")
ARITH_RE = re.compile(r"The answer is:?\s*\**\s*(-?\$?\d[\d,]*(?:\.\d+)?)\**\.?\**\s*$", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(r"answer is:?\s*\**\s*(<number>|N|<N>|X)\b", re.IGNORECASE)
CODE_RE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL)


def post(path, body, timeout=3600):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path):
    with urllib.request.urlopen(URL + path, timeout=10) as r:
        return json.loads(r.read())


def hangul_ratio(s):
    n = len(_WS.sub("", s))
    return len(_HANGUL.findall(s)) / n if n else 0.0


def repeat_info(s):
    lines = [x.strip() for x in s.splitlines() if x.strip()]
    max_run, run = 0, 0
    for i, x in enumerate(lines):
        run = run + 1 if i and x == lines[i - 1] else 1
        max_run = max(max_run, run)
    cnt = {}
    for x in lines:
        if len(x) >= 4:
            cnt[x] = cnt.get(x, 0) + 1
    max_count = max(cnt.values(), default=0)
    tail_loop = 0
    t = s.rstrip()
    if len(t) >= 1200:
        for p in range(1, 201):
            if t[-600:] == t[-600 - p:-p]:
                tail_loop = p
                break
    return {"max_run": max_run, "max_count": max_count, "tail_loop_period": tail_loop,
            "repeat": max_run >= 4 or max_count >= 8 or tail_loop > 0}


def metrics(p, content):
    m = {"chars": len(content), "hangul_ratio": round(hangul_ratio(content), 4), **repeat_info(content)}
    if p["kind"] == "code":
        blk = CODE_RE.search(content)
        m["opened"] = "```" in content
        m["closed"] = bool(blk)
        tree = None
        if blk:
            try:
                tree = ast.parse(blk.group(1))
            except SyntaxError:
                tree = None
        m["parse_ok"] = tree is not None
        m["def_ok"] = tree is not None and any(isinstance(n, ast.FunctionDef) and n.name == p["func"] for n in ast.walk(tree))
    elif p["kind"] == "arith":
        a = ARITH_RE.search(content.strip())
        m["format_ok"] = bool(a)
        m["extracted"] = a.group(1) if a else None
        try:
            m["correct"] = bool(a) and float(a.group(1).replace(",", "").replace("$", "")) == float(p["answer"])
        except ValueError:
            m["correct"] = False
        m["placeholder"] = bool(PLACEHOLDER_RE.search(content))
    else:
        f = KO_RE.findall(content)
        m["extracted"] = f[-1] if f else None
        m["format_ok"] = bool(f)
        m["correct"] = bool(f) and f[-1] == p["answer"]
    return m


def run(config):
    out = OUT / f"{config}{SUFFIX}.jsonl"
    if out.exists():
        sys.exit(f"이미 있음: {out} (덮어쓰지 않는다)")
    props = get("/props")
    prompts = [json.loads(x) for x in PROMPTS.read_text(encoding="utf-8").splitlines() if x.strip()]

    def one(p):
        body = {"model": config, "messages": [{"role": "user", "content": p["text"]}], "max_tokens": 4096,
                "temperature": 0.0, "seed": 1234, "stop": ["<|endoftext|>"]}
        t0 = time.time()
        r = post("/v1/chat/completions", body)
        ch = r["choices"][0]
        content = ch["message"].get("content") or ""
        return {"id": p["doc_id"], "kind": p["kind"], "config": config, "request": body,
                "content": content, "reasoning_content": ch["message"].get("reasoning_content"),
                "finish_reason": ch.get("finish_reason"), "usage": r.get("usage"), "seconds": round(time.time() - t0, 2),
                "metrics": metrics(p, content)}

    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(one, prompts))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(json.dumps({"_meta": {"config": config, "model_path": props.get("model_path"),
                                      "build_info": props.get("build_info"), "total_slots": props.get("total_slots"),
                                      "prompts_file": str(PROMPTS.relative_to(ROOT)), "seconds": round(time.time() - t0, 1),
                                      "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}}, ensure_ascii=False) + "\n")
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(table_n([config]) if SET == "n" else table([config]))


def load(config, suffix=""):
    rows = [json.loads(x) for x in (OUT / f"{config}{suffix}.jsonl").read_text(encoding="utf-8").splitlines()]
    return rows[0]["_meta"], rows[1:]


def rescore(rows):
    """저장된 원문으로 지표를 다시 계산한다 (지표 정의를 고쳐도 같은 원문에 같은 정의를 적용하기 위해)."""
    P = {json.loads(x)["doc_id"]: json.loads(x) for x in PROMPTS.read_text(encoding="utf-8").splitlines() if x.strip()}
    for r in rows:
        r["metrics"] = metrics(P[r["id"]], r["content"])
    return rows


def summarize(rows):
    rows = rescore(rows)
    med = lambda v: sorted(v)[len(v) // 2]  # noqa: E731
    by = {k: [r for r in rows if r["kind"] == k] for k in ("code", "arith", "ko_mcq")}
    s = {"n": len(rows),
         "length_stop": sum(r["finish_reason"] == "length" for r in rows),
         "repeat": sum(r["metrics"]["repeat"] for r in rows),
         "tokens_max": max(r["usage"]["completion_tokens"] for r in rows)}
    for k, rs in by.items():
        s[f"{k}_tokens_median"] = med([r["usage"]["completion_tokens"] for r in rs])
        s[f"{k}_length_stop"] = sum(r["finish_reason"] == "length" for r in rs)
        s[f"{k}_repeat"] = sum(r["metrics"]["repeat"] for r in rs)
    c = by["code"]
    for k in ("closed", "parse_ok", "def_ok"):
        s[f"code_{k}"] = sum(r["metrics"][k] for r in c)
    a = by["arith"]
    for k in ("format_ok", "correct", "placeholder"):
        s[f"arith_{k}"] = sum(r["metrics"][k] for r in a)
    k = by["ko_mcq"]
    s["ko_format_ok"] = sum(r["metrics"]["format_ok"] for r in k)
    s["ko_correct"] = sum(r["metrics"]["correct"] for r in k)
    hr = sorted(r["metrics"]["hangul_ratio"] for r in k)
    s["ko_hangul_median"], s["ko_hangul_min"] = hr[len(hr) // 2], hr[0]
    return s


def table_n(configs):
    L = ["| 구성 | 산수(N 꼴) 형식 /5 | 정답 /5 | 자리 글자(N 등) /5 | length 종료 /5 | 반복 /5 | 끝 문장 예 |", "|---" * 7 + "|"]
    for c in configs:
        rows = load(c, "__n")[1]
        P = {json.loads(x)["doc_id"]: json.loads(x) for x in (ROOT / "scripts/gen_probe_prompts_n.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
        ms = [metrics(P[r["id"]], r["content"]) for r in rows]
        last = rows[0]["content"].strip().splitlines()[-1][:60] if rows[0]["content"].strip() else ""
        L.append(f"| {c} | {sum(m['format_ok'] for m in ms)} | {sum(m['correct'] for m in ms)} | {sum(m['placeholder'] for m in ms)} | "
                 f"{sum(r['finish_reason'] == 'length' for r in rows)} | {sum(m['repeat'] for m in ms)} | {last.replace('|', '/')} |")
    return "\n".join(L)


def table(configs):
    L = ["| 구성 | length 종료 /20 | 반복 /20 | 토큰 중앙값 코드/산수/한국어 | 코드 블록 닫힘 /10 | ast.parse /10 | 함수 정의 /10 | "
         "코드 반복 /10 | 산수 형식 /5 | 산수 정답 /5 | 자리 글자 /5 | 한국어 형식 /5 | 한국어 정답 /5 | 한글 비율 중앙값 (최소) |",
         "|---" * 15 + "|"]
    for c in configs:
        s = summarize(load(c)[1])
        L.append(f"| {c} | {s['length_stop']} | {s['repeat']} | {s['code_tokens_median']}/{s['arith_tokens_median']}/{s['ko_mcq_tokens_median']} | "
                 f"{s['code_closed']} | {s['code_parse_ok']} | {s['code_def_ok']} | {s['code_repeat']} | {s['arith_format_ok']} | "
                 f"{s['arith_correct']} | {s['arith_placeholder']} | {s['ko_format_ok']} | {s['ko_correct']} | "
                 f"{s['ko_hangul_median']:.2f} ({s['ko_hangul_min']:.2f}) |")
    return "\n".join(L)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2])
    elif sys.argv[1] == "table":
        print(table(sys.argv[2:]))
    elif sys.argv[1] == "table-n":
        print(table_n(sys.argv[2:]))
    elif sys.argv[1] == "json":
        print(json.dumps({c: summarize(load(c)[1]) for c in sys.argv[2:]}, ensure_ascii=False, indent=1))

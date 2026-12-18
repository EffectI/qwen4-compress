#!/usr/bin/env python3
"""78_kld_run.sh 가 부른다. llama-perplexity 출력 원문의 통계를 results/ppl_screen/<언어>/<이름>.json 으로 옮긴다.

  79_kld_parse.py <base|quant> <en|ko> <이름> <모델> <표 파일|''> <글> <로그> <메모리 로그> <소요 초> <기준 로짓> <출력 json>

해석 규칙(통계 줄 형식, 줄 수 34, 도구 오류 문구, 기준 로짓 파일 크기 검사)은 scripts/76_ppl_parse.py 의 것을 그대로 불러 쓴다.
값을 계산하지 않고 도구가 찍은 숫자를 옮긴다. 해석에 실패하면 파일을 만들지 않고 종료 코드 3.
"""
import csv
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ppl76", ROOT / "scripts/76_ppl_parse.py")
P76 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P76)


def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(3)


def main():
    mode, lang, name, model, ple, textf, log, mem, secs, base_file, out = sys.argv[1:12]
    text = Path(log).read_text(errors="replace")
    lines = text.splitlines()
    errs = [l for l in lines if re.match(r"^[\d.]+ E ", l) or any(e in l for e in P76.TOOL_ERRORS)]
    if errs:
        fail(f"도구가 오류를 찍음 ({log}): " + " | ".join(e[:160] for e in errs[:5]))
    rec = {"name": name, "mode": mode, "lang": lang, "model": model, "ple": ple or None,
           "model_bytes": Path(model).stat().st_size,
           "command": next((l[2:] for l in lines[1:2] if l.startswith("# ")), ""),
           "text_file": textf, "text_sha256": hashlib.sha256(Path(textf).read_bytes()).hexdigest(),
           "code_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "elapsed_seconds": int(secs), "log": log, "base_logits_file": base_file}
    m = re.search(r"(?:calculating perplexity|computing) over (\d+) chunks, n_ctx=(\d+), batch_size=(\d+), n_seq=(\d+)", text)
    if not m:
        fail(f"조각 수 줄을 찾지 못함: {log}")
    rec["chunks"], rec["n_ctx"], rec["batch_size"], rec["n_seq"] = (int(x) for x in m.groups())
    for key, pat in (("n_expert", r"n_expert\s*=\s*(\d+)"), ("n_expert_used", r"n_expert_used\s*=\s*(\d+)")):
        mm = re.search(pat, text)
        rec[key] = int(mm.group(1)) if mm else None
    rows = [r for r in csv.DictReader(open(mem)) if r["used_mib"].isdigit()]
    rec["memory_mib"] = {"system_used_max": max((int(r["used_mib"]) for r in rows), default=None),
                         "available_min": min((int(r["available_mib"]) for r in rows), default=None),
                         "rss_max": max((int(r["rss_mib"]) for r in rows if r["rss_mib"].isdigit()), default=None)}
    rec["gpu_temp_max_c"] = max((int(r["gpu_temp_c"]) for r in rows if r["gpu_temp_c"].strip().isdigit()), default=None)
    if mode == "base":
        f = re.search(r"Final estimate: PPL = (\d+(?:\.\d+)?) \+/- (\d+(?:\.\d+)?)", text)
        if not f:
            fail(f"'Final estimate' 줄 없음: {log}")
        rec["ppl"] = {"value": float(f.group(1)), "uncertainty": float(f.group(2))}
        size = Path(base_file).stat().st_size
        with open(base_file, "rb") as bf:
            head = bf.read(20)
        n_ctx_f, n_vocab, n_chunk_f = (int.from_bytes(head[i:i + 4], "little") for i in (8, 12, 16))
        nv = 2 * ((n_vocab + 1) // 2) + 4
        expect = 20 + n_chunk_f * n_ctx_f * 4 + n_chunk_f * (n_ctx_f - 1 - n_ctx_f // 2) * nv * 2
        if size != expect or n_chunk_f != rec["chunks"] or n_ctx_f != rec["n_ctx"]:
            fail(f"기준 로짓 파일이 온전하지 않음: 크기 {size} (기대 {expect}), 조각 {n_chunk_f} (로그 {rec['chunks']}), n_ctx {n_ctx_f}")
        rec["base_logits_bytes"] = size
        rec["base_logits_header"] = {"n_ctx": n_ctx_f, "n_vocab": n_vocab, "n_chunk": n_chunk_f}
    else:
        stats, section = {}, None
        for l in lines:
            t = l.strip()
            sm = re.match(r"^=+ (.+?) =+$", t)
            if sm:
                section = sm.group(1)
                continue
            if section is None:
                continue
            if not t:
                section = None
                continue
            g = P76.LINE.match(t)
            if not g:
                fail(f"통계 절 '{section}' 안에 해석하지 못한 줄: {t!r} ({log})")
            key = re.sub(r"\s+", " ", g.group("name").strip())
            if key in stats:
                fail(f"같은 통계 이름이 두 번 나옴: {key} ({log})")
            stats[key] = {"value": float(g.group("val")), "uncertainty": float(g.group("err")) if g.group("err") else None,
                          "percent": bool(g.group("pct") or g.group("errpct")), "section": section, "raw": t}
        if len(stats) != P76.N_STATS:
            fail(f"통계 줄이 {len(stats)}줄 (기대 {P76.N_STATS}줄): {log}")
        missing = [k for k in P76.REQUIRED if k not in stats]
        if missing:
            fail(f"통계 줄 없음 {missing}: {log}")
        rec["stats"] = stats
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    if mode == "base":
        print(f"{lang}/{name}: PPL {rec['ppl']['value']} ± {rec['ppl']['uncertainty']}  조각 {rec['chunks']}")
    else:
        st = rec["stats"]
        print(f"{lang}/{name}: KLD {st['Mean KLD']['value']}  같은 1순위 {st['Same top p']['value']}%  "
              f"PPL 비율 {st['Mean PPL(Q)/PPL(base)']['value']}")


if __name__ == "__main__":
    if len(sys.argv) != 12:
        sys.exit(__doc__)
    main()

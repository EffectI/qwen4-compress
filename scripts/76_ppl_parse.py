#!/usr/bin/env python3
"""llama-perplexity 의 출력 원문에서 통계를 옮겨 results/ppl/<이름>.json 을 만든다. scripts/75_perplexity.sh 가 부른다.

  76_ppl_parse.py <base|quant> <이름> <모델 첫 조각> <로그> <메모리 로그> <소요 초> <기준 로짓 파일> <출력 json>

값을 계산하지 않는다. 도구가 찍은 숫자와 불확도(±)를 글자 그대로 옮긴다.
  base : "Final estimate: PPL = 값 +/- 불확도"
  quant: "====== ... statistics ======" 아래의 "이름 : 값 ± 불확도" 줄 전부
다음 경우에는 파일을 만들지 않고 종료 코드 3 으로 끝난다 (빈 값이나 틀린 값으로 넘어가지 않는다):
  - 필요한 줄이 없음, 통계 절 안에 해석하지 못한 줄이 있음(nan 등), 통계 줄이 34줄이 아님, 같은 이름이 두 번 나옴
  - 도구가 오류를 찍음 (도구는 어휘·컨텍스트 불일치를 오류로 찍고도 계속 계산하고 0 으로 끝난다)
  - base: 기준 로짓 파일의 크기가 조각 수와 어휘 크기로 계산한 값과 다름 (도구는 쓰기 실패를 검사하지 않는다)
"""
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
N_STATS = 34                # perplexity.cpp 의 통계 출력 줄 수: 퍼플렉시티 6, KL 발산 12, 토큰 확률 16
TOOL_ERRORS = ("inconsistent vocabulary", "has been computed with", "failed to read", "failed reading", "Unexpected negative standard deviation")
REQUIRED = ("Mean PPL(Q)", "Mean PPL(base)", "Mean PPL(Q)/PPL(base)", "Mean KLD", "Same top p")
LINE = re.compile(r"^(?P<name>[^:]+?)\s*:\s+(?P<val>-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(?P<pct>%?)\s*(?:±\s*(?P<err>\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(?P<errpct>%?))?\s*$")


def sha_text():
    h = hashlib.sha256((ROOT / "data/ppl/wikitext-2-raw/wiki.test.raw").read_bytes())
    return h.hexdigest()


def main():
    mode, name, model, log, mem, secs, base_file, out = sys.argv[1:9]
    text = Path(log).read_text(errors="replace")
    lines = text.splitlines()
    errs = [l for l in lines if re.match(r"^[\d.]+ E ", l) or any(e in l for e in TOOL_ERRORS)]
    if errs:
        print(f"도구가 오류를 찍음 ({log}): " + " | ".join(e[:160] for e in errs[:5]), file=sys.stderr)
        sys.exit(3)
    rec = {"name": name, "mode": mode, "model_first_piece": model,
           "command": next((l[2:] for l in lines[1:2] if l.startswith("# ")), ""),
           "text_file": "data/ppl/wikitext-2-raw/wiki.test.raw", "text_sha256": sha_text(),
           "code_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "script_sha256": {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in ("scripts/75_perplexity.sh", "scripts/76_ppl_parse.py")},
           "elapsed_seconds": int(secs), "log": log}
    cp = ROOT / "results" / "llama_cpp_commit.txt"
    rec["llama_cpp_commit"] = dict(l.split("=", 1) for l in cp.read_text().splitlines() if "=" in l).get("commit", "")
    m = re.search(r"(?:calculating perplexity|computing) over (\d+) chunks, n_ctx=(\d+), batch_size=(\d+), n_seq=(\d+)", text)
    if not m:
        print(f"조각 수 줄을 찾지 못함: {log}", file=sys.stderr)
        sys.exit(3)
    rec["chunks"], rec["n_ctx"], rec["batch_size"], rec["n_seq"] = (int(x) for x in m.groups())
    rows = [r for r in csv.DictReader(open(mem)) if r["used_mib"].isdigit()]
    rec["memory_mib"] = {"system_used_max": max((int(r["used_mib"]) for r in rows), default=None),
                         "available_min": min((int(r["available_mib"]) for r in rows), default=None),
                         "rss_max": max((int(r["rss_mib"]) for r in rows if r["rss_mib"].isdigit()), default=None)}
    rec["gpu_temp_max_c"] = max((int(r["gpu_temp_c"]) for r in rows if r["gpu_temp_c"].strip().isdigit()), default=None)
    if mode == "base":
        f = re.search(r"Final estimate: PPL = (\d+(?:\.\d+)?) \+/- (\d+(?:\.\d+)?)", text)
        if not f:
            print(f"'Final estimate' 줄 없음: {log}", file=sys.stderr)
            sys.exit(3)
        rec["ppl"] = {"value": float(f.group(1)), "uncertainty": float(f.group(2))}
        rec["base_logits_file"] = base_file
        size = Path(base_file).stat().st_size
        with open(base_file, "rb") as bf:
            head = bf.read(20)
        n_ctx_f, n_vocab, n_chunk_f = (int.from_bytes(head[i:i + 4], "little") for i in (8, 12, 16))
        nv = 2 * ((n_vocab + 1) // 2) + 4
        expect = 20 + n_chunk_f * n_ctx_f * 4 + n_chunk_f * (n_ctx_f - 1 - n_ctx_f // 2) * nv * 2
        if size != expect or n_chunk_f != rec["chunks"] or n_ctx_f != rec["n_ctx"]:
            print(f"기준 로짓 파일이 온전하지 않음: 크기 {size} (기대 {expect}), 조각 {n_chunk_f} (로그 {rec['chunks']}), n_ctx {n_ctx_f}", file=sys.stderr)
            sys.exit(3)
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
            if not t:                       # 절은 빈 줄에서 끝난다
                section = None
                continue
            g = LINE.match(t)
            if not g:
                print(f"통계 절 '{section}' 안에 해석하지 못한 줄: {t!r} ({log})", file=sys.stderr)
                sys.exit(3)
            key = re.sub(r"\s+", " ", g.group("name").strip())
            if key in stats:
                print(f"같은 통계 이름이 두 번 나옴: {key} ({log})", file=sys.stderr)
                sys.exit(3)
            stats[key] = {"value": float(g.group("val")), "uncertainty": float(g.group("err")) if g.group("err") else None,
                          "percent": bool(g.group("pct") or g.group("errpct")), "section": section, "raw": t}
        if len(stats) != N_STATS:
            print(f"통계 줄이 {len(stats)}줄 (기대 {N_STATS}줄): {log}", file=sys.stderr)
            sys.exit(3)
        missing = [k for k in REQUIRED if k not in stats]
        if missing:
            print(f"통계 줄 없음 {missing}: {log}", file=sys.stderr)
            sys.exit(3)
        rec["stats"] = stats
        rec["base_logits_file"] = base_file
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    if mode == "base":
        print(f"{name}: PPL {rec['ppl']['value']} ± {rec['ppl']['uncertainty']}  조각 {rec['chunks']}  최대 메모리 {rec['memory_mib']['system_used_max']}MiB")
    else:
        st = rec["stats"]
        print(f"{name}: PPL {st['Mean PPL(Q)']['raw'].split(':', 1)[1].strip()}  비율 {st['Mean PPL(Q)/PPL(base)']['raw'].split(':', 1)[1].strip()}  "
              f"KLD {st['Mean KLD']['raw'].split(':', 1)[1].strip()}  같은 1순위 {st['Same top p']['raw'].split(':', 1)[1].strip()}")


if __name__ == "__main__":
    if len(sys.argv) != 9:
        sys.exit(__doc__)
    main()

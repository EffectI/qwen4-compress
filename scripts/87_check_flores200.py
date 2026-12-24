#!/usr/bin/env python3
"""받은 FLORES-200 의 내용을 확인한다 (2026-12-24). 읽기만 하고 아무 파일도 쓰지 않는다. 토큰화·모델 실행 없음.

  python3 -I scripts/87_check_flores200.py calib/data/flores200/flores200_dataset 2>&1 | tee logs/87_check_flores200.log

보는 것: 언어 파일 수와 줄 수, 빈 줄, 줄바꿈으로 오해될 문자, 똑같은 파일, 메타데이터 열과 줄 수,
글(URL)마다 문장 수와 연속 여부, 줄 맞춤(영어와 같은 줄에 같은 숫자가 있는지), README·LICENSE 문구.
줄은 '\\n' 으로만 나눈다. str.splitlines() 는 U+2028, U+0085 등에서도 줄을 나눠 언어 사이의 줄 번호가 어긋날 수 있다.
"""
import csv
import hashlib
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

ROOT = Path(sys.argv[1])
NAME = re.compile(r"^([a-z]{3}_[A-Z][a-z]{3})\.(dev|devtest)$")
SPLIT_CHARS = {"\r": "CR", "\x0b": "VT", "\x0c": "FF", "\x1c": "FS", "\x1d": "GS", "\x1e": "RS",
               "\x85": "U+0085", "\u2028": "U+2028", "\u2029": "U+2029"}
INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))


def numbers(s):
    """두 자리 이상 숫자열. 다른 문자의 숫자(아랍·데바나가리 등)는 0~9로 바꿔 비교한다."""
    s = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in s)
    return set(re.findall(r"[0-9]{2,}", s))


def repeats(rows):
    """글자까지 같은 줄들의 줄 번호(1부터)."""
    at = defaultdict(list)
    for i, r in enumerate(rows):
        at[r].append(i + 1)
    return [v for v in at.values() if len(v) > 1]


def dist(counter):
    return ", ".join(f"{k}문장 {counter[k]}개" for k in sorted(counter))


lines, info = {}, defaultdict(dict)
print("== 1. 언어 파일")
for split in ("dev", "devtest"):
    files = sorted(p for p in (ROOT / split).iterdir())
    odd = [p.name for p in files if not (p.is_file() and (m := NAME.match(p.name)) and m[2] == split)]
    print(f"{split}: 파일 {len(files)}개, 이름 규칙 <언어 3글자>_<문자 4글자>.{split} 에 안 맞는 것 {len(odd)}개 {odd[:5]}")
    for p in files:
        if p.name in odd:
            continue
        raw = p.read_bytes()
        text = raw.decode("utf-8")  # 깨진 글자가 있으면 여기서 멈춘다
        rows = text.split("\n")
        end_nl = rows[-1] == ""
        rows = rows[:-1] if end_nl else rows
        code = p.name.split(".")[0]
        lines[split, code] = rows
        info[code][split] = {
            "lines": len(rows), "end_nl": end_nl, "bom": raw[:3] == b"\xef\xbb\xbf",
            "empty": [i + 1 for i, r in enumerate(rows) if not r.strip()],
            "invisible_only": [i + 1 for i, r in enumerate(rows) if r.strip() and not r.translate(INVISIBLE).strip()],
            "split_chars": Counter(SPLIT_CHARS[c] for r in rows for c in r if c in SPLIT_CHARS),
            "splitlines": len(text.splitlines()), "chars": sum(map(len, rows)), "bytes": len(raw),
            "repeats": repeats(rows), "sha": hashlib.sha256(raw).hexdigest()}

codes = {s: {c for (t, c) in lines if t == s} for s in ("dev", "devtest")}
print("dev 와 devtest 의 언어 목록이 같은가:", codes["dev"] == codes["devtest"])
langs = Counter(c[:3] for c in codes["dev"])
print(f"언어 코드(앞 3글자) {len(langs)}개, 문자가 둘 이상인 언어: "
      + ", ".join(f"{k}({'/'.join(sorted(c[4:] for c in codes['dev'] if c[:3] == k))})" for k, v in sorted(langs.items()) if v > 1))
for split in ("dev", "devtest"):
    c = Counter(info[k][split]["lines"] for k in codes[split])
    print(f"{split} 줄 수: " + ", ".join(f"{n}줄 {m}개 언어" for n, m in sorted(c.items())))
    print(f"  끝 줄바꿈이 없는 파일: {sorted(k for k in codes[split] if not info[k][split]['end_nl'])}")
    print(f"  BOM 이 있는 파일: {sorted(k for k in codes[split] if info[k][split]['bom'])}")
    print(f"  빈 줄: { {k: info[k][split]['empty'] for k in sorted(codes[split]) if info[k][split]['empty']} }")
    print(f"  보이지 않는 문자만 있는 줄: { {k: info[k][split]['invisible_only'] for k in sorted(codes[split]) if info[k][split]['invisible_only']} }")
    print(f"  '\\n' 밖의 줄나눔 문자: { {k: dict(info[k][split]['split_chars']) for k in sorted(codes[split]) if info[k][split]['split_chars']} }")
    print(f"  splitlines() 로 읽으면 줄 수가 달라지는 언어: { {k: info[k][split]['splitlines'] for k in sorted(codes[split]) if info[k][split]['splitlines'] != info[k][split]['lines']} }")
    rep = {k: info[k][split]["repeats"] for k in sorted(codes[split]) if info[k][split]["repeats"]}
    print(f"  영어 파일에서 되풀이된 줄: {info['eng_Latn'][split]['repeats']}")
    print(f"  글자까지 같은 줄이 두 번 이상 나오는 언어 {len(rep)}개 (줄 번호): {rep}")
    by = defaultdict(list)
    for k in codes[split]:
        by[info[k][split]["sha"]].append(k)
    print(f"  내용이 똑같은 파일: {[sorted(v) for v in by.values() if len(v) > 1]}")

print("\n== 2. 메타데이터")
meta = {}
for split in ("dev", "devtest"):
    p = ROOT / f"metadata_{split}.tsv"
    rows = [r.split("\t") for r in p.read_text(encoding="utf-8").split("\n")]
    rows = rows[:-1] if rows[-1] == [""] else rows
    head, body = rows[0], rows[1:]
    meta[split] = [dict(zip(head, r)) for r in body]
    print(f"{p.name}: 열 {head}, 머리줄 빼고 {len(body)}줄, 열 수가 다른 줄 {sum(len(r) != len(head) for r in body)}개, "
          f"URL 이 빈 줄 {sum(not d['URL'].strip() for d in meta[split])}개")
    with p.open(encoding="utf-8", newline="") as f:
        n_csv = sum(1 for _ in csv.DictReader(f, delimiter="\t"))
    print(f"  따옴표를 해석하는 csv 모듈로 읽은 줄 수: {n_csv}")
    print(f"  언어 파일 줄 수와 같은가: {all(info[k][split]['lines'] == len(body) for k in codes[split])}")
    for col in ("domain", "has_image", "has_hyperlink"):
        print(f"  {col}: {dict(Counter(d[col] for d in meta[split]))}")

print("\n== 3. 글(URL)")
for split in ("dev", "devtest"):
    urls = [d["URL"] for d in meta[split]]
    runs = [(u, len(list(g))) for u, g in groupby(urls)]
    per = Counter(urls)
    back = sorted(u for u, n in Counter(u for u, _ in runs).items() if n > 1)
    norm = {u.strip().rstrip("/").replace("http://", "https://").lower() for u in per}
    print(f"{split}: 문장 {len(urls)}, 서로 다른 URL {len(per)} (공백·대소문자·끝 '/' 를 맞추면 {len(norm)}), 연속 구간 {len(runs)}")
    print(f"  URL 마다 문장 수: {dist(Counter(per.values()))}")
    print(f"  같은 URL 이 떨어져 나오는 글: {len(back)}개")
    for u in back[:10]:
        print("   ", u, [i + 1 for i, x in enumerate(urls) if x == u])
    dom = defaultdict(set)
    for d in meta[split]:
        dom[d["domain"]].add(d["URL"])
    print("  분야별 글 수:", {k: len(v) for k, v in sorted(dom.items())})
    mixed = [u for u in per if len({(d['domain'], d['topic']) for d in meta[split] if d['URL'] == u}) > 1]
    print(f"  한 URL 안에서 domain·topic 이 바뀌는 글: {len(mixed)}개 (대소문자·빈칸 차이도 셈). 이 글들과 6문장 이상인 글:")
    for u in mixed + [u for u in per if per[u] > 5 and u not in mixed]:
        at = [i for i, x in enumerate(urls) if x == u]
        seq = [f"{t or '(빈칸)'} x{len(list(g))}" for t, g in groupby(meta[split][i]["topic"] for i in at)]
        print(f"    {u} 줄 {at[0] + 1}~{at[-1] + 1} ({len(at)}문장): {' / '.join(seq)}")
    en = lines[split, "eng_Latn"]
    words, pos = [], 0
    for u, g in groupby(range(len(urls)), key=lambda i: urls[i]):
        g = list(g)
        words.append(sum(len(en[i].split()) for i in g))
    words.sort()
    print(f"  연속 구간의 영어 단어 수: 최소 {words[0]}, 중앙 {words[len(words) // 2]}, 최대 {words[-1]}, 합계 {sum(words)}")
print("dev 와 devtest 에 함께 있는 URL:", len({d["URL"] for d in meta["dev"]} & {d["URL"] for d in meta["devtest"]}))
print("dev 와 devtest 에 함께 있는 영어 문장:", len(set(lines["dev", "eng_Latn"]) & set(lines["devtest", "eng_Latn"])))

print("\n== 4. 줄 맞춤 점검 (README 의 '같은 순서' 를 따로 확인)")
stop = {"wiki", "https", "wikinews", "wikibooks", "wikivoyage", "after", "about", "their", "first", "says", "world"}
for split in ("dev", "devtest"):
    en = lines[split, "eng_Latn"]
    groups = [(u, list(g)) for u, g in groupby(range(len(en)), key=lambda i: meta[split][i]["URL"])]
    slug = [set(w for w in re.findall(r"[a-z]{4,}", re.sub(r"%[0-9A-Fa-f]{2}", " ", u.split("/wiki/")[-1]).lower())) - stop for u, _ in groups]
    body = [" ".join(en[i] for i in g).lower() for _, g in groups]
    use = [i for i in range(len(groups)) if slug[i]]
    hit = lambda k: sum(any(w in body[(i + k) % len(body)] for w in slug[i]) for i in use) / len(use)
    print(f"{split}: URL 제목의 낱말이 그 글의 영어 문장에 나오는 글 {hit(0):.1%} / 다음 글과 짝지으면 {hit(1):.1%} (글 {len(use)}개)")
    num = {i: numbers(s) for i, s in enumerate(en)}
    rate = {}
    for code in sorted(codes[split]):
        rows = lines[split, code]
        idx = [i for i in num if num[i]]
        got = [len(num[i] & numbers(rows[i])) / len(num[i]) for i in idx]
        off = [len(num[i] & numbers(rows[(i + 1) % len(rows)])) / len(num[i]) for i in idx]
        rate[code] = (sum(got) / len(got), sum(off) / len(off))
    vals = sorted(v[0] for v in rate.values())
    print(f"  영어 문장의 두 자리 이상 숫자가 같은 줄의 번역에도 있는 비율 (숫자가 있는 {len(idx)}줄): "
          f"최소 {vals[0]:.1%}, 중앙 {vals[len(vals) // 2]:.1%}; 한 줄 밀면 최대 {max(v[1] for v in rate.values()):.1%}")
    print("  낮은 언어 10개, 줄을 -3..+3 밀었을 때의 비율 (0에서만 높으면 줄이 밀린 것이 아니다):")
    for c in sorted(rate, key=lambda c: rate[c][0])[:10]:
        r = lines[split, c]
        print(f"    {c} " + " ".join(
            f"{k:+d}:{sum(len(num[i] & numbers(r[(i + k) % len(r)])) / len(num[i]) for i in idx) / len(idx):.2f}" for k in range(-3, 4)))
    same = {c: sum(a == b for a, b in zip(lines[split, c], en)) for c in codes[split] if c != "eng_Latn"}
    print("  영어 원문과 글자까지 같은 줄이 있는 언어:", {c: n for c, n in sorted(same.items(), key=lambda x: -x[1]) if n})

print("\n== 5. README·LICENSE")
docs = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.parent.name not in ("dev", "devtest") and p.suffix != ".tsv")
print("언어·메타데이터 파일이 아닌 파일:", [str(p.relative_to(ROOT)) for p in docs])
for p in docs:
    t = p.read_text(encoding="utf-8", errors="replace")
    print(f"--- {p.name} ({len(t)}자), 라이선스 관련 낱말: {re.findall(r'(?i)licen[sc]e|creative commons|cc[- ]by|copyright|terms of use', t)}")
    print(t.strip())

print("\n== 6. 언어별 표 (dev / devtest)")
print("code\tdev_lines\tdev_chars\tdev_bytes\tdevtest_lines\tdevtest_chars\tdevtest_bytes")
for k in sorted(codes["dev"]):
    a, b = info[k]["dev"], info[k].get("devtest", {"lines": "", "chars": "", "bytes": ""})
    print(k, a["lines"], a["chars"], a["bytes"], b["lines"], b["chars"], b["bytes"], sep="\t")

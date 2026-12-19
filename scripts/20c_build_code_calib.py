#!/usr/bin/env python3
"""코드 보정 글 만들기: 이 장비의 파이썬 표준 라이브러리 소스(.py) (2026-12-19, 다운로드 없음).

  .venv/bin/python -I scripts/20c_build_code_calib.py candidates   → calib/data/code_py_candidates.jsonl (겹침 검사 입력)
  .venv/bin/python -I scripts/20_calib_overlap.py jsonl calib/data/code_py_candidates.jsonl calib/overlap_code_py.tsv
  .venv/bin/python -I scripts/20c_build_code_calib.py build        → calib/data/code_py_calib.txt, code_py_heldout.txt,
                                                                     calib/items.json·calib/sources.tsv 에 항목 추가(같은 이름은 바꿔 씀)

원본: /usr/lib/python3.12 (읽기만 한다). Ubuntu 패키지 libpython3.12-stdlib / libpython3.12-minimal / python3.12-venv 3.12.3-1ubuntu0.17.
고르는 규칙 (후보):
  - /usr/lib/python3.12 아래 *.py 일반 파일 (심볼릭 링크 제외)
  - 경로 요소에 test, tests, idlelib, site-packages, dist-packages 가 있으면 제외
  - 1,024 바이트 미만, 204,800 바이트 초과 제외
  - 문서 ID = /usr/lib/ 기준 상대 경로 (예: python3.12/asyncio/base_events.py)
  - 순서: 경로 정렬 뒤 random.Random(SEED=1234).shuffle
나누기: sha256(문서 ID) 앞 8자리(16진) 정수 % 10 == 0 → heldout(약 10%), 나머지 → calib (ko_web 과 같은 규칙).
겹침: calib/overlap_code_py.tsv 에 doc_id 가 있는 파일은 통째로 뺀다 (scripts/20_calib_overlap.py 기준 그대로).
글: 파일 원문(UTF-8)의 끝 공백·줄바꿈을 지우고 파일 사이를 빈 줄 하나("\\n\\n")로 잇는다. 파일 머리에 경로 등을 덧붙이지 않는다.
무결성: 고른 파일마다 dpkg 의 md5sums(/var/lib/dpkg/info/libpython3.12-*.md5sums)와 대조한다.
"""
import csv
import datetime
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path("/usr/lib/python3.12")
BASE = Path("/usr/lib")
CAND = ROOT / "calib/data/code_py_candidates.jsonl"
OV = ROOT / "calib/overlap_code_py.tsv"
OUT_CAL = ROOT / "calib/data/code_py_calib.txt"
OUT_HELD = ROOT / "calib/data/code_py_heldout.txt"
ITEMS = ROOT / "calib/items.json"
SOURCES = ROOT / "calib/sources.tsv"
EXCL_DIRS = {"test", "tests", "idlelib", "site-packages", "dist-packages"}
MIN_B, MAX_B = 1024, 204800
SEED = 1234
HELDOUT_MOD = 10
PKG_VER = "3.12.3-1ubuntu0.17"
MD5S = [Path("/var/lib/dpkg/info/libpython3.12-stdlib:arm64.md5sums"),
        Path("/var/lib/dpkg/info/libpython3.12-minimal:arm64.md5sums"),
        Path("/var/lib/dpkg/info/python3.12-venv.md5sums")]  # ensurepip 파일 1개


def split_of(doc_id):
    return "heldout" if int(hashlib.sha256(doc_id.encode()).hexdigest()[:8], 16) % HELDOUT_MOD == 0 else "calib"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def select():
    all_py = sorted(p for p in SRC.rglob("*.py"))
    drop = {"symlink": 0, "excluded_dir": 0, "lt_1024B": 0, "gt_204800B": 0, "not_utf8": 0}
    keep = []
    for p in all_py:
        rel = p.relative_to(BASE).as_posix()
        if p.is_symlink() or not p.is_file():
            drop["symlink"] += 1
        elif EXCL_DIRS & set(p.relative_to(SRC).parts[:-1]):
            drop["excluded_dir"] += 1
        elif p.stat().st_size < MIN_B:
            drop["lt_1024B"] += 1
        elif p.stat().st_size > MAX_B:
            drop["gt_204800B"] += 1
        else:
            try:
                p.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                drop["not_utf8"] += 1
                continue
            keep.append((rel, p))
    random.Random(SEED).shuffle(keep)
    return len(all_py), drop, keep


def cmd_candidates():
    n_all, drop, keep = select()
    with open(CAND, "w", encoding="utf-8") as f:
        for rel, p in keep:
            f.write(json.dumps({"doc_id": rel, "text": p.read_text(encoding="utf-8")}, ensure_ascii=False) + "\n")
    print(json.dumps({"py_files": n_all, "drop": drop, "candidates": len(keep), "out": str(CAND.relative_to(ROOT))},
                     ensure_ascii=False, indent=1))


def md5_table():
    t = {}
    for m in MD5S:
        for line in m.read_text().splitlines():
            h, path = line.split(None, 1)
            t["/" + path.strip()] = h
    return t


def cmd_build():
    n_all, drop, keep = select()
    with open(OV, encoding="utf-8") as f:
        ov_docs = {r["doc_id"] for r in csv.DictReader(f, delimiter="\t")}
    ov_sum = json.loads(OV.with_suffix(".summary.json").read_text(encoding="utf-8"))
    assert ov_sum["docs"] == len(keep), ("겹침 검사의 문서 수가 후보 수와 다르다", ov_sum["docs"], len(keep))
    md5 = md5_table()
    files, mism = [], []
    parts = {"calib": [], "heldout": []}
    n_ov = 0
    for rel, p in keep:
        b = p.read_bytes()
        h5 = hashlib.md5(b).hexdigest()
        if md5.get(str(p)) != h5:
            mism.append(rel)
        if rel in ov_docs:
            n_ov += 1
            continue
        sp = split_of(rel)
        parts[sp].append((rel, b.decode("utf-8").rstrip()))
        files.append({"doc_id": rel, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "split": sp})
    if mism:
        print("dpkg md5 불일치:", mism, file=sys.stderr)
        sys.exit(1)
    stats = {}
    for name, out in (("calib", OUT_CAL), ("heldout", OUT_HELD)):
        body = "\n\n".join(x for _i, x in parts[name]) + "\n"
        out.write_text(body, encoding="utf-8")
        stats[name] = {"path": str(out.relative_to(ROOT)), "docs": len(parts[name]), "chars": len(body),
                       "bytes": out.stat().st_size, "sha256": sha256_file(out)}
    # 원본 묶음 해시: 고른 파일 전부(겹침 제외 전)의 "sha256  문서ID" 줄을 문서 ID 순으로 이은 것의 sha256
    allsel = sorted((rel, hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_size) for rel, p in keep)
    manifest_sha = hashlib.sha256("".join(f"{h}  {r}\n" for r, h, _s in allsel).encode()).hexdigest()
    src_bytes = sum(s for _r, _h, s in allsel)
    source = {
        "dataset": "CPython standard library source as installed on this machine (local files, no download)",
        "path": str(SRC),
        "python_version": "3.12.3",
        "package": f"Ubuntu libpython3.12-stdlib / libpython3.12-minimal / python3.12-venv {PKG_VER} (arm64)",
        "integrity": "every selected file matched the dpkg md5sums of the package (" + ", ".join(m.name for m in MD5S) + ")",
        "selected_files": len(keep),
        "selected_bytes": src_bytes,
        "selected_manifest_sha256": manifest_sha,
        "manifest_rule": "sha256 of concatenated lines '<file sha256>  <doc_id>\\n' sorted by doc_id",
        "license": "PSF-2.0 (Python Software Foundation License)",
    }
    filt = {
        "py_files_under_path": n_all,
        "excluded": drop,
        "excluded_dirs": sorted(EXCL_DIRS),
        "size_range_bytes": [MIN_B, MAX_B],
        "excluded_overlap": n_ov,
        "split_rule": f"int(sha256(doc_id)[:8], 16) % {HELDOUT_MOD} == 0 -> heldout, else calib",
        "order": f"paths sorted, then random.Random({SEED}).shuffle; files joined by one blank line, trailing whitespace stripped",
        "doc_id_rule": "path relative to /usr/lib (e.g. python3.12/asyncio/base_events.py)",
        "script": "scripts/20c_build_code_calib.py",
    }
    ovc = {"result_tsv": str(OV.relative_to(ROOT)), "docs_checked": ov_sum["docs"],
           "overlap_docs": len(ov_sum["overlap_docs"]), "overlap_rows": ov_sum["overlap_rows"],
           "overlap_eval_items": ov_sum["overlap_eval_items"]}
    items = json.loads(ITEMS.read_text(encoding="utf-8"))
    new = []
    for name, use in (("code_py_calib", "calib (expert usage statistics; first 1,048,576 tokens)"),
                      ("code_py_heldout", "heldout (generation / KL checks of pruning candidates; not used for statistics)")):
        sp = name.rsplit("_", 1)[1]
        new.append({"name": name, "use": use, **stats[sp], "source": source, "filter": filt, "overlap_check": ovc,
                    "files": [f for f in files if f["split"] == sp],
                    "doc_ids": [i for i, _x in parts[sp]]})
    items["bundles"] = [b for b in items["bundles"] if b["name"] not in ("code_py_calib", "code_py_heldout")] + new
    items["updated"] = datetime.date.today().isoformat()
    ITEMS.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    with open(SOURCES, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
        cols = list(rows[0].keys())
    rows = [r for r in rows if r["repo"] != "local:/usr/lib/python3.12"]
    rows.append({"repo": "local:/usr/lib/python3.12", "revision": f"python 3.12.3 (Ubuntu {PKG_VER})",
                 "path": f"*.py ({len(keep)} files, see calib/items.json code_py_*)",
                 "local_path": "calib/data/code_py_calib.txt + calib/data/code_py_heldout.txt",
                 "bytes": str(src_bytes), "sha256": manifest_sha,
                 "sha256_published": "dpkg md5sums (per file)", "match": "yes" if not mism else "no",
                 "license": "PSF-2.0", "downloaded_at": "not downloaded (local install) " + datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    with open(SOURCES, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"drop": drop, "excluded_overlap": n_ov, "stats": stats, "selected_bytes": src_bytes,
                      "manifest_sha256": manifest_sha}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"candidates": cmd_candidates, "build": cmd_build}[sys.argv[1]]()

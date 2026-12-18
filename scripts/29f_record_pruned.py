#!/usr/bin/env python3
"""가지치기본 하나의 출처를 기록한다 (2026-12-18, 저비트 + 가지치기 조합).

  .venv/bin/python -I scripts/29f_record_pruned.py <구성 이름> <바탕 첫 조각.gguf> <선택 목록.json> <본체.gguf> <테이블.gguf>
        [--linked-from <원래 파일>]   본체를 새로 자르지 않고 이미 있던 파일을 하드 링크한 경우

하는 일
- 본체 파일의 sha256 을 디스크에서 다시 계산한다. 같은 폴더 kept_experts.json 의 sha256(자를 때 쓴 바이트로 계산한 값)과 다르면 멈춘다.
- 테이블 파일이 기존 단일 테이블(models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf)과 같은 inode 인지 확인한다.
- models/pruned/<구성>/provenance.json 을 쓴다 (바탕·선택 목록·스크립트 커밋·해시).
- results/pruned_builds.tsv 에 한 줄 추가 (같은 구성 이름이 이미 있으면 멈춘다).
- results/model_hashes.tsv 에 본체 한 줄 추가: models/ 기준 상대 경로, 바이트, sha256, matches_published = 자체 생성
  (55_run_record.py 는 넷째 칸을 run.json 에 옮겨 적기만 하고 검사하지 않는다. 테이블은 파일 이름이 같은 기존 줄로 조회된다).
바탕 파일 sha256 은 results/model_hashes.tsv 의 기록값(받을 때 공개값과 대조한 값)을 쓴다.
"""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HASHES = ROOT / "results/model_hashes.tsv"
BUILDS = ROOT / "results/pruned_builds.tsv"
REF_TABLE = ROOT / "models/pruned/REAP128_UD-Q4_K_XL/Qwen4-35B-A3B-engram-IQ4_NL.gguf"
BUILD_COLS = ["config", "base_file", "base_sha256", "selection_file", "selection_sha256", "result_bytes", "result_sha256",
              "built_at", "method", "prune_script_commit", "table_file"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config"); ap.add_argument("base"); ap.add_argument("sel"); ap.add_argument("body"); ap.add_argument("table")
    ap.add_argument("--linked-from")
    a = ap.parse_args()
    body, base, sel, table = (Path(x).resolve() for x in (a.body, a.base, a.sel, a.table))
    folder = body.parent
    rel_models = lambda p: str(p.relative_to(ROOT / "models"))  # noqa: E731
    rel_root = lambda p: str(p.relative_to(ROOT))  # noqa: E731

    known = {r["file"]: r for r in csv.DictReader(HASHES.open(), delimiter="\t")}
    base_key = str(base.relative_to(ROOT / "models/Qwen4-35B-A3B-GGUF"))
    if base_key not in known:
        sys.exit(f"바탕 파일 해시 기록 없음: {base_key}")
    body_key = rel_models(body)
    if body_key in known or any(k.endswith("/" + body.name) for k in known):
        sys.exit(f"이미 해시 기록에 같은 이름이 있음: {body.name}")
    if BUILDS.exists() and any(r["config"] == a.config for r in csv.DictReader(BUILDS.open(), delimiter="\t")):
        sys.exit(f"pruned_builds.tsv 에 이미 있음: {a.config}")

    t0 = time.time()
    body_sha = sha(body)
    secs = time.time() - t0
    kj_path = folder / "kept_experts.json"
    kj = json.loads(kj_path.read_text())
    if kj["sha256"] != body_sha:
        sys.exit(f"sha256 불일치: 디스크 {body_sha} / 자를 때 {kj['sha256']}")
    st_t, st_r = table.stat(), REF_TABLE.stat()
    same_inode = (st_t.st_ino, st_t.st_dev) == (st_r.st_ino, st_r.st_dev)
    if not same_inode:
        sys.exit(f"테이블이 기준 테이블과 같은 inode 가 아님: {table}")

    built_at = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(body.stat().st_mtime))
    commit_head = git("rev-parse", "HEAD")
    commit_script = git("log", "-1", "--format=%H", "--", "scripts/25_prune_gguf.py")
    dirty = git("status", "--porcelain", "--", "scripts/25_prune_gguf.py")
    prov = {
        "config": a.config,
        "method": "hardlink" if a.linked_from else "pruned",
        "linked_from": rel_root(Path(a.linked_from).resolve()) if a.linked_from else None,
        "base_file": rel_root(base), "base_sha256": known[base_key]["sha256"],
        "base_sha256_source": "results/model_hashes.tsv 기록값 (다운로드 때 공개값과 대조)",
        "selection_file": rel_root(sel), "selection_sha256": sha(sel),
        "prune_script": "scripts/25_prune_gguf.py", "prune_script_sha256": sha(ROOT / "scripts/25_prune_gguf.py"),
        "prune_script_commit": commit_script, "prune_script_uncommitted": bool(dirty), "repo_head_at_record": commit_head,
        "prune_args": "--drop-mtp",
        "expert_count": [kj["expert_count_before"], kj["expert_count_after"]],
        "body_file": rel_root(body), "body_bytes": body.stat().st_size, "body_sha256": body_sha,
        "body_sha256_check": f"디스크에서 다시 계산 ({secs:.0f}초), 자를 때 계산한 값(kept_experts.json)과 일치",
        "table_file": rel_root(table), "table_bytes": st_t.st_size,
        "table_note": "기존 단일 테이블 Qwen4-35B-A3B-engram-IQ4_NL.gguf 의 하드 링크 (같은 inode). sha256 은 model_hashes.tsv 의 같은 이름 줄",
        "total_bytes": body.stat().st_size + st_t.st_size,
        "built_at": built_at, "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (folder / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=1) + "\n")

    new = not BUILDS.exists()
    with BUILDS.open("a", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        if new:
            w.writerow(BUILD_COLS)
        w.writerow([a.config, prov["base_file"], prov["base_sha256"], prov["selection_file"], prov["selection_sha256"],
                    prov["body_bytes"], body_sha, built_at, prov["method"], commit_script, prov["table_file"]])
    with HASHES.open("a", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerow([body_key, prov["body_bytes"], body_sha, "자체 생성"])
    print(f"{a.config}\t{prov['body_bytes']}\t{body_sha}\t합계 {prov['total_bytes']}\t(sha 재계산 {secs:.0f}초)")


if __name__ == "__main__":
    main()

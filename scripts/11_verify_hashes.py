#!/usr/bin/env python3
"""받은 모델 파일의 sha256 을 계산해 저장소가 공개한 값(results/unsloth_gguf_files.tsv)과 비교하고
results/model_hashes.tsv 에 기록한다.

사용: scripts/11_verify_hashes.py models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL
      scripts/11_verify_hashes.py <폴더> [--published <공개 목록 TSV> ...] [--alias <저장한 이름>=<공개 목록의 경로> ...]

  --published  공개값을 찾을 목록(scripts/list_hf_files.py 출력 형식). 여러 번 줄 수 있다.
               주지 않으면 results/unsloth_gguf_files.tsv 하나 (기존 동작).
  --alias      저장할 때 이름을 바꾼 파일을 공개 목록의 경로와 짝짓는다 (내용은 같아야 일치로 나온다).
               예: Qwen4-35B-A3B-engram-IQ4_NL.gguf=engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file

기록하는 file 칸: models/Qwen4-35B-A3B-GGUF 아래 폴더면 그 기준 상대 경로(기존과 같음),
그 밖의 models/ 아래 폴더(예: models/pruned/<구성>)면 models/ 기준 상대 경로.
공개값을 찾는 열쇠: --alias 가 있으면 그 경로, 없으면 위 상대 경로, models/Qwen4-35B-A3B-GGUF 밖이면 파일 이름.
(2026-12-16: anik-jha 공개 목록과 이름을 바꿔 저장한 Unsloth 테이블 파일을 대조하려고 두 옵션을 추가)
"""
import argparse
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--published", action="append", default=None)
ap.add_argument("--alias", action="append", default=[])
a = ap.parse_args()

folder = Path(a.folder).resolve()
base = ROOT / "models" / "Qwen4-35B-A3B-GGUF"
in_base = folder == base or base in folder.parents
pub_files = [Path(p) for p in a.published] if a.published else [ROOT / "results" / "unsloth_gguf_files.tsv"]
alias = dict(x.split("=", 1) for x in a.alias)

published = {}
for pf in pub_files:
    with pf.open() as f:
        for row in csv.reader((l for l in f if not l.startswith("#")), delimiter="\t"):
            if row and row[0] != "size_GB":
                published[row[3]] = (int(row[1]), row[2])

out = ROOT / "results" / "model_hashes.tsv"
known = out.read_text().splitlines() if out.exists() else ["file\tsize_bytes\tsha256\tmatches_published"]
ok = True
for p in sorted(folder.glob("*.gguf")):
    rel = str(p.relative_to(base if in_base else ROOT / "models"))
    key = alias.get(p.name, rel if in_base else p.name)
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    digest, size = h.hexdigest(), p.stat().st_size
    match = published.get(key) == (size, digest)
    ok &= match
    line = f"{rel}\t{size}\t{digest}\t{'yes' if match else 'NO'}"
    known = [l for l in known if not l.startswith(rel + "\t")] + [line]
    print(line + ("" if key == rel else f"\t(공개 목록의 {key} 와 대조)"))
out.write_text("\n".join(known) + "\n")
sys.exit(0 if ok else 1)

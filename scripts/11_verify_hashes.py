#!/usr/bin/env python3
"""받은 모델 파일의 sha256 을 계산해 저장소가 공개한 값(results/unsloth_gguf_files.tsv)과 비교하고
results/model_hashes.tsv 에 기록한다.

사용: scripts/11_verify_hashes.py models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL
"""
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
folder = Path(sys.argv[1]).resolve()
base = ROOT / "models" / "Qwen4-35B-A3B-GGUF"

published = {}
with (ROOT / "results" / "unsloth_gguf_files.tsv").open() as f:
    for row in csv.reader((l for l in f if not l.startswith("#")), delimiter="\t"):
        if row and row[0] != "size_GB":
            published[row[3]] = (int(row[1]), row[2])

out = ROOT / "results" / "model_hashes.tsv"
known = out.read_text().splitlines() if out.exists() else ["file\tsize_bytes\tsha256\tmatches_published"]
ok = True
for p in sorted(folder.glob("*.gguf")):
    rel = str(p.relative_to(base))
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    digest, size = h.hexdigest(), p.stat().st_size
    match = published.get(rel) == (size, digest)
    ok &= match
    line = f"{rel}\t{size}\t{digest}\t{'yes' if match else 'NO'}"
    known = [l for l in known if not l.startswith(rel + "\t")] + [line]
    print(line)
out.write_text("\n".join(known) + "\n")
sys.exit(0 if ok else 1)

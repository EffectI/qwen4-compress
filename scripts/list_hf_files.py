#!/usr/bin/env python3
"""Hugging Face 저장소의 파일 목록, 크기, sha256 을 TSV 로 출력한다 (메타데이터만 조회, 다운로드 없음).

사용: scripts/list_hf_files.py unsloth/Qwen4-35B-A3B-GGUF > results/unsloth_gguf_files.tsv
"""
import json
import sys
import urllib.request

repo = sys.argv[1] if len(sys.argv) > 1 else "unsloth/Qwen4-35B-A3B-GGUF"
url = f"https://huggingface.co/api/models/{repo}?blobs=true"
with urllib.request.urlopen(url, timeout=60) as r:
    m = json.load(r)

print(f"# repo={m['id']} commit={m.get('sha')} lastModified={m.get('lastModified')}")
print("size_GB\tsize_bytes\tsha256\tfile")
for s in sorted(m.get("siblings", []), key=lambda s: s["rfilename"]):
    size = s.get("size") or 0
    sha = (s.get("lfs") or {}).get("sha256", "")
    print(f"{size / 1e9:.2f}\t{size}\t{sha}\t{s['rfilename']}")

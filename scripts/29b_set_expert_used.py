#!/usr/bin/env python3
"""GGUF 를 복사하면서 {arch}.expert_used_count (토큰마다 고르는 전문가 수) 하나만 바꾼다 (2026-12-17 지시 D).

사용: .venv/bin/python -I scripts/29b_set_expert_used.py <입력.gguf> <출력.gguf> <새 값>
KV 값은 UINT32 스칼라라 길이가 바뀌지 않는다. 파일 전체를 복사한 뒤 그 4바이트만 고쳐 쓰고,
다시 읽어 값과 나머지 바이트(바뀐 4바이트 밖)가 원본과 같은지 확인한다.
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "llama.cpp" / "gguf-py"))
import gguf  # noqa: E402
from gguf import GGUFValueType as VT  # noqa: E402


def main():
    src, dst, new = sys.argv[1], sys.argv[2], int(sys.argv[3])
    r = gguf.GGUFReader(src)
    arch = r.fields["general.architecture"].contents()
    key = f"{arch}.expert_used_count"
    f = r.fields[key]
    if f.types != [VT.UINT32]:
        sys.exit(f"{key} 형식이 UINT32 가 아니다: {f.types}")
    old = int(f.contents())
    n_exp = int(r.fields[f"{arch}.expert_count"].contents())
    if not (0 < new <= n_exp):
        sys.exit(f"새 값 {new} 이 범위 밖 (expert_count {n_exp})")
    off = f.offset + sum(int(p.nbytes) for p in f.parts[:-1])
    assert struct.unpack("<I", bytes(r.data[off:off + 4]))[0] == old
    del r
    tmp = Path(dst + ".part")
    shutil.copyfile(src, tmp)
    with open(tmp, "r+b") as fo:
        fo.seek(off)
        fo.write(struct.pack("<I", new))
    r2 = gguf.GGUFReader(str(tmp))
    got = int(r2.fields[key].contents())
    assert got == new, (got, new)
    del r2
    # 바뀐 4바이트 밖이 같은지: 앞부분과 뒷부분 해시 비교
    def h(path, skip):
        hs = hashlib.sha256()
        with open(path, "rb") as fi:
            pos = 0
            while True:
                b = fi.read(1 << 24)
                if not b:
                    break
                if pos <= skip < pos + len(b):
                    b = b[:skip - pos] + b"\0\0\0\0" + b[skip - pos + 4:]
                hs.update(b)
                pos += len(b)
        return hs.hexdigest()
    assert h(src, off) == h(str(tmp), off), "바뀐 4바이트 밖이 다르다"
    tmp.rename(dst)
    print(f"{dst}: {key} {old} -> {new} (오프셋 {off}), 나머지 바이트 원본과 같음")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main()

#!/usr/bin/env python3
"""GGUF 에서 층별로 고른 전문가만 남긴 가지치기본을 쓴다 (재양자화 없음, 바이트 복사).

선택 목록 JSON 은 {"keep": {"0": [번호, ...], ...}} (research/sources/anik-jha_REAP128/selections/qwen4-reap50.json 형식)
또는 {"0": [...], ...} 를 받는다. 남긴 번호는 오름차순으로 쓴다 (--keep-order 를 주면 목록 순서 그대로).

하는 일
- 전문가 축이 있는 텐서(ffn_{gate,up,down,gate_up}_exps.*, ffn_gate_inp.weight, exp_probs_b.*: 마지막 차원 = expert_count)에서
  선택 번호의 바이트만 복사한다. 전문가 하나 = 텐서 바이트 / expert_count, 이것이 양자화 블록의 정수 배인지 검사한다.
- KV {arch}.expert_count 를 남긴 개수로 바꾼다. 층마다 남긴 개수가 같아야 한다 (expert_count 는 모델 전체 값).
- 분할 KV(split.no, split.count, split.tensors.count)를 빼고 단일 파일로 쓴다. 다른 조각의 텐서(예: per_layer_token_embd,
  N-gram 테이블)는 쓰지 않으므로 서버에서 --ple 로 따로 지정한다.
- --drop-mtp: MTP 블록(blk.<n_layer>.* , nextn_predict_layers 개)을 빼고 block_count 를 줄이고 nextn_predict_layers 를 0 으로,
  길이가 block_count 인 배열 KV 를 앞에서부터 줄인다.
- 그 밖의 KV 는 원본 바이트를 그대로 복사하고 순서도 유지한다. 텐서 순서도 원본 순서다.

사용:
  .venv/bin/python -I scripts/25_prune_gguf.py --src <원본 첫 조각.gguf> --sel <선택.json> --out <출력.gguf> [--drop-mtp]
        [--kept-json <kept_experts.json>] [--dry-run]
  --compare <기준.gguf> : 쓴 뒤 출력과 기준 파일을 텐서별로 바이트 비교하고 헤더(KV·텐서 정보) 차이를 출력한다.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "llama.cpp" / "gguf-py"))
import gguf  # noqa: E402
from gguf import GGUFValueType as VT  # noqa: E402

SPLIT_KEYS = {"split.no", "split.count", "split.tensors.count"}
EXPERT_TENSOR_RE = re.compile(r"^blk\.(\d+)\.(ffn_(gate|up|down|gate_up)_exps\.(weight|bias|scale)|ffn_gate_inp\.weight|exp_probs_b\.bias)$")

SCALAR_FMT = {VT.UINT8: "<B", VT.INT8: "<b", VT.UINT16: "<H", VT.INT16: "<h", VT.UINT32: "<I", VT.INT32: "<i",
              VT.FLOAT32: "<f", VT.BOOL: "<?", VT.UINT64: "<Q", VT.INT64: "<q", VT.FLOAT64: "<d"}


def enc_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<Q", len(b)) + b


def enc_kv(key: str, types, value) -> bytes:
    """스칼라 또는 숫자·불 배열 KV 를 원래 형식으로 다시 쓴다 (바꾼 KV 에만 쓴다)."""
    out = enc_str(key) + struct.pack("<I", int(types[0]))
    if types[0] == VT.ARRAY:
        sub = types[-1]
        if sub not in SCALAR_FMT:
            raise ValueError(f"{key}: 배열 원소 형식 {sub} 은 다시 쓰지 못한다")
        out += struct.pack("<I", int(sub)) + struct.pack("<Q", len(value))
        out += b"".join(struct.pack(SCALAR_FMT[sub], v) for v in value)
    else:
        out += struct.pack(SCALAR_FMT[types[0]], value)
    return out


def field_bytes(r, f) -> bytes:
    n = sum(int(p.nbytes) for p in f.parts)
    return bytes(r.data[f.offset:f.offset + n])


def load_sel(path, n_layer, n_expert, keep_order):
    d = json.loads(Path(path).read_text())
    keep = d.get("keep", d)
    sel = {}
    for k, v in keep.items():
        il = int(k)
        ids = [int(x) for x in v]
        if len(set(ids)) != len(ids):
            sys.exit(f"층 {il}: 중복 번호")
        if any(x < 0 or x >= n_expert for x in ids):
            sys.exit(f"층 {il}: 범위 밖 번호 (expert_count {n_expert})")
        sel[il] = ids if keep_order else sorted(ids)
    missing = [il for il in range(n_layer) if il not in sel]
    extra = [il for il in sel if il >= n_layer]
    if missing or extra:
        sys.exit(f"선택 목록의 층이 맞지 않다: 빠짐 {missing}, 남음 {extra} (MoE 층 0..{n_layer - 1})")
    counts = {len(v) for v in sel.values()}
    if len(counts) != 1:
        sys.exit(f"층마다 남긴 개수가 다르다: {sorted(counts)} (expert_count 는 모델 전체 값이므로 같아야 한다)")
    return sel, counts.pop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--sel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--drop-mtp", action="store_true")
    ap.add_argument("--keep-order", action="store_true")
    ap.add_argument("--kept-json")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--compare")
    a = ap.parse_args()

    t0 = time.time()
    r = gguf.GGUFReader(a.src)
    arch = r.fields["general.architecture"].contents()
    kv = lambda k: r.fields[f"{arch}.{k}"].contents() if f"{arch}.{k}" in r.fields else None  # noqa: E731
    E = int(kv("expert_count"))
    block_count = int(kv("block_count"))
    nextn = int(kv("nextn_predict_layers") or 0)
    n_layer = block_count - nextn
    alignment = int(r.fields["general.alignment"].contents()) if "general.alignment" in r.fields else 32
    # 다른 조각에 본체 텐서가 있으면(예: BF16 은 본체가 조각 1·2 에 걸친다) 단일 파일로 쓸 수 없으므로 멈춘다.
    # 다른 조각에 N-gram 테이블(per_layer_token_embd)만 있으면 테이블은 --ple 로 따로 지정하면 된다.
    n_split = int(r.fields["split.count"].contents()) if "split.count" in r.fields else 1
    if n_split > 1:
        m = re.match(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", a.src)
        if not m:
            sys.exit(f"분할 파일 이름 형식을 알 수 없다: {a.src}")
        for i in range(2, n_split + 1):
            sib = f"{m.group(1)}-{i:05d}-of-{m.group(3)}.gguf"
            names = [t.name for t in gguf.GGUFReader(sib).tensors]
            other = [x for x in names if not x.startswith("per_layer_token_embd")]
            if other:
                sys.exit(f"{sib} 에 본체 텐서 {len(other)}개가 있다 (예: {other[:3]}). 여러 조각에 걸친 본체는 지원하지 않는다")
            print(f"조각 {i}: 테이블만 있음 ({names}) → 출력에 넣지 않음, 서버에서 --ple 로 지정")
    sel, K = load_sel(a.sel, n_layer, E, a.keep_order)
    new_block_count = n_layer if a.drop_mtp else block_count
    print(f"arch={arch} block_count={block_count} nextn={nextn} MoE층={n_layer} expert_count {E}->{K} "
          f"drop_mtp={a.drop_mtp} alignment={alignment}")

    # 텐서 목록과 전문가 텐서 확인
    plan = []  # (tensor, layer or None)
    for t in r.tensors:
        m = re.match(r"^blk\.(\d+)\.", t.name)
        il = int(m.group(1)) if m else None
        if a.drop_mtp and il is not None and il >= n_layer:
            continue
        ne = [int(x) for x in t.shape]
        if EXPERT_TENSOR_RE.match(t.name):
            if ne[-1] != E:
                sys.exit(f"{t.name}: 마지막 차원 {ne[-1]} != expert_count {E}")
            if il not in sel:
                sys.exit(f"{t.name}: 선택 목록에 층 {il} 이 없다 (MTP 블록이면 --drop-mtp)")
            blck, tsize = gguf.GGML_QUANT_SIZES[t.tensor_type]
            per_elems = int(np.prod(ne[:-1]))
            if per_elems % blck:
                sys.exit(f"{t.name}: 전문가 하나의 원소 수 {per_elems} 가 블록 크기 {blck} 의 배수가 아니다")
            per = per_elems // blck * tsize
            if per * E != int(t.n_bytes):
                sys.exit(f"{t.name}: 전문가 하나 {per} B × {E} != 텐서 {t.n_bytes} B")
            plan.append((t, il, per))
        else:
            if il is not None and ne and ne[-1] == E and len(ne) > 1:
                sys.exit(f"{t.name}: 전문가 축으로 보이는 차원이 있으나 규칙에 없는 이름이다. 확인 필요")
            plan.append((t, None, None))

    # KV: 원본 순서, 바꾼 것만 다시 인코딩
    kv_blobs = []
    changed = []
    for name, f in r.fields.items():
        if name.startswith("GGUF."):
            continue
        if name in SPLIT_KEYS:
            changed.append(f"{name}: 뺌")
            continue
        if name == f"{arch}.expert_count":
            kv_blobs.append(enc_kv(name, f.types, K)); changed.append(f"{name}: {E} -> {K}"); continue
        if a.drop_mtp and nextn:
            if name == f"{arch}.block_count":
                kv_blobs.append(enc_kv(name, f.types, new_block_count))
                changed.append(f"{name}: {block_count} -> {new_block_count}"); continue
            if name == f"{arch}.nextn_predict_layers":
                kv_blobs.append(enc_kv(name, f.types, 0)); changed.append(f"{name}: {nextn} -> 0"); continue
            if f.types[0] == VT.ARRAY and len(f.data) == block_count:
                vals = list(f.contents())[:new_block_count]
                kv_blobs.append(enc_kv(name, f.types, vals))
                changed.append(f"{name}: 길이 {block_count} -> {new_block_count}"); continue
        kv_blobs.append(field_bytes(r, f))
    for c in changed:
        print("KV", c)

    # 텐서 정보
    def pad(n):
        return (alignment - n % alignment) % alignment
    infos = []
    off = 0
    sizes = []
    for t, il, per in plan:
        ne = [int(x) for x in t.shape]
        nbytes = int(t.n_bytes)
        if il is not None:
            ne = ne[:-1] + [K]
            nbytes = per * K
        info = enc_str(t.name) + struct.pack("<I", len(ne)) + b"".join(struct.pack("<Q", x) for x in ne)
        info += struct.pack("<I", int(t.tensor_type)) + struct.pack("<Q", off)
        infos.append(info)
        sizes.append(nbytes)
        off += nbytes + pad(nbytes)
    version = int(r.fields["GGUF.version"].contents())
    header = b"GGUF" + struct.pack("<I", version) + struct.pack("<Q", len(plan)) + struct.pack("<Q", len(kv_blobs))
    header += b"".join(kv_blobs) + b"".join(infos)
    header += b"\0" * pad(len(header))
    total = len(header) + off
    n_exp_t = sum(1 for _, il, _ in plan if il is not None)
    print(f"텐서 {len(plan)}개 (전문가 텐서 {n_exp_t}개, 원본 {len(r.tensors)}개), KV {len(kv_blobs)}개, "
          f"헤더 {len(header)} B, 예상 파일 크기 {total} B")
    if a.dry_run:
        return

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    with open(out, "wb") as fo:
        fo.write(header); h.update(header)
        for (t, il, per), nbytes in zip(plan, sizes):
            src = r.data[t.data_offset:t.data_offset + int(t.n_bytes)]
            if il is None:
                buf = src
            else:
                buf = np.ascontiguousarray(src.reshape(E, per)[np.asarray(sel[il])])
            mv = memoryview(buf).cast("B")
            assert len(mv) == nbytes
            fo.write(mv); h.update(mv)
            p = pad(nbytes)
            if p:
                fo.write(b"\0" * p); h.update(b"\0" * p)
    size = out.stat().st_size
    assert size == total, (size, total)
    print(f"썼다: {out} {size} B sha256 {h.hexdigest()} ({time.time() - t0:.0f} s)")

    if a.kept_json:
        kj = {"source": str(Path(a.src).resolve()), "selection": str(Path(a.sel).resolve()), "expert_count_before": E,
              "expert_count_after": K, "drop_mtp": a.drop_mtp, "output": str(out.resolve()), "sha256": h.hexdigest(),
              "kept": {str(il): sel[il] for il in sorted(sel)}}
        Path(a.kept_json).write_text(json.dumps(kj, ensure_ascii=False, indent=1) + "\n")
        print("남긴 전문가 목록:", a.kept_json)

    if a.compare:
        compare(out, Path(a.compare))


def compare(p1: Path, p2: Path):
    r1, r2 = gguf.GGUFReader(str(p1)), gguf.GGUFReader(str(p2))
    k1 = [k for k in r1.fields if not k.startswith("GGUF.")]
    k2 = [k for k in r2.fields if not k.startswith("GGUF.")]
    print(f"[비교] KV 수 {len(k1)} / {len(k2)}, 순서 같음: {k1 == k2}")
    for k in k1:
        if k in r2.fields and field_bytes(r1, r1.fields[k]) != field_bytes(r2, r2.fields[k]):
            print(f"[비교] KV 바이트 다름: {k}")
    print(f"[비교] KV 한쪽에만: {sorted(set(k1) ^ set(k2))}")
    n1 = [t.name for t in r1.tensors]; n2 = [t.name for t in r2.tensors]
    print(f"[비교] 텐서 수 {len(n1)} / {len(n2)}, 이름·순서 같음: {n1 == n2}")
    t2 = {t.name: t for t in r2.tensors}
    nd = 0
    for t in r1.tensors:
        u = t2.get(t.name)
        if u is None:
            print(f"[비교] 기준에 없음: {t.name}"); nd += 1; continue
        same_meta = (t.tensor_type == u.tensor_type and list(t.shape) == list(u.shape)
                     and t.data_offset - r1.data_offset == u.data_offset - r2.data_offset)
        same_data = bytes(r1.data[t.data_offset:t.data_offset + int(t.n_bytes)]) == \
            bytes(r2.data[u.data_offset:u.data_offset + int(u.n_bytes)])
        if not (same_meta and same_data):
            nd += 1
            print(f"[비교] 다름: {t.name} meta={same_meta} data={same_data}")
    print(f"[비교] 데이터 시작 오프셋 {r1.data_offset} / {r2.data_offset}; 텐서 차이 {nd}개")


if __name__ == "__main__":
    main()

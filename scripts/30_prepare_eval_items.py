#!/usr/bin/env python3
"""평가 문항을 고정 시드로 추출한다 (업무지시서 6장).

- results/eval_items.json : 추출한 문항 ID, 데이터셋 리비전, 시드 (Git 에 올림)
- data/eval/<벤치마크>.jsonl : 실제 문항 (Git 제외, 이 스크립트로 다시 만들 수 있음)

모든 구성은 이 파일만 읽으므로 문항이 구성 사이에 달라지지 않는다.
평가 분할(test)만 건드린다. 보정용 데이터는 별도 스크립트에서 다른 분할로 만든다.

사용: .venv/bin/python scripts/30_prepare_eval_items.py
"""
import json
import random
from pathlib import Path

from datasets import get_dataset_config_names, load_dataset
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261205
N = 300

api = HfApi()
out_items = {"seed": SEED, "sampling": "random.Random(seed).sample(range(n), k), 정렬", "benchmarks": {}}
data_dir = ROOT / "data" / "eval"
data_dir.mkdir(parents=True, exist_ok=True)


def revision(repo):
    return api.dataset_info(repo).sha


def write_jsonl(name, rows):
    path = data_dir / f"{name}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return str(path.relative_to(ROOT))


def pick(n, k):
    return sorted(random.Random(SEED).sample(range(n), k))


# 1) MMLU-Pro (test 전체에서 300)
repo = "TIGER-Lab/MMLU-Pro"
rev = revision(repo)
ds = load_dataset(repo, split="test", revision=rev)
idx = pick(len(ds), N)
rows = [dict(ds[i], item_id=f"mmlu_pro/{ds[i]['question_id']}") for i in idx]
out_items["benchmarks"]["mmlu_pro"] = {
    "dataset": repo, "revision": rev, "split": "test", "pool_size": len(ds), "n": len(rows),
    "file": write_jsonl("mmlu_pro", rows), "item_ids": [r["item_id"] for r in rows],
}

# 2) GSM8K (main / test 에서 300). 문항 ID 가 없어 test 분할 안의 순번을 ID 로 쓴다.
repo = "openai/gsm8k"
rev = revision(repo)
ds = load_dataset(repo, "main", split="test", revision=rev)
idx = pick(len(ds), N)
rows = [dict(ds[i], item_id=f"gsm8k/test/{i}") for i in idx]
out_items["benchmarks"]["gsm8k"] = {
    "dataset": repo, "config": "main", "revision": rev, "split": "test", "pool_size": len(ds), "n": len(rows),
    "file": write_jsonl("gsm8k", rows), "item_ids": [r["item_id"] for r in rows],
}

# 3) HumanEval (164 전체)
repo = "openai/openai_humaneval"
rev = revision(repo)
ds = load_dataset(repo, split="test", revision=rev)
rows = [dict(r, item_id=f"humaneval/{r['task_id']}") for r in ds]
out_items["benchmarks"]["humaneval"] = {
    "dataset": repo, "revision": rev, "split": "test", "pool_size": len(ds), "n": len(rows),
    "file": write_jsonl("humaneval", rows), "item_ids": [r["item_id"] for r in rows],
}

# 4) KMMLU (45개 과목의 test 를 과목 이름순으로 이어 붙인 전체에서 300)
repo = "HAERAE-HUB/KMMLU"
rev = revision(repo)
pool = []
for cfg in sorted(get_dataset_config_names(repo, revision=rev)):
    ds = load_dataset(repo, cfg, split="test", revision=rev)
    for i, r in enumerate(ds):
        pool.append(dict(r, subject=cfg, item_id=f"kmmlu/{cfg}/test/{i}"))
idx = pick(len(pool), N)
rows = [pool[i] for i in idx]
out_items["benchmarks"]["kmmlu"] = {
    "dataset": repo, "revision": rev, "split": "test", "pool_size": len(pool), "n": len(rows),
    "file": write_jsonl("kmmlu", rows), "item_ids": [r["item_id"] for r in rows],
}

(ROOT / "results").mkdir(exist_ok=True)
with (ROOT / "results" / "eval_items.json").open("w", encoding="utf-8") as f:
    json.dump(out_items, f, ensure_ascii=False, indent=1)

for name, b in out_items["benchmarks"].items():
    print(f"{name}: {b['n']} / {b['pool_size']}  ({b['dataset']} @ {b['revision'][:8]})")

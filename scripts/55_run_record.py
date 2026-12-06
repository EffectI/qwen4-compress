#!/usr/bin/env python3
"""실행 기록과 자동 점검. scripts/50_run_eval.sh 가 평가 앞뒤로 부른다.

  55_run_record.py start  <실행 ID> [문항 수 제한]   → results/raw/<실행 ID>/run.json 을 만든다
  55_run_record.py finish <실행 ID>                  → scores.json 의 점수와 실패 문항 수, 속도·메모리·온도를 채운다

run.json 에 남기는 것: 실행 ID, 이 저장소의 커밋, 모델 파일과 해시, llama.cpp 커밋, 서버 실행 인자, 장비 구성(1대/RPC),
슬롯 수와 슬롯당 컨텍스트(서버 로그에서 읽은 값), 평가·채점·분석 스크립트와 문항 파일의 해시.

시작 전 점검 (맞지 않으면 평가를 시작하지 않는다, 종료 코드 3):
  - 서버 로그의 슬롯당 컨텍스트가 32768 이 아님, 슬롯 수가 4 가 아님, 서버 인자의 추론이 off 가 아님,
    temperature 가 0 이 아님, 시드가 1234 가 아님 (고정 설정과 다른 실행을 막는다)
  - 모델 파일의 해시 기록이 없음
점수는 scripts/57_score.py 가 만든 scores.json 에서만 읽는다. 빈 응답과 추출 실패는 오답으로 세어 분모에 남기고
건수를 따로 적는다. 실패 비율로 실행을 버리는 기준은 두지 않는다 (EVAL_CRITERIA.md 4.1).
"""
import csv
import glob
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "logs" / "run"
CTX_PER_SLOT = 32768
MAX_GEN_TOKS = 4096       # 태스크 설정(scripts/lm_eval_tasks/*.yaml)의 max_gen_toks. 그 파일의 해시가 함께 기록된다
FIXED = {"np": 4, "reasoning": "off", "temperature": 0.0, "seed": 1234}
EVAL_FILES = ["scripts/50_run_eval.sh", "scripts/55_run_record.py", "scripts/57_score.py", "scripts/score_humaneval.py",
              "scripts/56_compare_runs.py", "scripts/58_retention.py", "EVAL_CRITERIA.md",
              "scripts/lm_eval_tasks/utils.py", "results/eval_items.json",
              *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "scripts/lm_eval_tasks").glob("*.yaml")),
              *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "data/eval").glob("*.jsonl"))]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest()


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def read(name):
    p = RUN / name
    return p.read_text().strip() if p.exists() else ""


def side_logs():
    """현재 서버의 서버·메모리·온도 로그 경로."""
    name, ts = read("name"), read("ts")
    return {"server": read("server_log"),
            "mem": str(ROOT / f"logs/mem_{name}_{ts}.csv"),
            "temp": str(ROOT / f"logs/temp_{name}_{ts}.csv")}


def size(p):
    return Path(p).stat().st_size if p and Path(p).exists() else 0


def tail_from(path, offset):
    if not path or not Path(path).exists():
        return ""
    with open(path, "rb") as f:
        f.seek(offset)
        return f.read().decode("utf-8", "replace")


def _git(args):
    import subprocess
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def start(run_id, limit):
    out = ROOT / "results" / "raw" / run_id
    out.mkdir(parents=True, exist_ok=True)
    rec_path = out / "run.json"
    logs = side_logs()
    head = Path(logs["server"]).read_text(errors="replace")[:20000] if logs["server"] else ""
    args = next((l[2:] for l in head.splitlines()[1:2] if l.startswith("# ")), "")
    m = re.search(r"n_slots = (\d+), n_ctx_slot = (\d+)", head)
    model = re.search(r" -m (\S+)", args)
    files = []
    if model:
        folder = (ROOT / model.group(1)).parent
        known = {}
        hp = ROOT / "results" / "model_hashes.tsv"
        if hp.exists():
            for row in csv.DictReader(hp.open(), delimiter="\t"):
                known[row["file"]] = row
        for p in sorted(folder.glob("*.gguf")):
            rel = next((k for k in known if k.endswith("/" + p.name) or k == p.name), None)
            files.append({"file": str(p.relative_to(ROOT)), "size_bytes": p.stat().st_size,
                          "sha256": known[rel]["sha256"] if rel else None,
                          "matches_published": known[rel]["matches_published"] if rel else None})
    commit = ""
    cp = ROOT / "results" / "llama_cpp_commit.txt"
    if cp.exists():
        commit = dict(l.split("=", 1) for l in cp.read_text().splitlines() if "=" in l).get("commit", "")
    prev = json.loads(rec_path.read_text()) if rec_path.exists() else None
    rec = {
        "run_id": run_id,
        "code_commit": _git(["rev-parse", "HEAD"]),
        "code_uncommitted_changes": _git(["status", "--porcelain", "--", "scripts", "EVAL_CRITERIA.md"]).splitlines(),
        "started_at": prev["started_at"] if prev else now(),
        "resumed_at": (prev.get("resumed_at", []) + [now()]) if prev else [],
        "limit": int(limit) if limit else None,
        "settings": {"reasoning": (re.search(r"--reasoning (\S+)", args) or [None, None])[1],
                     "np": int((re.search(r" -np (\d+)", args) or [0, 0])[1]),
                     "seed": int((re.search(r"--seed (\d+)", args) or [0, 0])[1]),
                     "temperature": (re.search(r"--temp (\S+)", args) or [None, None])[1],
                     "ctx_per_slot_target": CTX_PER_SLOT, "max_gen_toks": MAX_GEN_TOKS},
        "server": {"args": args, "log": logs["server"],
                   "n_slots": int(m.group(1)) if m else None, "n_ctx_slot": int(m.group(2)) if m else None,
                   "topology": "RPC (여러 대)" if "--rpc" in args else "1대"},
        "model_files": files,
        "llama_cpp_commit": commit,
        "eval_files_sha256": {f: sha(ROOT / f) for f in EVAL_FILES if (ROOT / f).exists()},
        "log_offsets": prev["log_offsets"] if prev else {k: size(v) for k, v in logs.items()},
        "log_paths": logs,
    }
    rec_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    print(f"실행 기록: {rec_path.relative_to(ROOT)}")
    bad = []
    if rec["server"]["n_ctx_slot"] != CTX_PER_SLOT:
        bad.append(f"슬롯당 컨텍스트 {rec['server']['n_ctx_slot']} (기대 {CTX_PER_SLOT})")
    if rec["server"]["n_slots"] != FIXED["np"] or rec["settings"]["np"] != FIXED["np"]:
        bad.append(f"슬롯 수 {rec['server']['n_slots']}, -np {rec['settings']['np']} (기대 {FIXED['np']})")
    if rec["settings"]["reasoning"] != FIXED["reasoning"]:
        bad.append(f"추론 설정 {rec['settings']['reasoning']} (기대 {FIXED['reasoning']})")
    if rec["settings"]["temperature"] is None or float(rec["settings"]["temperature"]) != FIXED["temperature"]:
        bad.append(f"temperature {rec['settings']['temperature']} (기대 {FIXED['temperature']})")
    if rec["settings"]["seed"] != FIXED["seed"]:
        bad.append(f"시드 {rec['settings']['seed']} (기대 {FIXED['seed']})")
    missing = [f for f in EVAL_FILES if not (ROOT / f).exists()]
    if missing:
        bad.append("평가 파일 없음: " + ", ".join(missing))
    if any(f["sha256"] is None for f in files) or not files:
        bad.append("모델 해시 기록 없음 (scripts/11_verify_hashes.py 를 먼저 실행)")
    if bad:
        print("실행 전 점검 실패: " + "; ".join(bad), file=sys.stderr)
        sys.exit(3)


def finish(run_id):
    out = ROOT / "results" / "raw" / run_id
    rec_path = out / "run.json"
    rec = json.loads(rec_path.read_text())
    sp = out / "scores.json"
    if not sp.exists():
        print(f"채점 결과 없음: {sp}", file=sys.stderr)
        sys.exit(3)
    sc = json.loads(sp.read_text())
    bench = {t: {k: v for k, v in b.items() if k != "items"} for t, b in sc["benchmarks"].items()}
    violations = []

    off, paths = rec["log_offsets"], rec["log_paths"]
    gen = [(float(a), int(b)) for a, b in re.findall(r"\|\s+eval time =\s*([0-9.]+) ms /\s*(\d+) tokens", tail_from(paths["server"], off["server"]))]
    toks, ms = sum(t for _, t in gen), sum(m for m, _ in gen)
    speed = {"requests": len(gen), "gen_tokens": toks, "gen_seconds_sum": round(ms / 1000, 1),
             "tok_per_s_per_slot": round(toks / (ms / 1000), 2) if ms else None,
             "hit_max_gen_toks": sum(1 for _, t in gen if t >= MAX_GEN_TOKS)}
    mem = [l.split(",") for l in tail_from(paths["mem"], off["mem"]).splitlines() if l[:1].isdigit()]
    mem = [r for r in mem if len(r) >= 4 and r[1].isdigit()]
    temps = [int(m.group(1)) for l in tail_from(paths["temp"], off["temp"]).splitlines() if (m := re.match(r"[^,]+,\s*(\d+)", l))]
    elapsed = (out / "elapsed.txt").read_text().strip().splitlines() if (out / "elapsed.txt").exists() else []
    rec.update({
        "finished_at": now(),
        "scoring_version": sc["scoring_version"],
        "scorer_sha256": sc["scorer_sha256"],
        "benchmarks": bench,
        "mean_score": sc["mean_score"],
        "speed": speed,
        "memory_mib": {"system_used_max": max((int(r[1]) for r in mem), default=None),
                       "available_min": min((int(r[2]) for r in mem), default=None),
                       "server_rss_max": max((int(r[3]) for r in mem if r[3].strip().isdigit()), default=None)},
        "gpu_temp_max_c": max(temps, default=None),
        "elapsed": elapsed,
        "violations": violations,
        "auto_check": "실패" if violations else "통과",
    })
    rec_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    for task, b in bench.items():
        print(f"{task:10s} n={b['n']:4d} 점수={b['score']:.4f} 빈응답={b['empty']} 추출실패={b['no_match']}")
    print(f"평균={rec['mean_score']:.4f}  출력 상한 도달={speed['hit_max_gen_toks']}  tok/s(슬롯당)={speed['tok_per_s_per_slot']}  "
          f"최대 메모리={rec['memory_mib']['system_used_max']}MiB  최고 온도={rec['gpu_temp_max_c']}°C")
    if violations:
        print("자동 점검 실패: " + "; ".join(violations), file=sys.stderr)
        sys.exit(3)
    print("자동 점검 통과")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("start", "finish"):
        sys.exit(__doc__)
    if sys.argv[1] == "start":
        start(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        finish(sys.argv[2])

#!/usr/bin/env python3
"""HumanEval 채점. 모델이 만든 코드는 네트워크가 없는 일회용 컨테이너 안에서만 실행한다.

사용 (호스트):
  scripts/score_humaneval.py <lm-eval samples_q4_humaneval_*.jsonl> <결과.json>

호스트 쪽은 응답에서 코드를 뽑아 채점 프로그램을 만들고, 컨테이너(--network none, 읽기 전용,
권한 없음, 비루트 사용자, 메모리·프로세스 수 제한)에 표준입력으로 넘긴다. 컨테이너 안에서는 같은
파일이 --worker 로 실행되어 문항마다 별도 프로세스로 돌리고 통과 여부만 돌려준다.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

IMAGE = os.environ.get("SANDBOX_IMAGE", "spark-llm-sandbox:latest")
# 문항당 실행 제한. openai/human-eval 의 기본값(human_eval/evaluation.py: timeout: float = 3.0)을 그대로 쓴다.
TIMEOUT_S = 3.0


def extract_code(response: str) -> str:
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", response or "", flags=re.DOTALL)
    if blocks:
        return blocks[-1]
    return response or ""


def build_program(doc: dict, response: str) -> str:
    """채점 프로그램. openai/human-eval (human_eval/execution.py 의 check_program) 과 같은 구성이다:
        problem["prompt"] + completion + "\n" + problem["test"] + "\n" + f"check({problem['entry_point']})"
    문항 원문(prompt)은 항상 앞에 붙인다. prompt 에만 있는 import 와 보조 함수가 빠지지 않게 하기 위해서다
    (lm-evaluation-harness 의 humaneval/utils.py 도 doc["prompt"] + 응답 으로 만든다).
    채팅 모델은 함수 전체를 코드 블록으로 답하므로 completion 자리에는 코드 블록의 내용을 넣는다.
    응답이 함수를 다시 정의하면 뒤의 정의가 앞의 것을 덮어쓴다.
    """
    return f"{doc['prompt']}\n{extract_code(response)}\n{doc['test']}\ncheck({doc['entry_point']})\n"


def worker() -> None:
    jobs = json.load(sys.stdin)
    results = {}
    for job in jobs:
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "prog.py")
            with open(path, "w") as f:
                f.write(job["program"])
            try:
                p = subprocess.run(
                    [sys.executable, path], cwd=d, capture_output=True, text=True, timeout=TIMEOUT_S
                )
                ok = p.returncode == 0
                err = "" if ok else (p.stderr or "")[-300:]
            except subprocess.TimeoutExpired:
                ok, err = False, f"timeout {TIMEOUT_S}s"
        results[job["item_id"]] = {"passed": ok, "error": err}
    json.dump(results, sys.stdout)


def host(samples_path: str, out_path: str) -> None:
    jobs = []
    with open(samples_path, encoding="utf-8") as f:
        for line in f:
            s = json.loads(line)
            doc = s["doc"]
            resp = s["resps"][0][0] if s.get("resps") else ""
            jobs.append({"item_id": doc["item_id"], "program": build_program(doc, resp)})

    cmd = [
        "docker", "run", "--rm", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "--memory", "2g", "--pids-limit", "128", "--tmpfs", "/tmp:rw,size=256m",
        "-e", "TMPDIR=/tmp", "-e", "HOME=/tmp",
        "-v", f"{os.path.abspath(__file__)}:/score.py:ro",
        "--entrypoint", "python3", IMAGE, "/score.py", "--worker",
    ]
    try:      # 문항별 제한은 3.0초. 컨테이너 전체가 멈추는 경우를 막는 상한 (문항당 10초)
        p = subprocess.run(cmd, input=json.dumps(jobs), capture_output=True, text=True, timeout=60 + 10 * len(jobs))
    except subprocess.TimeoutExpired:
        sys.exit("채점 컨테이너가 제한 시간 안에 끝나지 않음 (채점 중단, 점수 없음)")
    if p.returncode != 0:
        sys.exit(f"채점 컨테이너 실패 (exit {p.returncode}): {p.stderr[-500:]}")
    results = json.loads(p.stdout)
    image_id = subprocess.run(
        ["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"], capture_output=True, text=True
    ).stdout.strip()
    n_pass = sum(r["passed"] for r in results.values())
    out = {
        "samples_file": samples_path, "sandbox_image": IMAGE, "sandbox_image_id": image_id,
        "timeout_s": TIMEOUT_S, "n": len(results), "passed": n_pass,
        "pass_at_1": n_pass / len(results) if results else None, "items": results,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"HumanEval pass@1 = {n_pass}/{len(results)} = {out['pass_at_1']:.4f}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--worker":
        worker()
    elif len(sys.argv) == 3:
        host(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__)

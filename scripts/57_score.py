#!/usr/bin/env python3
"""저장된 응답 원문을 채점한다. 모든 실행의 점수는 이 파일이 만든 scores.json 에서만 읽는다.

  57_score.py <실행 ID>        → results/raw/<실행 ID>/scores.json, humaneval_scored_v2.json

응답을 다시 생성하지 않는다. lm-eval 이 남긴 samples_q4_*.jsonl 의 응답 원문(resps)만 읽는다.
채점 규칙과 그 근거는 EVAL_CRITERIA.md 4장에 있다. 요약:

  MMLU-Pro   lm-evaluation-harness mmlu_pro 태스크(v3.1)의 필터를 그대로 쓴다.
             정규식 'answer is \\(?([ABCDEFGHIJ])\\)?' 의 첫 일치. TIGER-AI-Lab/MMLU-Pro 의 extract_answer 1단계와 같다.
             추출 전에 응답에서 '**' 를 지운다 (TIGER-AI-Lab/MMLU-Pro evaluate_from_api.py 의 response.replace('**', '')).
             채팅 모델이 답을 굵은 글씨로 감싸면("The answer is **(E)**") 정규식이 맞지 않기 때문이다.
  GSM8K      lm-evaluation-harness gsm8k_cot_zeroshot 태스크(v3.0)의 strict-match 필터와 exact_match 설정을 그대로 쓴다.
             정규식 'The answer is (\\-?[0-9\\.\\,]+).' 의 첫 일치. 비교 전에 예측과 정답 양쪽에서
             ',', '\\$', '(?s).*#### ', '\\.$' 를 지우고 대소문자를 무시해 문자열로 비교한다.
  KMMLU      프롬프트가 요구한 "정답: X" 형식의 마지막 일치 (이 실험에서 정한 규칙, 기준선 600개 응답 전수 대조로 확인).
  HumanEval  openai/human-eval 의 check_program 구성과 제한 시간 3.0초 (scripts/score_humaneval.py).

빈 응답과 추출 실패는 오답으로 세고 분모에 남긴다. 문항마다 실패 종류를 따로 적는다.
민감도 분석용으로 "마지막 일치" 규칙의 정오도 함께 적는다 (MMLU-Pro, GSM8K).
"""
import glob
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCORING_VERSION = "3"

# lm_eval/tasks/mmlu_pro/_default_template_yaml (lm_eval 0.4.13): regex_pattern: 'answer is \(?([ABCDEFGHIJ])\)?'
MMLU_PRO_RE = re.compile(r"answer is \(?([ABCDEFGHIJ])\)?")
# lm_eval/tasks/gsm8k/gsm8k-cot-zeroshot.yaml (lm_eval 0.4.13): regex_pattern: "The answer is (\\-?[0-9\\.\\,]+)."
GSM8K_RE = re.compile(r"The answer is (\-?[0-9\.\,]+).")
GSM8K_IGNORE = [",", r"\$", r"(?s).*#### ", r"\.$"]      # 같은 파일의 regexes_to_ignore
# scripts/lm_eval_tasks/utils.py 의 kmmlu_extract 와 같은 식 (기준선 측정 때 쓴 것 그대로)
KMMLU_RE = re.compile(r"정답\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])")


def _gsm_norm(s):
    for pat in GSM8K_IGNORE:
        s = re.sub(pat, "", s)
    return s.lower()


def score_text(task, row):
    """(정오, 예측, 실패 종류, 마지막 일치 규칙의 정오, 전처리 없는 규칙의 정오)"""
    raw_found = None
    resp = row["resps"][0][0] or ""
    doc = row["doc"]
    if task == "mmlu_pro":
        found = MMLU_PRO_RE.findall(resp.replace("**", ""))     # 출제 측 evaluate_from_api.py 와 같은 전처리
        raw_found = MMLU_PRO_RE.findall(resp)                    # 전처리 없는 lm-eval 필터 그대로 (민감도 분석용)
        target = doc["answer"]
        norm = lambda x: x
    elif task == "gsm8k":
        found = GSM8K_RE.findall(resp)
        target = _gsm_norm(doc["answer"])
        norm = _gsm_norm
    elif task == "kmmlu":
        found = KMMLU_RE.findall(resp)
        target = "ABCD"[int(doc["answer"]) - 1]
        norm = lambda x: x
    else:
        raise ValueError(task)
    if not resp.strip():
        return 0, None, "empty", 0, 0
    if not found:
        return 0, None, "no_match", 0, 0
    first_ok = int(norm(found[0]) == target)
    last_ok = int(norm(found[-1]) == target)
    if task == "kmmlu":          # KMMLU 의 주 규칙은 마지막 일치
        return last_ok, found[-1], None, last_ok, last_ok
    raw_ok = first_ok if raw_found is None else int(bool(raw_found) and norm(raw_found[0]) == target)
    return first_ok, found[0], None, last_ok, raw_ok


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(run_id):
    out = ROOT / "results" / "raw" / run_id
    if not out.is_dir():
        sys.exit(f"실행 폴더 없음: {out}")
    res = {"run_id": run_id, "scoring_version": SCORING_VERSION,
           "scorer_sha256": {f: sha(ROOT / f) for f in ("scripts/57_score.py", "scripts/score_humaneval.py")},
           "benchmarks": {}}
    for task in ("mmlu_pro", "gsm8k", "kmmlu"):
        files = sorted(glob.glob(str(out / "*" / f"samples_q4_{task}_*.jsonl")))
        if not files:
            sys.exit(f"{task}: 응답 파일 없음 ({out})")
        if len(files) > 1:
            sys.exit(f"{task}: 응답 파일이 {len(files)}개 (어느 것을 채점할지 정할 수 없음): {files}")
        rows = [json.loads(l) for l in open(files[-1], encoding="utf-8")]
        items = {}
        for r in rows:
            ok, pred, fail, last_ok, raw_ok = score_text(task, r)
            items[str(r["doc_id"])] = {"correct": ok, "pred": pred, "failure": fail, "correct_last_match": last_ok,
                                       "correct_no_strip": raw_ok,
                                       "v1_exact_match": int(r["exact_match"])}
        res["benchmarks"][task] = _summary(items, files[-1])
    # HumanEval: 격리 컨테이너에서 실행
    files = sorted(glob.glob(str(out / "*" / "samples_q4_humaneval_*.jsonl")))
    if not files:
        sys.exit(f"humaneval: 응답 파일 없음 ({out})")
    if len(files) > 1:
        sys.exit(f"humaneval: 응답 파일이 {len(files)}개 (어느 것을 채점할지 정할 수 없음): {files}")
    he_out = out / "humaneval_scored_v2.json"
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "score_humaneval.py"), files[-1], str(he_out)],
                       capture_output=True, text=True, cwd=ROOT)
    if p.returncode != 0:
        sys.exit(f"HumanEval 채점 실패: {p.stderr[-800:] or p.stdout[-800:]}")
    he = json.loads(he_out.read_text())
    rows = [json.loads(l) for l in open(files[-1], encoding="utf-8")]
    if len(he["items"]) != len(rows):
        sys.exit(f"HumanEval 채점 결과 수({len(he['items'])})가 응답 수({len(rows)})와 다름")
    items = {}
    for r in rows:
        resp = r["resps"][0][0] or ""
        v = he["items"][r["doc"]["item_id"]]         # 없는 문항이 있으면 여기서 KeyError 로 멈춘다
        fail = "empty" if not resp.strip() else None
        ok = int(bool(v["passed"]))
        items[str(r["doc_id"])] = {"correct": ok, "pred": None, "failure": fail, "correct_last_match": ok,
                                   "correct_no_strip": ok,
                                   "error": v.get("error", "")[-200:]}
    res["benchmarks"]["humaneval"] = _summary(items, files[-1])
    res["benchmarks"]["humaneval"]["timeout_s"] = he["timeout_s"]
    res["benchmarks"]["humaneval"]["sandbox_image_id"] = he["sandbox_image_id"]
    bs = res["benchmarks"]
    res["mean_score"] = sum(b["score"] for b in bs.values()) / len(bs)
    (out / "scores.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for t, b in bs.items():
        print(f"{t:10s} n={b['n']:4d} 점수={b['score']:.4f} 빈응답={b['empty']} 추출실패={b['no_match']}")
    print(f"평균={res['mean_score']:.4f}  (채점 규칙 v{SCORING_VERSION})")


def _summary(items, samples_file):
    n = len(items)
    return {"n": n, "score": sum(v["correct"] for v in items.values()) / n,
            "score_last_match": sum(v["correct_last_match"] for v in items.values()) / n,
            "empty": sum(1 for v in items.values() if v["failure"] == "empty"),
            "no_match": sum(1 for v in items.values() if v["failure"] == "no_match"),
            "samples": str(Path(samples_file).relative_to(ROOT)), "items": items}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

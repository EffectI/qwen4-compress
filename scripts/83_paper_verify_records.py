#!/usr/bin/env python3
"""논문 통제 실험 실행 21개의 검증 기록(results/verify/<실행 ID>.md)을 쓴다. 지휘가 돌린다.

하는 일
  1) 실행마다 지휘의 직접 대조를 계산한다. 하나라도 어긋나면 기록을 쓰지 않고 끝낸다.
     - run.json: 설정, 슬롯, limit, 이어 돌린 기록, 커밋되지 않은 변경, llama.cpp 커밋, 평가 파일 해시,
       채점 파일 해시, 서버 인자(-m, --ple 만 다름)를 paper_K192_A5_run1 과 대조
     - 모델 본체 해시를 results/model_hashes.tsv 와, 선택 목록 해시를 provenance.json 과 대조
     - 문항·프롬프트·정답 해시 1,064개를 paper_K192_A5_run1 과 대조
     - 등록된 정규식(57_score.py 와 같은 식)을 따로 구현해 900문항을 다시 채점하고 scores.json 과 대조
     - HumanEval 통과 수를 humaneval_scored_v2.json 과, 장부의 한 줄을 scores.json 과 대조
  2) 형식 때문에 달라지는 건수를 센다 (등록된 규칙이 아니다. 기록에 "추정"으로 적는다).
     - GSM8K: 끝의 임의 글자 `.` 을 뺀 식으로 읽었을 때 예측이 달라지는 문항
     - KMMLU: 답 표지가 `정답` 이 아닌 표기(정答案, 正答, 答 등)로 답 글자를 쓴 문항, 한자가 한글보다 많은 응답
  3) q4-verify 세 묶음의 보고(2026-12-22)에서 온 내용은 아래 NOTES 에 손으로 옮겨 적었다.

쓰는 법:  .venv/bin/python scripts/83_paper_verify_records.py [--dry-run]
이미 있는 기록은 덮어쓰지 않는다.
"""
import csv
import glob
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
REF = "paper_K192_A5_run1"
TASKS = ("mmlu_pro", "gsm8k", "kmmlu", "humaneval")
LABEL = {"mmlu_pro": "MMLU-Pro", "gsm8k": "GSM8K", "kmmlu": "KMMLU", "humaneval": "HumanEval"}

MP_RE = re.compile(r"answer is \(?([ABCDEFGHIJ])\)?")
GSM_RE = re.compile(r"The answer is (\-?[0-9\.\,]+).")
GSM_WIDE = re.compile(r"The answer is \$?(\-?[0-9][0-9\.\,]*)")
KM_RE = re.compile(r"정답\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])")
KM_WIDE = re.compile(r"(?:정답|정答案|正答案|正答|正답|正确答案|正確答案|答案|答)\s*(?:은|는|是|为|為)?\s*[:：]\s*\**\s*\(?([ABCD])(?![A-Za-z])"
                     r"|(?:정답)\s*(?:은|는)?\s*\**\s*\(?([ABCD])(?![A-Za-z])")


def gnorm(s):
    for pat in [",", r"\$", r"(?s).*#### ", r"\.$"]:
        s = re.sub(pat, "", s)
    return s.lower()


def samples(run, task):
    f = glob.glob(str(RAW / run / run / f"samples_q4_{task}_*.jsonl"))
    assert len(f) == 1, (run, task, f)
    rows = [json.loads(line) for line in open(f[0], encoding="utf-8")]
    rows.sort(key=lambda r: r["doc_id"])
    return rows


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def strip_model_args(args):
    return re.sub(r"(-m|--ple) \S+", r"\1 X", args)


def check(run, ref_run, ref_hashes, tsv, ledger):
    """직접 대조. 어긋난 것의 목록과 기록에 쓸 값을 돌려준다."""
    bad = []
    r = json.load(open(RAW / run / "run.json"))
    s = json.load(open(RAW / run / "scores.json"))
    for key in ("settings", "llama_cpp_commit", "eval_files_sha256", "scorer_sha256", "scoring_version"):
        if r[key] != ref_run[key]:
            bad.append(f"{key} 가 {REF} 와 다름")
    if strip_model_args(r["server"]["args"]) != strip_model_args(ref_run["server"]["args"]):
        bad.append("서버 인자가 -m, --ple 밖에서 다름")
    if (r["server"]["n_slots"], r["server"]["n_ctx_slot"], r["server"]["topology"]) != (4, 32768, "1대"):
        bad.append("슬롯·컨텍스트·장비 구성")
    if r["limit"] is not None or r["resumed_at"] or r["code_uncommitted_changes"]:
        bad.append("limit / 이어 돌림 / 커밋되지 않은 변경")
    if r["auto_check"] != "통과" or r["violations"]:
        bad.append("auto_check 또는 violations")
    body, table = r["model_files"]
    key = body["file"].replace("models/", "", 1)
    if tsv.get(key) != (str(body["size_bytes"]), body["sha256"]):
        bad.append("본체 해시가 model_hashes.tsv 와 다름")
    if table["sha256"] != ref_run["model_files"][1]["sha256"]:
        bad.append("테이블 해시가 A5 와 다름")
    prov = json.load(open(ROOT / Path(body["file"]).parent / "provenance.json"))
    if sha_file(ROOT / prov["selection_file"]) != prov["selection_sha256"]:
        bad.append("선택 목록 해시가 provenance 와 다름")
    if prov["body_sha256"] != body["sha256"]:
        bad.append("provenance 의 본체 해시가 run.json 과 다름")
    vals = {"run": r, "prov": prov, "extra": {}}
    for task in TASKS:
        rows = samples(run, task)
        if [(x["doc_id"], x["doc_hash"], x["prompt_hash"], x["target_hash"]) for x in rows] != ref_hashes[task]:
            bad.append(f"{task} 문항 해시가 {REF} 와 다름")
        items = s["benchmarks"][task]["items"]
        if len(rows) != len(items) or len(rows) != (164 if task == "humaneval" else 300):
            bad.append(f"{task} 문항 수")
        if abs(sum(v["correct"] for v in items.values()) / len(items) - s["benchmarks"][task]["score"]) > 1e-12:
            bad.append(f"{task} 점수가 문항 정오의 평균과 다름")
        if task == "humaneval":
            he = json.load(open(RAW / run / "humaneval_scored_v2.json"))
            if he["passed"] != sum(v["correct"] for v in items.values()) or he["timeout_s"] != 3.0:
                bad.append("HumanEval 통과 수 또는 제한 시간")
            vals["extra"]["he_passed"] = he["passed"]
            continue
        ex = dict(misread_wrong=[], misread_right=[], one_digit=[], alt=0, alt_right=0, han=0, wide=0)
        for x in rows:
            resp = x["resps"][0][0] or ""
            it = items[str(x["doc_id"])]
            if task == "mmlu_pro":
                f = MP_RE.findall(resp.replace("**", ""))
                ok = int(bool(f) and f[0] == x["doc"]["answer"])
            elif task == "gsm8k":
                tgt = gnorm(x["doc"]["answer"])
                f = GSM_RE.findall(resp)
                ok = int(bool(f) and gnorm(f[0]) == tgt)
                w = GSM_WIDE.findall(resp)
                okw = int(bool(w) and gnorm(w[0]) == tgt)
                if f and w and gnorm(f[0]) != gnorm(w[0]):
                    if okw and not ok:
                        ex["misread_wrong"].append(x["doc_id"])
                    if ok and not okw:
                        ex["misread_right"].append(x["doc_id"])
                if not f and w and okw:
                    ex["one_digit"].append(x["doc_id"])
                ex["wide"] += okw
            else:
                tgt = "ABCD"[int(x["doc"]["answer"]) - 1]
                f = KM_RE.findall(resp)
                ok = int(bool(f) and f[-1] == tgt)
                w = [a or b for a, b in KM_WIDE.findall(resp)]
                okw = int(bool(w) and w[-1] == tgt)
                if not f and w:
                    ex["alt"] += 1
                    ex["alt_right"] += okw
                ex["wide"] += okw
                if sum("\u4e00" <= c <= "\u9fff" for c in resp) > sum("\uac00" <= c <= "\ud7a3" for c in resp):
                    ex["han"] += 1
            if ok != it["correct"]:
                bad.append(f"{task} #{x['doc_id']} 재채점이 scores.json 과 다름")
        vals["extra"][task] = ex
    if abs(sum(s["benchmarks"][t]["score"] for t in TASKS) / 4 - s["mean_score"]) > 1e-12:
        bad.append("평균이 네 점수의 평균과 다름")
    fails = sum(s["benchmarks"][t]["empty"] + s["benchmarks"][t]["no_match"] for t in TASKS)
    led = ledger.get(run)
    if not led or (led["items"], led["mean_score"], led["failed_items"]) != ("1064", f"{s['mean_score']:.4f}", str(fails)):
        bad.append("장부의 문항 수·평균·실패 문항 수가 scores.json 과 다름")
    vals["scores"] = s
    vals["fails"] = fails
    return bad, vals


# ---- q4-verify 보고에서 옮긴 내용 (2026-12-22, 세 묶음) ---------------------------------------------------------
B1 = "묶음 1"
B2 = "묶음 2"
B3 = "묶음 3"
SEP_SAME = "선택에 쓴 통계 파일({})이 A5 목록(`reap_pool5c_K192.json`)의 것과 같은 경로·같은 해시이고, 디스크에서 다시 계산한 해시와도 같음(q4-verify)"
SEP_R = ("`calib/items.json`의 `paper_resample`과 `calib/resample/R<n>.json`이 같고 `eval_items_used: false`. 세 벌의 표본이 서로 겹치지 않음. "
         "평가 1,064문항과 출처 파일(e, k, c 전체)·q, m 입력 원문의 n-그램 대조에서 일치 0건. 보류분·겹침 검사에서 뺀 문서 0건(q4-verify)")
SEP_K = "선택 목록의 통계 파일 4개가 A5_run1 목록과 같은 경로·같은 해시. `reap_pool`을 다시 계산해 40층이 목록과 같음(q4-verify)"
GSM_RULE = ("GSM8K 공식 정규식 `The answer is (\\-?[0-9\\.\\,]+).`의 끝 `.`은 아무 글자 하나와 맞는다. 응답이 마침표 없이 숫자로 끝나면 "
            "이 `.`이 마지막 숫자를 먹는다(예: 720 → 72, 3.5 → 3.). 한 자리 수면 일치가 없어 추출 실패가 된다. 채점 코드는 규칙과 같고, 규칙이 원문을 다르게 읽는 것이다")

NOTES = {
    "paper_K192_Le": dict(batch=B1, conf="영어(e) 빼기. 보정 분야 k, c, q, m", verdict="통과", sep=SEP_SAME.format("k, c, qc, mc"), notes=[
        "규칙대로 채점됐지만 모델의 실제 답과 다른 문항: MMLU-Pro #221은 `\\boxed{G}`로 답했고 정답도 G인데 추출식에 맞지 않아 오답. GSM8K #74, #98은 \"The answer is N.\"이라고 글자 N을 썼고 본문의 계산(2, 112)은 정답. KMMLU #63은 출력 상한에서 잘렸는데 가정문 \"정답 B (37.2)를 다시 역산\"에서 B가 뽑혀 정답 처리. KMMLU #141은 \"정답: 없음 (모두 옳음)\".",
        "추출 실패 6건: MMLU-Pro #221, #224, #236(모두 `\\boxed{}` 형식, 뒤의 둘은 어느 쪽이든 오답), GSM8K #74, #98, KMMLU #141.",
    ]),
    "paper_K192_Lk": dict(batch=B1, conf="한국어(k) 빼기. 보정 분야 e, c, q, m", verdict="보류", sep=SEP_SAME.format("e, c, qc, mc"),
        agent="통과(절차 항목 기준). 분석에 넣기 전에 사용자 보고를 권고",
        hold="KMMLU에서 모델이 적은 최종 답이 대량으로 추출되지 않는다. `CLAUDE.md`의 \"정답 추출이 잘못되고 있는 것이 원문에서 보인다(건수와 관계없이)\"에 해당해 2026-12-22 사용자에게 보고했다. KMMLU 추출식은 이 실험이 정한 규칙이고(`EVAL_CRITERIA.md` 6장) 기준선 600개 응답으로만 확인한 것이다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        "KMMLU 응답 300개 가운데 {han}개는 한자가 한글보다 많다(지휘 직접. A5_run1은 0개). q4-verify는 279개가 한자 위주의 중국어 응답이라고 보고했다.",
        "추출 실패 231건 가운데 {alt}건은 `정答案: A`, `正答：D`, `答：B`, `正답: A` 같은 표기로 최종 답 글자를 적었다(지휘 직접. q4-verify: 203건, 표기별로 정答案 182, 正答 13, 答 7, 正답 1, 이 가운데 120건이 정답 글자와 같음). 나머지 28건은 같은 글자를 반복하다 잘렸거나 끝나지 않은 응답이다.",
        "다른 표기까지 읽으면 KMMLU는 {wide}/300이다(**추정**. 등록된 규칙이 아닌 넓은 정규식. 지휘와 q4-verify가 따로 계산해 같은 값). 등록된 규칙의 값은 41/300이고 A5_run1은 170/300, A5_run2는 161/300이다.",
        "MMLU-Pro, GSM8K, HumanEval에서는 언어 전환이 없다(한자 위주 응답 0건, q4-verify).",
        "MMLU-Pro #234는 본문의 \"The closest answer is B\"가 첫 일치라 B(오답)로 셌다. 최종 답 \"the answer is (E)\"는 정답이다. 규칙(첫 일치)대로다.",
    ]),
    "paper_K192_Lc": dict(batch=B1, conf="코드 원문(c) 빼기. 보정 분야 e, k, q, m", verdict="통과", sep=SEP_SAME.format("e, k, qc, mc"), notes=[
        "추출 실패 6건: MMLU-Pro #183 `\\boxed{E}`(정답 A, 어느 쪽이든 오답), #13 \"None of the provided options\", #87 \"the answer is\"에서 끊김, #117 반복. GSM8K #109 \"The answer is N.\"(본문의 답 16은 정답). KMMLU #279는 문항 원문에 수식이 빠진 문항 결함(A5와 같음).",
        "GSM8K #32는 첫 일치 99077, 마지막 96000, 정답 95200으로 어느 쪽이든 오답.",
    ]),
    "paper_K192_Lq": dict(batch=B1, conf="코드 문답(q) 빼기. 보정 분야 e, k, c, m", verdict="통과", sep=SEP_SAME.format("e, k, c, mc"), notes=[
        "추출 실패 4건: MMLU-Pro #239, #282(`\\boxed{D}`, 어느 쪽이든 오답), KMMLU #63(잘림), #279(문항 결함).",
        "MMLU-Pro #245는 잘린 응답의 가정문(\"the answer is C\")에서 C가 뽑혔고 오답이다. HumanEval #132는 응답이 잘려 마지막 닫힌 코드 블록으로 채점됐다(규칙대로).",
    ]),
    "paper_K192_Lcq": dict(batch=B1, conf="코드 두 분야(c, q) 빼기. 보정 분야 e, k, m", verdict="보류", sep=SEP_SAME.format("e, k, mc"),
        agent="통과(묶음 1). 묶음 2의 q4-verify가 전체 실행을 훑다가 이 실행의 GSM8K #235 오독을 따로 보고",
        hold="GSM8K 1문항(#235)에서 규칙이 모델이 쓴 숫자와 다른 값을 읽어 정답으로 셌다. 건수와 관계없이 보고 대상이라 2026-12-22 사용자에게 보고했다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        GSM_RULE + ".",
        "이 실행에서는 #235 한 문항이다. 모델은 \"The answer is 3.5\"(마침표 없음)라고 썼고 규칙은 \"3.\"으로 읽어 정답 3과 같다고 셌다(지휘 직접). 모델이 쓴 숫자로 읽으면 GSM8K는 291 → {gwide}/300이다(**추정**).",
        "HumanEval 1/164는 실제 생성 붕괴다(q4-verify가 164건을 자동 분류하고 8건을 읽음). 모델이 함수 시그니처와 docstring을 되풀이해 쓰고 `def`를 중첩하며 함수 본문을 쓰지 않는다. 응답 164개 가운데 147개가 10,000자 이상이고 95개는 닫힌 코드 블록이 없다. 실패 163건의 오류는 SyntaxError·IndentationError 약 146건, AssertionError 15건, 기타 2건. 코드 추출 때문에 정답이 버려진 경우는 보이지 않는다.",
        "MMLU-Pro #229는 \"corresponds to option (G)\"로 답했고 정답 G인데 오답 처리(규칙대로). #92는 잘린 응답의 가정문 \"If the answer is A\"에서 A가 뽑혀 정답 처리. #224는 잘림. KMMLU #279는 문항 결함.",
    ]),
    "paper_K192_Lm": dict(batch=B1, conf="수학(m) 빼기. 보정 분야 e, k, c, q", verdict="통과", sep=SEP_SAME.format("e, k, c, qc"), notes=[
        "GSM8K 오답 45건 가운데 43건은 \"The answer is <숫자>.\"로 답을 냈다. 읽은 10건은 모두 계산·해석 오류이고 응답은 짧다(400~1,600자). 나머지 2건(#180, #237)은 긴 풀이 도중 잘렸다. 반복이나 언어 전환은 없다.",
        "MMLU-Pro 추출 실패 22건 가운데 21건은 선택지를 계속 시험하는 8,000~12,000자 풀이가 계산 도중 끊긴 것이고, 1건(#40)은 \"**C. …**\" 형식(정답 E)이다. #205는 잘린 응답의 가정문에서 J가 뽑혔고 오답이다.",
        "KMMLU 추출 실패 3건: #210, #216 잘림, #279 문항 결함.",
    ]),
    "paper_K192_Dk15": dict(batch=B1, conf="용량-반응. 5분야, 한국어 비중 λ 0.1778, 한국어 글의 버린 몫 15.05%", verdict="통과", sep=SEP_SAME.format("5개 모두"), notes=[
        "추출 실패 6건: MMLU-Pro #224 `\\boxed{B}`(정답 E), #13 \"None of the above\", #121 잘림. KMMLU #63, #121 잘림, #279 문항 결함.",
        "KMMLU #266은 잘려서 최종 답이 없는데 가정문 \"정답 C = 2.29\"에서 C가 뽑혀 정답 처리(규칙대로, 마지막 일치).",
        "언어 전환 없음(한자 위주 응답 0건).",
    ]),
    "paper_K192_Dk25": dict(batch=B2, conf="용량-반응. 5분야, 한국어 비중 λ 0.0229, 한국어 글의 버린 몫 25.01%", verdict="통과", sep=SEP_SAME.format("5개 모두"), notes=[
        "추출 실패 7건: KMMLU 5건은 반복하다 끊김(#199는 \"看看看…\" 중국어 반복), KMMLU #279는 문항 결함, MMLU-Pro #99는 긴 풀이 도중 끊김.",
        "모델이 정답을 냈는데 형식 때문에 오답이 된 문항 0건. GSM8K 숫자 오독 0건(#235는 \"3.5.\"로 마침표가 있어 3.5로 읽히고 오답).",
    ]),
    "paper_K192_Dk35": dict(batch=B2, conf="용량-반응. 5분야, 한국어 비중 λ 0.0069, 한국어 글의 버린 몫 34.93%", verdict="보류", sep=SEP_SAME.format("5개 모두"),
        agent="실패(원인: 채점 규칙. 이 실행만의 문제 아님). 사용자가 현행 정규식을 유지하면 통과 조건을 만족한다고 보고",
        hold="GSM8K 1문항(#235)에서 규칙이 모델이 쓴 숫자와 다른 값을 읽어 정답으로 셌다. 2026-12-22 사용자에게 보고했다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        GSM_RULE + ".",
        "이 실행에서는 #235 한 문항이다(\"The answer is 3.5\" → \"3.\", 정답 3과 같다고 셈. 지휘 직접). 모델이 쓴 숫자로 읽으면 GSM8K는 291 → {gwide}/300이다(**추정**).",
        "KMMLU 추출 실패 73건 가운데 72건은 반복 루프에서 끊긴 것이다(\"활활활…\", \"中  中…\", \"에에에…\"). 나머지 #83은 긴 풀이 도중 끊김. 다른 표기로 답 글자를 쓴 응답은 {alt}건이라 넓게 읽어도 KMMLU 점수는 같다(지휘 직접).",
        "KMMLU 응답 가운데 한자가 한글보다 많은 것이 {han}개다(지휘 직접. q4-verify도 31개. A5_run1은 0개).",
        "형식 때문에 놓친 정답은 MMLU-Pro #13 1건(`\\boxed{A}`, 정답 A. 규칙대로 실패 처리). HumanEval 실패 11건은 모두 닫힌 코드 블록에서 나온 내용 오답.",
    ]),
    "paper_K192_Se": dict(batch=B2, conf="한 분야만: 영어(e)", verdict="보류", sep=SEP_SAME.format("e 1개"),
        agent="실패(원인: 채점 규칙. 이 실행만의 문제 아님). 사용자가 현행 정규식을 유지하면 통과 조건을 만족하지만, 그 경우에도 GSM8K 점수는 계산 능력보다 마침표 생략을 주로 반영한다고 보고",
        hold="GSM8K에서 규칙이 모델이 쓴 숫자와 다른 값을 읽은 문항이 많다. 2026-12-22 사용자에게 보고했다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        GSM_RULE + ".",
        "이 실행의 GSM8K: 끝자리가 잘려 **정답이 오답 처리된 문항 {nmw}개**(지휘 직접. q4-verify도 57개: #14, 29, 33, 34, 35, 39, 40, 41, 44, 48, 55, 63, 67, 77, 78, 84, 99, 101, 103, 112, 113, 120, 122, 123, 124, 130, 133, 137, 138, 140, 147, 160, 170, 171, 172, 174, 176, 179, 181, 183, 204, 211, 217, 219, 220, 225, 232, 239, 241, 242, 243, 254, 255, 271, 290, 291, 292). 한 자리 정답인데 추출 실패가 된 문항 {nod}개(#22, 74, 80, 116, 141, 193, 249, 256, 261, 267).",
        "모델이 쓴 숫자로 읽으면 GSM8K는 188 → {gwide}/300이다(**추정**. 등록된 규칙이 아님). 평균은 0.4332에서 약 0.489가 된다.",
        "그 밖의 GSM8K: \"The answer is N.\"을 글자 그대로 쓴 문항 14건(13건은 바로 앞 계산의 숫자가 정답. 형식을 따르지 않은 것으로 보고 규칙대로 실패). #104는 소문자 \"the answer is 14\"(정답 20), #237은 끊김.",
        "HumanEval 1/164는 실제 생성 실패다. 닫히지 않은 코드 블록 96개(69개는 반복하다 상한에서 끊김), 닫힌 블록 67개는 함수 안에 같은 이름의 함수를 다시 정의해 바깥 함수가 None을 돌려주는 형태 등. q4-verify가 164건을 분류하고 표본을 읽었다.",
        "MMLU-Pro 추출 실패 20건: 11건 반복 끊김. 형식만 다르고 답은 정답인 것 3건(#51, #111 \"the correct answer is:\\n\\nE.\", #296 \"Answer: (F)\"). KMMLU 추출 실패 23건: 14건 반복. 영어로 바뀌어 형식만 다르고 정답인 것 2건(#174, #123). 한자가 한글보다 많은 KMMLU 응답 {han}개(지휘 직접).",
    ]),
    "paper_K192_Sk": dict(batch=B2, conf="한 분야만: 한국어(k)", verdict="통과", sep=SEP_SAME.format("k 1개"), notes=[
        "HumanEval 2/164는 실제 생성 실패다. 코드 블록 없음 87개(그중 반복 50), 바깥 함수 안에 같은 이름 함수를 중첩 정의한 것 116개, 주석만 있는 본문 등.",
        "규칙대로지만 모델의 최종 답과 다르게 뽑힌 문항 3건(첫 일치 규칙): GSM8K #230(처음 27, 마지막 45 = 정답), MMLU-Pro #177, #237(어느 쪽이든 오답). 형식만 다르고 답은 정답인 것 1건(MMLU-Pro #51).",
        "추출 실패 35건: MMLU-Pro 20(9건 반복, 11건 결론 없이 이어짐), GSM8K 8(모두 답 문장 없이 끊김), KMMLU 7(반복 4, #13 \"정답: 해당 없음\", #279 문항 결함, #43 끊김). GSM8K 숫자 오독 0건. KMMLU 한자 위주 응답 0개.",
    ]),
    "paper_K192_Sc": dict(batch=B2, conf="한 분야만: 코드 원문(c)", verdict="통과", sep=SEP_SAME.format("c 1개"), notes=[
        "KMMLU 추출 실패 22건: 18건 반복(중국어 반복 다수), #102는 중국어로 풀이하다 끊김, \"정답:\" 없이 글자 하나만 낸 3건(#148 D 정답, #214 A 정답, #250 A 오답). 한자가 한글보다 많은 KMMLU 응답 {han}개(지휘 직접).",
        "GSM8K 3건: #19 \"Therefore, the answer is 36.\"(소문자, 정답 36. 형식 때문에 실패), #198, #208 \"The answer is unknown.\" GSM8K 숫자 오독 0건.",
        "규칙대로지만 모델 답과 다르게 뽑힌 문항: MMLU-Pro #6(처음 A, 마지막 C = 정답), #203(처음 I, 마지막 H = 정답). 첫 일치 규칙에 따른 것.",
        "HumanEval 실패 14건은 모두 닫힌 블록에서 나온 내용 오답이고 9건은 A5_run1에서도 실패한 문항이다.",
    ]),
    "paper_K192_Sq": dict(batch=B2, conf="한 분야만: 코드 문답(q)", verdict="보류", sep=SEP_SAME.format("qc 1개"),
        agent="실패(원인: 채점 규칙. 이 실행만의 문제 아님). 사용자가 현행 정규식을 유지하면 통과 조건을 만족한다고 보고",
        hold="GSM8K 1문항(#218)에서 규칙이 모델이 쓴 숫자와 다른 값을 읽어 정답으로 셌다. 2026-12-22 사용자에게 보고했다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        GSM_RULE + ".",
        "이 실행에서는 #218 한 문항이다(모델의 답 5.8이 \"5.\"로 읽혀 정답 5와 같다고 셈. 지휘 직접). 모델이 쓴 숫자로 읽으면 GSM8K는 271 → {gwide}/300이다(**추정**).",
        "KMMLU 추출 실패 25건 가운데 24건은 반복 끊김, #14는 답 없이 설명만 함. 한자가 한글보다 많은 KMMLU 응답 {han}개(지휘 직접).",
        "HumanEval 실패 8건은 모두 내용 오답이고 8건 모두 A5_run1에서도 실패한 문항이다.",
    ]),
    "paper_K192_Sm": dict(batch=B2, conf="한 분야만: 수학(m)", verdict="보류", sep=SEP_SAME.format("mc 1개"),
        agent="실패(원인: 채점 규칙. 이 실행만의 문제 아님). 사용자가 현행 정규식을 유지하면 통과 조건을 만족한다고 보고",
        hold="GSM8K 1문항(#235)에서 규칙이 모델이 쓴 숫자와 다른 값을 읽어 정답으로 셌다. 2026-12-22 사용자에게 보고했다. 원인이 규칙에 있으므로 재측정하지 않는다",
        notes=[
        GSM_RULE + ".",
        "이 실행에서는 #235 한 문항이다(\"The answer is 3.5\" → \"3.\". 지휘 직접). 모델이 쓴 숫자로 읽으면 GSM8K는 291 → {gwide}/300이다(**추정**).",
        "HumanEval 6/164는 실제 생성 실패다. 코드 블록을 3개 이상 낸 응답 111개(\"Wait, let me reconsider\"로 같은 틀린 코드를 반복), 바깥 함수 안에 같은 이름 함수를 중첩 정의한 것 107개, 자연어 코드(SyntaxError 62), 반복하다 상한에서 끊긴 것 17개.",
        "KMMLU 추출 실패 41건 가운데 40건은 반복 끊김, #279는 문항 결함. 한자가 한글보다 많은 KMMLU 응답 {han}개(지휘 직접).",
        "MMLU-Pro 4건: #89 `\\boxed{I}`(정답), #234 `\\boxed{E}`(정답)는 형식 때문에 실패. #224, #239는 오답. #40은 가정문 \"where the answer is C\"가 첫 일치(최종 E = 정답).",
    ]),
    "paper_K192_R1": dict(batch=B3, conf="재표집 1번째 벌. 5분야, 분야마다 262,144토큰 표본으로 통계를 새로 수집", verdict="통과", sep=SEP_R, notes=[
        "선택 목록: 통계 파일로 `reap_pool`을 다시 계산해 40층이 목록과 같다(q4-verify).",
        "추출 실패 6건: MMLU-Pro #183 `\\boxed{9}`(숫자), #190 끊김, #195 `\\boxed{H}` 다음 `\\boxed{B}`로 끝남(정답 I, 점수 영향 없음). KMMLU #63, #266 반복하다 끊김, #279 문항 결함.",
        "GSM8K #133은 끝자리 오독이 있지만 어느 쪽으로 읽어도 오답이다(묶음 2의 q4-verify 보고).",
    ]),
    "paper_K192_R2": dict(batch=B3, conf="재표집 2번째 벌. 5분야, 분야마다 262,144토큰 표본으로 통계를 새로 수집", verdict="통과", sep=SEP_R, notes=[
        "선택 목록: `reap_pool`을 다시 계산해 40층이 목록과 같다(q4-verify).",
        "규칙대로 채점했지만 실제 답과 다른 문항 2건: MMLU-Pro #281 `\\boxed{A}`, #299 `\\boxed{E}`는 실제 답이 정답과 같지만 추출식에 맞지 않아 오답 처리(A5_run1의 #225, #292와 같은 현상).",
        "추출 실패 나머지: MMLU-Pro #293 끊김, KMMLU #63 끊김, #279 문항 결함.",
    ]),
    "paper_K192_R3": dict(batch=B3, conf="재표집 3번째 벌. 5분야, 분야마다 262,144토큰 표본으로 통계를 새로 수집", verdict="통과", sep=SEP_R, notes=[
        "선택 목록: `reap_pool`을 다시 계산해 40층이 목록과 같다(q4-verify).",
        "규칙대로지만 실제 답과 다른 문항 2건: MMLU-Pro #237 `\\boxed{\\text{(I)}}`, #248 \"The correct choice is (C).\"는 실제 답이 정답과 같지만 오답 처리.",
        "추출 실패 나머지: MMLU-Pro #183 `\\boxed{-3}`, #293 \"(NA)\". KMMLU #49 \"정답: 없음\", #63, #261, #266 끊김, #279 문항 결함.",
    ]),
    "paper_K192_A5_run2": dict(batch=B3, conf="기준 구성 A5(5분야)의 2회차. 모델 파일은 1회차와 같다", verdict="보류", sep="1회차와 같은 모델 파일·같은 선택 목록(36a93aa5…)",
        agent="실패(재현성 대조 기각)",
        hold="1회차와의 대조에서 MMLU-Pro가 기각됐다. `EVAL_CRITERIA.md` 3장, `PAPER_PROTOCOL.md` 8장, `CLAUDE.md`에 따라 멈추고 2026-12-22 사용자에게 보고했다. 이 실행의 파일에서는 결함을 찾지 못했다. 대조는 대칭이라 두 실행 중 어느 쪽이 벗어났는지 정할 수 없다",
        notes=[
        "`scripts/56_compare_runs.py paper_K192_A5_run1 paper_K192_A5_run2`(지휘가 직접 다시 돌림, 종료 코드 5): MMLU-Pro 0.6500 → 0.7233, 한쪽만 정답 12/34, 정확 p 0.0016(Holm 기준 0.0125)로 **기각**. GSM8K 3/3(p 1.0000), KMMLU 32/23(p 0.2806), HumanEval 5/0(p 0.0625)은 기각되지 않음. 평균 0.7749 대 0.7781.",
        "원인으로 배제한 것(q4-verify): 채점(불일치 46문항 가운데 44문항은 모델이 고른 글자 자체가 다름), 설정·파일(서버 인자 27개가 글자 그대로 같음. 본체·테이블 해시를 디스크에서 다시 계산해 같음. llama-server 바이너리, 평가 파일 17개, 문항 해시 1,064개, lm-eval 설정이 같음).",
        "지휘가 본 것: 뒤집힌 46문항은 문항 번호 구간(50문항씩 run1만/run2만 정답 3/5, 0/4, 2/5, 1/6, 1/6, 5/8)과 과목에 고르게 퍼져 있다. 두 실행의 응답 길이(중앙값 1,913자 / 1,942자)와 고른 글자 분포도 비슷하다. 특정 구간에서 생긴 사고의 흔적은 없다.",
        "응답이 달라진 문항 수(MMLU-Pro 293/300)는 기준선 두 실행(295), Q2 두 실행(292)과 비슷하다. 다른 점은 뒤집힌 방향이 한쪽으로 쏠린 것이다(기준선 12/21, Q2 18/20).",
        "원인은 확인하지 못했다. 동시 4 생성의 흔들림(설정 수준, 모든 실행에 걸림)이거나 우연이다(**추정**). 같은 모델을 `_r2`로 다시 재도 이 대조 결과 자체는 바뀌지 않는다.",
        "그 밖: KMMLU #12는 \"容易容易…\"를 반복하는 출력 붕괴. MMLU-Pro #183 `\\boxed{7}`, #292 끊김. HumanEval에서 run1만 맞힌 5문항 가운데 3문항(#75, #108, #129)은 생성 코드를 읽어 내용 오답임을 확인(q4-verify).",
    ]),
    "paper_K128_A5": dict(batch=B3, conf="2단계 곡선. 5분야 선택, 층마다 128개 유지", verdict="통과", sep=SEP_K, notes=[
        "추출 실패 10건: MMLU-Pro 6건 가운데 5건은 반복하다 끊김, #262는 1,042자에서 문장 중간에 끝남(출력 상한이 아니고 원인은 확인하지 못함). KMMLU #259 \"정답: 1000\", #279 문항 결함 등.",
        "규칙대로지만 실제 답과 다른 문항 3건(점수 영향 없음): MMLU-Pro #224, #247은 끊긴 응답의 가정문에서 첫 일치로 뽑힘, KMMLU #291은 \"정답: A, B, C, D 중 0.9 없음…\"에서 A가 뽑힘.",
    ]),
    "paper_K160_A5": dict(batch=B3, conf="2단계 곡선. 5분야 선택, 층마다 160개 유지", verdict="통과", sep=SEP_K, notes=[
        "규칙대로지만 실제 답과 다른 문항 1건: MMLU-Pro #249 `\\boxed{\\text{H. 90,000 calories}}`는 실제 답이 정답 H와 같지만 오답 처리.",
        "MMLU-Pro 추출 실패 나머지 6건은 끊김(추정). HumanEval #132는 시간 초과(3.0초, 지수 시간 풀이라 정상적인 실패).",
    ]),
    "paper_K224_A5": dict(batch=B3, conf="2단계 곡선. 5분야 선택, 층마다 224개 유지", verdict="통과", sep=SEP_K, notes=[
        "추출 실패 2건: MMLU-Pro #117(출력 상한에서 끊김, 추정), KMMLU #279(문항 결함).",
        "규칙대로지만 실제 답과 다른 문항 1건(점수 영향 없음): MMLU-Pro #245는 가정문 \"where the answer is A\"에서 첫 일치로 A가 뽑힘. 최종 답은 (B), 정답은 E.",
    ]),
}
ORDER = list(NOTES)


def record(run, v):
    n = NOTES[run]
    r, s, ex = v["run"], v["scores"]["benchmarks"], v["extra"]
    body = r["model_files"][0]
    fmt = dict(han=ex["kmmlu"]["han"], alt=ex["kmmlu"]["alt"], wide=ex["kmmlu"]["wide"], gwide=ex["gsm8k"]["wide"],
               nmw=len(ex["gsm8k"]["misread_wrong"]), nod=len(ex["gsm8k"]["one_digit"]))
    hold = n["verdict"] == "보류"
    out = [f"# 검증 기록: {run}", ""]
    out.append(f"- 실행: {r['started_at'][:10]} {r['started_at'][11:19]} ~ {r['finished_at'][:10] + ' ' if r['finished_at'][:10] != r['started_at'][:10] else ''}{r['finished_at'][11:19]} UTC, 1,064문항, 장비 1대, 채점 규칙 v3")
    out.append(f"- 구성: 논문 통제 실험(`PAPER_PROTOCOL.md`). {n['conf']}. UD-Q2_K_XL 바탕, `reap_pool` 기준. 모델 `{Path(body['file']).parent.name}`(본체 {body['size_bytes']:,} B)")
    out.append(f"- 검증: q4-verify 보고(2026-12-22, {n['batch']}). 지휘가 `scripts/83_paper_verify_records.py`로 설정·해시·문항·장부를 직접 대조하고 900문항을 따로 다시 채점함")
    if hold:
        out.append(f"- **판정: 보류** (절차 항목은 모두 일치. 사용자 결정 대기)")
        out.append(f"  - q4-verify의 판정: {n['agent']}")
        out.append(f"  - 보류 사유: {n['hold']}.")
    else:
        out.append("- **판정: 통과**")
    out.append("- **확증 여부: 확증 판정 대상 아님** (`PAPER_PROTOCOL.md`: 논문 구성은 유지율 확증 판정을 받지 않는다)")
    out += ["", "## 값", "", "| 항목 | 값 |", "|---|---|", f"| 평균 | {v['scores']['mean_score']:.4f} |"]
    for t in TASKS:
        k = sum(x["correct"] for x in s[t]["items"].values())
        out.append(f"| {LABEL[t]} | {s[t]['score']:.4f} ({k}/{s[t]['n']}) |")
    nm = ", ".join(f"{LABEL[t]} {s[t]['no_match']}" for t in TASKS if s[t]["no_match"])
    emp = sum(s[t]["empty"] for t in TASKS)
    out += ["", f"빈 응답 {emp}, 추출 실패 {v['fails'] - emp}{'(' + nm + ')' if nm else ''}. 출력 상한 도달 {r['speed']['hit_max_gen_toks']}건. "
                f"최고 온도 {r['gpu_temp_max_c']}°C, 최대 메모리 {r['memory_mib']['system_used_max']:,}MiB. {r['elapsed'][0]}."]
    g = ex["gsm8k"]
    rule_issue = bool(g["misread_wrong"] or g["misread_right"] or g["one_digit"])
    score_row = "일치"
    score_note = ""
    if run == "paper_K192_Lk":
        score_row = "일치(규칙 기준)"
        score_note = " 다만 KMMLU에서 다른 표기로 적힌 최종 답 203건이 추출되지 않음(아래)"
    elif rule_issue and hold:
        score_row = "일치(규칙 기준)"
        score_note = " 다만 GSM8K에서 규칙이 모델이 쓴 숫자와 다른 값을 읽은 문항이 있음(아래)"
    out += ["", "## 항목별", "", "| # | 항목 | 판정 | 근거 |", "|---|---|---|---|"]
    out.append(f"| 1 | 설정 | 일치 | 서버 인자는 A5_run1과 `-m`, `--ple`만 다름. settings, n_slots 4, n_ctx_slot 32768, llama.cpp {r['llama_cpp_commit'][:8]}, 평가 파일 17개 해시가 A5_run1과 같음. limit null, 이어 돌린 기록 없음, `code_uncommitted_changes` 빔(커밋 {r['code_commit'][:7]})(지휘 직접). lm-eval 로그의 동시 4·시드 1234·생성 설정, 캐시된 요청 0/1064(q4-verify) |")
    out.append(f"| 2 | 모델 해시 | 일치 | 본체 {body['sha256'][:8]}…가 `model_hashes.tsv`, provenance와 같음. 선택 목록 `{Path(v['prov']['selection_file']).name}`의 디스크 해시 {v['prov']['selection_sha256'][:8]}…가 provenance와 같음(지휘 직접). 본체 해시를 디스크에서 다시 계산해 같음. 테이블은 A5와 같은 inode의 하드 링크(da740466…). kept_experts가 선택 목록과 같음(q4-verify) |")
    out.append("| 3 | 문항 | 일치 | 300/300/300/164. 문항·프롬프트·정답 해시가 A5_run1과 1,064문항 모두 같음(지휘 직접) |")
    out.append(f"| 4 | 채점 | {score_row} | 규칙의 정규식을 따로 구현해 MMLU-Pro·GSM8K·KMMLU 900문항을 다시 채점, 문항별 정오가 scores.json과 모두 같음. HumanEval 통과 수({ex['he_passed']})가 `humaneval_scored_v2.json`과 같고 제한 시간 3.0초(지휘 직접). q4-verify도 따로 재채점해 일치했고 오답 표본과 추출 실패 원문을 읽음.{score_note} |")
    out.append("| 5 | 실행 점검 | 일치 | auto_check 통과, violations 없음(지휘 직접). 실행 구간의 서버 오류 줄 0, truncated 0, 90°C 이상 0회(q4-verify) |")
    out.append("| 6 | 장부 | 일치 | `ledger.csv`의 문항 수·평균·실패 문항 수가 `scores.json`과 같음(지휘 직접) |")
    out.append(f"| 7 | 데이터 분리 | 일치 | {n['sep']} |")
    if run == "paper_K192_A5_run2":
        out.append("| 8 | 재현성 | **불일치** | 1회차와의 대조에서 MMLU-Pro 기각(정확 p 0.0016 < Holm 기준 0.0125). 아래 참고 |")
    out += ["", "## 적어 둘 것", ""]
    out += ["- " + x.format(**fmt) if "{" in x and "\\boxed{" not in x and "\\text{" not in x else "- " + x for x in n["notes"]]
    out += ["", "## 확인하지 못한 것", ""]
    if run != "paper_K192_A5_run2":
        out.append("- 재현성: 1회 측정이라 대조할 상대가 없다.")
    out.append("- 출력 상한에 닿은 요청이 어느 문항인지: 서버 로그가 요청과 문항을 잇지 않는다. 건수는 서버 로그에서 센 값이고 run.json과 같다.")
    if n["sep"].startswith("선택에 쓴 통계 파일") or run == "paper_K192_A5_run2":
        out.append("- 데이터 분리: 통계 파일이 A5와 같다는 것까지만 확인했다. 현재 `calib/items.json`으로 보정 묶음과 평가 문항의 겹침을 다시 대조하지는 않았다(A5_run1 기록과 같은 범위).")
    elif run.startswith("paper_K192_R"):
        out.append("- e, k, c 표본 구간을 원문으로 되돌려 대조하지는 않았다. 대신 표본이 잘려 나온 출처 파일 전체(상위집합)를 평가 문항과 대조했다.")
    out.append("- HumanEval 코드를 호스트에서 다시 실행하지는 않았다. 통과 수는 `humaneval_scored_v2.json`과 scores.json의 대조로 확인했다.")
    return "\n".join(out) + "\n"


def main():
    dry = "--dry-run" in sys.argv
    ref_run = json.load(open(RAW / REF / "run.json"))
    ref_hashes = {t: [(x["doc_id"], x["doc_hash"], x["prompt_hash"], x["target_hash"]) for x in samples(REF, t)] for t in TASKS}
    tsv = {}
    for line in open(ROOT / "results" / "model_hashes.tsv", encoding="utf-8").read().splitlines()[1:]:
        f = line.split("\t")
        tsv[f[0]] = (f[1], f[2])
    ledger = {row["run_id"]: row for row in csv.DictReader(io.StringIO(open(ROOT / "results" / "ledger.csv", encoding="utf-8", newline="").read()))}
    texts, failed = {}, False
    for run in ORDER:
        bad, v = check(run, ref_run, ref_hashes, tsv, ledger)
        g, k = v["extra"]["gsm8k"], v["extra"]["kmmlu"]
        print(f"{run:22s} {'어긋남: ' + '; '.join(bad) if bad else '직접 대조 모두 일치'} | GSM8K 오독→오답 {len(g['misread_wrong'])}, 오독→정답 {len(g['misread_right'])}, 한 자리 {len(g['one_digit'])} | KMMLU 다른 표기 {k['alt']}, 한자 우세 {k['han']}, 넓게 읽은 정답 {k['wide']}")
        failed |= bool(bad)
        texts[run] = record(run, v)
    if failed:
        sys.exit("직접 대조에서 어긋난 실행이 있어 기록을 쓰지 않았다")
    for run, text in texts.items():
        path = ROOT / "results" / "verify" / f"{run}.md"
        if path.exists():
            print("이미 있음, 건너뜀:", path.name)
        elif not dry:
            path.write_text(text, encoding="utf-8")
            print("씀:", path.name)
    if dry:
        print(texts["paper_K192_Lk"])
        print(texts["paper_K192_Se"])


if __name__ == "__main__":
    main()

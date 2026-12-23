#!/usr/bin/env python3
"""논문 초안에 인용하는 사후 기술 통계 (PAPER_PROTOCOL.md 8장 2026-12-23). 읽기 전용: results/raw 는 건드리지 않는다.

채점, 판정, 등록된 분석(82_paper_contrasts.py), 사후 분석(84_paper_posthoc.py)은 바꾸지 않는다.
여기서 내는 값은 모두 결과를 본 뒤에 정한 기술 통계이고, 유의하다는 주장에 쓰지 않는다.
정규식과 "반복하다 끊김"의 판정은 84_paper_posthoc.py 의 것을 불러 그대로 쓴다.

  (가) public_pruned_kmmlu  공개 가지치기본(combo_REAP128_UD-Q4_K_XL)의 KMMLU 응답에 84의 X1 분류와 X2 추출을 적용
  (나) last_layers_k        dropped_share.json 의 층별 값에서 마지막 여섯 층(34~39)의 한국어 버린 몫
  (다) calib_han_share      보정 글 다섯 파일의 한자 비율 (파일이 있을 때만. calib/data 는 저장소에 올리지 않는다)
  (라) lang_mix             KMMLU 응답의 언어 구성 (한자 글자, 한글 음절, 영어 낱말)
  (마) humaneval_fail       HumanEval 오답의 길이와 코드 블록 (논문 실행과, 초안 4.1절의 2분야 작은 시험 둘)
  (바) gsm8k_misread        GSM8K 등록된 식과 X2 식이 서로 다른 숫자를 읽은 문항 (GSM8K 응답 파일이 있는 모든 실행)
  (사) lm_gsm8k_sample      수학 빼기(Lm) GSM8K 오답에서 고정 시드로 뽑은 10건 (읽은 결과는 변경 기록에 적는다)
  (아) humaneval_ended_sample  코드 분야 없는 한 분야 구성 셋의 "끝난 오답"에서 고정 시드로 뽑은 10건씩 (읽은 결과는 변경 기록에 적는다)
  (자) retention_if_written    (바)에서 정오가 바뀐 문항이 있는 본 과제 실행(논문 실행이 아닌 것)의 유지율을, 끝자리가 잘린 문항만
                               적힌 숫자로 읽어 다시 계산. 계산은 58_retention.py 의 것을 불러 그대로 쓴다. 등록된 판정을 대신하지 않는다.

쓰는 법:  .venv/bin/python scripts/85_paper_descriptives.py
출력:     results/paper/descriptives.json, results/paper/descriptives.md
"""
import glob
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
OUT = ROOT / "results" / "paper"

_spec = importlib.util.spec_from_file_location("posthoc84", ROOT / "scripts" / "84_paper_posthoc.py")
ph = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ph)

_spec58 = importlib.util.spec_from_file_location("retention58", ROOT / "scripts" / "58_retention.py")
ret = importlib.util.module_from_spec(_spec58)
_spec58.loader.exec_module(ret)

BASELINE = ["baseline_BF16_run1", "baseline_BF16_run2"]
PUBLIC = "combo_REAP128_UD-Q4_K_XL"
EXTRA_KMMLU = [PUBLIC, "baseline_BF16_run1", "baseline_BF16_run2", "quant_UD-Q2_K_XL", "quant_UD-Q2_K_XL_run2"]
EXTRA_HUMANEVAL = ["P_Q2_K224_trial50", "P_Q2_K192_trial50"]      # 초안 4.1절의 2분야(영어 + 한국어) 작은 시험
SAMPLE_SEED = 20261223

# (라) 수식을 지우는 식: $$…$$, \[…\], \(…\), 한 줄 안의 $…$, \명령
LATEX = [r"(?s)\$\$.*?\$\$", r"(?s)\\\[.*?\\\]", r"(?s)\\\(.*?\\\)", r"\$[^$\n]*\$", r"\\[A-Za-z]+"]
WORD = re.compile(r"[A-Za-z]{2,}")
WORD3 = re.compile(r"[A-Za-z]{3,}")          # 세는 규칙을 바꿨을 때의 값(영어 낱말을 3자 이상으로)을 함께 적는다


def is_han(c):
    return "\u4e00" <= c <= "\u9fff"


def is_hangul(c):
    return "\uac00" <= c <= "\ud7a3"


def sample_rows(run, bench):
    f = glob.glob(str(RAW / run / run / f"samples_q4_{bench}_*.jsonl"))
    if len(f) != 1:
        return None
    return sorted((json.loads(line) for line in open(f[0], encoding="utf-8")), key=lambda r: int(r["doc_id"]))


def score_items(run, bench):
    return json.loads((RAW / run / "scores.json").read_text())["benchmarks"][bench]["items"]


def resp_of(r):
    return r["resps"][0][0] or ""


def lang_counts(s, strip):
    if strip:
        for pat in LATEX:
            s = re.sub(pat, " ", s)
    return sum(map(is_han, s)), sum(map(is_hangul, s)), len(WORD.findall(s))


def lang_class(han, hangul, eng):
    """영어 낱말 수가 한자 글자 수와 한글 글자 수보다 모두 많으면 en, 아니고 한자가 한글보다 많으면 zh, 아니고 한글이 있으면 ko."""
    if eng > han and eng > hangul:
        return "en"
    if han > hangul:
        return "zh"
    return "ko" if hangul > 0 else "none"


def lang_mix(run):
    rows = sample_rows(run, "kmmlu")
    if rows is None:
        return None
    o = {"n": len(rows), "han_dominant": 0, "han_zero": 0, "hangul_zero": 0,
         "zh": 0, "en": 0, "ko": 0, "none": 0, "raw_zh": 0, "raw_en": 0, "raw_ko": 0, "raw_none": 0,
         "w3_zh": 0, "w3_en": 0, "w3_ko": 0, "w3_none": 0,
         "en_within_han_dominant": 0, "en_strict": 0, "total_han": 0, "total_hangul": 0, "total_eng_words": 0}
    for r in rows:
        s = resp_of(r)
        h0, g0, e0 = lang_counts(s, False)
        h, g, e = lang_counts(s, True)
        o["han_dominant"] += h0 > g0            # 84의 han_dominant 와 같은 정의
        o["han_zero"] += h0 == 0
        o["hangul_zero"] += g0 == 0
        c = lang_class(h, g, e)
        o[c] += 1
        o["raw_" + lang_class(h0, g0, e0)] += 1
        t = s
        for pat in LATEX:
            t = re.sub(pat, " ", t)
        o["w3_" + lang_class(h, g, len(WORD3.findall(t)))] += 1
        o["en_within_han_dominant"] += (c == "en" and h0 > g0)
        o["en_strict"] += (h < 10 and g < 10 and e >= 15)
        o["total_han"] += h0
        o["total_hangul"] += g0
        o["total_eng_words"] += e0
    return o


def humaneval_fail(run):
    rows = sample_rows(run, "humaneval")
    if rows is None:
        return None
    sc = score_items(run, "humaneval")
    o = {"n": len(rows), "wrong": 0, "wrong_gt10000": 0, "wrong_le10000": 0, "wrong_lt3000": 0, "wrong_one_fence": 0, "wrong_odd_fence": 0,
         "wrong_loop": 0, "wrong_ended": 0, "all_gt10000": 0, "all_one_fence": 0}
    for r in rows:
        s = resp_of(r)
        nf = s.count("```")
        o["all_gt10000"] += len(s) > 10000
        o["all_one_fence"] += nf == 1
        if int(sc[str(r["doc_id"])]["correct"]):
            continue
        o["wrong"] += 1
        o["wrong_gt10000"] += len(s) > 10000
        o["wrong_le10000"] += len(s) <= 10000
        o["wrong_lt3000"] += len(s) < 3000
        o["wrong_one_fence"] += nf == 1
        o["wrong_odd_fence"] += nf % 2 == 1
        o["wrong_loop"] += ph.is_loop(s)
        o["wrong_ended"] += not (len(s) > 10000 or nf % 2 == 1 or ph.is_loop(s))   # 10,000자 이하, 코드 블록이 닫힘, 반복 아님
    return o


def gsm8k_misread(run):
    rows = sample_rows(run, "gsm8k")
    if rows is None:
        return None
    o = {"n": len(rows), "misread": 0, "right_scored_wrong": 0, "wrong_scored_right": 0, "reg_no_match_but_number": 0, "items": []}
    for r in rows:
        s = resp_of(r)
        tgt = ph.gnorm(r["doc"]["answer"])
        fr, fw = ph.GSM_RE.findall(s), ph.GSM_WIDE.findall(s)
        ok = int(bool(fr) and ph.gnorm(fr[0]) == tgt)
        okw = int(bool(fw) and ph.gnorm(fw[0]) == tgt)
        if fr and fw and ph.gnorm(fr[0]) != ph.gnorm(fw[0]):
            o["misread"] += 1
            o["right_scored_wrong"] += int(okw and not ok)
            o["wrong_scored_right"] += int(ok and not okw)
            if len(o["items"]) < 5:
                o["items"].append({"doc_id": int(r["doc_id"]), "registered": fr[0], "written": fw[0], "target": tgt})
        o["reg_no_match_but_number"] += int(bool(fw) and not fr)
    return o


def gsm_written(run, ids, reg):
    """등록된 식과 X2 식이 서로 다른 숫자를 읽은 문항만 적힌 숫자로 다시 채점한 GSM8K 정오 배열과, 정오가 바뀐 문항 번호."""
    rows = {str(r["doc_id"]): r for r in sample_rows(run, "gsm8k")}
    out, changed = reg.copy(), []
    for j, i in enumerate(ids):
        s = resp_of(rows[i])
        tgt = ph.gnorm(rows[i]["doc"]["answer"])
        fr, fw = ph.GSM_RE.findall(s), ph.GSM_WIDE.findall(s)
        if fr and fw and ph.gnorm(fr[0]) != ph.gnorm(fw[0]):
            if float(ph.gnorm(fr[0]) == tgt) != reg[j]:
                sys.exit(f"{run} GSM8K #{i}: 등록된 식으로 다시 읽은 정오가 scores.json 과 다름")
            new = float(ph.gnorm(fw[0]) == tgt)
            if new != reg[j]:
                changed.append(int(i))
            out[j] = new
    return out, changed


def retention_if_written(run):
    """끝자리가 잘린 문항만 적힌 숫자로 읽었을 때의 유지율. 작은 시험(벤치마크당 50문항)은 등록된 계산처럼 95% 구간만 쓴다."""
    limit = 50 if len(sample_rows(run, "gsm8k")) == 50 else 0
    level = 0.95 if limit else ret.CONFIRMATORY_LEVEL
    cfg, _ = ret.load([run], "correct", limit)
    base, _ = ret.load(BASELINE, "correct", limit)
    ids = cfg["gsm8k"][0]
    c2, changed = gsm_written(run, ids, cfg["gsm8k"][1])
    b2, base_changed = [], []
    for b in BASELINE:
        one, _ = ret.load([b], "correct", limit)
        arr, ch = gsm_written(b, ids, one["gsm8k"][1])
        b2.append(arr)
        base_changed += ch
    cfg2, base2 = dict(cfg), dict(base)
    cfg2["gsm8k"] = (ids, c2)
    base2["gsm8k"] = (ids, np.mean(b2, axis=0))

    def brief(a):
        o = {"retention": a["retention"], "ci95": a["ci95"], "config_mean": a["config_mean"], "baseline_mean": a["baseline_mean"],
             "gsm8k_config": a["per_benchmark"]["gsm8k"]["config"], "gsm8k_n": a["per_benchmark"]["gsm8k"]["n"],
             "point_criterion_met": a["point_criterion_met"]}
        if limit:
            o["trial_rejected"] = bool(a["ci95"][1] < ret.MARGIN)       # EVAL_CRITERIA 2.6: 95% 구간 상한 < 0.90
        else:
            o["ci_confirmatory"] = a["ci"]
            o["level"] = a["level"]
        return o

    return {"limit": limit or None, "changed_items": changed, "baseline_changed_items": base_changed,
            "registered": brief(ret.analyse(cfg, base, level)), "written": brief(ret.analyse(cfg2, base2, level))}


def kmmlu_x1x2(run):
    """84의 KMMLU 분류와 추출을 한 실행에 그대로 적용한다 (84는 검증 통과 기록이 있는 논문 실행만 읽는다)."""
    rows = sample_rows(run, "kmmlu")
    sc = score_items(run, "kmmlu")
    o = {"n": len(rows), "registered": 0, "wide": 0, "answered_wide": 0, "wrong_answered": 0, "alt_notation": 0,
         "alt_notation_right": 0, "loop": 0, "other_fail": 0, "han_dominant": 0, "mismatch_with_scores_json": 0}
    for r in rows:
        s = resp_of(r)
        tgt = "ABCD"[int(r["doc"]["answer"]) - 1]
        fr = ph.KM_RE.findall(s)
        fw = [x or y for x, y in ph.KM_WIDE.findall(s)]
        ok = int(bool(fr) and fr[-1] == tgt)
        okw = int(bool(fw) and fw[-1] == tgt)
        o["mismatch_with_scores_json"] += ok != int(sc[str(r["doc_id"])]["correct"])
        o["registered"] += ok
        o["wide"] += okw
        o["answered_wide"] += bool(fw)
        o["han_dominant"] += sum(map(is_han, s)) > sum(map(is_hangul, s))
        if ok:
            continue
        if fr:
            o["wrong_answered"] += 1
        elif fw:
            o["alt_notation"] += 1
            o["alt_notation_right"] += okw
        elif ph.is_loop(s):
            o["loop"] += 1
        else:
            o["other_fail"] += 1
    o["accuracy_among_answered"] = o["wide"] / o["answered_wide"] if o["answered_wide"] else None
    if o["mismatch_with_scores_json"]:
        sys.exit(f"{run}: 등록된 식으로 다시 읽은 KMMLU 정오가 scores.json 과 {o['mismatch_with_scores_json']}문항 다름")
    return o


def last_layers_k():
    ds = json.loads((OUT / "dropped_share.json").read_text())
    out = {}
    for name in ("Lk", "Se", "Sc", "Sq", "Sm"):
        r = ds["per_layer"][name]["k"]["r"]
        if len(r) != 40:
            sys.exit(f"dropped_share.json: {name} 의 층 수가 40이 아님")
        out[name] = {"layers_34_39": [round(float(x), 3) for x in r[34:40]], "mean_40_layers": round(float(ds["lists"][name]["k"]["r_mean"]), 3)}
    return out


def calib_han_share():
    files = {"e": ("data/ppl/wikitext-2-raw/wiki.train.raw", False), "k": ("calib/data/ko_web_calib.txt", False),
             "c": ("calib/data/code_py_calib.txt", False), "q": ("calib/data/codeqa_chat_calib.jsonl", True),
             "m": ("calib/data/math_orca_chat_calib.jsonl", True)}
    out = {}
    for dom, (rel, is_jsonl) in files.items():
        p = ROOT / rel
        if not p.exists():
            out[dom] = {"file": rel, "missing": True}
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        text = "".join(json.loads(line)["text"] for line in raw.splitlines() if line.strip()) if is_jsonl else raw
        han, hgl = sum(map(is_han, text)), sum(map(is_hangul, text))
        latin = sum(("a" <= c <= "z") or ("A" <= c <= "Z") for c in text)
        out[dom] = {"file": rel, "denominator": "jsonl 의 text 필드 글자 수" if is_jsonl else "파일 글자 수", "chars": len(text),
                    "han": han, "han_pct": 100 * han / len(text), "hangul_pct": 100 * hgl / len(text), "latin_letter_pct": 100 * latin / len(text)}
        if is_jsonl:
            out[dom]["han_pct_of_raw_file_chars"] = 100 * sum(map(is_han, raw)) / len(raw)
    return out


def lm_sample():
    run = "paper_K192_Lm"
    it = score_items(run, "gsm8k")
    wrong = [k for k, v in it.items() if int(v["correct"]) == 0]          # scores.json 에 적힌 순서
    rng = random.Random(SAMPLE_SEED)
    pick = sorted(rng.sample(wrong, 10), key=int)
    a5 = score_items("paper_K192_A5_run1", "gsm8k")
    return {"run": run, "seed": SAMPLE_SEED, "n_wrong": len(wrong), "n_wrong_no_number": sum(1 for k in wrong if it[k].get("failure")),
            "sample_doc_ids": [int(k) for k in pick], "a5_run1_correct_on_sample": sum(int(a5[k]["correct"]) for k in pick)}


def humaneval_ended_sample():
    rng = random.Random(SAMPLE_SEED)
    out = {}
    for run in ("paper_K192_Se", "paper_K192_Sk", "paper_K192_Sm"):          # 이 순서로 한 난수열에서 뽑는다
        rows, sc = sample_rows(run, "humaneval"), score_items(run, "humaneval")
        ended = []
        for r in rows:
            s = resp_of(r)
            if not int(sc[str(r["doc_id"])]["correct"]) and not (len(s) > 10000 or s.count("```") % 2 == 1 or ph.is_loop(s)):
                ended.append(int(r["doc_id"]))
        out[run] = {"n_ended_wrong": len(ended), "sample_doc_ids": sorted(rng.sample(ended, 10))}
    return {"seed": SAMPLE_SEED, "runs": out}


def main():
    posthoc = json.loads((OUT / "posthoc.json").read_text())
    paper_runs = sorted(posthoc["X1"])                       # 84가 쓴 실행(검증 통과 기록이 있는 논문 실행 27개)
    res = {"note": "PAPER_PROTOCOL.md 8장 2026-12-23 의 사후 기술 통계. 유의하다는 주장에 쓰지 않는다.",
           "paper_runs": paper_runs, "lang_rule": {"latex_removed": LATEX, "english_word": WORD.pattern,
                                                   "class": "en: 영어 낱말 수 > 한자 글자 수, 한글 글자 수 / zh: 그 밖에 한자 > 한글 / ko: 그 밖에 한글 > 0 / none",
                                                   "en_strict": "수식을 지운 뒤 한자 < 10, 한글 < 10, 영어 낱말 >= 15",
                                                   "variants": "raw_*: 수식을 지우지 않음 / w3_*: 수식을 지우고 영어 낱말을 3자 이상으로 셈"}}
    res["public_pruned_kmmlu"] = {r: kmmlu_x1x2(r) for r in (PUBLIC, "paper_K192_Lk", "paper_K192_A5_run1")}
    for r in ("paper_K192_Lk", "paper_K192_A5_run1"):       # 84의 결과와 같은지 확인
        a, b = res["public_pruned_kmmlu"][r], posthoc["X1"][r]
        if (a["wide"] != posthoc["X2"][r]["kmmlu"]["wide"] or a["registered"] != posthoc["X2"][r]["kmmlu"]["reg"]
                or a["loop"] != b["classes"]["kmmlu"]["loop"] or a["han_dominant"] != b["extra"]["kmmlu"].get("han_dominant", 0)):
            sys.exit(f"{r}: 84의 결과와 다름")
    res["last_layers_k"] = last_layers_k()
    res["calib_han_share"] = calib_han_share()
    res["lang_mix"] = {r: lang_mix(r) for r in paper_runs + EXTRA_KMMLU if (RAW / r).exists()}
    for r in paper_runs:
        if res["lang_mix"][r]["han_dominant"] != posthoc["X1"][r]["extra"]["kmmlu"].get("han_dominant", 0):
            sys.exit(f"{r}: 한자가 더 많은 응답 수가 84의 결과와 다름")
    res["humaneval_fail"] = {r: humaneval_fail(r) for r in paper_runs + EXTRA_HUMANEVAL}
    res["gsm8k_misread"] = {}
    for d in sorted(p.name for p in RAW.iterdir() if p.is_dir()):
        m = gsm8k_misread(d)
        if m is not None:
            res["gsm8k_misread"][d] = m
    res["retention_if_written"] = {r: retention_if_written(r) for r, v in res["gsm8k_misread"].items()
                                   if not r.startswith("paper_") and (v["right_scored_wrong"] or v["wrong_scored_right"])}
    res["lm_gsm8k_sample"] = lm_sample()
    res["humaneval_ended_sample"] = humaneval_ended_sample()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "descriptives.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    L = ["# 논문 초안의 사후 기술 통계 (`scripts/85_paper_descriptives.py`)", "",
         "결과를 본 뒤에 정한 기술 통계다(`PAPER_PROTOCOL.md` 8장 2026-12-23). 유의하다는 주장에 쓰지 않는다.", "",
         "## (라) KMMLU 응답의 언어 구성", "",
         "수식을 지운 뒤 응답마다 한자 글자 수, 한글 글자 수, 영어 낱말 수를 센다. 영어 낱말이 둘보다 많으면 영어 위주, 아니고 한자가 한글보다 많으면 중국어 위주, 그 밖은 한국어 위주다.", "",
         "| 실행 | 한자 > 한글 (84와 같은 값) | 중국어 위주 | 영어 위주 | 한국어 위주 | 글자 없음 | 영어 위주 (수식 안 지움) | 영어 위주 (낱말 3자 이상) | 영어 위주이면서 한자 > 한글 | 한자·한글 10자 미만, 영어 낱말 15개 이상 | 한자 0자 |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r, v in res["lang_mix"].items():
        L.append(f"| {r} | {v['han_dominant']} | {v['zh']} | {v['en']} | {v['ko']} | {v['none']} | {v['raw_en']} | {v['w3_en']} | {v['en_within_han_dominant']} | {v['en_strict']} | {v['han_zero']} |")
    L += ["", "## (마) HumanEval 오답의 길이와 코드 블록", "",
          "| 실행 | 오답 | 10,000자 초과 | 10,000자 이하 | 3,000자 미만 | 코드 블록을 열기만 함 | 닫히지 않은 블록 | 끝 240자 반복 | 끝난 오답 |", "|---|---|---|---|---|---|---|---|---|"]
    for r, v in res["humaneval_fail"].items():
        L.append(f"| {r} | {v['wrong']} | {v['wrong_gt10000']} | {v['wrong_le10000']} | {v['wrong_lt3000']} | {v['wrong_one_fence']} | {v['wrong_odd_fence']} | {v['wrong_loop']} | {v['wrong_ended']} |")
    L += ["", "\"끝난 오답\"은 10,000자 이하이고 코드 블록이 닫혔고 끝 240자가 반복이 아닌 오답이다. "
          "끝의 두 실행은 초안 4.1절의 2분야 작은 시험(벤치마크당 50문항)이다.", "",
          "## (바) GSM8K 등록된 식의 끝자리 오독", "",
          "등록된 식과 X2 식이 서로 다른 숫자를 읽은 문항이 있는 실행만 적는다. 응답 파일이 있는 실행은 "
          f"{len(res['gsm8k_misread'])}개다.", "",
          "| 실행 | 문항 | 다르게 읽은 문항 | 정답이 오답 처리 | 오답이 정답 처리 | 등록된 식만 못 읽음 | 예 (등록된 식 / 적힌 숫자 / 정답) |", "|---|---|---|---|---|---|---|"]
    for r, v in res["gsm8k_misread"].items():
        if v["misread"] or v["reg_no_match_but_number"]:
            ex = "; ".join(f"#{x['doc_id']} {x['registered']} / {x['written']} / {x['target']}" for x in v["items"][:2])
            L.append(f"| {r} | {v['n']} | {v['misread']} | {v['right_scored_wrong']} | {v['wrong_scored_right']} | {v['reg_no_match_but_number']} | {ex} |")
    L += ["", "## (자) 끝자리가 잘린 문항만 적힌 숫자로 읽었을 때의 유지율 (본 과제 실행)", "",
          "(바)에서 정오가 바뀐 문항이 있는 실행 가운데 논문 실행이 아닌 것이다. 계산은 `58_retention.py`의 것을 그대로 불렀다. "
          "등록된 채점과 판정을 대신하지 않는다. 작은 시험(벤치마크당 50문항)의 기각 기준은 95% 구간 상한 < 0.90이다.", "",
          "| 실행 | 읽는 법 | GSM8K | 평균 정확도 | 유지율 | 95% 구간 | 확증 수준 구간 | 작은 시험 기각 | 정오가 바뀐 문항 |", "|---|---|---|---|---|---|---|---|---|"]
    for r, v in res["retention_if_written"].items():
        for name, key in (("등록된 식", "registered"), ("적힌 숫자", "written")):
            a = v[key]
            conf = f"[{a['ci_confirmatory'][0]:.4f}, {a['ci_confirmatory'][1]:.4f}]" if "ci_confirmatory" in a else "(작은 시험)"
            rej = ("기각" if a["trial_rejected"] else "기각 아님") if "trial_rejected" in a else "(전체 측정)"
            ch = ", ".join(f"#{i}" for i in v["changed_items"]) if key == "written" else ""
            L.append(f"| {r} | {name} | {round(a['gsm8k_config'] * a['gsm8k_n'])}/{a['gsm8k_n']} | {a['config_mean']:.4f} | {a['retention']:.4f} | "
                     f"[{a['ci95'][0]:.4f}, {a['ci95'][1]:.4f}] | {conf} | {rej} | {ch} |")
    L += ["", "기준선 두 실행에는 끝자리가 잘린 문항이 없어 기준선 값은 두 읽는 법에서 같다.", ""]
    if any(v["baseline_changed_items"] for v in res["retention_if_written"].values()):
        sys.exit("기준선에서 정오가 바뀐 문항이 있음: 위 문장을 고쳐야 한다")
    L += ["## (가) 공개 가지치기본의 KMMLU (84의 X1, X2를 그대로 적용)", "",
          "| 실행 | 등록된 채점 | 너그러운 추출 | 답이 읽힌 응답 | 그 가운데 정답률 | 답을 냈고 오답 | 다른 표기 (그중 정답) | 반복하다 끊김 | 그 밖 | 한자 > 한글 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r, v in res["public_pruned_kmmlu"].items():
        L.append(f"| {r} | {v['registered']} | {v['wide']} | {v['answered_wide']} | {v['accuracy_among_answered']:.3f} | {v['wrong_answered']} | {v['alt_notation']} ({v['alt_notation_right']}) | {v['loop']} | {v['other_fail']} | {v['han_dominant']} |")
    L += ["", "## (나) 마지막 여섯 층(34~39)에서 버린 한국어 몫 (%)", "", "| 목록 | 34 | 35 | 36 | 37 | 38 | 39 | 40층 평균 |", "|---|---|---|---|---|---|---|---|"]
    for r, v in res["last_layers_k"].items():
        L.append(f"| {r} | " + " | ".join(f"{x:.1f}" for x in v["layers_34_39"]) + f" | {v['mean_40_layers']:.1f} |")
    L += ["", "## (다) 보정 글의 한자 비율", "", "| 분야 | 파일 | 분모 | 글자 수 | 한자 | 한자 비율 (%) | 한글 비율 (%) | 라틴 글자 비율 (%) |", "|---|---|---|---|---|---|---|---|"]
    for d, v in res["calib_han_share"].items():
        L.append(f"| {d} | {v['file']} | 파일 없음 | | | | | |" if v.get("missing") else
                 f"| {d} | {v['file']} | {v['denominator']} | {v['chars']:,} | {v['han']:,} | {v['han_pct']:.4f} | {v['hangul_pct']:.2f} | {v['latin_letter_pct']:.1f} |")
    s = res["lm_gsm8k_sample"]
    L += ["", "## (사) 수학 빼기(Lm) GSM8K 오답의 표본", "",
          f"오답 {s['n_wrong']}건(그중 숫자 답이 없는 것 {s['n_wrong_no_number']}건)에서 시드 {s['seed']}로 뽑은 10건: "
          + ", ".join(f"#{i}" for i in s["sample_doc_ids"]) + f". A5 1회차는 이 가운데 {s['a5_run1_correct_on_sample']}건을 맞혔다.", "",
          "## (아) HumanEval 끝난 오답의 표본", "", f"시드 {res['humaneval_ended_sample']['seed']}의 난수열 하나에서 아래 순서로 10건씩 뽑았다.", ""]
    for r, v in res["humaneval_ended_sample"]["runs"].items():
        L.append(f"- {r} (끝난 오답 {v['n_ended_wrong']}건): " + ", ".join(f"#{i}" for i in v["sample_doc_ids"]))
    L.append("")
    (OUT / "descriptives.md").write_text("\n".join(L), encoding="utf-8")
    print(f"쓴 파일: {OUT / 'descriptives.json'}, {OUT / 'descriptives.md'}")
    lk = res["lang_mix"]["paper_K192_Lk"]
    print("Lk 언어 구성:", {k: lk[k] for k in ("han_dominant", "zh", "en", "ko", "none", "raw_zh", "raw_en", "raw_ko", "w3_zh", "w3_en", "w3_ko", "en_within_han_dominant", "en_strict", "han_zero")})
    print("Lm 표본:", s)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""결과 표 results/summary.csv 를 만든다. 원본은 읽기만 하고 고치지 않는다.

  .venv/bin/python scripts/80_summary.py [--read-gguf] [--check]

넣는 실행
  results/verify/<실행 ID>.md 의 마지막 판정이 '통과'인 실행만 넣는다(재검증 절이 있으면 그 판정이 마지막이다).
  검증 기록이 없거나 실패인 실행, 예비 시험(pilot_*)은 표에 넣지 않고 화면에 목록으로 적는다.

값의 출처 (직접 계산하지 않는다)
  점수·유지율·신뢰구간·판정·민감도 분석  results/retention/<실행 ID들을 +로 이은 것>.json (= scripts/58_retention.py 의 출력)
  기준선 개별 실행의 점수, 빈 응답·추출 실패    results/raw/<실행 ID>/scores.json (채점 규칙 v3)
  두 실행의 대조                              scripts/56_compare_runs.py 의 출력 (같은 구성을 두 번 잰 경우)
  파일 크기, 메모리, 속도, 온도, 장비 구성       results/raw/<실행 ID>/run.json (파이프라인이 logs/ 의 서버·메모리·온도 로그에서 뽑은 값)
                                              메모리는 logs/mem_*.csv 에서 다시 읽어 run.json 과 같은지 확인한다.
                                              '기동 전 사용량'은 그 로그의 첫 줄(서버를 띄우기 전 장비 전체 사용량)이다.
  전문가 수, 가중치당 평균 비트               GGUF 헤더. 모델 파일을 읽는 것은 --read-gguf 를 줄 때만 하고(약 40초 CPU),
                                              결과는 results/model_header_info.json 에 첫 조각의 sha256 으로 저장해 다음부터 그대로 쓴다.
                                              측정 중에는 --read-gguf 를 주지 않는다 (CPU 사용이 tok/s 를 흐린다).

확증 판정의 순서 (EVAL_CRITERIA.md 2.5, 7장)
  아래 CONFIGS 의 계열·순서는 EVAL_CRITERIA.md 7장을 옮긴 것이다. 7장의 순서 문자열이 그 파일에 그대로 있는지 확인한다.
  계열 안에서 순서대로 '합격'이 이어지는 동안만 확증 판정이고, 처음 합격이 아닌 구성까지는 그 판정이 확증이며
  그 뒤 구성과 순서에 없는 구성은 '참고(확증 아님)'다. 순서 중간에 아직 재지 않은 구성이 있으면 그 뒤도 확증이 아니다.

--check  58_retention.py 를 임시 폴더로 다시 돌려 results/retention/*.json 과 같은지 확인한다(표는 바꾸지 않는다).

가지치기본(전문가 일부만 남긴 본체 1개 + 별도 테이블 파일, 서버 인자 --ple)도 같은 방식이다: 파일 크기는 model_files 의
합(본체 + 테이블), 남긴 전문가 수는 본체 GGUF 헤더의 expert_count 다. 검증 기록의 단서는 VERIFY_NOTE·EXTRA_NOTES 에 옮긴다.

새 구성(가지치기·조합)을 넣을 때는 CONFIGS 에 한 줄을 더한다. 7장 순서 밖에서 잰 구성은 판정 순서를 None 으로
적는다(그 계열의 '참고(확증 아님)'으로 들어가고 확증 판정 칸은 '확증 아님(판정 순서 밖)'). 검증을 통과했는데 CONFIGS 에
없는 실행은 '미분류(참고)'로 표에 넣고 경고를 낸다.

같은 구성을 여러 번 잰 경우(최종 답 재확인, EVAL_CRITERIA.md 2.4): 구성 행은 results/retention/<ID1>+<ID2>.json(문항별
평균)의 값이고, 그 아래에 실행별 행(행 종류 '구성 개별 실행(참고)', results/retention/<ID>.json)을 덧붙인다. 확증 판정과
계열 순서의 이어짐은 2.4에 따라 첫 실행의 판정으로 정한다.
"""
import argparse
import csv
import glob
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv" / "bin" / "python")
BENCH = ("mmlu_pro", "gsm8k", "humaneval", "kmmlu")          # 표의 열 순서 (지시서 순서)
BENCH_KO = {"mmlu_pro": "MMLU-Pro", "gsm8k": "GSM8K", "humaneval": "HumanEval", "kmmlu": "KMMLU"}
BASELINE_RUNS = ["baseline_BF16_run1", "baseline_BF16_run2"]
HEADER_CACHE = ROOT / "results" / "model_header_info.json"
OUT = ROOT / "results" / "summary.csv"

# (구성 이름, 계열, 계열 안 판정 순서, 실행 ID 목록). 순서는 EVAL_CRITERIA.md 7장.
CONFIGS = [
    ("Q8_0", "A 양자화", 1, ["quant_Q8_0"]),
    ("UD-Q6_K_XL", "A 양자화", 2, ["quant_UD-Q6_K_XL"]),
    ("UD-Q5_K_XL", "A 양자화", 3, ["quant_UD-Q5_K_XL"]),
    ("UD-Q4_K_XL", "A 양자화", 4, ["quant_UD-Q4_K_XL"]),
    ("UD-Q3_K_XL", "A 양자화", 5, ["quant_UD-Q3_K_XL"]),
    # 최종 답 후보라 두 번 쟀다(EVAL_CRITERIA.md 2.4). 첫 실행이 앞에 온다(확증 판정은 첫 실행의 것을 유지).
    ("UD-Q2_K_XL", "A 양자화", 6, ["quant_UD-Q2_K_XL", "quant_UD-Q2_K_XL_run2"]),
    # 7장 순서 밖의 공개 양자화본(7장: "이 밖의 양자화본을 나중에 재면 '참고(확증 아님)'로 적는다").
    # 판정 순서 None = 순서 밖. 표에는 이 목록 순서(파일 크기가 큰 것부터)대로 넣는다.
    ("UD-IQ2_M", "A 양자화", None, ["quant_UD-IQ2_M"]),
    ("UD-IQ2_S", "A 양자화", None, ["quant_UD-IQ2_S"]),
    ("UD-IQ2_XS", "A 양자화", None, ["quant_UD-IQ2_XS"]),
    ("UD-IQ2_XXS", "A 양자화", None, ["quant_UD-IQ2_XXS"]),
    ("UD-IQ1_M", "A 양자화", None, ["quant_UD-IQ1_M"]),
    ("UD-IQ1_S", "A 양자화", None, ["quant_UD-IQ1_S"]),
    # 계열 C(조합·채택 기법). 7장 순서 1: 공개 가지치기본(층당 전문가 128/256, UD-Q4_K_XL에서 잘라낸 것과 바이트 동일).
    ("REAP128 + UD-Q4_K_XL (공개 가지치기본)", "C 조합·채택 기법", 1, ["combo_REAP128_UD-Q4_K_XL"]),
    # 자체 제작 가지치기본(UD-Q2_K_XL 바탕, 224/256 유지, 5분야 통계 최댓값 기준). 7장 순서 밖.
    ("P5_Q2_K224_reap_max5c (자체 가지치기 224 + UD-Q2_K_XL)", "C 조합·채택 기법", None, ["combo_P5_Q2_K224_reap_max5c"]),
]
ORDER_TEXT = {"A 양자화": "Q8_0 → UD-Q6_K_XL → UD-Q5_K_XL → UD-Q4_K_XL → UD-Q3_K_XL → UD-Q2_K_XL",
              "C 조합·채택 기법": "REAP128 + UD-Q4_K_XL → REAP128 + UD-Q3_K_XL → REAP128 + UD-Q2_K_XL"}

# 검증 기록에 적힌 단서. 표의 '검증 기록' 칸 뒤에 붙이는 말과 '비고'에 더하는 말 (results/verify/<실행 ID>.md 에서 옮김).
VERIFY_NOTE = {
    "combo_REAP128_UD-Q4_K_XL": "통과, 데이터 분리 확인 불가(공개본의 보정 데이터 목록 없음, 사용자 결정 2026-12-21)",
    "combo_P5_Q2_K224_reap_max5c": "통과",
}
EXTRA_NOTES = {
    "combo_REAP128_UD-Q4_K_XL": [
        "공개 파일 anik-jha/Qwen4-35B-A3B-16GB-DFlash-GGUF 의 REAP50-UD-Q4_K_XL(층당 전문가 128/256)과 Unsloth IQ4_NL 테이블. "
        "텐서가 Unsloth UD-Q4_K_XL 첫 조각에서 공개 선택 목록대로 고른 바이트와 같음(검증 기록)",
        "데이터 분리: 확인 불가. 공개본의 보정 데이터 문항 목록이 없어 평가 문항과 문항 단위로 대조하지 못함(사용자 결정 2026-12-21)",
        "KMMLU 0점: 한국어 문항에 한국어 대신 주로 라틴 문자·한자로 답하고 '정답: X' 형식을 지키지 못함(추출 실패 299/300, "
        "남은 1문항은 오답, 출력 상한 도달 102, 검증 기록)",
    ],
    "combo_P5_Q2_K224_reap_max5c": [
        "자체 제작: UD-Q2_K_XL 첫 조각에서 층당 전문가 224/256 을 남기고 바이트를 잘라냄(재양자화 없음). 선택 목록 reap_max5c_K224 "
        "(영어·한국어·코드·코드 문답·수학 5분야 전문가 사용 통계의 최댓값 기준)",
        "계열 C 판정 순서 1(공개 가지치기본)이 불합격이라 순서가 끊겼고, 이 구성은 순서에도 없음",
        "단서: 1회 측정. 작은 시험 6개 중 200문항 점수가 가장 좋은 것을 골라 쟀고 전체 측정이 그 200문항을 포함해 점추정이 위로 "
        "치우쳤을 수 있음(선택 편향, 크기는 재지 않음, 검증 기록)",
    ],
}

COLUMNS = [
    "구성", "행 종류", "실행 ID", "장비 구성", "계열", "판정 순서", "확증 여부",
    "남긴 전문가 수", "전체 전문가 수(원본)", "토큰당 활성 전문가 수",
    "비트(이름)", "평균 비트(첫 조각)", "평균 비트(전체 조각)",
    "MMLU-Pro", "GSM8K", "HumanEval", "KMMLU", "평균",
    "유지율 MMLU-Pro", "유지율 GSM8K", "유지율 HumanEval", "유지율 KMMLU", "벤치마크별 유지율 95% 구간", "80% 미만 벤치마크",
    "평균 유지율", "95% 구간 하한", "95% 구간 상한", "98.33% 구간 하한", "98.33% 구간 상한",
    "지시서 기준(점추정>=0.90)", "확증 판정(98.33%)",
    "민감도: 마지막 일치", "민감도: 기준선 실패=정답", "민감도: 굵은 글씨 미제거",
    "빈 응답 수", "추출 실패 수", "실패 문항(벤치마크별)", "출력 상한 도달 수",
    "파일 크기(바이트)", "최대 시스템 사용 메모리(MiB)", "최소 가용 메모리(MiB)", "서버 프로세스 RSS 최대(MiB)",
    "기동 전 시스템 사용(MiB)", "tok/s(슬롯당)", "최고 GPU 온도(°C)", "lm-eval 소요(초)",
    "두 실행 대조", "모델 해시 공개값 일치", "검증 기록", "비고",
]


def f4(x):
    return "" if x is None else f"{x:.4f}"


def verify_status(run_id):
    """검증 기록의 마지막 판정. 없으면 None."""
    p = ROOT / "results" / "verify" / f"{run_id}.md"
    if not p.exists():
        return None, None
    verdicts = re.findall(r"판정[:：]?\s*\**\s*(통과|실패)", p.read_text(encoding="utf-8"))
    return (verdicts[-1] if verdicts else "판정 문구 없음"), str(p.relative_to(ROOT))


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def run_json(rid):
    return load_json(ROOT / "results" / "raw" / rid / "run.json")


def scores_json(rid):
    return load_json(ROOT / "results" / "raw" / rid / "scores.json")


def mem_from_log(rec):
    """메모리 로그 전체(서버 기동 포함)의 최댓값과 첫 줄. run.json 값과 대조용."""
    p = Path(rec["log_paths"]["mem"])
    rows = [l.strip().split(",") for l in p.read_text().splitlines() if l[:1].isdigit()]
    rows = [r for r in rows if len(r) >= 4 and r[1].isdigit()]
    return {"first_used": int(rows[0][1]),
            "used_max": max(int(r[1]) for r in rows),
            "avail_min": min(int(r[2]) for r in rows),
            "rss_max": max(int(r[3]) for r in rows if r[3].strip().isdigit())}


def name_bits(name):
    if name.upper().startswith("BF16"):
        return "16"
    m = re.search(r"Q(\d)", name)
    return m.group(1) if m else ""


def header_info(rec, read_gguf, cache):
    """GGUF 헤더의 전문가 수와 가중치당 평균 비트. 캐시 키는 첫 조각의 sha256."""
    files = rec["model_files"]
    key = files[0]["sha256"]
    if key in cache:
        return cache[key]
    if not read_gguf:
        return None
    sys.path.insert(0, str(ROOT / "tools" / "llama.cpp" / "gguf-py"))
    import gguf  # noqa: E402
    tb = tn = 0
    first = None
    meta = {}
    for i, f in enumerate(files):
        r = gguf.GGUFReader(str(ROOT / f["file"]))
        b = sum(int(t.n_bytes) * 8 for t in r.tensors)
        n = sum(int(t.n_elements) for t in r.tensors)
        if i == 0:
            first = b / n
            for fld in r.fields.values():
                if fld.name.endswith(".expert_count") or fld.name.endswith(".expert_used_count"):
                    meta[fld.name.split(".")[-1]] = int(fld.contents())
        tb += b
        tn += n
    info = {"files": [f["file"] for f in files], "bpw_first_shard": round(first, 4),
            "bpw_all_shards": round(tb / tn, 4), "n_weights_all_shards": tn,
            "expert_count": meta.get("expert_count"), "expert_used_count": meta.get("expert_used_count")}
    cache[key] = info
    return info


def retention_file(runs):
    return ROOT / "results" / "retention" / ("+".join(runs) + ".json")


def compare_runs(a, b):
    out = subprocess.run([PY, str(ROOT / "scripts" / "56_compare_runs.py"), a, b], capture_output=True, text=True)
    line = next(l for l in out.stdout.splitlines() if l.startswith("{"))
    return json.loads(line)


def compare_text(c):
    parts = []
    for t in BENCH:
        r = c["benchmarks"][t]
        parts.append(f"{BENCH_KO[t]} 차이 {r['diff']:+.4f} 한쪽만 정답 {r['only_a_correct']}/{r['only_b_correct']} "
                     f"정확 p={r['p_exact']:.3f}")
    return (f"{c['b']} − {c['a']}: 평균 차이 {c['mean_diff']:+.4f}; " + "; ".join(parts)
            + f"; McNemar+Holm(0.05): {c['verdict']}")


def failures(rids):
    empty = nomatch = 0
    per = {}
    for rid in rids:
        for b, v in scores_json(rid)["benchmarks"].items():
            empty += v["empty"]
            nomatch += v["no_match"]
            k = sum(1 for it in v["items"].values() if it["failure"])
            if k:
                per[BENCH_KO[b]] = per.get(BENCH_KO[b], 0) + k
    return empty, nomatch, ", ".join(f"{k} {v}" for k, v in sorted(per.items())) or "없음"


def sens_text(s, with_verdict=True):
    """확증 판정을 하지 않는 구성(판정 순서 밖 등)은 58_retention.py 의 verdict 를 옮기지 않는다."""
    t = f"{s['retention']:.4f} [{s['ci'][0]:.4f}, {s['ci'][1]:.4f}]"
    return f"{t} {s['verdict']}" if with_verdict else t


def resource_cols(rec, notes):
    m = rec["memory_mib"]
    lg = mem_from_log(rec)
    if (lg["used_max"], lg["avail_min"], lg["rss_max"]) != (m["system_used_max"], m["available_min"], m["server_rss_max"]):
        notes.append(f"메모리 로그 전체 최댓값({lg['used_max']}/{lg['avail_min']}/{lg['rss_max']} MiB)이 run.json 측정 구간 값과 다름")
    el = "".join(rec.get("elapsed") or [])
    sec = re.search(r"(\d+)초", el)
    return {
        "파일 크기(바이트)": sum(f["size_bytes"] for f in rec["model_files"]),
        "최대 시스템 사용 메모리(MiB)": m["system_used_max"],
        "최소 가용 메모리(MiB)": m["available_min"],
        "서버 프로세스 RSS 최대(MiB)": m["server_rss_max"],
        "기동 전 시스템 사용(MiB)": lg["first_used"],
        "tok/s(슬롯당)": rec["speed"]["tok_per_s_per_slot"],
        "최고 GPU 온도(°C)": rec["gpu_temp_max_c"],
        "lm-eval 소요(초)": int(sec.group(1)) if sec else "측정 안 함",
        "출력 상한 도달 수": rec["speed"]["hit_max_gen_toks"],
        "장비 구성": rec["server"]["topology"],
        "모델 해시 공개값 일치": "예" if all(f.get("matches_published") == "yes" for f in rec["model_files"]) else
                              " + ".join({"yes": "예"}.get(f.get("matches_published"), str(f.get("matches_published")))
                                         for f in rec["model_files"]),
    }


def header_cols(info):
    if info is None:
        return {k: "측정 안 함" for k in ("남긴 전문가 수", "전체 전문가 수(원본)", "토큰당 활성 전문가 수",
                                          "평균 비트(첫 조각)", "평균 비트(전체 조각)")}
    return {"남긴 전문가 수": info["expert_count"], "토큰당 활성 전문가 수": info["expert_used_count"],
            "평균 비트(첫 조각)": f"{info['bpw_first_shard']:.2f}", "평균 비트(전체 조각)": f"{info['bpw_all_shards']:.2f}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--read-gguf", action="store_true", help="캐시에 없는 모델 파일의 GGUF 헤더를 읽는다")
    ap.add_argument("--check", action="store_true", help="58_retention.py 를 다시 돌려 저장된 출력과 대조")
    a = ap.parse_args()

    crit = (ROOT / "EVAL_CRITERIA.md").read_text(encoding="utf-8")
    for fam, txt in ORDER_TEXT.items():
        if txt not in crit:
            sys.exit(f"EVAL_CRITERIA.md 7장에 계열 {fam} 의 순서 '{txt}' 가 없음. CONFIGS 를 7장과 맞출 것")

    # 1. 실행 분류
    all_runs = sorted(p.name for p in (ROOT / "results" / "raw").iterdir() if p.is_dir())
    status = {r: verify_status(r) for r in all_runs}
    passed = {r for r, (v, _) in status.items() if v == "통과"}
    excluded = [(r, v or "검증 기록 없음") for r, (v, _) in status.items() if r not in passed]

    cache = load_json(HEADER_CACHE) if HEADER_CACHE.exists() else {}
    rows = []
    known = set(BASELINE_RUNS)

    # 2. 기준선
    if not all(r in passed for r in BASELINE_RUNS):
        sys.exit("기준선 두 실행 가운데 검증 통과가 아닌 것이 있음: " + str({r: status[r][0] for r in BASELINE_RUNS}))
    base_recs = {r: run_json(r) for r in BASELINE_RUNS}
    base_info = header_info(base_recs[BASELINE_RUNS[0]], a.read_gguf, cache)
    original_experts = base_info["expert_count"] if base_info else None
    bcmp = compare_runs(*BASELINE_RUNS)
    if bcmp["verdict"] != "유의한 차이 없음":
        print("경고: 기준선 두 실행이 유의하게 다름. 어느 쪽을 쓸지 고르지 않고 보고할 것", file=sys.stderr)

    # 3. 구성 (계열 순서대로. 판정 순서가 없는 구성은 계열 끝에 CONFIGS 의 순서대로)
    fam_state = {}
    cfg_rows = []
    retention_baselines = []
    configs = [(n, f, o, r, i) for i, (n, f, o, r) in enumerate(CONFIGS)]
    for r in sorted(passed - known - {x for c in CONFIGS for x in c[3]}):
        configs.append((r, "미분류", None, [r], len(configs)))
        print(f"경고: {r} 는 검증 통과지만 CONFIGS 에 없음. '참고(확증 아님)'로 넣음", file=sys.stderr)

    def load_retention(runs):
        rf = retention_file(runs)
        if not rf.exists():
            sys.exit(f"{rf} 없음. 먼저: {PY} scripts/58_retention.py --config {' '.join(runs)} --out {rf.relative_to(ROOT)}")
        ret = load_json(rf)
        if ret["config_runs"] != runs or ret["baseline_runs"] != BASELINE_RUNS or ret.get("limit"):
            sys.exit(f"{rf}: 실행 ID·기준선·문항 수가 기대와 다름")
        p = ret["primary"]
        retention_baselines.append({b: p["per_benchmark"][b]["baseline"] for b in BENCH} | {"mean": p["baseline_mean"]})
        return ret

    def score_cols(row, ret, notes, with_verdict=True):
        p = ret["primary"]
        for b in BENCH:
            v = p["per_benchmark"][b]
            row[BENCH_KO[b]] = f4(v["config"])
            row["유지율 " + BENCH_KO[b]] = f4(v["retention"])
        row["벤치마크별 유지율 95% 구간"] = "; ".join(
            f"{BENCH_KO[b]} [{p['per_benchmark'][b]['ci95'][0]:.4f}, {p['per_benchmark'][b]['ci95'][1]:.4f}]" for b in BENCH)
        row["80% 미만 벤치마크"] = ", ".join(BENCH_KO[b] for b in BENCH if p["per_benchmark"][b]["below_80"]) or "없음"
        row["평균"] = f4(p["config_mean"])
        row["평균 유지율"] = f4(p["retention"])
        row["95% 구간 하한"], row["95% 구간 상한"] = f4(p["ci95"][0]), f4(p["ci95"][1])
        if abs(p["level"] - (1 - 0.05 / 3)) > 1e-9:
            notes.append(f"확증 수준이 {p['level']:.4f} (기대 0.9833)")
        row["98.33% 구간 하한"], row["98.33% 구간 상한"] = f4(p["ci"][0]), f4(p["ci"][1])
        row["지시서 기준(점추정>=0.90)"] = "충족" if p["point_criterion_met"] else "미충족"
        row["민감도: 마지막 일치"] = sens_text(ret["sensitivity_last_match"], with_verdict)
        row["민감도: 기준선 실패=정답"] = sens_text(ret["sensitivity_baseline_failures_correct"], with_verdict)
        row["민감도: 굵은 글씨 미제거"] = sens_text(ret["sensitivity_no_strip"], with_verdict)

    for name, fam, order, runs, _ in sorted(configs, key=lambda c: (c[1], c[2] if c[2] is not None else 999, c[4])):
        known.update(runs)
        notes = []
        ok_runs = [r for r in runs if r in passed]
        if order is None:
            confirm = "참고(확증 아님)"
            not_confirmed = "확증 아님(판정 순서 밖)"
            notes.append("EVAL_CRITERIA.md 7장의 판정 순서 밖이라 확증 판정을 하지 않음. 98.33% 구간은 참고값이고, "
                         "58_retention.py 출력의 verdict 는 판정 순서를 모르고 낸 값이라 옮기지 않음")
        elif fam_state.get(fam) == "끊김":
            confirm = "참고(확증 아님)"
            not_confirmed = "확증 아님(순서가 끊긴 뒤)"
            notes.append("계열의 판정 순서가 앞에서 끊겨 확증 판정을 하지 않음. 98.33% 구간은 참고값")
        else:
            confirm = "확증"
            not_confirmed = None
        if not ok_runs:
            if fam in ORDER_TEXT and order is not None:
                fam_state[fam] = "끊김"          # 순서 중간이 비면 그 뒤는 확증이 아님
            continue
        if len(ok_runs) != len(runs):
            notes.append("검증 통과가 아닌 실행 제외: " + ",".join(sorted(set(runs) - set(ok_runs))))
        ret = load_retention(ok_runs)
        p = ret["primary"]
        # 확증 판정: EVAL_CRITERIA.md 2.4 "확증 판정 자체는 순서(2.5) 안에서 처음 잰 실행으로 내린 것을 유지"
        first_ret = load_retention(ok_runs[:1]) if len(ok_runs) > 1 else ret
        first_verdict = first_ret["primary"]["verdict"]
        recs = [run_json(r) for r in ok_runs]
        info = header_info(recs[0], a.read_gguf, cache)
        row = {"구성": name, "행 종류": "구성" if len(ok_runs) == 1 else f"구성({len(ok_runs)}회 문항별 평균)",
               "실행 ID": "+".join(ok_runs), "계열": fam, "판정 순서": order if order is not None else "순서 밖",
               "확증 여부": confirm, "비트(이름)": name_bits(name),
               "전체 전문가 수(원본)": original_experts if original_experts is not None else "측정 안 함"}
        row |= header_cols(info)
        score_cols(row, ret, notes, not not_confirmed)
        if not_confirmed:
            row["확증 판정(98.33%)"] = not_confirmed
        elif len(ok_runs) == 1:
            row["확증 판정(98.33%)"] = p["verdict"]
        else:
            row["확증 판정(98.33%)"] = (p["verdict"] if p["verdict"] == first_verdict else
                                       f"{first_verdict}(첫 실행, 확증) / 두 실행 평균 {p['verdict']}")
            notes.append(f"점수·유지율·구간은 {len(ok_runs)}회의 문항별 평균. 확증 판정은 EVAL_CRITERIA.md 2.4에 따라 "
                         f"첫 실행 {ok_runs[0]}의 판정({first_verdict})을 유지하고, 두 실행 평균의 판정({p['verdict']})을 함께 적음")
        e, nm, per = failures(ok_runs)
        row["빈 응답 수"], row["추출 실패 수"], row["실패 문항(벤치마크별)"] = e, nm, per
        res = [resource_cols(rc, notes) for rc in recs]
        if len(res) == 1:
            row |= res[0]
        else:
            row["실패 문항(벤치마크별)"] = per + f" ({len(ok_runs)}회 합)"
            row |= {k: max(x[k] for x in res) for k in ("최대 시스템 사용 메모리(MiB)", "서버 프로세스 RSS 최대(MiB)",
                                                         "최고 GPU 온도(°C)")}
            row["출력 상한 도달 수"] = sum(x["출력 상한 도달 수"] for x in res)
            row["최소 가용 메모리(MiB)"] = min(x["최소 가용 메모리(MiB)"] for x in res)
            row["파일 크기(바이트)"] = res[0]["파일 크기(바이트)"]
            row["장비 구성"] = "/".join(sorted({x["장비 구성"] for x in res}))
            row["모델 해시 공개값 일치"] = "/".join(x["모델 해시 공개값 일치"] for x in res)
            for k in ("기동 전 시스템 사용(MiB)", "tok/s(슬롯당)", "lm-eval 소요(초)"):
                row[k] = " / ".join(str(x[k]) for x in res)
            row["두 실행 대조"] = compare_text(compare_runs(ok_runs[0], ok_runs[1])) if len(ok_runs) == 2 else ""
            notes.append("메모리·온도는 실행들의 최댓값, tok/s·소요·기동 전 사용은 실행별 값, "
                         "빈 응답·추출 실패·출력 상한 도달은 실행들의 합")
        if len(ok_runs) == 1:
            row["두 실행 대조"] = "1회 측정"
        row["검증 기록"] = "; ".join(status[r][1] + (f" ({VERIFY_NOTE[r]})" if r in VERIFY_NOTE else "") for r in ok_runs)
        for r in ok_runs:
            notes.extend(EXTRA_NOTES.get(r, []))
        row["비고"] = "; ".join(notes)
        cfg_rows.append(row)
        # 여러 번 잰 구성: 기준선처럼 개별 실행 행을 참고로 덧붙인다
        if len(ok_runs) > 1:
            for i, (rid, rc, rs) in enumerate(zip(ok_runs, recs, res)):
                rret = first_ret if i == 0 else load_retention([rid])
                inotes = []
                irow = {"구성": name, "행 종류": "구성 개별 실행(참고)", "실행 ID": rid, "계열": fam,
                        "판정 순서": order if order is not None else "순서 밖",
                        "확증 여부": confirm if i == 0 else "참고(확증 아님)", "비트(이름)": name_bits(name),
                        "전체 전문가 수(원본)": original_experts if original_experts is not None else "측정 안 함"}
                irow |= header_cols(info)
                score_cols(irow, rret, inotes, not not_confirmed)
                rv = rret["primary"]["verdict"]
                if not_confirmed:
                    irow["확증 판정(98.33%)"] = not_confirmed
                elif i == 0:
                    irow["확증 판정(98.33%)"] = rv
                    inotes.append("판정 순서 안에서 처음 잰 실행. 이 구성의 확증 판정은 이 실행의 것(EVAL_CRITERIA.md 2.4)")
                else:
                    irow["확증 판정(98.33%)"] = f"{rv}(재측정, 참고)"
                    inotes.append("최종 답 재확인용 재측정(EVAL_CRITERIA.md 2.4). 판정은 첫 실행의 것을 유지하고, "
                                  "재측정에서 하한이 0.90 아래로 내려가면 그 사실을 적는다")
                e1, nm1, per1 = failures([rid])
                irow["빈 응답 수"], irow["추출 실패 수"], irow["실패 문항(벤치마크별)"] = e1, nm1, per1
                irow |= rs
                irow["두 실행 대조"] = "구성 평균 행 참고"
                irow["검증 기록"] = status[rid][1]
                irow["비고"] = "; ".join(inotes)
                cfg_rows.append(irow)
        if fam in ORDER_TEXT and confirm == "확증" and first_verdict != "합격":
            fam_state[fam] = "끊김"

    # 4. 기준선 행 (두 실행 평균 + 개별 실행). 평균 점수는 58_retention.py 출력의 기준선 값
    if retention_baselines:
        rb = retention_baselines[0]
        if any(x != rb for x in retention_baselines):
            sys.exit("retention 파일마다 기준선 점수가 다름")
    else:
        rb = None
    brow = {"구성": "BF16 (기준선)", "행 종류": "기준선(두 실행 문항별 평균)", "실행 ID": "+".join(BASELINE_RUNS),
            "계열": "기준선", "판정 순서": "", "확증 여부": "해당 없음", "비트(이름)": "16",
            "전체 전문가 수(원본)": original_experts if original_experts is not None else "측정 안 함"}
    brow |= header_cols(base_info)
    for b in BENCH:
        brow[BENCH_KO[b]] = f4(rb[b]) if rb else "측정 안 함"
        brow["유지율 " + BENCH_KO[b]] = ""
    brow["평균"] = f4(rb["mean"]) if rb else ""
    for k in ("80% 미만 벤치마크", "평균 유지율", "95% 구간 하한", "95% 구간 상한", "98.33% 구간 하한", "98.33% 구간 상한",
              "지시서 기준(점추정>=0.90)", "확증 판정(98.33%)", "민감도: 마지막 일치", "민감도: 기준선 실패=정답",
              "민감도: 굵은 글씨 미제거"):
        brow[k] = "기준선"
    e, nm, per = failures(BASELINE_RUNS)
    brow["빈 응답 수"], brow["추출 실패 수"], brow["실패 문항(벤치마크별)"] = e, nm, per + " (두 실행 합)"
    bres = {r: resource_cols(base_recs[r], []) for r in BASELINE_RUNS}
    brow["파일 크기(바이트)"] = bres[BASELINE_RUNS[0]]["파일 크기(바이트)"]
    brow["최대 시스템 사용 메모리(MiB)"] = max(x["최대 시스템 사용 메모리(MiB)"] for x in bres.values())
    brow["최소 가용 메모리(MiB)"] = min(x["최소 가용 메모리(MiB)"] for x in bres.values())
    brow["서버 프로세스 RSS 최대(MiB)"] = max(x["서버 프로세스 RSS 최대(MiB)"] for x in bres.values())
    brow["기동 전 시스템 사용(MiB)"] = " / ".join(str(x["기동 전 시스템 사용(MiB)"]) for x in bres.values())
    brow["최고 GPU 온도(°C)"] = max(x["최고 GPU 온도(°C)"] for x in bres.values())
    brow["출력 상한 도달 수"] = sum(x["출력 상한 도달 수"] for x in bres.values())
    brow["tok/s(슬롯당)"] = " / ".join(str(x["tok/s(슬롯당)"]) for x in bres.values())
    brow["lm-eval 소요(초)"] = " / ".join(str(x["lm-eval 소요(초)"]) for x in bres.values())
    brow["장비 구성"] = "/".join(sorted({x["장비 구성"] for x in bres.values()}))
    brow["모델 해시 공개값 일치"] = "/".join(x["모델 해시 공개값 일치"] for x in bres.values())
    brow["두 실행 대조"] = compare_text(bcmp)
    brow["검증 기록"] = "; ".join(status[r][1] + " (재검증 v3)" for r in BASELINE_RUNS)
    brow["비고"] = ("점수는 58_retention.py 출력의 기준선 값(문항별 두 실행 평균, 채점 v3). 메모리·온도는 두 실행의 최댓값, "
                  "tok/s·소요·기동 전 사용은 run1 / run2. 실패 수와 출력 상한 도달 수는 두 실행의 합")
    rows.append(brow)
    for r in BASELINE_RUNS:
        rec, sc = base_recs[r], scores_json(r)["benchmarks"]
        row = {"구성": "BF16 (기준선)", "행 종류": "기준선 개별 실행(참고)", "실행 ID": r, "계열": "기준선",
               "판정 순서": "", "확증 여부": "해당 없음", "비트(이름)": "16",
               "전체 전문가 수(원본)": original_experts if original_experts is not None else "측정 안 함"}
        row |= header_cols(base_info)
        for b in BENCH:
            row[BENCH_KO[b]] = f4(sc[b]["score"])
            row["유지율 " + BENCH_KO[b]] = ""
        row["평균"] = f4(scores_json(r)["mean_score"])
        for k in ("80% 미만 벤치마크", "평균 유지율", "95% 구간 하한", "95% 구간 상한", "98.33% 구간 하한", "98.33% 구간 상한",
                  "지시서 기준(점추정>=0.90)", "확증 판정(98.33%)", "민감도: 마지막 일치", "민감도: 기준선 실패=정답",
                  "민감도: 굵은 글씨 미제거"):
            row[k] = ""
        e, nm, per = failures([r])
        row["빈 응답 수"], row["추출 실패 수"], row["실패 문항(벤치마크별)"] = e, nm, per
        notes = ["점수는 scores.json(채점 v3). run.json 의 benchmarks·mean_score 는 v1 채점 값이라 쓰지 않음"]
        row |= bres[r]
        row["두 실행 대조"] = "기준선 평균 행 참고"
        row["검증 기록"] = status[r][1] + " (재검증 v3)"
        row["비고"] = "; ".join(notes)
        rows.append(row)
    rows.extend(cfg_rows)

    # 5. 쓰기
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            missing = [c for c in COLUMNS if c not in r]
            for c in missing:
                r[c] = ""
            w.writerow({c: r[c] for c in COLUMNS})
    if a.read_gguf or not HEADER_CACHE.exists():
        HEADER_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"썼음: {OUT.relative_to(ROOT)} ({len(rows)}줄)")

    # 6. 화면 보고: 표에서 뺀 실행, 최종 답 후보
    print("\n표에 넣지 않은 실행:")
    for r, v in excluded:
        print(f"  {r}: {v}" + ("  (예비 시험, 표 대상 아님)" if r.startswith("pilot_") else ""))
    cands = [r for r in cfg_rows if "개별 실행" not in r["행 종류"]]   # 최종 답은 구성 행(여러 번 잰 구성은 평균 행)으로 고른다
    met = [r for r in cands if r["지시서 기준(점추정>=0.90)"] == "충족"]
    conf = [r for r in cands if r["확증 여부"] == "확증" and r["확증 판정(98.33%)"] == "합격"]
    key = lambda r: int(r["최대 시스템 사용 메모리(MiB)"])
    for label, lst in (("지시서 기준 충족", met), ("확증 판정 합격", conf)):
        if lst:
            best = min(lst, key=key)
            print(f"{label} 중 최대 메모리가 가장 작은 구성: {best['구성']} ({best['최대 시스템 사용 메모리(MiB)']} MiB, "
                  f"유지율 {best['평균 유지율']}, 실행 {best['실행 ID']}"
                  + (", 재측정 전" if "+" not in best["실행 ID"] else "") + ")")
        else:
            print(f"{label} 구성 없음")
    for r in cands:
        if r["80% 미만 벤치마크"] not in ("없음", ""):
            print(f"개별 벤치마크 80% 미만: {r['구성']}: {r['80% 미만 벤치마크']}")

    # 7. 재현 확인
    if a.check:
        with tempfile.TemporaryDirectory() as td:
            for row in cfg_rows:
                runs = row["실행 ID"].split("+")
                out = Path(td) / "r.json"
                subprocess.run([PY, str(ROOT / "scripts" / "58_retention.py"), "--config", *runs, "--out", str(out)],
                               check=True, capture_output=True)
                same = load_json(out) == load_json(retention_file(runs))
                print(f"재계산 대조 {row['실행 ID']}: {'같음' if same else '다름'}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""논문 통제 실험의 추가 측정 5회(PAPER_PROTOCOL.md 8장 2026-12-22 처리 3)의 검증 기록을 쓴다. 지휘가 돌린다.

  .venv/bin/python scripts/83b_paper_verify_replicates.py [--dry-run]

83_paper_verify_records.py 의 직접 대조(check)를 그대로 쓰고 다음을 더한다.
  - 같은 모델의 첫 실행과 모델 파일(경로·크기·해시), 서버 인자가 글자 그대로 같은지
  - 같은 구성의 실행 쌍마다 scripts/56_compare_runs.py 를 다시 돌린 결과. 사전 등록대로 기각 여부와 관계없이 적는다
  - KMMLU 의 다른 표기 수는 사후 분석(84_paper_posthoc.py)의 X2 식으로 센다 (등록된 규칙이 아니다)
q4-verify 의 보고(2026-12-22, 추가 측정 묶음)에서 온 내용은 아래 NOTES 에 손으로 옮겨 적었다.
하나라도 어긋나면 기록을 쓰지 않고 끝낸다. 이미 있는 기록은 덮어쓰지 않는다.
"""
import csv
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name, fn):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / fn)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m83 = load("m83", "83_paper_verify_records.py")
m84 = load("m84", "84_paper_posthoc.py")
m83.KM_WIDE = m84.KM_WIDE          # 다른 표기는 사후 분석의 정의로 센다
RAW, REF, TASKS, LABEL = m83.RAW, m83.REF, m83.TASKS, m83.LABEL

A5 = [f"paper_K192_A5_run{i}" for i in (1, 2, 3, 4)]
GROUP = {"paper_K192_A5_run3": A5, "paper_K192_A5_run4": A5,
         "paper_K192_Le_run2": ["paper_K192_Le", "paper_K192_Le_run2"],
         "paper_K192_Lk_run2": ["paper_K192_Lk", "paper_K192_Lk_run2"],
         "paper_K192_Dk35_run2": ["paper_K192_Dk35", "paper_K192_Dk35_run2"]}
ORDER = ["paper_K192_A5_run3", "paper_K192_Le_run2", "paper_K192_Lk_run2", "paper_K192_Dk35_run2", "paper_K192_A5_run4"]
SEP = "모델 파일이 첫 실행과 같으므로 선택 목록도 같다. 선택 목록의 디스크 해시가 provenance와 같음(지휘 직접). {}"

# ---- q4-verify 보고에서 옮긴 내용 -------------------------------------------------------------------------------
I1 = ("서버 로그에 `n_slots = 4, n_ctx_slot = 32768`이 한 번(서버 1회 구동). lm-eval 로그의 동시 4·시드 1234·생성 설정, 캐시된 요청 0/1064, 경고·오류 줄 0. "
      "A5_run1의 커밋과 이 실행의 커밋 사이에 측정·채점 파일은 바뀌지 않음(q4-verify)")
I2 = "본체와 테이블의 해시를 디스크에서 다시 계산해 같음. 테이블은 같은 inode의 하드 링크(da740466…). `kept_experts.json`의 40층이 선택 목록과 같음(q4-verify)"
I4 = ("q4-verify도 따로 재채점해 정오·추출값·실패 종류가 900문항 모두 같았고, 추출 실패 전부와 GSM8K 오답 전부(끝부분)를 원문으로 읽음. "
      "HumanEval 실패는 모두 실행 결과의 오답(AssertionError, IndexError)이고 코드 추출 문제 0건. GSM8K 끝자리 오독 0건(지휘, q4-verify)")
I5 = "서버 로그의 오류 줄 0, truncated 0, 90°C 이상 0회, 메모리 부족 흔적 없음(가용 메모리 최소 81.5GB 이상), 파이프라인 FAIL=0(q4-verify)"
I7 = "선택 목록에 적힌 통계 파일의 디스크 해시가 기록과 같고, 선택 목록의 마지막 커밋은 측정 전(q4-verify)"
UNV = ["데이터 분리: 선택 목록과 통계 파일이 바뀌지 않았다는 것까지만 확인했다. 보정 묶음과 평가 문항의 겹침은 다시 대조하지 않았다(첫 실행 기록과 같은 범위).",
       "커널 로그의 메모리 부족 기록은 보지 않았다. 서버 로그, 파이프라인 로그, 메모리 로그로 판단했다."]
UNV_A5 = UNV + ["A5 1회차와 2회차의 MMLU-Pro 차이의 원인은 확인하지 못했다. 파일·설정·채점에서는 차이가 없다."]
A5_SPREAD = ("A5 네 실행의 MMLU-Pro 정답 수는 195, 217, 204, 207이다. 기각된 쌍은 가장 낮은 1회차와 가장 높은 2회차의 쌍 하나다. "
             "2회차만 맞힌 34문항을 3회차는 18개, 4회차는 12개 맞혔다(q4-verify). 실행 간 흔들림의 양 끝이 한 쌍에 걸린 것으로 보인다(**추정**).")
COMMON = dict(verdict="통과", agent="통과", i1=I1, i2=I2, i4=I4, i5=I5, i7=I7)

NOTES = {
    "paper_K192_A5_run3": dict(COMMON, conf="기준 구성 A5(5분야)의 3회차", unverified=UNV_A5, notes=[
        A5_SPREAD,
        "추출 실패 6건(지휘가 원문 끝을 읽음): MMLU-Pro #224 `\\boxed{F}`(정답 E, 어느 쪽이든 오답), #237 \"The correct choice is **(I)**\"(정답 I인데 형식 때문에 실패). KMMLU #63 풀이 도중 끊김, #176과 #291은 40자보다 긴 주기로 같은 풀이를 되풀이하다 끊김, #279 문항 결함(수식 누락).",
        "MMLU-Pro #210은 끊긴 응답의 가정문 \"If the answer is C\"가 첫 일치라 정답으로 셌다(규칙대로. 최종 답은 없음. q4-verify).",
        "@KMMLU에서 한자가 한글보다 많은 응답 {han}개, 다른 표기로 답을 적은 응답 {alt}개, 끝 240자가 40자 이하 주기로 되풀이되는 응답 0개. 언어 전환과 반복 붕괴는 없다.",
    ]),
    "paper_K192_A5_run4": dict(COMMON, conf="기준 구성 A5(5분야)의 4회차", unverified=UNV_A5, notes=[
        A5_SPREAD,
        "추출 실패 8건(지휘가 원문 끝을 읽음): MMLU-Pro #237 \"The correct choice is **(I)**\"(정답 I인데 형식 때문에 실패. 3회차와 같은 표기), #96은 40자보다 긴 주기로 되풀이하다 끊김, #190과 #235는 풀이 도중 끊김. KMMLU #111은 \"세로로 세로로 …\"를 되풀이하는 출력 붕괴(오답), #97과 #291은 풀이 도중 끊김, #279 문항 결함.",
        "@KMMLU에서 한자가 한글보다 많은 응답 {han}개, 다른 표기로 답을 적은 응답 {alt}개. 반복 붕괴는 #111 한 건이다(A5 2회차에도 #12 한 건이 있었다).",
    ]),
    "paper_K192_Le_run2": dict(COMMON, conf="영어(e) 빼기의 2회차. 보정 분야 k, c, q, m", unverified=UNV, notes=[
        "추출 실패 5건(지휘가 원문 끝을 읽음): MMLU-Pro #237 `\\boxed{I}`(정답 I인데 형식 때문에 실패), #229 `\\boxed{C}`(정답 G), #236 `\\boxed{A}`(정답 D). KMMLU #63 풀이 도중 끊김, #279 문항 결함.",
        "규칙대로지만 모델의 최종 답과 다르게 읽힌 문항(q4-verify, 지휘가 #192를 원문으로 확인): MMLU-Pro #192는 첫 일치 D(정답)이고 최종 답은 \"the answer is (A)\"라 정답으로 셌다. #259는 끊긴 응답의 가정문 \"If the answer is D\"가 첫 일치라 정답으로 셌다. #68은 \"answer is Carbon?\"에서 C가 뽑혔다(정답 F, 어느 쪽이든 오답).",
        "@KMMLU에서 한자가 한글보다 많은 응답 {han}개, 다른 표기로 답을 적은 응답 {alt}개, 끝 240자가 40자 이하 주기로 되풀이되는 응답 0개. 언어 전환과 반복 붕괴는 없다.",
    ]),
    "paper_K192_Lk_run2": dict(COMMON, conf="한국어(k) 빼기의 2회차. 보정 분야 e, c, q, m", unverified=UNV,
        verdict="통과 (단서 있음)",
        verdict_note="KMMLU에서 다른 표기로 적힌 최종 답이 등록된 식에 걸리지 않는 것이 첫 실행과 같다. 사용자가 2026-12-22에 등록된 채점을 그대로 쓰고 사후 분석으로 따로 보고하기로 정한 문제다(`results/verify/paper_K192_Lk.md`의 \"추가\")",
        agent="통과하되 사용자에게 알릴 것 있음(중국어 전환이 다시 나옴)", i4_verdict="일치(규칙 기준)",
        i4=I4 + ". 다만 KMMLU에서 다른 표기로 적힌 최종 답이 추출되지 않음(아래)", notes=[
        "@**중국어 전환이 다시 나왔다.** KMMLU 응답 300개 가운데 {han}개는 한자가 한글보다 많다(지휘 직접, q4-verify도 273. 첫 실행 279). 두 실행에서 함께 전환된 문항은 262개다(q4-verify).",
        "@추출 실패 227건 가운데 {alt}건은 다른 표기로 최종 답 글자를 적었고 그중 {alt_right}건이 정답 글자와 같다(지휘 직접, q4-verify도 같은 값. 첫 실행 203건 중 120건). 표기별(q4-verify): `정答案` 164(정답 87), `정答` 20(15), `正答` 21(10), `正答案` 2(1), 그 밖 1(1).",
        "@다른 표기까지 읽으면 KMMLU는 {kwide}/300이다(**추정**. 등록된 규칙이 아닌 사후 분석 X2의 식). 등록된 규칙의 값은 49/300이다. 첫 실행은 41/300과 161/300이었다.",
        "나머지 추출 실패 19건: 끝 240자가 40자 이하 주기로 되풀이되는 응답 12건(첫 실행 22건), 긴 중국어 풀이 도중 끊긴 것 6건, 그리고 #209 `正解: B`. #209는 정답 글자와 같지만 X2의 표지 목록에 없는 표기라 사후 분석에서도 읽지 않는다(지휘가 원문으로 확인).",
        "MMLU-Pro, GSM8K, HumanEval에서는 언어 전환이 없다(q4-verify). GSM8K #81은 \"The answer is N.\"이라고 글자 N을 써서 추출 실패가 됐고 본문의 계산 19는 정답이다. MMLU-Pro #192는 첫 일치 D(정답), 최종 답 A라 정답으로 셌다(규칙대로).",
    ]),
    "paper_K192_Dk35_run2": dict(COMMON, conf="용량-반응 Dk35의 2회차. 5분야, 한국어 글의 버린 몫 34.93%", unverified=UNV,
        agent="통과하되 사용자에게 알릴 것 있음(반복 붕괴가 다시 나옴. 앞 기록의 반복 건수 72는 사후 분석의 정의로 센 값과 다름)", notes=[
        "**반복 붕괴가 다시 나왔다.** KMMLU 추출 실패 73건 가운데 63건은 끝 240자가 40자 이하 주기로 되풀이된다(사후 분석 X1의 정의. 지휘 직접, q4-verify도 63). 8건(#22, 25, 64, 121, 208, 223, 224, 252)은 40자보다 긴 주기의 되풀이이고 2건(#63, #176)은 풀이 도중 끊겼다(q4-verify, 지휘가 #63과 #176을 원문으로 확인).",
        "첫 실행을 같은 정의로 세면 추출 실패 73건 가운데 61건이다(지휘 직접, q4-verify). 첫 실행 기록에 적힌 \"72건\"은 주기 길이를 정하지 않고 원문을 읽어 센 값이다. 주기를 600자까지 넓히면 첫 실행 73건, 이 실행 71건이다(지휘 직접).",
        "반복 붕괴가 일어난 문항은 두 실행에서 많이 다르다. 40자 이하 주기의 반복이 두 실행 모두에서 나온 문항은 30개다(q4-verify).",
        "@KMMLU에서 한자가 한글보다 많은 응답 {han}개(첫 실행 31개, 두 실행 모두 해당하는 문항 10개. q4-verify). 다른 표기로 답을 적은 응답 {alt}개.",
        "MMLU-Pro 추출 실패 2건: #224 `\\boxed{F}`(정답 E), #121은 결론 없이 끊김(지휘가 원문 끝을 읽음). 출력 상한 도달 74건(첫 실행 75건).",
    ]),
}


def compare(a, b):
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "56_compare_runs.py"), a, b], capture_output=True, text=True)
    if p.returncode not in (0, 5):
        sys.exit(f"56_compare_runs.py {a} {b}: 종료 코드 {p.returncode}\n{p.stderr}")
    j = json.loads(next(line for line in p.stdout.splitlines() if line.startswith("{")))
    j["exit"] = p.returncode
    return j


def short(r):
    return r.replace("paper_K192_", "")


def record(run, v, cmps, counts):
    n = NOTES[run]
    r, s, ex = v["run"], v["scores"]["benchmarks"], v["extra"]
    body = r["model_files"][0]
    first = GROUP[run][0]
    mine = [c for c in cmps if run in (c["a"], c["b"])]
    rejected = [c for c in mine if c["exit"] == 5]
    out = [f"# 검증 기록: {run}", ""]
    out.append(f"- 실행: {r['started_at'][:10]} {r['started_at'][11:19]} ~ {r['finished_at'][11:19]} UTC, 1,064문항, 장비 1대, 채점 규칙 v3")
    out.append(f"- 구성: 논문 통제 실험의 추가 측정(`PAPER_PROTOCOL.md` 8장 2026-12-22 처리 3). {n['conf']}. 모델 `{Path(body['file']).parent.name}`(본체 {body['size_bytes']:,} B), 첫 실행 `{first}`과 같은 파일")
    out.append("- 검증: q4-verify 보고(2026-12-22, 추가 측정 묶음). 지휘가 `scripts/83b_paper_verify_replicates.py`로 설정·해시·문항·장부를 직접 대조하고 900문항을 따로 다시 채점했으며, 반복 측정 대조를 직접 다시 돌림")
    out.append(f"- **판정: {n['verdict']}**" + (f". {n['verdict_note']}" if n.get("verdict_note") else ""))
    out.append(f"  - q4-verify의 판정: {n['agent']}")
    out.append("- **확증 여부: 확증 판정 대상 아님** (`PAPER_PROTOCOL.md`: 논문 구성은 유지율 확증 판정을 받지 않는다)")
    out.append("- 쓰임: 등록된 분석에는 넣지 않는다. 사후 분석 X1~X4, X6에만 쓴다(`PAPER_PROTOCOL.md` 8장)")
    out += ["", "## 값", "", "| 항목 | 값 |", "|---|---|", f"| 평균 | {v['scores']['mean_score']:.4f} |"]
    for t in TASKS:
        k = sum(x["correct"] for x in s[t]["items"].values())
        prev = ", ".join(f"{short(o)} {counts[o][t]}" for o in GROUP[run] if o != run)
        out.append(f"| {LABEL[t]} | {s[t]['score']:.4f} ({k}/{s[t]['n']}). 같은 구성의 다른 실행: {prev} |")
    nm = ", ".join(f"{LABEL[t]} {s[t]['no_match']}" for t in TASKS if s[t]["no_match"])
    emp = sum(s[t]["empty"] for t in TASKS)
    out += ["", f"빈 응답 {emp}, 추출 실패 {v['fails'] - emp}{'(' + nm + ')' if nm else ''}. 출력 상한 도달 {r['speed']['hit_max_gen_toks']}건. "
                f"최고 온도 {r['gpu_temp_max_c']}°C, 최대 메모리 {r['memory_mib']['system_used_max']:,}MiB. {r['elapsed'][0]}."]
    g, k = ex["gsm8k"], ex["kmmlu"]
    out += ["", "## 항목별", "", "| # | 항목 | 판정 | 근거 |", "|---|---|---|---|"]
    out.append(f"| 1 | 설정 | 일치 | 서버 인자가 첫 실행 `{first}`과 글자 그대로 같고 A5_run1과는 `-m`, `--ple`만 다름. settings, n_slots 4, n_ctx_slot 32768, llama.cpp {r['llama_cpp_commit'][:8]}, 평가 파일 17개 해시와 채점 파일 해시가 A5_run1과 같음. limit null, 이어 돌린 기록 없음, `code_uncommitted_changes` 빔(커밋 {r['code_commit'][:7]})(지휘 직접). {n['i1']} |")
    out.append(f"| 2 | 모델 해시 | 일치 | 본체 {body['sha256'][:8]}…와 테이블의 경로·크기·해시가 첫 실행의 run.json과 같고 `model_hashes.tsv`, provenance와 같음. 선택 목록 `{Path(v['prov']['selection_file']).name}`의 디스크 해시 {v['prov']['selection_sha256'][:8]}…가 provenance와 같음(지휘 직접). {n['i2']} |")
    out.append("| 3 | 문항 | 일치 | 300/300/300/164. 문항·프롬프트·정답 해시가 A5_run1과 1,064문항 모두 같음(지휘 직접) |")
    out.append(f"| 4 | 채점 | {n.get('i4_verdict', '일치')} | 규칙의 정규식을 따로 구현해 MMLU-Pro·GSM8K·KMMLU 900문항을 다시 채점, 문항별 정오가 scores.json과 모두 같음. HumanEval 통과 수({ex['he_passed']})가 `humaneval_scored_v2.json`과 같고 제한 시간 3.0초(지휘 직접). {n['i4']} |")
    out.append(f"| 5 | 실행 점검 | 일치 | auto_check 통과, violations 없음(지휘 직접). {n['i5']} |")
    out.append("| 6 | 장부 | 일치 | `ledger.csv`의 문항 수·평균·실패 문항 수가 `scores.json`과 같음(지휘 직접) |")
    out.append(f"| 7 | 데이터 분리 | 일치 | {SEP.format(n['i7'])} |")
    rep = "기각된 쌍 없음" if not rejected else "기각된 쌍 있음: " + ", ".join(f"{short(c['a'])}·{short(c['b'])}" for c in rejected)
    out.append(f"| 8 | 반복 측정 대조 | {'기각 없음' if not rejected else '**기각 있음**'} | `scripts/56_compare_runs.py`를 이 실행이 든 쌍 {len(mine)}개에 돌림(지휘 직접, q4-verify도 같은 값). {rep}. 아래 표 |")
    out += ["", "## 반복 측정 대조", "",
            "벤치마크별 McNemar 정확 검정과 Holm(쌍 안에서 벤치마크 4개, 전체 0.05). 한쪽만 맞힌 문항 수는 앞 실행 / 뒤 실행 순이다. 사전 등록대로 기각 여부와 관계없이 적는다. 쌍 여러 개를 본 것에 대한 보정은 하지 않았다.", "",
            "| 쌍 | MMLU-Pro | GSM8K | KMMLU | HumanEval | 결과 |", "|---|---|---|---|---|---|"]
    for c in mine:
        cells = [f"{b['only_a_correct']}/{b['only_b_correct']} (p {b['p_exact']:.4f}){' **기각**' if b['reject'] else ''}" for b in (c["benchmarks"][t] for t in TASKS)]
        out.append(f"| {short(c['a'])} · {short(c['b'])} | " + " | ".join(cells) + f" | {c['verdict']} |")
    out += ["", "## 적어 둘 것", ""]
    fmt = dict(han=k["han"], alt=k["alt"], alt_right=k["alt_right"], kwide=k["wide"], gwide=g["wide"],
               nmis=len(g["misread_wrong"]) + len(g["misread_right"]) + len(g["one_digit"]))
    out += ["- " + (x.format(**fmt) if x.startswith("@") else x).lstrip("@") for x in n["notes"]]
    out += ["", "## 확인하지 못한 것", ""]
    out += ["- " + x for x in n["unverified"]]
    out.append("- 출력 상한에 닿은 요청이 어느 문항인지: 서버 로그가 요청과 문항을 잇지 않는다. 건수는 서버 로그에서 센 값이고 run.json과 같다.")
    out.append("- HumanEval 코드를 호스트에서 다시 실행하지는 않았다. 통과 수는 `humaneval_scored_v2.json`과 scores.json의 대조로 확인했다.")
    return "\n".join(out) + "\n"


def main():
    dry = "--dry-run" in sys.argv
    ref_run = json.load(open(RAW / REF / "run.json"))
    ref_hashes = {t: [(x["doc_id"], x["doc_hash"], x["prompt_hash"], x["target_hash"]) for x in m83.samples(REF, t)] for t in TASKS}
    tsv = {}
    for line in open(ROOT / "results" / "model_hashes.tsv", encoding="utf-8").read().splitlines()[1:]:
        f = line.split("\t")
        tsv[f[0]] = (f[1], f[2])
    ledger = {row["run_id"]: row for row in csv.DictReader(io.StringIO(open(ROOT / "results" / "ledger.csv", encoding="utf-8", newline="").read()))}
    counts = {}
    for run in sorted({r for g in GROUP.values() for r in g}):
        sc = json.load(open(RAW / run / "scores.json"))["benchmarks"]
        counts[run] = {t: sum(x["correct"] for x in sc[t]["items"].values()) for t in TASKS}
    cmps, seen = [], set()
    for g in GROUP.values():
        for i, a in enumerate(g):
            for b in g[i + 1:]:
                if (a, b) not in seen:
                    seen.add((a, b))
                    cmps.append(compare(a, b))
    for c in cmps:
        print(f"{short(c['a']):10s} · {short(c['b']):10s} {c['verdict']}")
    texts, failed = {}, False
    for run in ORDER:
        bad, v = m83.check(run, ref_run, ref_hashes, tsv, ledger)
        fr = json.load(open(RAW / GROUP[run][0] / "run.json"))
        key = lambda j: [(a["file"], a["size_bytes"], a["sha256"]) for a in j["model_files"]]
        if key(v["run"]) != key(fr):
            bad.append("모델 파일이 첫 실행과 다름")
        if v["run"]["server"]["args"] != fr["server"]["args"]:
            bad.append("서버 인자가 첫 실행과 다름")
        g, k = v["extra"]["gsm8k"], v["extra"]["kmmlu"]
        print(f"{run:22s} {'어긋남: ' + '; '.join(bad) if bad else '직접 대조 모두 일치'} | GSM8K 오독 {len(g['misread_wrong']) + len(g['misread_right'])}, 한 자리 {len(g['one_digit'])} | KMMLU 다른 표기 {k['alt']}(정답 {k['alt_right']}), 한자 우세 {k['han']}, 넓게 읽은 정답 {k['wide']}")
        failed |= bool(bad)
        if run in NOTES:
            texts[run] = record(run, v, cmps, counts)
    if failed:
        sys.exit("직접 대조에서 어긋난 실행이 있어 기록을 쓰지 않았다")
    if set(texts) != set(ORDER):
        sys.exit("NOTES 가 비어 있는 실행이 있어 기록을 쓰지 않았다")
    for run, text in texts.items():
        path = ROOT / "results" / "verify" / f"{run}.md"
        if path.exists():
            print("이미 있음, 건너뜀:", path.name)
        elif not dry:
            path.write_text(text, encoding="utf-8")
            print("씀:", path.name)
    if dry:
        print(texts["paper_K192_Lk_run2"])


if __name__ == "__main__":
    main()

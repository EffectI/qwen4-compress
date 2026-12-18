#!/usr/bin/env python3
"""저비트 + 가지치기 조합의 KL 발산 표 (2026-12-18). 값은 results/ppl_screen/{en,ko}/<이름>.json (78_kld_run.sh 출력) 그대로다.

사용: .venv/bin/python -I scripts/79b_kld_table_lowbit.py
출력: results/ppl_screen/table_lowbit.md, results/ppl_screen/table_lowbit.json
바탕별로 "바탕만"(가지치기 없음, 1차 선별의 잣대 측정)과 "바탕 + 가지치기"를 나란히 놓고,
같은 선택 목록을 UD-Q4_K_XL 에 적용한 "가지치기만" 값도 함께 적는다. 기준 로짓은 모두 가지치기 전 UD-Q4_K_XL.
79_kld_table.py (table.md, best_by_K.json) 는 건드리지 않는다.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "results/ppl_screen"
TABLE_BYTES = 11520258240
# 구성 이름, 바탕, 선택 목록, K, 바탕만 결과 이름, 가지치기만 결과 이름(UD-Q4_K_XL)
ROWS = [
    ("UD-Q4_K_XL_self", "UD-Q4_K_XL", "-", 256, None, None),
    ("reap_pool_K160", "UD-Q4_K_XL", "reap_pool_K160", 160, "UD-Q4_K_XL_self", None),
    ("reap_pool_K128", "UD-Q4_K_XL", "reap_pool_K128", 128, "UD-Q4_K_XL_self", None),
    ("UD-Q2_K_XL", "UD-Q2_K_XL", "-", 256, None, None),
    ("P_Q2_K224", "UD-Q2_K_XL", "wsum_pool_K224", 224, "UD-Q2_K_XL", "wsum_pool_K224"),
    ("P_Q2_K192", "UD-Q2_K_XL", "reap_pool_K192", 192, "UD-Q2_K_XL", "reap_pool_K192"),
    ("P_Q2_K160", "UD-Q2_K_XL", "reap_pool_K160", 160, "UD-Q2_K_XL", "reap_pool_K160"),
    ("P_Q2_K128", "UD-Q2_K_XL", "reap_pool_K128", 128, "UD-Q2_K_XL", "reap_pool_K128"),
    ("UD-IQ2_XXS", "UD-IQ2_XXS", "-", 256, None, None),
    ("P_IQ2XXS_K224", "UD-IQ2_XXS", "wsum_pool_K224", 224, "UD-IQ2_XXS", "wsum_pool_K224"),
    ("P_IQ2XXS_K192", "UD-IQ2_XXS", "reap_pool_K192", 192, "UD-IQ2_XXS", "reap_pool_K192"),
    ("UD-IQ1_S", "UD-IQ1_S", "-", 256, None, None),
    ("P_IQ1S_K224", "UD-IQ1_S", "wsum_pool_K224", 224, "UD-IQ1_S", "wsum_pool_K224"),
    ("P_IQ1S_K192", "UD-IQ1_S", "reap_pool_K192", 192, "UD-IQ1_S", "reap_pool_K192"),
]
YARD = ["UD-Q3_K_XL", "UD-Q2_K_XL", "UD-IQ2_XXS", "UD-IQ1_S"]
ALIAS = {"reap_pool_K160": "P_Q4_K160 (같은 파일)", "reap_pool_K128": "P_Q4_K128 (같은 파일)"}


def get(name, lang):
    p = D / lang / f"{name}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    s = d["stats"]
    return {"kld": s["Mean KLD"]["value"], "kld_unc": s["Mean KLD"]["uncertainty"], "p99": s["99.0% KLD"]["value"],
            "top": s["Same top p"]["value"], "ppl": s["Mean PPL(Q)/PPL(base)"]["value"], "bytes": d["model_bytes"],
            "rss": d["memory_mib"]["rss_max"], "sec": d["elapsed_seconds"], "temp": d["gpu_temp_max_c"]}


def main():
    out, L = [], []
    yard = {lang: {y: get(y, lang) for y in YARD} for lang in ("en", "ko")}
    for name, base, sel, K, base_only, prune_only in ROWS:
        r = {"name": name, "base": base, "selection": sel, "K": K, "base_only": base_only, "prune_only": prune_only}
        for lang in ("en", "ko"):
            r[lang] = get(name, lang)
            r[lang + "_base_only"] = get(base_only, lang)["kld"] if base_only and get(base_only, lang) else None
            r[lang + "_prune_only"] = get(prune_only, lang)["kld"] if prune_only and get(prune_only, lang) else None
            r[lang + "_below"] = [y for y, v in yard[lang].items() if r[lang] and v and r[lang]["kld"] < v["kld"]]
        b = (r["en"] or r["ko"] or {}).get("bytes")
        r["total_bytes"] = b + TABLE_BYTES if b else None
        out.append(r)
    (D / "table_lowbit.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")

    f = lambda v, n=4: "-" if v is None else f"{v:.{n}f}"  # noqa: E731
    L += ["# 저비트 양자화 + 가지치기: 가지치기 전 UD-Q4_K_XL 대비 KL 발산\n",
          "- 기준 로짓과 측정 조건은 table.md 와 같다 (영어 wiki.test.raw 580조각, 한국어 ko_web_heldout.txt 앞 580조각, -c 512 -b 2048).",
          "- 크기 = 본체 파일 + N-gram 테이블 11.52 GB. 바탕만 행의 본체는 원본 첫 조각(MTP 블록 포함), 가지치기 행은 MTP 블록을 뺀 단일 파일.",
          "- 바탕만 = 그 양자화본(가지치기 없음, 1차 선별에서 잰 값). 가지치기만 = 같은 선택 목록을 UD-Q4_K_XL 에 적용한 값(1차 선별).",
          "- 바탕만 + 가지치기만 = 두 값의 단순 합 (참고용 산술값, 측정값이 아님). 평균 KLD 단위 nats.",
          "- 잣대보다 작음 = 그 언어의 평균 KLD 가 해당 양자화본(가지치기 없음)보다 작다.",
          "- P_Q4_K160, P_Q4_K128 은 1차 선별의 reap_pool_K160, reap_pool_K128 파일을 하드 링크한 것이라 그 측정값을 그대로 쓴다.\n"]
    for lang, title in (("en", "영어"), ("ko", "한국어")):
        L += [f"## {title}\n",
              "| 구성 | 바탕 | 선택 목록 | K | 크기 GB | 평균 KLD | 바탕만 | 가지치기만 | 바탕만 + 가지치기만 | 99% KLD | 같은 1순위 % | PPL 비율 | 최대 RSS MiB | 잣대보다 작음 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in out:
            x = r[lang]
            if x is None:
                L.append(f"| {r['name']} | {r['base']} | {r['selection']} | {r['K']} | - | (측정 없음) | | | | | | | | |")
                continue
            bo, po = r[lang + "_base_only"], r[lang + "_prune_only"]
            if r["name"] in ALIAS:
                po = x["kld"]
                bo = r[lang + "_base_only"]
            s = (bo + po) if (bo is not None and po is not None and r["base"] != "UD-Q4_K_XL") else None
            nm = r["name"] + (f" = {ALIAS[r['name']]}" if r["name"] in ALIAS else "")
            L.append(f"| {nm} | {r['base']} | {r['selection']} | {r['K']} | {r['total_bytes'] / 1e9:.2f} | "
                     f"{x['kld']:.6f} ± {x['kld_unc']:.6f} | {f(bo, 6)} | {f(po, 6)} | {f(s, 6)} | {x['p99']:.4f} | {x['top']:.3f} | "
                     f"{x['ppl']:.4f} | {x['rss']} | {', '.join(r[lang + '_below']) or '-'} |")
        L.append("")
    (D / "table_lowbit.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

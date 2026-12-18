#!/usr/bin/env python3
"""results/ppl_screen/{en,ko}/*.json (78_kld_run.sh 의 출력)을 모아 선별 표를 만든다. 값은 도구가 찍은 그대로다.

사용: .venv/bin/python -I scripts/79_kld_table.py
출력: results/ppl_screen/table.{json,md}, results/ppl_screen/best_by_K.json
  best_by_K: K마다 (expert_used_count 를 바꾸지 않은) 가지치기본 가운데 영어·한국어 평균 KL 발산의 평균이 가장 작은 것
잣대 비교: 각 구성의 평균 KL 발산이 잣대(UD-Q3_K_XL, UD-Q2_K_XL, UD-IQ2_XXS, UD-IQ1_S)보다 작은지를 언어별로 적는다.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "results/ppl_screen"
REFS = ["UD-Q4_K_XL_self", "UD-Q3_K_XL", "UD-Q2_K_XL", "UD-IQ2_XXS", "UD-IQ1_S", "pub_REAP128_UD-Q4_K_XL"]
YARD = ["UD-Q3_K_XL", "UD-Q2_K_XL", "UD-IQ2_XXS", "UD-IQ1_S"]
TABLE_BYTES = 11520258240
KEYS = {"kld_mean": "Mean KLD", "kld_median": "Median KLD", "kld_p99": "99.0% KLD", "kld_p99.9": "99.9% KLD",
        "same_top": "Same top p", "ppl_ratio": "Mean PPL(Q)/PPL(base)", "rms_dp": "RMS Δp"}


def load():
    rows = {}
    for lang in ("en", "ko"):
        for p in sorted((D / lang).glob("*.json")):
            d = json.loads(p.read_text())
            if d["mode"] != "quant":
                continue
            r = rows.setdefault(d["name"], {"name": d["name"], "model": d["model"], "ple": d["ple"], "model_bytes": d["model_bytes"],
                                            "n_expert": d.get("n_expert"), "n_expert_used": d.get("n_expert_used")})
            r[lang] = {k: d["stats"][v]["value"] for k, v in KEYS.items()}
            r[lang]["kld_mean_unc"] = d["stats"]["Mean KLD"]["uncertainty"]
            r[lang]["same_top_unc"] = d["stats"]["Same top p"]["uncertainty"]
            r[lang]["rss_max_mib"] = d["memory_mib"]["rss_max"]
            r[lang]["seconds"] = d["elapsed_seconds"]
            r[lang]["gpu_temp_max_c"] = d["gpu_temp_max_c"]
    return rows


def kind(name):
    if name in REFS:
        return "ref"
    return "used" if re.search(r"_used\d+$", name) else "pruned"


def main():
    rows = load()
    for r in rows.values():
        m = re.search(r"_K(\d+)", r["name"])
        r["K"] = int(m.group(1)) if m else (128 if r["name"].startswith("pub_") else 256)
        r["kind"] = kind(r["name"])
        # 도구 로그에 n_expert_used 줄이 찍히지 않으므로 파일 이름 규칙(_used<N>, 29b_set_expert_used.py 가 KV 를 바꿔 만든 사본)에서 읽는다
        mu = re.search(r"_used(\d+)$", r["name"])
        r["n_expert_used"] = int(mu.group(1)) if mu else 8
        # 본체 + 테이블 (원본 조각 2개짜리는 둘째 조각 = 테이블)
        r["total_bytes"] = r["model_bytes"] + TABLE_BYTES
        if "en" in r and "ko" in r:
            r["kld_mean_avg"] = (r["en"]["kld_mean"] + r["ko"]["kld_mean"]) / 2
        for lang in ("en", "ko"):
            if lang in r:
                r[lang]["below"] = [y for y in YARD if y in rows and lang in rows[y] and r[lang]["kld_mean"] < rows[y][lang]["kld_mean"]]
    best = {}
    for K in (224, 192, 160, 128):
        c = [r for r in rows.values() if r["kind"] == "pruned" and r["K"] == K and "kld_mean_avg" in r]
        if c:
            best[str(K)] = min(c, key=lambda r: r["kld_mean_avg"])["name"]
    (D / "best_by_K.json").write_text(json.dumps(best, indent=1) + "\n")
    (D / "table.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")

    def order(r):
        return ({"ref": 0, "pruned": 1, "used": 2}[r["kind"]], REFS.index(r["name"]) if r["name"] in REFS else 0,
                -r["K"], r.get("kld_mean_avg", 9e9))
    L = ["# 가지치기 선별: 가지치기 전 UD-Q4_K_XL 대비 KL 발산\n",
         "- 기준 로짓: 가지치기 전 UD-Q4_K_XL. 영어 = wiki.test.raw 580조각, 한국어 = ko_web_heldout.txt 앞 580조각. 조각 길이 512 (뒤 절반만 채점), 배치 2048.",
         "- 값은 llama-perplexity 출력 원문. KLD 단위 nats, 같은 1순위 = 다음 토큰 1순위 일치율 %, PPL 비율 = PPL(구성)/PPL(UD-Q4_K_XL).",
         "- 크기 = 본체 파일 + N-gram 테이블 11.52 GB. 잣대보다 작음 = 평균 KLD 가 그 잣대보다 작다.\n"]
    for lang, title in (("en", "영어"), ("ko", "한국어")):
        L += [f"## {title}\n",
              "| 구성 | 종류 | K | 선택 수 | 크기 GB | 평균 KLD | 중앙값 | 99% | 99.9% | 같은 1순위 % | PPL 비율 | 잣대보다 작음 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in sorted(rows.values(), key=order):
            if lang not in r:
                continue
            x = r[lang]
            L.append(f"| {r['name']} | {r['kind']} | {r['K']} | {r['n_expert_used']} | {r['total_bytes'] / 1e9:.2f} | "
                     f"{x['kld_mean']:.6f} ± {x['kld_mean_unc']:.6f} | {x['kld_median']:.6f} | {x['kld_p99']:.4f} | {x['kld_p99.9']:.4f} | "
                     f"{x['same_top']:.3f} ± {x['same_top_unc']:.3f} | {x['ppl_ratio']:.4f} | {', '.join(x['below']) or '-'} |")
        L.append("")
    L.append(f"K별 가장 좋은 가지치기본(영어·한국어 평균 KLD 의 평균): {best}\n")
    (D / "table.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()

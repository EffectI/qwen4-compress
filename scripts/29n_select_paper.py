#!/usr/bin/env python3
"""논문 통제 실험(PAPER_PROTOCOL.md 3장)의 선택 목록과 표 (2026-12-21).

정의는 scripts/29h_select_experts_multi.py 의 reap_pool 과 같다. 같은 결과가 나오도록 29h 의 함수(load, norm, top)를
그대로 불러 쓴다 (29h 는 고치지 않는다). 평가 문항은 쓰지 않는다.
  reap_pool<분야 집합> : 층마다 분야별 reap_sum 점유율(층 안에서 합 1로 정규화)의 분야 평균 → 상위 K, 동점은 번호가 작은 쪽.
  한 분야만 쓰면 그 분야의 점유율 순위다. 평균은 분야 순서대로 더한 뒤 분야 수로 나눈다 (29h 와 같은 순서).

  .venv/bin/python -I scripts/29n_select_paper.py lists     A5 대조 + 빼기 6개·한 분야 5개 목록 (1,048,576토큰 통계)
  .venv/bin/python -I scripts/29n_select_paper.py rlists    재표집 R1~R3 의 5분야 목록 + 각 벌의 한 분야 목록(분석용)
  .venv/bin/python -I scripts/29n_select_paper.py tables    results/paper/dropped_share.{json,md}, jaccard.{json,md}

출력: results/expert_usage/selections/paper_<이름>_K192.json (기존 목록과 같은 형식),
      results/paper/a5_check.json, dropped_share.*, jaccard.*
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sel29h", ROOT / "scripts/29h_select_experts_multi.py")
H = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(H)

EU = ROOT / "results/expert_usage"
SEL = EU / "selections"
OUT = ROOT / "results/paper"
RS = EU / "resample"
K = 192
DOMS = ["e", "k", "c", "qc", "mc"]                       # 순서는 29h 의 5c 묶음과 같다
MAIN = {g: H.DOM[g][:2] for g in DOMS}                    # (통계 파일, 묶음 이름)
PUBNAME = {"e": "e", "k": "k", "c": "c", "qc": "q", "mc": "m"}   # 표에 쓰는 분야 기호 (q = codeqa_chat, m = math_orca_chat)
PAPER = {
    "Le": ["k", "c", "qc", "mc"], "Lk": ["e", "c", "qc", "mc"], "Lc": ["e", "k", "qc", "mc"],
    "Lq": ["e", "k", "c", "mc"], "Lcq": ["e", "k", "mc"], "Lm": ["e", "k", "c", "qc"],
    "Se": ["e"], "Sk": ["k"], "Sc": ["c"], "Sq": ["qc"], "Sm": ["mc"],
}
RNAMES = ["R1", "R2", "R3"]
DEFIN = ("reap_pool<분야 집합>: 층마다 분야별 reap_sum 점유율(층 안에서 합 1로 정규화)의 분야 평균(분야 순서대로 더한 뒤 분야 수로 나눔) "
         "→ 상위 K, 동점은 번호가 작은 쪽 (scripts/29h_select_experts_multi.py 의 reap_pool 과 같은 정의, 같은 함수). "
         "한 분야만 쓰면 그 분야의 점유율 순위. PAPER_PROTOCOL.md 2·3장")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT))


def rfile(i, g):
    """재표집 벌 i(1~3)의 분야 g 통계 파일과 묶음 이름 (scripts/29t_resample_stats.sh 가 만든다).
    일반 글 e, k, c 는 R<i>_txt, 채팅 꼴 qc, mc 는 R<i>_chat 파일의 같은 이름 묶음."""
    return RS / f"R{i}_{'chat' if g in ('qc', 'mc') else 'txt'}_UD-Q4_K_XL.json", g


def load_set(src):
    """src: {분야: (파일, 묶음 이름)} → 점유율, 파일 정보"""
    sh, files = {}, {}
    for g, (path, label) in src.items():
        S = H.load(path, label)
        sh[g] = {"w": [H.norm(L["weight_sum"]) for L in S["layers"]], "r": [H.norm(L["reap_sum"]) for L in S["layers"]]}
        grp = S["group"]
        files[g] = {"path": rel(path), "group": grp["label"], "sha256": sha(path), "n_tokens": grp["n_tokens"],
                    "n_sequences": grp["n_sequences"], "source_tokens": grp.get("source_tokens"),
                    "tool_checks": S["meta"].get("checks"), "model": S["meta"].get("model")}
        assert S["meta"]["n_layer"] == 40 and S["meta"]["n_expert"] == 256, path
    return sh, files


def select(sh, doms, k=K):
    return {il: sorted(H.top(sum(sh[g]["r"][il] for g in doms) / len(doms), k)) for il in range(40)}


def write_list(name, doms, keep, files, extra=None):
    doc = {"criterion": "reap_pool", "K": K, "n_layer": 40, "n_expert_before": 256, "domains": doms,
           "definition": DEFIN, "stats_files": {g: files[g] for g in doms},
           "keep": {str(il): keep[il] for il in range(40)}}
    if extra:
        doc.update(extra)
    p = SEL / f"paper_{name}_K{K}.json"
    if p.exists():
        old = json.loads(p.read_text())
        if old["keep"] != doc["keep"]:
            sys.exit(f"이미 있는 목록과 내용이 다름, 멈춤: {p}")
        print(f"있음(같은 내용): {rel(p)}")
        return p
    p.write_text(json.dumps(doc, ensure_ascii=False) + "\n")
    print(f"썼다: {rel(p)} sha256 {sha(p)}")
    return p


def read_keep(p):
    return {int(k): set(v) for k, v in json.loads(Path(p).read_text())["keep"].items()}


def cmd_lists():
    sh, files = load_set(MAIN)
    # A5 대조: 기존 목록 reap_pool5c_K192 를 위 정의로 다시 계산해 비교
    a5p = SEL / "reap_pool5c_K192.json"
    a5 = json.loads(a5p.read_text())
    mine = select(sh, DOMS)
    diff = {il: sorted(set(a5["keep"][str(il)]) ^ set(mine[il])) for il in range(40)}
    nd = sum(len(v) for v in diff.values())
    stat_same = {g: a5["stats_files"][g]["sha256"] == files[g]["sha256"] for g in DOMS}
    chk = {"list": rel(a5p), "list_sha256": sha(a5p), "list_domains": a5["domains"], "list_criterion": a5["criterion"],
           "list_K": a5["K"], "recomputed_domains": DOMS, "layers_identical": sum(1 for v in diff.values() if not v),
           "n_layers": 40, "symmetric_difference_total": nd, "differences": {str(k): v for k, v in diff.items() if v},
           "stats_sha256_same_as_list_record": stat_same,
           "kept_experts_of_model_same": None}
    kj = json.loads((ROOT / "models/pruned/P5_Q2_K192_reap_pool5c/kept_experts.json").read_text())["kept"]
    chk["kept_experts_of_model_same"] = all(sorted(kj[str(il)]) == mine[il] for il in range(40))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "a5_check.json").write_text(json.dumps(chk, ensure_ascii=False, indent=1) + "\n")
    print(f"A5 대조: 층 {chk['layers_identical']}/40 같음, 차이 합 {nd}, 통계 해시 같음 {stat_same}, "
          f"모델 kept_experts 같음 {chk['kept_experts_of_model_same']}")
    if nd or not all(stat_same.values()) or not chk["kept_experts_of_model_same"]:
        sys.exit("A5 대조 불일치, 멈춤")
    for name, doms in PAPER.items():
        write_list(name, doms, select(sh, doms), files)


def cmd_rlists():
    for i in (1, 2, 3):
        src = {g: rfile(i, g) for g in DOMS}
        miss = [str(p) for p, _ in src.values() if not p.exists()]
        if miss:
            sys.exit(f"통계 없음: {miss}")
        sh, files = load_set(src)
        samp = {"resample_set": f"R{i}", "sample_manifest": f"calib/resample/R{i}.json",
                "sample_manifest_sha256": sha(ROOT / f"calib/resample/R{i}.json")}
        write_list(f"R{i}", DOMS, select(sh, DOMS), files, samp)
        for g in DOMS:
            write_list(f"R{i}_{PUBNAME[g]}", [g], select(sh, [g]), files, {**samp, "use": "분석용(S3). 모델은 만들지 않음"})


def dropped(sh, keep):
    out = {}
    for g in DOMS:
        row = {}
        for kind in ("w", "r"):
            v = []
            for il in range(40):
                m = np.ones(256, dtype=bool)
                m[list(keep[il])] = False
                v.append(float(sh[g][kind][il][m].sum()))
            row[f"{kind}_mean"] = 100 * float(np.mean(v))
            row[f"{kind}_max"] = 100 * float(np.max(v))
            row[f"{kind}_per_layer"] = [100 * x for x in v]
        out[PUBNAME[g]] = row
    return out


def jstats(a, b):
    v = [len(a[il] & b[il]) / len(a[il] | b[il]) for il in range(40)]
    return {"mean": float(np.mean(v)), "min": float(np.min(v)), "max": float(np.max(v))}


def cmd_tables():
    sh, files = load_set(MAIN)
    names = ["A5"] + list(PAPER) + RNAMES
    path = {"A5": SEL / "reap_pool5c_K192.json", **{n: SEL / f"paper_{n}_K{K}.json" for n in list(PAPER) + RNAMES}}
    miss = [n for n in names if not path[n].exists()]
    if miss:
        sys.exit(f"목록 없음: {miss}")
    keep = {n: read_keep(path[n]) for n in names}
    meta = {"lists_files": {n: {"path": rel(path[n]), "sha256": sha(path[n])} for n in names},
            "stats_files": {PUBNAME[g]: files[g] for g in DOMS},
            "unit": "percent (0-100); mean/max over 40 layers of the per-layer share of the dropped experts",
            "w": "weight_sum share", "r": "reap_sum share",
            "domains": {"e": "wikitext2_train", "k": "ko_web", "c": "code_py", "q": "codeqa_chat", "m": "math_orca_chat"},
            "note": "1,048,576-token statistics (UD-Q4_K_XL) for every list including R1-R3; in-sample for lists built from them"}
    D = {n: dropped(sh, keep[n]) for n in names}
    lists = {n: {d: {k: D[n][d][k] for k in ("w_mean", "w_max", "r_mean", "r_max")} for d in D[n]} for n in names}
    per_layer = {n: {d: {"w": D[n][d]["w_per_layer"], "r": D[n][d]["r_per_layer"]} for d in D[n]} for n in names}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dropped_share.json").write_text(json.dumps({"lists": lists, "meta": meta, "per_layer": per_layer},
                                                       ensure_ascii=False, indent=1) + "\n")
    pd = list(PUBNAME.values())
    T = ["# 선택 목록별로 버려지는 전문가의 분야별 점유율 (K192)\n",
         "- 1,048,576토큰 통계(UD-Q4_K_XL, R 목록도 같은 통계)에서 잰 값. 단위 %. 칸 = 층 평균 / 층 최대.",
         "- w = 가중치 합 점유율, r = reap_sum 점유율. q = 코드 문답(채팅 꼴), m = 수학(채팅 꼴).\n",
         "| 목록 | " + " | ".join(f"r {d}" for d in pd) + " | " + " | ".join(f"w {d}" for d in pd) + " |",
         "|---" * (1 + 2 * len(pd)) + "|"]
    for n in names:
        L = lists[n]
        T.append(f"| {n} | " + " | ".join(f"{L[d]['r_mean']:.2f} / {L[d]['r_max']:.2f}" for d in pd) + " | "
                 + " | ".join(f"{L[d]['w_mean']:.2f} / {L[d]['w_max']:.2f}" for d in pd) + " |")
    T.append("\n목록 파일과 sha256: dropped_share.json 의 meta.lists_files")
    (OUT / "dropped_share.md").write_text("\n".join(T) + "\n")

    # ---------- Jaccard ----------
    rk = {}
    for i in (1, 2, 3):
        rk[f"R{i}"] = keep[f"R{i}"]
        for g in DOMS:
            p = SEL / f"paper_R{i}_{PUBNAME[g]}_K{K}.json"
            rk[f"R{i}_{PUBNAME[g]}"] = read_keep(p)
    J = {"definition": "층마다 |A∩B|/|A∪B| (남긴 전문가 192개 집합), 40층의 평균·최소·최대", "K": K}
    J["a_resample_5domain"] = {f"{a}-{b}": jstats(rk[a], rk[b]) for a, b in (("R1", "R2"), ("R1", "R3"), ("R2", "R3"))}
    J["b_within_set_domain_pairs"] = {}
    for i in (1, 2, 3):
        for x, a in enumerate(pd):
            for b in pd[x + 1:]:
                J["b_within_set_domain_pairs"][f"R{i}:{a}-{b}"] = jstats(rk[f"R{i}_{a}"], rk[f"R{i}_{b}"])
    J["c_same_domain_across_sets"] = {}
    for d in pd:
        for a, b in ((1, 2), (1, 3), (2, 3)):
            J["c_same_domain_across_sets"][f"{d}:R{a}-R{b}"] = jstats(rk[f"R{a}_{d}"], rk[f"R{b}_{d}"])
    J["d_lists15"] = {a: {b: jstats(keep[a], keep[b]) for b in names} for a in names}

    def summ(dct):
        m = [v["mean"] for v in dct.values()]
        return {"n_pairs": len(m), "mean_of_layer_means": float(np.mean(m)), "min_of_layer_means": float(np.min(m)),
                "max_of_layer_means": float(np.max(m)), "min_layer": float(min(v["min"] for v in dct.values()))}
    J["summary"] = {"a_resample_5domain": summ(J["a_resample_5domain"]),
                    "b_within_set_domain_pairs": summ(J["b_within_set_domain_pairs"]),
                    "c_same_domain_across_sets": summ(J["c_same_domain_across_sets"])}
    J["lists_files"] = {**meta["lists_files"],
                        **{f"R{i}_{d}": {"path": rel(SEL / f"paper_R{i}_{d}_K{K}.json"), "sha256": sha(SEL / f"paper_R{i}_{d}_K{K}.json")}
                           for i in (1, 2, 3) for d in pd}}
    (OUT / "jaccard.json").write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n")
    f3 = lambda s: f"{s['mean']:.4f} | {s['min']:.4f} | {s['max']:.4f}"  # noqa: E731
    M = ["# 선택 목록 사이 Jaccard (K192, 층별 값의 평균 / 최소 / 최대)\n", "## 요약 (쌍마다의 층 평균을 다시 요약)\n",
         "| 묶음 | 쌍 수 | 층 평균의 평균 | 층 평균의 최소 | 층 평균의 최대 | 층 값 최소 |", "|---|---|---|---|---|---|"]
    for k, v in J["summary"].items():
        M.append(f"| {k} | {v['n_pairs']} | {v['mean_of_layer_means']:.4f} | {v['min_of_layer_means']:.4f} | "
                 f"{v['max_of_layer_means']:.4f} | {v['min_layer']:.4f} |")
    for key, title in (("a_resample_5domain", "(가) R1~R3 5분야 목록 사이"),
                       ("b_within_set_domain_pairs", "(나) 같은 벌 안의 한 분야 목록 사이 (분야 쌍)"),
                       ("c_same_domain_across_sets", "(다) 같은 분야, 벌 사이")):
        M += [f"\n## {title}\n", "| 쌍 | 평균 | 최소 | 최대 |", "|---|---|---|---|"]
        M += [f"| {k} | {f3(v)} |" for k, v in J[key].items()]
    M += ["\n## (라) 목록 15개 서로 사이 (층 평균)\n", "| | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    M += [f"| {a} | " + " | ".join(f"{J['d_lists15'][a][b]['mean']:.3f}" for b in names) + " |" for a in names]
    M += ["\n(라)의 최소·최대는 jaccard.json 의 d_lists15"]
    (OUT / "jaccard.md").write_text("\n".join(M) + "\n")
    print("\n".join(T))
    print("\n".join(M[:8]))


if __name__ == "__main__":
    {"lists": cmd_lists, "rlists": cmd_rlists, "tables": cmd_tables}[sys.argv[1]]()

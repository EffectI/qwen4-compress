#!/usr/bin/env python3
"""언어 가설 3단계: T2 가 엉뚱한 것을 기각하지 않는지 가짜 자료로 본다 (LANG_PROTOCOL.md 9.6) (2026-12-24, 결과를 열기 전). GPU 안 씀.

몰림(S)이 토큰 종류 수나 토큰 수만 따라가고 웹 비율과는 상관없는 자료를 2,000번씩 만들어, 고친 T2 와 처음 등록한 T2 가 음수로 기각되는 비율을 센다.
S 가 웹 비율을 정말로 따라가는 자료에서 기각되는 비율(찾는 힘)도 센다. 측정 결과는 쓰지 않는다. 검정 함수는 87c 의 것을 쓴다.

  .venv/bin/python -I scripts/87e_lang_step3_error_rates.py | tee logs/lang_step3_error_rates.log
"""
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("a", ROOT / "scripts/87c_lang_step3_analyze.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
NSIM, NPERM = 2000, 999

man = json.loads(a.MAN.read_text())
L, info = man["order"], man["languages"]
types = json.loads(a.TYPES.read_text())["languages"]
x = np.array([info[c]["cc_share_pct"] for c in L])
tok = np.array([info[c]["tokens_vs_english"] for c in L])
nt = np.array([types[c]["exp_entropy"] for c in L])
nl = np.array([0.0 if info[c]["group"] == "Latn" else 1.0 for c in L])
g = np.random.default_rng(1)


def z(v):
    return (v - v.mean()) / v.std()


def rate(base, sd, covs):
    """순위 편상관의 Freedman-Lane 순열 검정(양측 0.05)이 음수로 기각되는 비율."""
    Z = np.column_stack([np.ones(30)] + [a.ranks(c) for c in covs])
    H = Z @ np.linalg.pinv(Z)
    ex, k = a.ranks(x) - H @ a.ranks(x), 0
    for _ in range(NSIM):
        ry = a.ranks(base + sd * g.normal(size=30))
        ey = ry - H @ ry
        r = a.corr(ey, ex)
        e = g.permuted(np.tile(ey, (NPERM, 1)), axis=1)
        k += r < 0 and (1 + (np.abs(a.corr(e - e @ H.T, ex)) >= abs(r) - 1e-12).sum()) / (NPERM + 1) < 0.05
    return 100 * k / NSIM


Z = np.column_stack([np.ones(30)] + [a.ranks(c) for c in (tok, nt, nl)])
res = a.residual(a.ranks(x), Z)
print(f"웹 비율의 순위를 세 공변량이 설명하는 몫: {1 - res.var() / a.ranks(x).var():.2f}")
print(f"T2 가 음수로 기각된 비율 (%, 가짜 자료 {NSIM}번씩. 관계가 없을 때 우연이면 2.5)")
wx, wt = -z(np.log10(x)), -z(np.log(nt))
for name, base in (("토큰 종류 수만", wt), ("토큰 수만", z(np.log(tok))), ("웹 비율만", wx), ("웹 비율과 토큰 종류 수를 반씩", z(wx + wt))):
    for sd in (0.3, 0.6, 1.0):
        print(f"  S가 따라가는 것: {name}, 잡음 {sd}: 고친 T2 {rate(base, sd, [tok, nt, nl]):.1f}, 처음 T2 {rate(base, sd, [tok, nl]):.1f}", flush=True)

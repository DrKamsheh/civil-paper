#!/usr/bin/env python3
"""Reproduce the derived statistics quoted in the paper beyond plot_curves.py.

Prints, from ptaid/data.json alone:
  1. Leave-one-out interpolation errors per axis (Section 5.1 paragraph).
  2. Whole-grid main-effect ranges (Fig. 8 tornado values).
  3. The governing-span screening equation, its coefficients, significance and
     residual statistics (Section 5.3).
  4. The design-chart accuracy: reference-case contours (Fig. 9) plus the
     regression-derived load/fcu corrections, evaluated against all 675 cases.

Run from the repo root:  python3 software/analysis_extras.py
"""
import json
import os
import statistics as st

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "ptaid", "data.json")))
SPANS = [6, 7, 8, 9, 10]
LOADS = [2, 3, 4]
FCUS = [30, 35, 40]


def rate(x, dl, ll, y, f):
    return DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(f)]


def cells():
    for x in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for y in SPANS:
                    for f in FCUS:
                        yield x, y, dl, ll, f, rate(x, dl, ll, y, f)


# ---------------------------------------------------------------- 1. LOO ----
def loo():
    print("=== 1. Leave-one-out midpoint re-prediction errors (%) ===")
    axes = {
        "X span": lambda x, y, dl, ll, f: (rate(x - 1, dl, ll, y, f) + rate(x + 1, dl, ll, y, f)) / 2 if x in (7, 8, 9) else None,
        "Y span": lambda x, y, dl, ll, f: (rate(x, dl, ll, y - 1, f) + rate(x, dl, ll, y + 1, f)) / 2 if y in (7, 8, 9) else None,
        "dead": lambda x, y, dl, ll, f: (rate(x, 2, ll, y, f) + rate(x, 4, ll, y, f)) / 2 if dl == 3 else None,
        "live": lambda x, y, dl, ll, f: (rate(x, dl, 2, y, f) + rate(x, dl, 4, y, f)) / 2 if ll == 3 else None,
        "fcu": lambda x, y, dl, ll, f: (rate(x, dl, ll, y, 30) + rate(x, dl, ll, y, 40)) / 2 if f == 35 else None,
    }
    pooled, span_pool = [], []
    for name, pred in axes.items():
        errs = []
        for x, y, dl, ll, f, v in cells():
            p = pred(x, y, dl, ll, f)
            if p is not None:
                errs.append(abs(p - v) / v * 100)
        e = np.array(errs)
        pooled += errs
        if "span" in name:
            span_pool += errs
        print(f"  {name:7} n={len(e):4}  median={np.median(e):5.2f}  "
              f"p95={np.percentile(e, 95):5.2f}  max={e.max():5.2f}")
    sp = np.array(span_pool)
    po = np.array(pooled)
    print(f"  spans pooled: median={np.median(sp):.2f}  p95={np.percentile(sp, 95):.2f}  max={sp.max():.2f}")
    print(f"  all pooled:   median={np.median(po):.2f}  p95={np.percentile(po, 95):.2f}  max={po.max():.2f}")


# ------------------------------------------------- 2. main effects (Fig 8) --
def main_effects():
    print("\n=== 2. Whole-grid main-effect ranges, kg/m2 (Fig. 8) ===")
    cs = list(cells())

    def rng(key, levels):
        means = [st.mean([c[5] for c in cs if key(c) == lv]) for lv in levels]
        return max(means) - min(means)

    for name, key, levels in [
        ("Total load (D+L) 4-8", lambda c: c[2] + c[3], range(4, 9)),
        ("X span 6-10", lambda c: c[0], SPANS),
        ("Y span 6-10", lambda c: c[1], SPANS),
        ("Live alone 2-4", lambda c: c[3], LOADS),
        ("Dead alone 2-4", lambda c: c[2], LOADS),
        ("fcu 30-40", lambda c: c[4], FCUS),
    ]:
        print(f"  {name:22} {rng(key, levels):.2f}")


# ------------------------------------------- 3. screening equation (S 5.3) --
def equation():
    print("\n=== 3. Governing-span screening equation (Section 5.3) ===")
    A = np.array([(x, y, dl + ll, f, q) for x, y, dl, ll, f, q in cells()], dtype=float)
    X, Y, W, F, Q = A[:, 0], A[:, 1], A[:, 2], A[:, 3], A[:, 4]
    Lx, Ln = np.maximum(X, Y), np.minimum(X, Y)
    M = np.column_stack([Lx, Lx**2, Ln, Ln**2, Lx * Ln, W, W * Lx, F, np.ones_like(Q)])
    names = ["Lmax", "Lmax^2", "Lmin", "Lmin^2", "Lmax*Lmin", "w", "w*Lmax", "fcu", "const"]
    coef, *_ = np.linalg.lstsq(M, Q, rcond=None)
    pred = M @ coef
    resid = Q - pred
    n, k = M.shape
    se = np.sqrt(np.diag((resid**2).sum() / (n - k) * np.linalg.inv(M.T @ M)))
    p = 2 * (1 - stats.t.cdf(np.abs(coef / se), n - k))
    r2 = 1 - (resid**2).sum() / ((Q - Q.mean())**2).sum()
    pct = np.abs(resid) / Q * 100
    print(f"  n={n}  R2={r2:.3f}  median|err|={np.median(pct):.1f}%  "
          f"p95={np.percentile(pct, 95):.1f}%  max={pct.max():.1f}%")
    for nm, c, pv in zip(names, coef, p):
        print(f"    {nm:10} {c:+.4f}   p={pv:.1e}")
    return coef


# ------------------------------------------------ 4. design chart (Fig 9) --
def design_chart():
    print("\n=== 4. Design chart + corrections vs all 675 cases (Fig. 9) ===")
    errs = []
    for x, y, dl, ll, f, q in cells():
        qref = rate(x, 3, 3, y, 35)
        w, lmax = dl + ll, max(x, y)
        pred = qref + (0.496 + 0.0195 * lmax) * (w - 6) - 0.03875 * (f - 35)
        errs.append(abs(pred - q) / q * 100)
    e = np.array(errs)
    print(f"  median={np.median(e):.2f}%  p90={np.percentile(e, 90):.2f}%  "
          f"p95={np.percentile(e, 95):.2f}%  max={e.max():.2f}%")


if __name__ == "__main__":
    loo()
    main_effects()
    equation()
    design_chart()

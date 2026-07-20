#!/usr/bin/env python3
"""Reproduce the derived statistics quoted in the paper beyond plot_curves.py.

Prints, from ptaid/data.json alone:
  1. Leave-one-out interpolation errors per axis (Section 5.1 paragraph).
  2. Whole-grid main-effect ranges (Fig. 8 tornado values).
  3. The Lmax/Lmin screening equation, its coefficients and residual
     statistics (Section 5.3).
  4. The design-chart accuracy: reference-case contours (Fig. 9) plus the
     regression-derived load/fcu corrections, evaluated against all 675 cases.

Run from the repo root:  python3 software/analysis_extras.py
"""
import json
import os
import statistics as st

import numpy as np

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
    print("\n=== 3. Lmax/Lmin screening equation (Section 5.3) ===")
    A = np.array([(x, y, dl + ll, f, q) for x, y, dl, ll, f, q in cells()], dtype=float)
    X, Y, W, F, Q = A[:, 0], A[:, 1], A[:, 2], A[:, 3], A[:, 4]
    Lx, Ln = np.maximum(X, Y), np.minimum(X, Y)
    M = np.column_stack([Lx, Lx**2, Ln, Ln**2, Lx * Ln, W, W * Lx, F, np.ones_like(Q)])
    names = ["Lmax", "Lmax^2", "Lmin", "Lmin^2", "Lmax*Lmin", "w", "w*Lmax", "fcu", "const"]
    coef, *_ = np.linalg.lstsq(M, Q, rcond=None)
    pred = M @ coef
    resid = Q - pred
    n, k = M.shape
    # No p-values: the grid is a deterministic, unreplicated full factorial, so
    # inferential statistics have no error model here (round-4/5 review).
    r2 = 1 - (resid**2).sum() / ((Q - Q.mean())**2).sum()
    pct = np.abs(resid) / Q * 100
    print(f"  n={n}  R2={r2:.3f}  median|err|={np.median(pct):.1f}%  "
          f"p95={np.percentile(pct, 95):.1f}%  max={pct.max():.1f}%")
    for nm, c in zip(names, coef):
        print(f"    {nm:10} {c:+.4f}")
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


def orientation_by_gap():
    """Orientation (transpose) effect vs span gap (Section 5.2 refined claims)."""
    print("\n=== 5. Orientation effect by span gap (band-long = longer span in Y) ===")
    for gap in (1, 2, 3, 4):
        diffs, longwins, n = [], 0, 0
        for a in SPANS:
            b = a + gap
            if b > 10:
                continue
            for dl in LOADS:
                for ll in LOADS:
                    for f in FCUS:
                        bl = rate(a, dl, ll, b, f)   # band the longer span
                        bs = rate(b, dl, ll, a, f)   # band the shorter span
                        diffs.append(abs(bs - bl) / max(bs, bl) * 100)
                        longwins += bl < bs
                        n += 1
        print(f"  gap {gap} m: n={n:3}  band-long lower {longwins}/{n}  "
              f"mean|diff|={st.mean(diffs):.1f}%  max={max(diffs):.1f}%")
    sub = [abs(rate(b, dl, ll, a, f) - rate(a, dl, ll, b, f))
           / max(rate(b, dl, ll, a, f), rate(a, dl, ll, b, f)) * 100
           for a in SPANS for b in SPANS if a < b and b - a <= 3
           for dl in LOADS for ll in LOADS for f in FCUS]
    print(f"  gaps 1-3 pooled: mean={st.mean(sub):.1f}%  median={st.median(sub):.1f}%")


def fcu_steps():
    """Per-cell fcu steps (Section 5.3 spread behind the 0.15-0.23 coefficients)."""
    print("\n=== 6. Per-cell fcu 5 MPa steps ===")
    steps = []
    for x in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for y in SPANS:
                    a, b, c = (rate(x, dl, ll, y, f) for f in FCUS)
                    steps += [a - b, b - c]
    print(f"  n={len(steps)}  min={min(steps):.2f}  mean={st.mean(steps):.3f}  max={max(steps):.2f}")


def multiaxis_holdout():
    """Blocked two-axis holdout (Section 5.1 reviewer request).

    The one-axis LOO holds four variables fixed; this re-predicts each interior
    (x, y) node bilinearly from its FOUR diagonal span neighbours
    (x±1, y±1) — a simultaneous two-axis, double-step interpolation test on the
    two axes with the largest one-axis errors.
    """
    print("\n=== 9. Blocked two-axis (span x span) holdout ===")
    errs, signed = [], []
    for x in (7, 8, 9):
        for y in (7, 8, 9):
            for dl in LOADS:
                for ll in LOADS:
                    for f in FCUS:
                        q = rate(x, dl, ll, y, f)
                        p = (rate(x - 1, dl, ll, y - 1, f) + rate(x - 1, dl, ll, y + 1, f)
                             + rate(x + 1, dl, ll, y - 1, f) + rate(x + 1, dl, ll, y + 1, f)) / 4
                        errs.append(abs(p - q) / q * 100)
                        signed.append((p - q) / q * 100)
    e, s = np.array(errs), np.array(signed)
    under = s[s < 0]
    print(f"  n={len(e)}  median={np.median(e):.1f}%  p95={np.percentile(e, 95):.1f}%  "
          f"max={e.max():.1f}%  under-predict {len(under)}/{len(s)} "
          f"({len(under)/len(s)*100:.0f}%, worst {under.min():.1f}%)")


def equation_cv_grouped(k=5, seed=42):
    """Grouped k-fold CV of the screening equation (Section 5.3, round-4 fix).

    Eq. (1) collapses orientation (Lmax/Lmin) and the dead/live split (w=D+L),
    so the 675 rows contain only 225 unique predictor vectors (group sizes
    1-6 rows, average 3: orientation multiplicity 1-2 x load-split
    multiplicity 1-3). Random row-split CV therefore leaks: most test rows
    have an identical predictor in training. Here entire predictor groups are
    held out, so every test row's predictor vector is genuinely unseen.
    """
    print(f"\n=== 10b. Screening equation grouped {k}-fold CV (225 predictor groups) ===")
    rows = [(max(x, y), min(x, y), dl + ll, f, q) for x, y, dl, ll, f, q in cells()]
    groups = {}
    for r in rows:
        groups.setdefault(r[:4], []).append(r)
    keys = sorted(groups)
    rng = np.random.RandomState(seed)
    order = rng.permutation(len(keys))
    folds = np.array_split(order, k)

    def design(B):
        B = np.array(B, dtype=float)
        Lx, Ln, W, F = B[:, 0], B[:, 1], B[:, 2], B[:, 3]
        return np.column_stack([Lx, Lx**2, Ln, Ln**2, Lx * Ln, W, W * Lx, F,
                                np.ones(len(B))])

    errs = []
    for i in range(k):
        test_keys = {keys[j] for j in folds[i]}
        train = [r for kk in keys if kk not in test_keys for r in groups[kk]]
        test = [r for kk in test_keys for r in groups[kk]]
        coef, *_ = np.linalg.lstsq(design(train), np.array(train)[:, 4], rcond=None)
        pred = design(test) @ coef
        q = np.array(test)[:, 4]
        errs += list(np.abs(pred - q) / q * 100)
    e = np.array(errs)
    print(f"  out-of-group: median={np.median(e):.1f}%  p95={np.percentile(e, 95):.1f}%  "
          f"max={e.max():.1f}%")


def equation_cv(k=5, seed=42):
    """Random row-split k-fold CV (kept for comparison; leaks — see grouped CV).

    The printed Eq. (1) is fitted and evaluated on the same 675 cases; this
    reports the out-of-fold error distribution instead.
    """
    print(f"\n=== 10. Screening equation {k}-fold cross-validation ===")
    A = np.array([(x, y, dl + ll, f, q) for x, y, dl, ll, f, q in cells()], dtype=float)
    rng = np.random.RandomState(seed)
    idx = rng.permutation(len(A))
    folds = np.array_split(idx, k)
    errs = []
    for i in range(k):
        test = folds[i]
        train = np.concatenate([folds[j] for j in range(k) if j != i])
        def design(B):
            X, Y, W, F = B[:, 0], B[:, 1], B[:, 2], B[:, 3]
            Lx, Ln = np.maximum(X, Y), np.minimum(X, Y)
            return np.column_stack([Lx, Lx**2, Ln, Ln**2, Lx * Ln, W, W * Lx, F,
                                    np.ones(len(B))])
        coef, *_ = np.linalg.lstsq(design(A[train]), A[train, 4], rcond=None)
        pred = design(A[test]) @ coef
        errs += list(np.abs(pred - A[test, 4]) / A[test, 4] * 100)
    e = np.array(errs)
    print(f"  out-of-fold: median={np.median(e):.1f}%  p95={np.percentile(e, 95):.1f}%  "
          f"max={e.max():.1f}%")


def signed_errors():
    """Safety-direction (signed) error analysis for the screening aids (Section 5.1/5.3).

    Absolute errors say how far off an estimator is; for a safety-relevant
    quantity the DIRECTION matters too — an under-prediction (estimate below
    the tabulated FE value) is the unconservative side. Reported for the
    leave-one-out interpolation check, the printed Eq. (1) coefficients, and
    the design chart + corrections.
    """
    print("\n=== 8. Signed (safety-direction) errors ===")
    EQ = {"const": -6.7534, "Lmax": 0.5376, "Lmax2": 0.0882, "Lmin": 1.0564,
          "Lmin2": 0.1677, "LmaxLmin": -0.3028, "w": 0.4959, "wLmax": 0.0195,
          "fcu": -0.0387}

    def report(name, pairs):
        s = np.array([(p - q) / q * 100 for p, q in pairs])
        under = s[s < 0]
        print(f"  {name}: n={len(s)}  under-predict {len(under)}/{len(s)} "
              f"({len(under)/len(s)*100:.0f}%)  worst under {under.min():.1f}%  "
              f"worst over +{s.max():.1f}%")

    loo_pairs = []
    axes = {
        "x": lambda x, y, dl, ll, f: (rate(x - 1, dl, ll, y, f) + rate(x + 1, dl, ll, y, f)) / 2 if x in (7, 8, 9) else None,
        "y": lambda x, y, dl, ll, f: (rate(x, dl, ll, y - 1, f) + rate(x, dl, ll, y + 1, f)) / 2 if y in (7, 8, 9) else None,
    }
    for _, pred in axes.items():
        for x, y, dl, ll, f, q in cells():
            p = pred(x, y, dl, ll, f)
            if p is not None:
                loo_pairs.append((p, q))
    report("LOO span midpoints", loo_pairs)

    eq_pairs = []
    for x, y, dl, ll, f, q in cells():
        lx, ln, w = max(x, y), min(x, y), dl + ll
        p = (EQ["const"] + EQ["Lmax"] * lx + EQ["Lmax2"] * lx**2 + EQ["Lmin"] * ln
             + EQ["Lmin2"] * ln**2 + EQ["LmaxLmin"] * lx * ln + EQ["w"] * w
             + EQ["wLmax"] * w * lx + EQ["fcu"] * f)
        eq_pairs.append((p, q))
    report("Eq. (1) printed coeffs", eq_pairs)

    ch_pairs = []
    for x, y, dl, ll, f, q in cells():
        qref = rate(x, 3, 3, y, 35)
        w, lmax = dl + ll, max(x, y)
        p = qref + (0.496 + 0.0195 * lmax) * (w - 6) - 0.03875 * (f - 35)
        ch_pairs.append((p, q))
    report("Chart + corrections", ch_pairs)


def longer_span_nonmonotonic():
    """Section 5.2/5.3: the rate is NOT monotonic in the longer span.

    Counts adjacent comparisons where one direction stays STRICTLY the longer at
    both ends and lengthening it LOWERS the rate (paper's 85 of 324 claim).
    """
    print("\n=== 11. Longer-span non-monotonicity (rate falls as the longer span grows) ===")
    ylong = xlong = ytot = xtot = 0
    for dl in LOADS:
        for ll in LOADS:
            for f in FCUS:
                for x in SPANS:
                    for y in SPANS:
                        if y + 1 in SPANS and y > x:          # Y strictly longer both ends
                            ytot += 1
                            ylong += rate(x, dl, ll, y + 1, f) < rate(x, dl, ll, y, f)
                        if x + 1 in SPANS and x > y:          # X strictly longer both ends
                            xtot += 1
                            xlong += rate(x + 1, dl, ll, y, f) < rate(x, dl, ll, y, f)
    print(f"  Y-long decreasing {ylong}/{ytot}  X-long decreasing {xlong}/{xtot}  "
          f"total {ylong + xlong}/{ytot + xtot}")


def curve_monotonicity():
    """Non-monotonic rate-Y-span curve count (Section 5.3 '130 of the 135')."""
    print("\n=== 7. Rate-Y-span curve monotonicity ===")

    def non_mono(vals):
        inc = all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1))
        dec = all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1))
        return not (inc or dec)

    n = bad = 0
    for x in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for f in FCUS:
                    n += 1
                    bad += non_mono([rate(x, dl, ll, y, f) for y in SPANS])
    print(f"  Y-direction curves (X-family x load case x fcu): {bad}/{n} non-monotonic")
    n = bad = 0
    for y in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for f in FCUS:
                    n += 1
                    bad += non_mono([rate(x, dl, ll, y, f) for x in SPANS])
    print(f"  X-direction curves (Y-family x load case x fcu): {bad}/{n} non-monotonic")


if __name__ == "__main__":
    loo()
    main_effects()
    equation()
    design_chart()
    orientation_by_gap()
    fcu_steps()
    curve_monotonicity()
    longer_span_nonmonotonic()
    signed_errors()
    multiaxis_holdout()
    equation_cv()
    equation_cv_grouped()

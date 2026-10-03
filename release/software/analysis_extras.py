#!/usr/bin/env python3
"""Reproduce the derived statistics quoted in the paper beyond plot_curves.py.

Prints, from ptaid/data.json alone:
  1. Leave-one-out interpolation errors per axis (Section 5.1 paragraph).
  2. Whole-grid main-effect ranges (Fig. 8 tornado values).
  3. The Lmax/Lmin screening equation, its coefficients and residual
     statistics (Section 5.3).
  4. The design-chart accuracy: reference-case contours (Fig. 9) plus the
     regression-derived load/fcu corrections, evaluated against all 675 cases.
  5-17. Orientation, fcu steps, curve shape, signed errors, holdouts, grouped
     CV, per-family regression, a load-balancing consistency fit, the strand
     quantum, the fcu step shape, the X=10/Y=6 cell's share of the worst
     interpolation errors and the Eq. (1) error locations (Sections 5.1-5.3).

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


def per_family_regression():
    """Section 5.3 per-X-family multiple regression (rate ~ Y + SDL + LL + fcu).

    Previously quoted as literals only; computed here so the paper's
    'reproducible regression analysis' claim holds. Also reports the total-load
    sensitivity (common SDL/LL slope) as a share of each family's mean rate.
    """
    print("\n=== 12. Per-family multiple regression (rate ~ Y + SDL + LL + fcu) ===")
    for x in SPANS:
        rows = [(y, dl, ll, f, q) for xx, y, dl, ll, f, q in cells() if xx == x]
        A = np.array(rows, dtype=float)
        M = np.column_stack([A[:, 0], A[:, 1], A[:, 2], A[:, 3], np.ones(len(A))])
        coef, *_ = np.linalg.lstsq(M, A[:, 4], rcond=None)
        res = A[:, 4] - M @ coef
        r2 = 1 - (res**2).sum() / ((A[:, 4] - A[:, 4].mean())**2).sum()
        r_span = np.corrcoef(A[:, 0], A[:, 4])[0, 1]
        Mw = np.column_stack([A[:, 0], A[:, 1] + A[:, 2], A[:, 3], np.ones(len(A))])
        cw, *_ = np.linalg.lstsq(Mw, A[:, 4], rcond=None)
        print(f"  X={x:2}: R2={r2:.3f}  span {coef[0]:+.3f}/m  SDL {coef[1]:+.3f}  LL {coef[2]:+.3f}  "
              f"fcu {coef[3] * 5:+.3f}/5MPa  r_span={r_span:.2f}  total-load {cw[1]:.3f} "
              f"({cw[1] / A[:, 4].mean() * 100:.1f}% of family mean)")


def load_balancing_fit():
    """Mechanics consistency check of the grid (Section 5.3).

    Load balancing (Lin, 1963) gives a tendon force per unit width of about
    w L^2 / (8 a) in EACH direction of a column-supported slab, so for a given
    slab thickness a steel rate roughly proportional to w (X^2 + Y^2) / a.
    Fitted form:  q = k * w (X^2 + Y^2) / (8 (t - 0.065)) + c_f * sqrt(fcu) + c0
    with w = 25 t (1 + 1/27) + SDL + LL (self-weight incl. drop panels t/3 deep
    over span/3 x span/3, ASSUMED geometry; 65 mm ASSUMED drape offset). Only the
    thickness rule makes the proxy non-monotonic in span, so agreement with the
    grid's curve shapes tests whether those shapes are consistent with the
    thickness steps. No causal claim is made from the fit.
    """
    print("\n=== 13. Load-balancing consistency fit (assumed drape t-65 mm, drops t/3 x span/3) ===")
    rows = []
    for x, y, dl, ll, f, q in cells():
        t = DATA[str(x)][f"D{dl}L{ll}"][str(y)]["t_mm"] / 1000
        w = 25 * t * (1 + 1 / 27) + dl + ll
        rows.append((x, y, dl, ll, f, q, w * (x * x + y * y) / (8 * (t - 0.065))))
    A = np.array(rows, dtype=float)
    M = np.column_stack([A[:, 6], np.sqrt(A[:, 4]), np.ones(len(A))])

    def fit(mask):
        coef, *_ = np.linalg.lstsq(M[mask], A[mask, 5], rcond=None)
        pred = M @ coef
        res = A[:, 5] - pred
        r2 = 1 - (res[mask]**2).sum() / ((A[mask, 5] - A[mask, 5].mean())**2).sum()
        pe = np.abs(res[mask]) / A[mask, 5] * 100
        return coef, pred, r2, pe

    flag = (A[:, 0] == 10) & (A[:, 1] == 6)
    allm = np.ones(len(A), bool)
    coef, pred, r2, pe = fit(allm)
    under = ((pred - A[:, 5]) < 0).mean() * 100
    print(f"  all 675:  R2={r2:.3f}  median|err|={np.median(pe):.1f}%  p95={np.percentile(pe, 95):.1f}%  "
          f"max={pe.max():.1f}%  under-predict {under:.0f}%  coef k={coef[0]:.4f} "
          f"c_f={coef[1]:+.3f} (-> {coef[1] * (np.sqrt(40) - np.sqrt(30)):+.2f} kg/m2 over 30-40 MPa) c0={coef[2]:+.3f}")
    c2, p2, r22, pe2 = fit(~flag)
    print(f"  excluding the X=10/Y=6 cell (27 values): R2={r22:.3f}  median|err|={np.median(pe2):.1f}%  "
          f"p95={np.percentile(pe2, 95):.1f}%  max={pe2.max():.1f}%")
    fe = (A[flag, 5] - p2[flag]) / A[flag, 5] * 100
    print(f"  X=10/Y=6 cell vs that fit: grid above fit by median {np.median(fe):.0f}% "
          f"(range {fe.min():.0f}% to {fe.max():.0f}%)")
    # mean residual by span cell
    worst = []
    for x in SPANS:
        for y in SPANS:
            m = (A[:, 0] == x) & (A[:, 1] == y)
            worst.append((abs((A[m, 5] - pred[m]).mean()), x, y, (A[m, 5] - pred[m]).mean()))
    worst.sort(reverse=True)
    print("  largest mean cell residuals (grid - fit, all-675 fit): "
          + ", ".join(f"X{x}/Y{y} {r:+.2f}" for _, x, y, r in worst[:3]))
    # adjacent-Y step-direction agreement (excluding X=10 Y6->7)
    agree = tot = 0
    for x in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for f in FCUS:
                    for y in SPANS[:-1]:
                        if x == 10 and y == 6:
                            continue
                        i1 = [k for k, r in enumerate(rows) if r[:5] == (x, y, dl, ll, f)][0]
                        i2 = [k for k, r in enumerate(rows) if r[:5] == (x, y + 1, dl, ll, f)][0]
                        dg = A[i2, 5] - A[i1, 5]
                        dp = pred[i2] - pred[i1]
                        if dg == 0:
                            continue
                        tot += 1
                        agree += np.sign(dg) == np.sign(dp)
    print(f"  adjacent Y-step direction agrees with the fit in {agree}/{tot} "
          f"({agree / tot * 100:.0f}%; excluding X=10 Y6->7)")
    # constant-thickness Y steps that LOWER the rate
    low = {}
    for x in SPANS:
        n = c = 0
        for dl in LOADS:
            for ll in LOADS:
                for y in SPANS[:-1]:
                    t1 = DATA[str(x)][f"D{dl}L{ll}"][str(y)]["t_mm"]
                    t2 = DATA[str(x)][f"D{dl}L{ll}"][str(y + 1)]["t_mm"]
                    if t1 != t2:
                        continue
                    for f in FCUS:
                        n += 1
                        c += rate(x, dl, ll, y + 1, f) < rate(x, dl, ll, y, f)
        low[x] = (c, n)
    print("  constant-thickness Y steps that LOWER the rate: "
          + ", ".join(f"X={x} {c}/{n}" for x, (c, n) in low.items()))
    ch = [(rate(10, dl, ll, 7, f) / rate(10, dl, ll, 6, f) - 1) * 100
          for dl in LOADS for ll in LOADS for f in FCUS]
    print(f"  X=10, Y 6->7 at constant 230 mm: rate changes {min(ch):+.1f}% to {max(ch):+.1f}% (all 27 cases)")


def strand_quantum():
    """Size of one 12.7 mm strand in rate units, vs the grid's small differences.

    One full-length strand in one direction of the 3 x 3-panel model adds
    0.775 kg/m x 3L / (9 X Y) kg/m2 (L = the span it runs along). This is a
    size comparison only (partial-length tendons give finer resolution).
    """
    print("\n=== 14. Strand quantum vs small grid differences ===")
    kgm = 98.7e-6 * 7850
    qs = [kgm * 3 * L / (9 * x * y) for x in SPANS for y in SPANS for L in (x, y)]
    print(f"  one full-length 12.7 mm strand = {min(qs):.3f}-{max(qs):.3f} kg/m2 "
          f"(0.775 kg/m; 3 x 3-panel model, plan 3X x 3Y)")
    d = []
    for x in SPANS:
        for y in SPANS:
            for f in FCUS:
                for a, b in ((2, 3), (2, 4), (3, 4)):
                    v1, v2 = rate(x, a, b, y, f), rate(x, b, a, y, f)
                    if abs(v1 - v2) > 1e-9:
                        d.append(abs(v1 - v2))
    print(f"  dead/live interchange: {len(d)} nonzero differences, "
          f"{min(d):.3f}-{max(d):.2f} kg/m2 (median {st.median(d):.2f})")
    # Y-curves still non-monotonic after ignoring reversals below two quanta of that bay
    for k in (0, 2):
        bad = 0
        for x in SPANS:
            for dl in LOADS:
                for ll in LOADS:
                    for f in FCUS:
                        v = [rate(x, dl, ll, y, f) for y in SPANS]
                        tol = [k * kgm * 3 * x / (9 * x * y) for y in SPANS]   # banded-Y strand quantum
                        steps = [v[i + 1] - v[i] for i in range(4)]
                        up = any(s > tol[i] for i, s in enumerate(steps))
                        down = any(s < -tol[i] for i, s in enumerate(steps))
                        bad += up and down
        print(f"  Y-curves non-monotonic ignoring reversals < {k} strand(s): {bad}/135")


def fcu_step_shape():
    """Section 5.2: the second 5 MPa step is not smaller than the first."""
    print("\n=== 15. fcu step shape (30->35 vs 35->40) ===")
    s1, s2, larger, equal, red = [], [], 0, 0, []
    for x in SPANS:
        for dl in LOADS:
            for ll in LOADS:
                for y in SPANS:
                    a, b, c = (rate(x, dl, ll, y, f) for f in FCUS)
                    s1.append(a - b)
                    s2.append(b - c)
                    larger += (b - c) > (a - b) + 1e-9
                    equal += abs((b - c) - (a - b)) <= 1e-9
                    red.append((a - c) / a * 100)
    m30 = st.mean(rate(x, dl, ll, y, 30) for x in SPANS for dl in LOADS for ll in LOADS for y in SPANS)
    m40 = st.mean(rate(x, dl, ll, y, 40) for x in SPANS for dl in LOADS for ll in LOADS for y in SPANS)
    print(f"  mean step 30->35 {st.mean(s1):.3f}, 35->40 {st.mean(s2):.3f} kg/m2; "
          f"35->40 larger in {larger}/225, equal in {equal}")
    print(f"  30->40 reduction: ratio of means {(1 - m40 / m30) * 100:.2f}%, per-cell {min(red):.1f}-{max(red):.1f}%")


def loo_worst_involving_flagged_cell(top=41):
    """Section 5.1: how many of the worst span-axis LOO errors involve X=10/Y=6."""
    print("\n=== 16. Worst span-axis LOO errors and the X=10/Y=6 cell ===")
    errs = []
    for x, y, dl, ll, f, q in cells():
        if x in (7, 8, 9):
            p = (rate(x - 1, dl, ll, y, f) + rate(x + 1, dl, ll, y, f)) / 2
            nodes = {(x - 1, y), (x, y), (x + 1, y)}
            errs.append((abs(p - q) / q * 100, (10, 6) in nodes))
        if y in (7, 8, 9):
            p = (rate(x, dl, ll, y - 1, f) + rate(x, dl, ll, y + 1, f)) / 2
            nodes = {(x, y - 1), (x, y), (x, y + 1)}
            errs.append((abs(p - q) / q * 100, (10, 6) in nodes))
    errs.sort(reverse=True)
    inv = sum(b for _, b in errs[:top])
    rest = [e for e, b in errs if not b]
    print(f"  {inv} of the worst {top} (of {len(errs)}) involve the X=10/Y=6 node; "
          f"without it: max {max(rest):.1f}%, p95 {np.percentile(rest, 95):.1f}%")


def equation_worst_case():
    """Section 5.3: where the Eq. (1) errors are largest (printed 4-dp coefficients)."""
    print("\n=== 17. Eq. (1) error locations (printed coefficients) ===")
    EQ = {"const": -6.7534, "Lmax": 0.5376, "Lmax2": 0.0882, "Lmin": 1.0564,
          "Lmin2": 0.1677, "LmaxLmin": -0.3028, "w": 0.4959, "wLmax": 0.0195,
          "fcu": -0.0387}
    out = []
    for x, y, dl, ll, f, q in cells():
        lx, ln, w = max(x, y), min(x, y), dl + ll
        p = (EQ["const"] + EQ["Lmax"] * lx + EQ["Lmax2"] * lx**2 + EQ["Lmin"] * ln
             + EQ["Lmin2"] * ln**2 + EQ["LmaxLmin"] * lx * ln + EQ["w"] * w
             + EQ["wLmax"] * w * lx + EQ["fcu"] * f)
        out.append(((p - q) / q * 100, x, y, dl, ll, f, q, p))
    out.sort(key=lambda r: -abs(r[0]))
    e, x, y, dl, ll, f, q, p = out[0]
    print(f"  worst {e:+.1f}% at X={x} Y={y} SDL/LL={dl}/{ll} fcu={f} (grid {q:.2f}, eq {p:.2f})")
    ab = np.array([abs(r[0]) for r in out])
    print(f"  median|err|={np.median(ab):.1f}%  p95={np.percentile(ab, 95):.1f}%  max={ab.max():.1f}%")
    top = out[:27]
    six10 = sum({r[1], r[2]} == {6, 10} for r in top)
    six9 = sum({r[1], r[2]} == {6, 9} for r in top)
    m610 = max(abs(r[0]) for r in out if {r[1], r[2]} == {6, 10})
    print(f"  of the 27 largest: {six10} at the 6 x 10 m pair, {six9} at 6 x 9 m; "
          f"6 x 10 m maximum {m610:.1f}%")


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
    per_family_regression()
    load_balancing_fit()
    strand_quantum()
    fcu_step_shape()
    loo_worst_involving_flagged_cell()
    equation_worst_case()

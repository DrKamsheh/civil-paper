#!/usr/bin/env python3
"""Recover the plotted values of the thesis's absolute-quantity charts (Figs 5.17-5.25).

Why this exists
---------------
The parametric grid released with this work (`ptaid/data.json`) holds the TOTAL
prestressing-steel rate in kg/m2. It does not hold the split between the uniform
(X) and banded (Y) tendons, and the spreadsheet behind the thesis's absolute-mass
charts was not preserved. Those charts are therefore the only surviving record of
the banded-only quantity.

They are, however, embedded in the thesis PDF as *vector* chart objects, not as
bitmaps: every plotted vertex is present in the page's drawing operators. This
script reads those vertices and maps them back to data values using the chart's
own printed axis labels as the calibration. The result is a faithful recovery of
the plotted numbers -- not a hand-digitised estimate off a screenshot -- and it is
reproducible by rerunning this script against the thesis PDF.

Precision: the value axis spans 4500 kg over ~160 pt, i.e. ~28 kg per pt. PDF
coordinates carry far more precision than that, so the recovered values are
limited by Excel's own plotting round-off, not by this extraction. Values are
reported to 3 significant figures for that reason.

Usage:  python3 software/digitize_thesis_fig.py [--json OUT]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
THESIS = os.path.join(ROOT, "Hatem Kotb Thesis.pdf")

# Chart registry. Page indices are 0-based PyMuPDF pages.
# Each thesis page carries two charts (uniform-X above, banded-Y below).
# `band` selects which of the two vertically-stacked charts on the page.
CHARTS = {
    # key: (page, band, X-span, description)
    "fig_5_22_banded_X9": (111, "lower", 9.0, "Banded (Y) prestressing steel, fcu=40 MPa, X=9.0 m"),
}

# The nine load cases in the chart legend order (SDL, LL) in kN/m2.
LOAD_CASES = [(2, 2), (2, 3), (2, 4), (3, 2), (3, 3), (3, 4), (4, 2), (4, 3), (4, 4)]
Y_SPANS = [6.0, 7.0, 8.0, 9.0, 10.0]

# The parametric model is three identical panels in each direction (thesis Ch. 4),
# so the modelled floor area is (3X) x (3Y) -- the absolute-mass charts are
# whole-model quantities, not per-bay ones.
PANELS_X = PANELS_Y = 3


def _axis_calibration(page, band):
    """Return (x_positions, y_at_zero, y_at_4500) read from the chart's own labels."""
    ticks = {}
    xs = {}
    for b in page.get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            for s in line["spans"]:
                t = s["text"].strip()
                x0, y0, x1, y1 = s["bbox"]
                ycen, xcen = (y0 + y1) / 2, (x0 + x1) / 2
                if t in {"0", "4500"}:
                    ticks.setdefault(t, []).append(ycen)
                if t in {"6", "7", "8", "9", "10"}:
                    xs.setdefault(t, []).append((ycen, xcen))
    # the page holds two charts; pick the upper or lower set of value ticks
    pick = (lambda v: min(v)) if band == "upper" else (lambda v: max(v))
    y_zero, y_top = pick(ticks["0"]), pick(ticks["4500"])
    # category labels sit just below their chart
    x_pos = []
    for lab in ("6", "7", "8", "9", "10"):
        cands = [xc for yc, xc in xs[lab] if (yc < y_zero + 40 and yc > y_zero)]
        x_pos.append(sum(cands) / len(cands))
    return x_pos, y_zero, y_top


def _anchors(item):
    """Data-point anchors of a path item ('l' segments, or 'c' Bezier anchors)."""
    if item[0] == "l":
        return [item[1], item[2]]
    if item[0] == "c":                     # Excel smoothed line: anchors are ends
        return [item[1], item[4]]
    return []


def extract(key):
    import fitz
    page_no, band, x_span, desc = CHARTS[key]
    doc = fitz.open(THESIS)
    page = doc[page_no]
    x_pos, y_zero, y_top = _axis_calibration(page, band)
    lo, hi = (min(y_top, y_zero), max(y_top, y_zero))

    def value(y):
        return (y_zero - y) / (y_zero - y_top) * 4500.0

    series = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.width < 100:                          # data series span the full plot width
            continue
        if not (lo - 20 < r.y0 and r.y1 < hi + 20):
            continue
        if (d.get("width") or 0) < 1.0:            # gridlines are thin
            continue
        pts = []
        for it in d["items"]:
            for p in _anchors(it):
                if not pts or abs(pts[-1][0] - p.x) > 0.5 or abs(pts[-1][1] - p.y) > 0.5:
                    pts.append((p.x, p.y))
        if len(pts) != len(x_pos):
            continue
        if not all(abs(p[0] - x) < 2.0 for p, x in zip(pts, x_pos)):
            continue
        series.append([round(value(y), 1) for _, y in pts])

    # The chart draws nine legend entries but only six distinct curves: the
    # dead/live interchange pairs plot on top of each other, so each is stroked
    # twice, while the three self-symmetric cases (2,2), (3,3), (4,4) are stroked
    # once. That multiplicity is what identifies the curves, and it is asserted
    # below rather than assumed -- if the chart ever fails to show it, this errors
    # out instead of guessing a mapping.
    counts = {}
    for vals in series:
        counts.setdefault(tuple(vals), 0)
        counts[tuple(vals)] += 1
    curves = sorted(counts.items(), key=lambda kv: sum(kv[0]))
    singles = [c for c, n in curves if n == 1]
    doubles = [c for c, n in curves if n == 2]
    if len(series) != 9 or len(singles) != 3 or len(doubles) != 3:
        raise SystemExit(
            f"unexpected chart structure: {len(series)} paths, "
            f"{len(singles)} single + {len(doubles)} doubled curves (expected 9, 3, 3)")

    # singles are the equal-load cases in ascending order; doubles are the three
    # interchange pairs, also ascending by total load
    assigned = {}
    for (sdl_ll), curve in zip([(2, 2), (3, 3), (4, 4)], singles):
        assigned[sdl_ll] = list(curve)
    for (a, b), curve in zip([(2, 3), (2, 4), (3, 4)], doubles):
        assigned[(a, b)] = list(curve)
        assigned[(b, a)] = list(curve)
    uniq = [(assigned[lc], lc) for lc in LOAD_CASES]
    return {
        "chart": key,
        "description": desc,
        "x_span_m": x_span,
        "fcu_mpa": 40,
        "y_spans_m": Y_SPANS,
        "units": "kg (total mass of banded tendons in the Y-direction)",
        "provenance": ("recovered from the vector chart geometry of the thesis PDF "
                       f"(page {page_no + 1}); calibrated on the chart's printed axis labels"),
        "series": [{"sdl_kn_m2": sdl, "ll_kn_m2": ll, "kg": vals}
                   for vals, (sdl, ll) in uniq],
    }


def cross_check(rec):
    """Sanity-check the recovery against the released total-rate grid.

    The banded (Y) tendons are a SUBSET of the total steel, so the recovered mass
    must be positive and must stay below the total mass implied by data.json.
    The parametric model is three identical panels in each direction (thesis
    Chapter 4), so the modelled floor area is (3X) x (3Y) = 9XY, not one bay.
    """
    sys.path.insert(0, HERE)
    from ptaid import estimate
    x = rec["x_span_m"]
    rows = []
    for s in rec["series"]:
        for y, kg in zip(rec["y_spans_m"], s["kg"]):
            total_rate = estimate(x, y, s["sdl_kn_m2"], s["ll_kn_m2"], rec["fcu_mpa"])["rate_kg_m2"]
            total_kg = total_rate * PANELS_X * PANELS_Y * x * y
            rows.append((s["sdl_kn_m2"], s["ll_kn_m2"], y, kg, total_kg, kg / total_kg))
    bad = [r for r in rows if not (0 < r[5] < 1)]
    frac = sorted(r[5] for r in rows)
    print(f"cross-check against data.json total mass (n={len(rows)}):")
    print(f"  banded/total fraction: min={frac[0]:.3f}  median={frac[len(frac)//2]:.3f}  max={frac[-1]:.3f}")
    print(f"  out-of-range (must be 0<f<1): {len(bad)}")
    for r in bad[:5]:
        print("   ", r)
    return not bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(HERE, "thesis_fig_data.json"))
    ap.add_argument("--chart", default="fig_5_22_banded_X9")
    a = ap.parse_args()
    rec = extract(a.chart)
    n = len(rec["series"])
    print(f"{a.chart}: recovered {n} series x {len(rec['y_spans_m'])} points")
    for s in rec["series"]:
        print(f"  SDL={s['sdl_kn_m2']} LL={s['ll_kn_m2']}: {s['kg']}")
    if n != 9:
        print(f"ERROR: expected 9 load-case series, got {n}", file=sys.stderr)
        sys.exit(1)
    ok = cross_check(rec)
    with open(a.json, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    print("wrote", a.json)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

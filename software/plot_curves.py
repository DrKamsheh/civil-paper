#!/usr/bin/env python3
"""Re-plot the design-aid curve figures natively from the extracted grid.

Replaces the PDF-cropped thesis charts (which carried a truncated axis label and
low resolution) with clean, grayscale-safe vector-quality PNGs generated from
ptaid/data.json — the same 675-case grid, which matches the published thesis
tables to two-decimal precision apart from the 13 documented corrections logged in
extract_data.py (KNOWN_CORRECTIONS: 4.58 -> 3.40 and, from ptaid 1.1.0, the 12 cells
the first author confirmed as as-run from his spreadsheet's Sheet1).
One figure per fixed X-span (6, 8, 10 m) at fcu = 30 MPa; three stacked
panels per figure (SDL = 2, 3, 4 kN/m²), each showing the live-load family.

Every panel of a family shares one value axis, and the two X = 8 m figures (30 and
40 MPa, paper Figs 5 and 10) share theirs with each other. Per-panel autoscaling
would make each panel fill its box identically and so hide the very effects the
figures exist to show -- see family_ylim().

Run from the repo root:  python3 software/plot_curves.py
"""
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "ptaid", "data.json")))
OUTDIR = os.path.join(HERE, "..", "paper", "figures")
os.makedirs(OUTDIR, exist_ok=True)   # release repo has no paper/ tree

YS = [6, 7, 8, 9, 10]
LL = [2, 3, 4]
# grayscale-safe: distinct line style + marker per live-load level
STYLE = {2: ("-", "D"), 3: ("-.", "s"), 4: ("--", "^")}


def family_ylim(x, fcus, pad=0.5):
    """Common value-axis limits covering every panel of an X family.

    Letting each panel autoscale is actively misleading here: the three SDL
    panels then fill their boxes identically and the ~1 kg/m2 shift between load
    levels becomes invisible, and two figures of the same X family at different
    fcu land on different axes, so the concrete-grade effect cannot be read off
    the page either. One range per family fixes both.
    """
    vals = [DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(f)]
            for f in fcus for dl in (2, 3, 4) for ll in LL for y in YS]
    # at least 0.2 kg/m2 below the lowest point: a value just above a round
    # limit (2.17 over 2.0 at X = 8 m, 40 MPa) otherwise has its marker cut by the
    # bottom spine, as matplotlib clips markers to the axes
    lo = math.floor((min(vals) - 0.2) / pad) * pad
    # one extra half-step of headroom so the corner "SDL = ..." label always sits
    # clear of the topmost curve (at X = 6 m it otherwise lands on it)
    hi = math.ceil(max(vals) / pad) * pad + pad
    # ... and more where needed: the label box covers the top ~19% of the panel over
    # Y = 6-7 m, and at X = 6 m the SDL = 4 kN/m2, LL = 4 kN/m2 point at Y = 6 m
    # (5.30 kg/m2 at fcu = 30 MPa) still sat under it, its marker hidden by the label's white box
    left = [DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(f)]
            for f in fcus for dl in (2, 3, 4) for ll in LL for y in YS[:2]]
    while (max(left) - lo) / (hi - lo) > 0.78:
        hi += pad
    return lo, hi


def span_axis(ax, minor_ticks=False):
    """The Y-span axis: ticks at the modelled spans (6-10 m, every 0.5 m with
    minor_ticks, else every metre), with a little room beyond 6 and 10 m. Limits set
    exactly at the first and last data point cut the end markers in half, since
    matplotlib clips markers to the axes."""
    ax.set_xlim(YS[0] - 0.2, YS[-1] + 0.2)
    ax.xaxis.set_major_locator(MultipleLocator(0.5 if minor_ticks else 1))


def plot_family(x, fcu=30, ylim=None):
    # sharey: the SDL panels are meant to be compared with each other.
    # Height matters for the page, not just the plot: printed 3.1 in wide in a
    # 9.25 in column, the old 6.4 in figure stood 6.0 in tall (65% of the column),
    # so it could share a column with neither body text nor another figure and
    # stranded whatever space was left. At 4.4 in a figure prints 4.13 in tall, so
    # two of them plus captions fit one column with room to spare.
    fig, axes = plt.subplots(3, 1, figsize=(3.3, 4.4), sharex=True, sharey=True)
    for ax, dl in zip(axes, (2, 3, 4)):
        for ll in LL:
            rates = [DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(fcu)] for y in YS]
            ls, mk = STYLE[ll]
            ax.plot(YS, rates, ls, marker=mk, color="black", markersize=4.5,
                    markerfacecolor="white", linewidth=1.2,
                    label=f"LL = {ll} kN/m²")
        ax.text(0.03, 0.94, f"SDL = {dl} kN/m²", transform=ax.transAxes,
                fontsize=8, va="top",
                bbox=dict(boxstyle="square,pad=0.15", facecolor="white",
                          edgecolor="none"))
        # shorter panels: label every 2 kg/m2 and keep a 1 kg/m2 minor gridline,
        # so the value grid is unchanged but the labels do not crowd
        ax.yaxis.set_major_locator(MultipleLocator(2))
        ax.yaxis.set_minor_locator(MultipleLocator(1))
        ax.grid(True, which="major", color="0.80", linewidth=0.5)
        ax.grid(True, which="minor", color="0.90", linewidth=0.4)
        ax.set_ylabel("Steel rate (kg/m²)", fontsize=8)
        ax.tick_params(labelsize=7)
        span_axis(ax, minor_ticks=True)
        ax.set_ylim(*(ylim or family_ylim(x, [fcu])))
    axes[-1].set_xlabel("Span in the Y-direction (m)", fontsize=8)
    axes[0].set_title(f"$f_{{cu}}$ = {fcu} MPa,  X = {x}.0 m", fontsize=9)
    # One legend for the figure, in a single row beneath the axis. The live-load
    # styling is identical in all three panels, and at this (page-efficient) panel
    # height no in-axes corner stays clear of the curves in every family.
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=6.5,
               frameon=False, handlelength=2.2, columnspacing=1.4,
               borderaxespad=0.1)
    fig.tight_layout(h_pad=0.5, rect=(0, 0.035, 1, 1))
    out = os.path.join(OUTDIR, f"fig_curves_X{x}_fcu{fcu}.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def plot_study_plan():
    """Native replacement for the thesis study-plan crop (Fig. 3).

    The original crop carried lowercase unit typos ('kn/m2', 'Mpa') and labelled
    the varied dead load 'Dead'/'D' rather than the superimposed dead load (SDL)
    used consistently in the text and in Figs 4-6. This redraws the same 5x5 x 9 x 3
    factorial as a clean grayscale schematic with correct SI unit casing and 'SDL'.
    """
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    fig, ax = plt.subplots(figsize=(3.4, 3.4))
    ax.set_xlim(0, 10); ax.set_ylim(3.0, 12); ax.axis("off")

    def box(cx, cy, w, h, lines, fs=7.5, fc="white"):
        ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                     boxstyle="round,pad=0.08,rounding_size=0.18",
                     linewidth=1.1, edgecolor="black", facecolor=fc))
        ax.text(cx, cy, "\n".join(lines), ha="center", va="center", fontsize=fs)

    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                     mutation_scale=11, linewidth=1.1, color="black"))

    # three input factors across the top: equal boxes with a visible gap between
    # them (the old 3.4/2.6/3.0 widths overlapped and the middle box's text touched
    # its border), every line short enough for the 7 pt type to clear the edges
    tops = [(1.7, ["Span grid", "X = 6–10 m", "Y = 6–10 m", "(5 × 5 = 25)"]),
            (5.0, ["Load cases, kN/m²", "SDL = 2, 3, 4", "LL = 2, 3, 4", "(3 × 3 = 9)"]),
            (8.3, ["Concrete", "f$_{cu}$ = 30, 35,", "40 MPa", "(3)"])]
    for cx, lines in tops:
        box(cx, 10.6, 3.0, 2.0, lines, fs=7.0)

    # multiply-down into the model box; the product label sits right of the
    # right-hand arrow, clear of every arrow line
    for cx, _ in tops:
        arrow(cx, 9.6, 5.0, 7.9)
    ax.text(8.4, 8.7, "25 × 9 × 3", ha="center", va="center", fontsize=7.5, style="italic")
    box(5.0, 7.0, 7.6, 1.6, ["675 design models", "RAM Concept · ECP 203-2020 service limits",
                             "(+ ACI 318 flexural check, Sec. 2)"], fs=7.0, fc="0.93")

    arrow(5.0, 6.2, 5.0, 5.0)
    box(5.0, 4.1, 7.6, 1.5, ["Required (minimum passing)", "steel rate (kg/m²)"], fs=8.0, fc="0.86")

    fig.tight_layout(pad=0.3)
    out = os.path.join(OUTDIR, "fig_4_3_study_plan.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def plot_tornado():
    """Main-effect ranges: mean steel rate at each level of one
    parameter, averaged over all other cases; the bar is the range of those
    means across the parameter's studied span. Whole-grid, so it is robust to
    the non-monotonic span curves (a one-factor sweep at a single reference
    case would understate the span effect)."""
    import statistics as st

    cells = []
    for x in (6, 7, 8, 9, 10):
        for dl in LL:
            for ll in LL:
                for y in YS:
                    for f in (30, 35, 40):
                        cells.append((x, y, dl, ll, f,
                                      DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(f)]))

    def rng(key, levels):
        means = [st.mean([c[5] for c in cells if key(c) == lv]) for lv in levels]
        return max(means) - min(means)

    effects = [
        ("Total load (SDL + LL)\n4 → 8 kN/m²", rng(lambda c: c[2] + c[3], range(4, 9))),
        ("X-direction span\n6 → 10 m", rng(lambda c: c[0], (6, 7, 8, 9, 10))),
        ("Y-direction span\n6 → 10 m", rng(lambda c: c[1], (6, 7, 8, 9, 10))),
        ("Live load alone\n2 → 4 kN/m²", rng(lambda c: c[3], LL)),
        ("Superimposed dead alone\n2 → 4 kN/m²", rng(lambda c: c[2], LL)),
        ("Concrete strength f$_{cu}$\n30 → 40 MPa", rng(lambda c: c[4], (30, 35, 40))),
    ]
    effects.sort(key=lambda e: e[1])

    fig, ax = plt.subplots(figsize=(3.3, 2.9))
    labels = [e[0] for e in effects]
    vals = [e[1] for e in effects]
    bars = ax.barh(range(len(vals)), vals, height=0.62, color="0.55",
                   edgecolor="black", linewidth=0.8)
    for i, v in enumerate(vals):
        ax.text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=7.5)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Range of mean steel rate across the\nparameter's studied span (kg/m²)",
                  fontsize=7.5)
    ax.set_xlim(0, max(vals) * 1.18)
    ax.tick_params(labelsize=7)
    ax.grid(True, axis="x", color="0.85", linewidth=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(pad=0.4)
    out = os.path.join(OUTDIR, "fig_tornado.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def plot_design_chart():
    """One-page graphical estimator: contours of the steel rate over the (X, Y)
    span plane at the reference case (SDL = LL = 3 kN/m², fcu = 35 MPa), i.e.
    the exact grid values, with the regression-derived load and strength
    corrections printed beneath. The corrections are Eq. (1)'s load and strength
    terms, taken from analysis_extras.py (CHART_*), which also reports their
    accuracy: chart + its printed 2-dp corrections reproduce the full 675-case grid
    with a median error of 1.5% (95% within 7.8%; ptaid 1.1.0 grid)."""
    import numpy as np
    from analysis_extras import CHART_F5, CHART_W, CHART_WL

    xs = np.array([6, 7, 8, 9, 10], dtype=float)
    Z = np.array([[DATA[str(int(x))]["D3L3"][str(int(y))]["35"] for x in xs]
                  for y in xs])  # rows = Y, cols = X

    fig, ax = plt.subplots(figsize=(3.3, 3.55))
    levels = np.arange(3.0, 7.6, 0.5)
    cf = ax.contourf(xs, xs, Z, levels=levels, cmap="Greys", vmin=Z.min() - 1.2,
                     alpha=0.85, extend="neither")
    cs = ax.contour(xs, xs, Z, levels=levels, colors="black", linewidths=0.7)
    # label every whole kg/m2 only: labelling all 0.5 steps crowded the contours
    # and pushed labels onto the axes, where they were clipped mid-digit
    ax.clabel(cs, levels=[lv for lv in levels if lv % 1 == 0],
              inline=True, fontsize=6.5, fmt="%.1f", inline_spacing=3)
    # the grid-point dots on the frame (spans of 6 and 10 m) would be cut in half by
    # the axes clip, as the contours fill the frame exactly: drawn unclipped, on top
    ax.plot(*np.meshgrid(xs, xs), marker=".", color="black", markersize=2.5,
            linestyle="none", clip_on=False, zorder=3)
    ax.set_xlabel("Span in the X-direction (m)", fontsize=8)
    ax.set_ylabel("Span in the Y-direction (m)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.set_title("Steel rate (kg/m²) at SDL = LL = 3 kN/m², f$_{cu}$ = 35 MPa",
                 fontsize=7.5)
    ax.set_aspect("equal")
    fig.text(0.5, 0.075,
             f"Corrections:  +1 kN/m² total load: +({CHART_W:.2f} + {CHART_WL:.2f}·L$_{{max}}$) kg/m²"
             f"\n+5 MPa f$_{{cu}}$: −{abs(CHART_F5):.2f} kg/m²   (L$_{{max}}$ = longer span, m)",
             ha="center", fontsize=7, linespacing=1.5)
    fig.tight_layout(rect=(0, 0.10, 1, 1))
    out = os.path.join(OUTDIR, "fig_design_chart.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def _banded_record(x="9"):
    """Banded-Y masses (kg) at X = 9 m, fcu = 40 MPa, in the series layout of
    thesis_fig_data.json: preferably the recorded per-direction masses, else the
    digitised thesis chart."""
    per_dir = os.path.join(HERE, "data", "per_direction_masses_fcu40.json")
    if os.path.exists(per_dir):
        m = json.load(open(per_dir))["masses"][x]
        ys = sorted(next(iter(m.values())), key=float)
        return {"x_span_m": float(x), "fcu_mpa": 40, "y_spans_m": [float(y) for y in ys],
                "series": [{"sdl_kn_m2": int(c[1]), "ll_kn_m2": int(c[3]),
                            "kg": [m[c][y]["y_banded_kg"] for y in ys]} for c in m]}
    src = os.path.join(HERE, "thesis_fig_data.json")
    return json.load(open(src)) if os.path.exists(src) else None


def plot_banded_absolute():
    """Native replacement for the thesis's banded-quantity crop (Fig. 7).

    Values (ptaid 1.1.0 onwards) are the recorded banded-Y strand masses of the
    X = 9 m, fcu = 40 MPa models, from the released per-direction record
    data/per_direction_masses_fcu40.json (the working spreadsheet's Sheet1, which
    the first author confirmed as as-run RAM output, round 1, 3 Oct 2026). Before
    that record was released, the figure was re-plotted from `thesis_fig_data.json`,
    recovered from the vector geometry of the thesis chart (Fig. 5.22) by
    `digitize_thesis_fig.py`; those readings sit 2-6 kg (0.1-4.3%) below the
    recorded masses (a chart-calibration offset) and remain the fallback when the
    per-direction record is absent.

    Two deliberate changes from the crop it replaces. The value axis stops just
    above the largest plotted quantity instead of running to 4500 kg, so the
    curves use the full height. And the nine legend entries collapse to the six
    curves actually drawn: the dead/live interchange pairs coincide exactly here,
    which the original chart hid by overplotting them.
    """
    rec = _banded_record()
    if rec is None:
        print("skip banded figure: neither data/per_direction_masses_fcu40.json nor "
              "thesis_fig_data.json is present")
        return None
    ys = rec["y_spans_m"]
    by_case = {(s["sdl_kn_m2"], s["ll_kn_m2"]): s["kg"] for s in rec["series"]}
    # the six-curve legend below relies on the interchange pairs coinciding exactly
    for a, b in ((2, 3), (2, 4), (3, 4)):
        assert by_case[(a, b)] == by_case[(b, a)], f"pair {a}/{b} no longer coincides"

    # one entry per DISTINCT curve; interchange pairs are named in the label
    CURVES = [((2, 2), "2 + 2", "-", "D"),
              ((2, 3), "2 + 3  (= 3 + 2)", "--", "s"),
              ((2, 4), "2 + 4  (= 4 + 2)", "-.", "^"),
              ((3, 3), "3 + 3", ":", "o"),
              ((3, 4), "3 + 4  (= 4 + 3)", "-", "v"),
              ((4, 4), "4 + 4", "--", "*")]

    fig, ax = plt.subplots(figsize=(3.3, 3.0))
    for case, lab, ls, mk in CURVES:
        ax.plot(ys, by_case[case], ls, marker=mk, color="black", markersize=4.2,
                markerfacecolor="white", linewidth=1.1, label=lab)
    top = max(max(s["kg"]) for s in rec["series"])
    ax.set_ylim(0, top * 1.03)
    ax.yaxis.set_major_locator(MultipleLocator(500))
    ax.grid(True, color="0.85", linewidth=0.5)
    span_axis(ax)                                     # models exist only at whole metres
    ax.set_xlabel("Span in the Y-direction (m)", fontsize=8)
    ax.set_ylabel("Banded prestressing steel (kg)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.set_title(f"$f_{{cu}}$ = {rec['fcu_mpa']} MPa,  X = {rec['x_span_m']} m"
                 f"  ({PANEL_NOTE})", fontsize=8)
    ax.legend(fontsize=6.3, loc="upper left", framealpha=0.9, handlelength=2.6,
              borderpad=0.3, labelspacing=0.3,
              title="SDL + LL (kN/m²)", title_fontsize=6.5)
    fig.tight_layout()
    out = os.path.join(OUTDIR, "fig_banded_absolute_X9.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


PANEL_NOTE = "3 × 3 panels"


if __name__ == "__main__":
    # Figs 5 and 10 are the same X = 8 m family at 30 and 40 MPa and the paper
    # invites the reader to compare them directly, so they must share one value
    # axis covering both grades -- otherwise each autoscales and the concrete-grade
    # effect the pair exists to show is scaled away.
    X8_YLIM = family_ylim(8, [30, 40])
    for x in (6, 8, 10):
        print("wrote", plot_family(x, ylim=X8_YLIM if x == 8 else None))
    # strength-comparison figure for the appendix: same X = 8.0 m family at 40 MPa,
    # to sit beside the 30 MPa Fig. 5 and show the marginal effect of concrete grade
    print("wrote", plot_family(8, fcu=40, ylim=X8_YLIM))
    print("wrote", plot_study_plan())
    print("wrote", plot_tornado())
    print("wrote", plot_design_chart())
    print("wrote", plot_banded_absolute())

#!/usr/bin/env python3
"""Figures of the 8-page proceedings paper (paper/build_proceedings.py), from data.json.

    python3 paper/proceedings_figures.py    -> paper/figures/proc_{system,curves,effects}.png
"""
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "software"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib.ticker import MultipleLocator
import numpy as np
from plot_curves import DATA, LL, STYLE, YS
from analysis_extras import CHART_F5, CHART_W, CHART_WL

FIGS = os.path.join(HERE, "figures")
FULL, BODY = 7.2, 5.45          # inches: full text width, body column of the template
plt.rcParams.update({"font.family": "serif", "font.serif": ["P052", "Palatino Linotype", "DejaVu Serif"],
                     "mathtext.fontset": "custom", "mathtext.rm": "P052", "mathtext.it": "P052:italic",
                     "font.size": 8, "axes.linewidth": 0.7, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5})


def save(fig, name):
    out = os.path.join(FIGS, name)
    fig.savefig(out, dpi=400, metadata={"Software": None})
    plt.close(fig)
    print("saved:", os.path.normpath(out))


def system():
    """Schematic of the parametric system: plan (3 x 3 panels) and section at an interior column."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(BODY, 2.35), gridspec_kw=dict(width_ratios=(1, 1.32)))
    X, Y, L = 9.0, 7.0, 9.0
    c, d = 0.5, L / 3
    a.add_patch(Rectangle((-c / 2, -c / 2), 3 * X + c, 3 * Y + c, fc="white", ec="black", lw=0.9))
    for i in range(4):
        for j in range(4):
            x0, x1 = max(i * X - d / 2, -c / 2), min(i * X + d / 2, 3 * X + c / 2)
            y0, y1 = max(j * Y - d / 2, -c / 2), min(j * Y + d / 2, 3 * Y + c / 2)
            a.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="0.85", ec="0.45", lw=0.5))
    for y in np.linspace(0.9, 3 * Y - 0.9, 13):
        a.plot([-c / 2, 3 * X + c / 2], [y, y], color="0.35", lw=0.45)
    for i in range(4):
        for off in (-0.5, 0, 0.5):
            x = min(max(i * X + off, 0.0), 3 * X)
            a.plot([x, x], [-c / 2, 3 * Y + c / 2], color="black", lw=0.9, ls=(0, (4, 1.5)))
        for j in range(4):
            a.add_patch(Rectangle((i * X - .35, j * Y - .35), .7, .7, fc="black", zorder=5))
    kw = dict(arrowprops=dict(arrowstyle="<->", lw=0.6, shrinkA=0, shrinkB=0))
    a.annotate("", (X, -2), (2 * X, -2), **kw); a.text(1.5 * X, -2.5, "X", ha="center", va="top", style="italic")
    a.annotate("", (-2, Y), (-2, 2 * Y), **kw); a.text(-2.6, 1.5 * Y, "Y", ha="right", va="center", style="italic")
    a.set_xlim(-4.6, 28.2); a.set_ylim(-5.2, 22.2); a.set_aspect("equal"); a.axis("off")
    

    # section, not to scale: drop panel under the slab, column, dimensions
    t, e = 1.0, 1 / 3
    b.add_patch(Polygon([(0, t), (10, t), (10, 0), (6.7, 0), (6.7, -e), (3.3, -e), (3.3, 0), (0, 0)],
                        fc="0.88", ec="black", lw=0.9))
    b.add_patch(Rectangle((4.6, -2.0), 0.8, 2.0 - e, fc="0.88", ec="black", lw=0.9))
    xs = np.linspace(0, 10, 200)
    b.plot(xs, 0.8 - 0.62 * np.clip(np.abs(xs - 5) / 5, 0, 1) ** 1.6, color="black", lw=1, ls=(0, (4, 1.5)))
    b.text(8.1, 1.13, "draped tendon", ha="center", va="bottom", fontsize=7.5)
    b.annotate("", (8.1, 0.46), (8.1, 1.12), arrowprops=dict(arrowstyle="->", lw=0.5))
    for x, y0, y1, s in ((1.2, 0, t, "$t$"), (2.6, -e, 0, "$t$/3")):
        b.annotate("", (x, y0), (x, y1), **kw)
    b.text(1.4, 0.72, "$t$", va="center"); b.text(2.4, -0.19, "$t$/3", ha="right", va="center")
    b.plot([2.3, 3.3], [-e, -e], color="0.5", lw=0.4)
    b.annotate("", (3.3, -0.62), (6.7, -0.62), **kw)
    b.text(3.95, -0.70, "$L$$_{max}$/3", ha="center", va="top")
    b.annotate("", (4.6, -1.62), (5.4, -1.62), **kw); b.text(5.6, -1.62, "500 mm", va="center")
    b.set_xlim(-0.2, 10.2); b.set_ylim(-2.15, 1.75); b.axis("off")
    for ax, s in ((a, "(a) Plan"), (b, "(b) Section at a column (not to scale)")):
        ax.annotate(s, (0.5, 0.97), xycoords=("axes fraction", "figure fraction"), ha="center", va="top", fontsize=8.5)
    fig.subplots_adjust(left=0.0, right=0.98, top=0.91, bottom=0.0, wspace=0.05)
    save(fig, "proc_system.png")


def curves():
    """Rate against the Y span: X = 6, 8, 10 m (columns) x SDL (rows), fcu = 30 MPa."""
    fig, axs = plt.subplots(3, 3, figsize=(FULL, 4.35), sharex=True, sharey=True)
    for j, x in enumerate((6, 8, 10)):
        for i, dl in enumerate((2, 3, 4)):
            ax = axs[i, j]
            for ll in LL:
                ls, mk = STYLE[ll]
                ax.plot(YS, [DATA[str(x)][f"D{dl}L{ll}"][str(y)]["30"] for y in YS], ls, marker=mk, ms=4,
                        color="black", mfc="white", lw=1.1, label=f"LL = {ll} kN/m²", clip_on=False)
            if x == 10:     # the flagged cell
                v = [DATA["10"][f"D{dl}L{ll}"]["6"]["30"] for ll in LL]
                ax.add_patch(Rectangle((5.86, min(v) - .55), .28, max(v) - min(v) + 1.1, fc="none", ec="0.35",
                                       lw=0.8, ls=":"))
            ax.set_xlim(5.75, 10.2); ax.set_ylim(1.5, 9.9)
            ax.yaxis.set_major_locator(MultipleLocator(2)); ax.yaxis.set_minor_locator(MultipleLocator(1))
            ax.xaxis.set_major_locator(MultipleLocator(1))
            ax.grid(True, which="major", color="0.82", lw=0.5); ax.grid(True, which="minor", color="0.91", lw=0.4)
            ax.text(0.97, 0.06, f"SDL = {dl} kN/m²", transform=ax.transAxes, ha="right", fontsize=8)
            if i == 0: ax.set_title(f"$X$ = {x} m", fontsize=9)
            if i == 2: ax.set_xlabel("Span $Y$ (m)")
            if j == 0: ax.set_ylabel("$q$ (kg/m²)")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, handlelength=3, fontsize=8)
    fig.tight_layout(h_pad=0.5, w_pad=0.6, rect=(0, 0.045, 1, 1), pad=0.3)
    save(fig, "proc_curves.png")


def effects():
    """(a) whole-grid main-effect ranges; (b) design chart at SDL = LL = 3, fcu = 35."""
    cells = [(x, y, dl, ll, f, DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(f)])
             for x in YS for y in YS for dl in LL for ll in LL for f in (30, 35, 40)]

    def rng(key):
        g = {}
        for c in cells: g.setdefault(key(c), []).append(c[5])
        m = [st.mean(v) for v in g.values()]
        return max(m) - min(m)
    eff = sorted([("SDL + LL\n4–8 kN/m²", rng(lambda c: c[2] + c[3])), ("$X$ span\n6–10 m", rng(lambda c: c[0])),
                  ("$Y$ span\n6–10 m", rng(lambda c: c[1])), ("LL alone\n2–4 kN/m²", rng(lambda c: c[3])),
                  ("SDL alone\n2–4 kN/m²", rng(lambda c: c[2])),
                  ("$f$$_{cu}$\n30–40 MPa", rng(lambda c: c[4]))], key=lambda e: e[1])
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 3.0), gridspec_kw=dict(width_ratios=(1, 1.02)))
    a.barh(range(6), [e[1] for e in eff], height=0.6, color="0.6", ec="black", lw=0.7)
    for i, (_, v) in enumerate(eff): a.text(v + .05, i, f"{v:.2f}", va="center")
    a.set_yticks(range(6), [e[0] for e in eff]); a.set_xlim(0, 3.1)
    a.set_xlabel("Range of mean $q$ (kg/m²)"); a.set_title("(a) Main effects over the whole grid", fontsize=8.5)
    a.spines[["top", "right"]].set_visible(False)
    s = np.array(YS, float)
    Z = np.array([[DATA[str(x)]["D3L3"][str(y)]["35"] for x in YS] for y in YS])
    lv = np.arange(3.0, 7.6, 0.5)
    b.contourf(s, s, Z, levels=lv, cmap="Greys", vmin=Z.min() - 1.2, vmax=Z.max() + 2.2)
    cs = b.contour(s, s, Z, levels=lv, colors="black", linewidths=0.7)
    b.clabel(cs, inline=True, fontsize=7, fmt="%.1f", inline_spacing=2, manual=[
        (6.95, 6.1), (6.75, 6.8), (7.0, 8.3), (7.55, 7.7), (8.7, 7.55), (9.4, 8.0), (9.5, 8.65), (9.3, 9.1)])
    b.plot(*np.meshgrid(s, s), marker=".", color="black", ms=3, ls="none", clip_on=False, zorder=3)
    b.set_aspect("equal"); b.set_xlabel("Span $X$ (m)"); b.set_ylabel("Span $Y$ (m)")
    b.xaxis.set_major_locator(MultipleLocator(1)); b.yaxis.set_major_locator(MultipleLocator(1))
    b.set_title("(b) $q$ (kg/m²), SDL = LL = 3 kN/m², $f$$_{cu}$ = 35 MPa", fontsize=8.5)
    assert (round(CHART_W, 2), round(CHART_WL, 2), round(CHART_F5, 2)) == (0.49, 0.02, -0.19)   # caption text
    fig.tight_layout(pad=0.3, w_pad=1.2)
    save(fig, "proc_effects.png")


if __name__ == "__main__":
    system(); curves(); effects()

#!/usr/bin/env python3
"""Re-plot the design-aid curve figures natively from the extracted grid.

Replaces the PDF-cropped thesis charts (which carried a truncated axis label and
low resolution) with clean, grayscale-safe vector-quality PNGs generated from
ptaid/data.json — the same 675-case grid that reproduces the thesis tables
exactly. One figure per fixed X-span (6, 8, 10 m) at fcu = 30 MPa; three stacked
panels per figure (SDL = 2, 3, 4 kN/m²), each showing the live-load family.

Run from the repo root:  python3 software/plot_curves.py
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "ptaid", "data.json")))
OUTDIR = os.path.join(HERE, "..", "paper", "figures")

YS = [6, 7, 8, 9, 10]
LL = [2, 3, 4]
# grayscale-safe: distinct line style + marker per live-load level
STYLE = {2: ("-", "D"), 3: ("-.", "s"), 4: ("--", "^")}


def plot_family(x, fcu=30):
    fig, axes = plt.subplots(3, 1, figsize=(3.3, 6.4), sharex=True)
    for ax, dl in zip(axes, (2, 3, 4)):
        for ll in LL:
            rates = [DATA[str(x)][f"D{dl}L{ll}"][str(y)][str(fcu)] for y in YS]
            ls, mk = STYLE[ll]
            ax.plot(YS, rates, ls, marker=mk, color="black", markersize=4.5,
                    markerfacecolor="white", linewidth=1.2,
                    label=f"LL = {ll} kN/m²")
        ax.text(0.03, 0.9, f"SDL = {dl} kN/m²", transform=ax.transAxes,
                fontsize=8, va="top")
        ax.grid(True, which="both", color="0.85", linewidth=0.5)
        ax.yaxis.set_major_locator(MultipleLocator(1))
        ax.set_ylabel("Steel rate (kg/m²)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.set_xlim(6, 10)
        ax.legend(fontsize=6.5, loc="lower right", framealpha=0.9,
                  handlelength=2.4, borderpad=0.3)
    axes[-1].set_xlabel("Span in the Y-direction (m)", fontsize=8)
    axes[0].set_title(f"$f_{{cu}}$ = {fcu} MPa,  X = {x}.0 m", fontsize=9)
    fig.tight_layout(h_pad=0.6)
    out = os.path.join(OUTDIR, f"fig_curves_X{x}_fcu{fcu}.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


if __name__ == "__main__":
    for x in (6, 8, 10):
        print("wrote", plot_family(x))
    # strength-comparison figure for the appendix: same X = 8.0 m family at 40 MPa,
    # to sit beside the 30 MPa Fig. 5 and show the marginal effect of concrete grade
    print("wrote", plot_family(8, fcu=40))

#!/usr/bin/env python3
"""Regenerate data/per_direction_masses_fcu40.json from the working spreadsheet (provenance).

The first author's working spreadsheet ("Hatem Kotb Thesis data.xlsx", Sheet1) records,
beneath each model row, an 'x' row and a 'y' row: the strand mass (kg) of the uniform
tendons running in X and of the banded tendons running in Y, for the whole 3 x 3-panel
model, at fcu = 40 MPa, for X = 7-10 m and Y = 6-10 m (X = 6 m has no such rows). The
first author confirmed these as as-run RAM Concept output and Sheet1 as the master record
of the study (author query form, round 1, Q05(b)/(c), 3 Oct 2026).

This script copies those 180 records verbatim, and records alongside them the area-basis
check (x + y) / (q x 3X x 3Y) against the released grid rate q (ptaid/data.json). It reads
the spreadsheet through paper/source_checks.workbook_sheet1(), the repository's one reader
of that file. The spreadsheet is not distributed in this repository, so
there this script documents provenance and cannot be re-run (like extract_data.py, which
needs the thesis PDF).

Run from the repo root:  python3 software/extract_per_direction.py
"""
import json
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GRID_PATH = os.path.join(HERE, "ptaid", "data.json")
OUT = os.path.join(HERE, "data", "per_direction_masses_fcu40.json")

CASES = ["D2L2", "D2L3", "D2L4", "D3L2", "D3L3", "D3L4", "D4L2", "D4L3", "D4L4"]
X_SPANS = (7, 8, 9, 10)
Y_SPANS = (6, 7, 8, 9, 10)
DEVIATION = 0.05     # report cells whose mass record and rate disagree by more than 5%


def ratio_check(masses: dict, grid: dict) -> dict:
    """(x + y) / (q x 3X x 3Y) for every recorded cell; q = the fcu 40 MPa grid rate.

    Shared with the test suite so the metadata stored in the JSON is re-derived, not
    trusted.
    """
    ratios, dev = [], []
    for xk, cases in masses.items():
        for case, ys in cases.items():
            for yk, m in ys.items():
                q = grid[xk][case][yk]["40"]
                r = (m["x_uniform_kg"] + m["y_banded_kg"]) / (q * 9 * int(xk) * int(yk))
                ratios.append(r)
                if abs(r - 1) > DEVIATION:
                    dev.append({"X_m": int(xk), "Y_m": int(yk), "case": case,
                                "ratio": round(r, 4), "rate_kg_m2": q,
                                "mass_implied_rate_kg_m2": round(r * q, 2)})
    dev.sort(key=lambda d: (d["X_m"], d["Y_m"], CASES.index(d["case"])))
    return {"n": len(ratios), "median": round(st.median(ratios), 4),
            "mean": round(st.mean(ratios), 4), "deviating": dev}


def main():
    sys.path.insert(0, os.path.join(ROOT, "paper"))
    from source_checks import workbook_sheet1   # needs the (undistributed) workbook

    _, raw = workbook_sheet1()
    assert sorted(raw) == [(x, y) for x in X_SPANS for y in Y_SPANS], sorted(raw)
    masses = {}
    for x in X_SPANS:
        masses[str(x)] = {}
        for i, case in enumerate(CASES):
            masses[str(x)][case] = {}
            for y in Y_SPANS:
                xs, ys = raw[(x, y)]
                assert xs[i] > 0 and ys[i] > 0, (x, y, case)
                masses[str(x)][case][str(y)] = {"x_uniform_kg": xs[i], "y_banded_kg": ys[i]}

    with open(GRID_PATH) as f:
        grid = json.load(f)
    chk = ratio_check(masses, grid)
    assert chk["n"] == 180, chk["n"]

    meta = {
        "title": "Per-direction prestressing-strand masses of the 3 x 3-panel RAM Concept "
                 "models, fcu = 40 MPa",
        "quantity": "strand mass of the whole 3 x 3-panel model, split by tendon direction",
        "units": "kg",
        "fields": {
            "x_uniform_kg": "strands of the uniformly distributed tendons running in the "
                            "X direction (parallel to the X span)",
            "y_banded_kg": "strands of the banded tendons running in the Y direction "
                           "(banded over the column lines parallel to the Y span)",
        },
        "keys": "masses[X][case][Y], X and Y in m (as strings), case 'DdLl' = superimposed "
                "dead load d kN/m2 and live load l kN/m2 -- the same keys as ptaid/data.json",
        "fcu_MPa": 40,
        "coverage": "X = 7-10 m, Y = 6-10 m, all 9 load cases: 180 cells",
        "not_covered": "X = 6 m (the spreadsheet holds no per-direction record for it) and "
                       "fcu = 30 and 35 MPa",
        "relation_to_rate": "per-direction rate (kg/m2) = mass / (3X x 3Y); the total rate "
                            "q in ptaid/data.json is (x + y) / (3X x 3Y)",
        "source": "the first author's working spreadsheet (Sheet1, the 'x' and 'y' rows "
                  "beneath each model row; values copied verbatim). The spreadsheet itself is "
                  "not distributed.",
        "confirmation": "confirmed by the first author (H. M. Kotb) as as-run RAM Concept "
                        "output, with Sheet1 as the master record of the study (author query "
                        "form, round 1, 3 Oct 2026)",
        "area_basis_check": {
            "definition": "(x_uniform_kg + y_banded_kg) / (q x 3X x 3Y), q = the fcu = 40 MPa "
                          "rate of the same cell in ptaid/data.json (ptaid 1.1.0)",
            "n": chk["n"],
            "median": chk["median"],
            "mean": chk["mean"],
            "cells_deviating_more_than_5_percent": chk["deviating"],
            "note": "In these cells the mass record and the rate recorded for the same model "
                    "disagree by more than 5%; the cause is not established, so the "
                    "per-direction split there is uncertain. Against the ptaid 1.0.0 grid (the "
                    "printed thesis values apart from its one correction, at 9 x 6 m) 13 cells "
                    "deviated: the four others were "
                    "X x Y = 8 x 9 m SDL/LL 2/4 and 4/2 and 10 x 6 m SDL/LL 3/4 and 4/3, whose "
                    "printed 40 MPa rates were replaced in 1.1.0 by the as-run values, which "
                    "these masses match.",
            "corrected_and_retained_cells": "Of the six 40 MPa rates corrected in ptaid 1.1.0, "
                    "five agree with these masses to within 0.2% (7 x 9 m SDL/LL 3/3; 8 x 9 m "
                    "2/4 and 4/2; 10 x 6 m 3/4 and 4/3); the sixth, 10 x 7 m SDL/LL 4/4 "
                    "(5.26 kg/m2), does not (masses imply 4.55 kg/m2; listed above). At "
                    "10 x 6 m SDL/LL 2/4, where the first author identified the printed 4.83 "
                    "kg/m2 as the as-run value (Sheet1 records 4.92), the masses imply "
                    "4.93 kg/m2 (2.0% above the released rate, below the 5% threshold); the "
                    "same masses and the same 2.0% apply at 4/2.",
        },
        "caveats": [
            "Masses only: the effective prestress, the tendon count and the tendon profile "
            "are not recorded, so a per-direction average precompression (P/A) can only be "
            "estimated under an assumed effective stress.",
            "Recorded at fcu = 40 MPa only.",
            "The X = 10 m / Y = 6 m cell departs markedly from load-balancing expectation "
            "(see the paper); its masses are released as recorded.",
        ],
    }
    out = {"_meta": meta, "masses": masses}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(f"wrote {OUT}: {chk['n']} cells; (x + y) / (q x 3X x 3Y) median {chk['median']}, "
          f"mean {chk['mean']}; {len(chk['deviating'])} cells deviate by more than 5%")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Regenerate ptaid/data.json from the thesis PDF (provenance script).

Parses thesis Tables 5.2–5.6 (pages 85–105 of 'Hatem Kotb Thesis.pdf', 0-indexed
84/89/94/99/104): for each fixed X-span family, 9 load-case blocks of 5 rows
(Y = 6..10 m) with slab thickness and steel rates at fcu = 30/35/40 MPa.

The thesis PDF is not distributed; place it at the repo root to run this.
Run from the repo root:  python3 software/extract_data.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, "..", "Hatem Kotb Thesis.pdf")
OUT = os.path.join(HERE, "ptaid", "data.json")

PAGES = {6: 84, 7: 89, 8: 94, 9: 99, 10: 104}
CASES = [(2, 2), (2, 3), (2, 4), (3, 2), (3, 3), (3, 4), (4, 2), (4, 3), (4, 4)]

# Documented source corrections applied after parsing, as
#     (X, "DdLl", Y, fcu): (value printed in the thesis table, as-run RAM value), kg/m2.
# The parser must find exactly the printed value before the as-run value replaces it,
# so a re-issued thesis PDF (or a mis-parse) fails loudly here instead of being
# silently overridden.
#
# Thesis Table 5.5 (X = 9) prints the fcu = 40 MPa rate for load case D3L3 at Y = 6 m
# as 4.58, which is physically inconsistent for this workflow: steel demand must not
# rise as concrete strength increases, and the 35 MPa value for the same cell is 3.77.
# The correct as-run RAM value is 3.40, confirmed by the author (H. Kotb, Jul 2026) from
# the workbook (Sheet1). We do NOT infer it from the equal-total-load cases (D2L4/D4L2 =
# 3.56), because dead and live carry different load factors and are not strictly
# interchangeable.
#
# The remaining twelve entries (ptaid 1.1.0) come from the first author's round-1 reply
# to the author query form (Q05, 3 Oct 2026). He identified Sheet1 of the working spreadsheet as the master
# record of the study (the other sheets were pasted from it) and, cell by cell, named the
# as-run RAM value for the 13 cells where Sheet1 and the printed thesis tables differ:
# Sheet1 holds the as-run value in these 12, which therefore replace the printed values.
# In the 13th cell, X=10, D2L4, Y=6, fcu=40, he named the PRINTED 4.83 (Sheet1 4.92) as
# the as-run value, so it is deliberately NOT overridden. The sub-precision Sheet1
# differences at X=10, Y=9/10 (<= 0.005 kg/m2) are rounding, not corrections, and are
# left as printed.
KNOWN_CORRECTIONS = {
    ("9", "D3L3", "6", "40"): (4.58, 3.40),    # Jul 2026, Sheet1
    ("6", "D2L3", "6", "30"): (3.25, 3.27),    # round 1, Q05 (3 Oct 2026), Sheet1
    ("6", "D2L4", "6", "30"): (3.69, 3.71),
    ("7", "D3L3", "9", "40"): (4.29, 4.37),
    ("8", "D2L4", "9", "30"): (5.23, 5.62),
    ("8", "D2L4", "9", "35"): (5.12, 5.50),
    ("8", "D2L4", "9", "40"): (4.95, 5.31),
    ("8", "D4L2", "9", "30"): (5.23, 5.62),
    ("8", "D4L2", "9", "35"): (5.12, 5.50),
    ("8", "D4L2", "9", "40"): (4.95, 5.31),
    ("10", "D3L4", "6", "40"): (5.36, 5.63),
    ("10", "D4L3", "6", "40"): (5.36, 5.63),
    ("10", "D4L4", "7", "40"): (5.31, 5.26),
}


def parse_page(doc, pno):
    rows = {}
    for w in doc[pno].get_text("words"):
        y = round(w[1] / 6) * 6
        rows.setdefault(y, []).append((w[0], w[4]))
    data_rows = []
    for y in sorted(rows):
        toks = [t for _, t in sorted(rows[y])]
        nums = [float(t.replace(",", "")) for t in toks
                if re.fullmatch(r"\d+(\.\d+)?", t.replace(",", ""))]
        # data row signature: model, Y(6-10), thickness(mm), rate30, rate35, rate40
        if len(nums) == 6 and nums[1] in (6, 7, 8, 9, 10) and 100 <= nums[2] <= 400:
            data_rows.append(nums)
    return data_rows


def main():
    import fitz   # PyMuPDF; imported here so KNOWN_CORRECTIONS is importable without it

    doc = fitz.open(PDF)
    dataset = {}
    for x, pno in PAGES.items():
        rows = parse_page(doc, pno)
        assert len(rows) == 45, f"X={x}: expected 45 rows, got {len(rows)}"
        dataset[str(x)] = {}
        for i, (dl, ll) in enumerate(CASES):
            block = rows[i * 5:(i + 1) * 5]
            assert [r[1] for r in block] == [6, 7, 8, 9, 10]
            dataset[str(x)][f"D{dl}L{ll}"] = {
                str(int(r[1])): {"t_mm": int(r[2]), "30": r[3], "35": r[4], "40": r[5]}
                for r in block
            }
    # Replace the printed values by the confirmed as-run values before the sanity guards.
    for (x, case, y, f), (printed, as_run) in KNOWN_CORRECTIONS.items():
        assert dataset[x][case][y][f] == printed, \
            f"correction {(x, case, y, f)}: parsed {dataset[x][case][y][f]}, expected the printed " \
            f"{printed} — thesis PDF changed or mis-parsed; review KNOWN_CORRECTIONS"
        dataset[x][case][y][f] = as_run

    # Sanity guards so a layout/font change in a future PDF fails loudly here
    # rather than silently emitting wrong numbers. Plausible ECP-203 PT rates for
    # this parameter space sit well within 1.5–10.5 kg/m2; thicknesses 120–320 mm.
    rates, thicks = [], []
    for xv in dataset.values():
        for c in xv.values():
            for yv in c.values():
                thicks.append(yv["t_mm"])
                rates += [yv["30"], yv["35"], yv["40"]]
    assert len(rates) == 675, f"expected 675 rates, got {len(rates)}"
    assert all(1.5 <= r <= 10.5 for r in rates), \
        f"steel rate outside plausible range [{min(rates)}, {max(rates)}] — check PDF parse"
    assert all(120 <= t <= 320 for t in thicks), \
        f"slab thickness outside plausible range [{min(thicks)}, {max(thicks)}] — check PDF parse"
    # Higher strength lowers steel demand, so after the documented corrections every
    # cell must be non-increasing across fcu = 30 -> 35 -> 40. This catches a swapped
    # column order or a mis-parsed digit (e.g. the corrected D3L3 4.58 typo) loudly.
    for xk, xv in dataset.items():
        for ck, c in xv.items():
            for yk, yv in c.items():
                assert yv["30"] >= yv["35"] >= yv["40"], \
                    f"steel rate not decreasing with fcu at X={xk} {ck} Y={yk}: " \
                    f'{yv["30"]}/{yv["35"]}/{yv["40"]} — check parse or add a correction'

    with open(OUT, "w") as f:
        json.dump(dataset, f, indent=1)
    print(f"wrote {OUT}: {len(rates)} steel-rate values (expected 675), all sanity checks passed")


if __name__ == "__main__":
    main()

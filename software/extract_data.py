#!/usr/bin/env python3
"""Regenerate ptaid/data.json from the thesis PDF (provenance script).

Parses thesis Tables 5.2–5.6 (pages 85–105 of 'Hatem Kotb Thesis.pdf', 0-indexed
84/89/94/99/104): for each fixed X-span family, 9 load-case blocks of 5 rows
(Y = 6..10 m) with slab thickness and steel rates at fcu = 30/35/40 MPa.

Run from the repo root:  python3 software/extract_data.py
"""
import json
import os
import re

import fitz

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, "..", "Hatem Kotb Thesis.pdf")
OUT = os.path.join(HERE, "ptaid", "data.json")

PAGES = {6: 84, 7: 89, 8: 94, 9: 99, 10: 104}
CASES = [(2, 2), (2, 3), (2, 4), (3, 2), (3, 3), (3, 4), (4, 2), (4, 3), (4, 4)]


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
    # Higher strength lowers steel demand only weakly, so individual cases can
    # invert; the *average* trend must still decrease with fcu (catches a swapped
    # 30/35/40 column order without failing on the real data's minor inversions).
    def _mean(k):
        vs = [yv[k] for xv in dataset.values() for c in xv.values() for yv in c.values()]
        return sum(vs) / len(vs)
    assert _mean("30") > _mean("35") > _mean("40"), \
        "mean steel rate not decreasing with fcu — check the 30/35/40 column order"

    with open(OUT, "w") as f:
        json.dump(dataset, f, indent=1)
    print(f"wrote {OUT}: {len(rates)} steel-rate values (expected 675), all sanity checks passed")


if __name__ == "__main__":
    main()

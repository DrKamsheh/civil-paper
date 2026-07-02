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
    with open(OUT, "w") as f:
        json.dump(dataset, f, indent=1)
    n = sum(1 for xv in dataset.values() for c in xv.values() for yv in c.values()
            for k in yv if k in ("30", "35", "40"))
    print(f"wrote {OUT}: {n} steel-rate values (expected 675)")


if __name__ == "__main__":
    main()

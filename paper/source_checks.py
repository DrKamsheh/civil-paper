#!/usr/bin/env python3
"""Source-record checks behind the paper's provenance and comparison statements.

Everything here reads source records that are NOT distributed in this repository: the
first author's thesis PDF, his working spreadsheet, and Sadek's (2022) thesis. To run it,
place them at the paths given by THESIS_PDF, WORKBOOK and SADEK_PDF below. The grid-only statistics live in
software/analysis_extras.py; this script covers the cross-checks that need those
external records. No third-party dependency beyond PyMuPDF (already required for
figure extraction); the .xlsx is read with the standard library (zipfile + XML).

    python3 paper/source_checks.py            # all sections
    python3 paper/source_checks.py sadek      # one section by name

Sections
  table35    thesis Table 3.5 (the "RAM vs ADAPT" table): its ADAPT column equals
             Sadek's (2022) published ADAPT Builder rates, and its RAM column equals
             the released grid x 1.04 (D2L2) / x 1.02 (D2L3, D3L3)
  sadek      present grid vs Sadek (2022) over every overlapping cell
             (X, Y in 8-10 m; SDL/LL 2/2, 2/3, 3/2, 3/3; fcu 30-40)
  workbook   per-direction tendon masses recorded in the working spreadsheet
             (Sheet1 'x'/'y' rows, fcu = 40 MPa, X = 7-10 m): area basis of the
             kg/m2 rate, per-direction rates, implied average precompression
  research   ptaid research-mode extrapolation vs Sadek's 11-12 m results scaled by
             the 8-10 m overlap ratio, and vs the unpublished X=10 / Y=11 workbook row
"""
import json
import os
import re
import statistics as st
import sys
import zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "software"))

GRID = json.load(open(os.path.join(ROOT, "software", "ptaid", "data.json")))
THESIS_PDF = os.path.join(ROOT, "Hatem Kotb Thesis.pdf")
SADEK_PDF = os.path.join(ROOT, "sadek", "Sadek_2022_thesis_compressed-1.pdf")
WORKBOOK = os.path.join(ROOT, "Hatem Kotb Thesis data.xlsx")

LC = ["D2L2", "D2L3", "D2L4", "D3L2", "D3L3", "D3L4", "D4L2", "D4L3", "D4L4"]
STRAND_KG_M = 98.7e-6 * 7850.0      # 12.7 mm seven-wire strand: 98.7 mm2 -> 0.775 kg/m


def g(x, y, lc, f):
    return GRID[str(x)][lc][str(y)][str(f)]


def pct(a):
    return f"{100 * a:.1f}%"


# ---------------------------------------------------------------- Sadek tables
def sadek_tables():
    """{(dl, ll, X, Y): (t_mm, [r30, r35, r40])} parsed from Sadek (2022) Tables 5.3-5.7."""
    import pymupdf
    doc = pymupdf.open(SADEK_PDF)
    recs = {}
    for p in range(140, 185):
        t = doc[p].get_text()
        m = re.search(r"For Load Case no \((\d+)\.0\)\s*D\.L \+ L\.L = ([\d.]+) \+ ([\d.]+)", t)
        if not m:
            continue
        dl, ll = float(m.group(2)), float(m.group(3))
        body = t[t.find("40.0", m.end()) + 4:]
        nums = [float(z) for z in re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", body)]
        i, X = 0, None
        while len(nums) - i >= 5:
            if len(nums) - i >= 6 and nums[i + 3] >= 100:      # model no., X, Y, t, 3 rates
                X, Y, th, v = nums[i + 1], nums[i + 2], nums[i + 3], nums[i + 4:i + 7]
                i += 7
            elif nums[i + 2] >= 100:                              # model no., Y, t, 3 rates
                Y, th, v = nums[i + 1], nums[i + 2], nums[i + 3:i + 6]
                i += 6
            else:
                break
            recs[(dl, ll, X, Y)] = (th, v)
    return recs


def section_table35():
    print("=== thesis Table 3.5 ('RAM vs ADAPT') provenance ===")
    ram = {"D2L2": [4.26, 5.22, 5.03, 4.29, 4.99, 5.93],
           "D2L3": [4.95, 6.02, 5.67, 4.87, 5.75, 6.66],
           "D3L3": [5.61, 6.92, 6.53, 5.46, 6.47, 7.45]}
    adapt = {"D2L2": [4.27, 5.12, 5.30, 5.10, 5.23, 6.27],
             "D2L3": [5.02, 5.95, 6.11, 5.37, 6.16, 7.09],
             "D3L3": [5.90, 7.01, 7.15, 6.06, 6.90, 8.07]}
    bays = [(9, 8), (9, 9), (9, 10), (10, 8), (10, 9), (10, 10)]
    sad = sadek_tables()
    same, scale, rg, rt = 0, {}, [], []
    for lc in ram:
        dl, ll = float(lc[1]), float(lc[3])
        for i, (x, y) in enumerate(bays):
            s = sad[(dl, ll, float(x), float(y))][1][0]          # Sadek, fcu 30
            same += abs(s - adapt[lc][i]) < 0.005
            grid = g(x, y, lc, 30)
            scale.setdefault(lc, []).append(ram[lc][i] / grid)
            rg.append(grid / adapt[lc][i])
            rt.append(ram[lc][i] / adapt[lc][i])
    print(f"  'ADAPT' cells identical to Sadek (2022) fcu-30 tables: {same}/18")
    for lc, s in scale.items():
        print(f"  'RAM' / released grid, {lc}: {min(s):.4f}-{max(s):.4f}")
    print(f"  printed RAM / ADAPT : mean {pct(st.mean(rt))}, range {pct(min(rt))}-{pct(max(rt))}, "
          f"{sum(r > 1 for r in rt)}/18 above 100%")
    print(f"  released grid / Sadek ADAPT : mean {pct(st.mean(rg))}, range {pct(min(rg))}-{pct(max(rg))}, "
          f"lower in {sum(r < 1 for r in rg)}/18")


def section_sadek():
    print("=== present grid vs Sadek (2022), overlapping cells ===")
    sad = sadek_tables()
    rows = []
    for (dl, ll, X, Y), (th, v) in sad.items():
        if X in (8, 9, 10) and Y in (8, 9, 10) and dl in (2, 3, 4) and ll in (2, 3, 4):
            lc = f"D{int(dl)}L{int(ll)}"
            leaf = GRID[str(int(X))][lc][str(int(Y))]
            for f, s in zip(("30", "35", "40"), v):
                rows.append((leaf[f] / s, s / leaf[f], leaf["t_mm"] == th))
    r = [a for a, _, _ in rows]
    inv = [b for _, b, _ in rows]
    print(f"  matched cells n={len(rows)}; thickness identical in {sum(c for *_, c in rows)}/{len(rows)}")
    print(f"  present/Sadek: mean {pct(st.mean(r))}, median {pct(st.median(r))}, "
          f"range {pct(min(r))}-{pct(max(r))}, present lower in {sum(a < 1 for a in r)}/{len(r)}")
    print(f"  Sadek/present: mean {pct(st.mean(inv))}, range {pct(min(inv))}-{pct(max(inv))}")
    return st.mean(r)


# ----------------------------------------------------------------- workbook
def _xlsx_sheet(path, name):
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    z = zipfile.ZipFile(path)
    ss = [''.join(x.text or '' for x in si.iter('{%s}t' % ns['m']))
          for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns)]
    rels = {r.get("Id"): r.get("Target")
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rid = [s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
           for s in wb.find("m:sheets", ns) if s.get("name") == name][0]
    target = rels[rid].lstrip("/")
    target = target if target.startswith("xl/") else "xl/" + target
    cells = {}
    for c in ET.fromstring(z.read(target)).iter("{%s}c" % ns["m"]):
        v = c.find("m:v", ns)
        if v is None:
            continue
        val = v.text
        if c.get("t") == "s":
            val = ss[int(val)]
        elif c.get("t") not in ("str", "b", "e", "inlineStr"):
            try:
                val = float(val)
            except ValueError:
                pass
        cells[c.get("r")] = val
    return cells


def _col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def workbook_sheet1():
    """Rates and per-direction masses from Sheet1 (model rows with 'x'/'y' rows beneath)."""
    c = _xlsx_sheet(WORKBOOK, "Sheet1")
    rates, masses = {}, {}
    for row in range(9, 80):
        b = c.get(f"B{row}")
        m = re.match(r"X=(\d+),Y=(\d+)", b) if isinstance(b, str) else None
        if not m:
            continue
        X, Y = int(m.group(1)), int(m.group(2))
        for i, lc in enumerate(LC):
            for j, f in enumerate(("30", "35", "40")):
                v = c.get(f"{_col(3 + 3 * i + j)}{row}")
                if isinstance(v, float):
                    rates[(X, Y, lc, f)] = v
        xs = [c.get(f"{_col(5 + 3 * i)}{row + 1}") for i in range(9)]
        ys = [c.get(f"{_col(5 + 3 * i)}{row + 2}") for i in range(9)]
        if X >= 7 and Y <= 10 and all(isinstance(v, float) for v in xs + ys):
            masses[(X, Y)] = (xs, ys)
    return rates, masses


def section_workbook():
    print("=== working spreadsheet (Sheet1): per-direction tendon masses, fcu = 40 MPa ===")
    rates, masses = workbook_sheet1()
    # beyond 2-dp rounding (the 1e-9 absorbs float noise such as Sheet1's 8.954999... vs 8.96)
    diff = [(k, v, g(k[0], k[1], k[2], k[3])) for k, v in rates.items()
            if k[0] <= 10 and k[1] <= 10 and abs(v - round(g(k[0], k[1], k[2], k[3]), 2)) > 0.005 + 1e-9]
    print(f"  Sheet1 rate cells differing from the released grid beyond 2-dp rounding: {len(diff)}"
          + "".join(f"\n    X={k[0]}, Y={k[1]}, {k[2]}, fcu {k[3]}: Sheet1 {v:.2f}, grid {gv:.2f}"
                    for k, v, gv in sorted(diff)))
    # area basis: (x + y) / (rate * 9XY)
    ratio, sh = [], {}
    for (X, Y), (xs, ys) in masses.items():
        for i, lc in enumerate(LC):
            ratio.append((xs[i] + ys[i]) / (g(X, Y, lc, 40) * 9 * X * Y))
            sh.setdefault((X, Y), []).append(xs[i] / (xs[i] + ys[i]))
    print(f"  {len(ratio)} cells; (x + y) / (rate x 3X x 3Y): median {st.median(ratio):.4f}, "
          f"mean {st.mean(ratio):.4f}; {sum(abs(r - 1) > 0.05 for r in ratio)} cells deviate > 5%")
    for X in (7, 8, 9, 10):
        a, b = st.mean(sh[(X, 6)]), st.mean(sh[(X, 10)])
        print(f"  X={X}: uniform-X share of total strand mass {pct(a)} at Y=6 -> {pct(b)} at Y=10 "
              f"(load-case means)")
    for Y in (6, 10):                       # the ranges §5.2 quotes: over individual cells
        cells = [v for X in (7, 8, 9, 10) for v in sh[(X, Y)]]
        print(f"  Y={Y}: uniform-X share over all {len(cells)} cells {pct(min(cells))}-{pct(max(cells))}")
    # X = 10, Y 6 -> 7: per-direction rate per unit plan area
    for Y in (6, 7):
        xs, ys = masses[(10, Y)]
        ux = st.mean(v / (9 * 10 * Y) for v in xs)
        by = st.mean(v / (9 * 10 * Y) for v in ys)
        print(f"  X=10, Y={Y}: uniform-X {ux:.2f} kg/m2, banded-Y {by:.2f} kg/m2 (mean of 9 load cases)")
    # implied average precompression per direction (section perpendicular to the tendons)
    print("  implied average precompression (assumed effective stress fpe), MPa:")
    t_of = {6: 0.14, 7: 0.16, 8: 0.18, 9: 0.20, 10: 0.23}
    for fpe in (1100.0, 1200.0, 1488.0):
        low, n, worst = 0, 0, (9e9, None)
        for (X, Y), (xs, ys) in masses.items():
            t = t_of[max(X, Y)]
            for i, lc in enumerate(LC):
                # uniform X tendons run 3X long across a 3Y-wide section; banded Y run 3Y across 3X
                for kg, L, W, d in ((xs[i], 3 * X, 3 * Y, "X"), (ys[i], 3 * Y, 3 * X, "Y")):
                    area = kg / 7850.0 / L                      # m2 of strand
                    p = area * fpe / (W * t)                    # MN/m2 = MPa
                    n += 1
                    low += p < 0.9
                    if p < worst[0]:
                        worst = (p, f"X={X},Y={Y},{lc},{d}")
        print(f"    fpe={fpe:.0f}: {low}/{n} direction-cells below 0.9 MPa; lowest {worst[0]:.2f} at {worst[1]}")
    xs, ys = masses[(9, 6)]
    print(f"  X=9,Y=6,D2L2 banded mass {ys[0]:.0f} kg = {ys[0] / (3 * 6) / STRAND_KG_M:.1f} "
          f"full-length strands across the 4 column lines")


# ----------------------------------------------------------------- research mode
def section_research(ratio=None):
    print("=== research-mode extrapolation vs external records beyond 10 m ===")
    from ptaid import estimate_extended
    if ratio is None:
        ratio = section_sadek()
    sad = sadek_tables()
    err = []
    for (dl, ll, X, Y), (th, v) in sad.items():
        if (X > 10 or Y > 10) and dl <= 4 and ll <= 4 and X >= 8 and Y >= 8:
            for f, s in zip((30, 35, 40), v):
                try:
                    e = estimate_extended(X, Y, dl, ll, f)["rate_kg_m2"]
                except ValueError:
                    continue
                err.append(e / (ratio * s) - 1)
    print(f"  vs Sadek 11-12 m x {ratio:.3f} (8-10 m overlap ratio): n={len(err)}, mean {pct(st.mean(err))}, "
          f"median {pct(st.median(err))}, range {pct(min(err))} to {pct(max(err))}")
    rates, _ = workbook_sheet1()
    e2 = []
    for (X, Y, lc, f), v in rates.items():
        if (X, Y) == (10, 11):
            try:
                e = estimate_extended(10, 11, int(lc[1]), int(lc[3]), int(f))["rate_kg_m2"]
            except ValueError:
                continue
            e2.append(e / v - 1)
    if e2:
        print(f"  vs unpublished workbook row X=10,Y=11 (RAM output run at 230 mm, not the rule's "
              f"250 mm, outside the study plan -- first author, round 1): n={len(e2)}, "
              f"mean {pct(st.mean(e2))}, range {pct(min(e2))} to {pct(max(e2))}")


SECTIONS = {"table35": section_table35, "sadek": section_sadek,
            "workbook": section_workbook, "research": section_research}

if __name__ == "__main__":
    which = sys.argv[1:] or list(SECTIONS)
    for name in which:
        SECTIONS[name]()
        print()

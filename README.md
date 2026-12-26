# Design Aids for Two-Way Post-Tensioned Flat Slabs (ECP 203-2020)

**[Web calculator](https://drkamsheh.github.io/civil-paper/)** ·
**[Paper (8 pages, PDF)](docs/paper/PT-flat-slab-design-aids-proceedings.pdf)** ·
**[Extended edition (PDF)](docs/paper/PT-flat-slab-design-aids.pdf)** ·
**[Extended edition (web)](https://drkamsheh.github.io/civil-paper/paper/)** ·
**[Poster](poster/PT-flat-slab-design-aids-poster.pdf)**

Manuscript, dataset and software for:

> Kotb, H. M., Kamsheh, R., & Abdallah, H. A. A. — *Design Aid Curves for Two-Way
> Post-Tensioned Flat Slabs (ECP 203)*, IOCCI 2026 (Sciforum-205977);
> manuscript prepared for MDPI *Engineering Proceedings*.

**Cite the paper above.** The 675-case grid was produced for the first author's
M.Sc. research and is published in full as Appendix B of its extended edition, which is the
authoritative printed source for every value here.

## What this contains

- **`software/ptaid/data.json`** — the complete 675-case parametric grid
  (prestressing-steel rate, kg/m², and slab thickness, mm): spans 6–10 m in both
  directions × 9 superimposed dead/live load cases (2–4 kN/m² each) ×
  fcu 30/35/40 MPa (cube strength; entered in RAM Concept as the converted cylinder
  strength), for a two-way flat slab WITH DROP PANELS at all 16 columns (3 × 3 panels,
  500 mm columns, drops Lmax/3 × Lmax/3 projecting t/3, t = Lmax/45 rounded up to
  10 mm, 12.7 mm unbonded strand); RAM Concept models, ECP 203-2020 serviceability limits with
  the ACI 318-based flexural strength check (see the paper's Section 2 for the hybrid basis).
- **`software/data/per_direction_masses_fcu40.json`** — the per-direction strand masses
  (kg; uniform-X and banded-Y tendons separately) of the 3 × 3-panel models at
  fcu = 40 MPa, for X = 7–10 m × Y = 6–10 m × 9 load cases (180 cells; none recorded for
  X = 6 m), from Sheet1 of the first author's working spreadsheet, confirmed by him as
  as-run RAM Concept output. Its `_meta` block documents units, field meanings and the
  area-basis check against `data.json` (median ratio 1.001; 9 cells deviate by more
  than 5%, listed there). Masses only — effective prestress and tendon counts are not
  recorded.
- **`software/ptaid/`** — `ptaid`, a dependency-free Python estimator
  (5-D multilinear interpolation + derived insights). Out-of-domain queries raise
  `OutOfDomainError`; extrapolation exists only as an explicitly opted-into,
  UNVALIDATED research mode (`estimate_extended`, CLI `--extended`).
- **`docs/index.html`** — the self-contained web calculator (same data and
  algorithm, generated from `data.json`; live at
  https://drkamsheh.github.io/civil-paper/).
- **`software/analysis_extras.py`** — reproduces the grid-derived statistics
  quoted in the paper (leave-one-out and blocked two-axis holdouts, main-effect
  ranges, screening-equation fit + grouped CV, signed-error tails, curve
  monotonicity, per-family regression, a load-balancing consistency fit). Statistics
  that rest on external evidence — the scale-model deflections, the inter-study
  comparison with Sadek (2022), the designed-project check — are quoted from the
  paper's sources and are not recomputable from this repository; those that rest on
  the per-direction tendon masses can be recomputed from the released mass record.
- **`software/plot_curves.py`** — re-plots the paper's curve figures from the grid.
- **`software/extract_data.py`** — provenance: documents the extraction rules
  and the documented corrections (below); `software/extract_per_direction.py` does the
  same for the mass record. The data
  cannot be regenerated from this repository alone (the source PDF, the working
  spreadsheet and the RAM Concept models are not distributed).
- **`paper/`** — manuscript sources: `build_proceedings.py` generates the 8-page *Engineering
  Proceedings* paper (PDF, and the Word file on MDPI's template); `build_paper.py` generates
  the extended edition, its supplementary material: the PDF and web editions in
  `docs/paper/`; `references.json` is the reference list; `source_checks.py` holds the
  checks against the undistributed source records.
- **`poster/`** — the IOCCI 2026 poster.
- **`software/tests/`** + CI — grid fidelity, interpolation behaviour, domain
  gating, the thickness rule, DL/LL symmetry, the CLI, and numeric (tolerance-checked)
  JS/Python parity of the web calculator.

## Install / use

```bash
pip install ./software          # installs the dependency-free `ptaid` package
ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40

python -m pytest software/tests/    # needs pytest, numpy, pymupdf; node for the JS parity tests

pip install -r requirements.txt     # to rebuild the paper, figures and calculator
python paper/build_proceedings.py   # 8-page paper (needs LibreOffice and fonts-urw-base35)
python paper/build_paper.py         # paper PDF + web edition (needs Chromium via Playwright)
python software/build_web.py        # docs/index.html from the template + data.json
```

## Provenance & corrections (complete log)

- Authoritative source: the grid as published in the paper's extended edition (Appendix B, Tables B1–B5).
  It is extracted from the printed tables of the source thesis and departs from them
  only in the 13 documented corrections below (`KNOWN_CORRECTIONS` in `extract_data.py`,
  which records each cell's printed and as-run value). Cells are X × Y (m), SDL/LL
  (kN/m²), fcu (MPa); values printed → as-run, kg/m².
- Version 1.0.0 (Jul 2026), one correction: 9 × 6, 3/3, 40: 4.58 → **3.40** — the printed
  value is physically inconsistent (exceeds its 35 MPa neighbour 3.77); the as-run value
  was confirmed by the first author against the source workbook, Sheet1.
- Version 1.1.0 (3 Oct 2026), twelve corrections: the first author identified Sheet1 of
  his working spreadsheet as the master record of the study and, for each cell where it
  differs from the printed tables, named the as-run value (author query form, round 1).
  Where that is the Sheet1 value, it replaces the printed one:
  6 × 6, 2/3, 30: 3.25 → **3.27**; 6 × 6, 2/4, 30: 3.69 → **3.71**;
  7 × 9, 3/3, 40: 4.29 → **4.37**;
  8 × 9, 2/4, 30/35/40: 5.23/5.12/4.95 → **5.62/5.50/5.31**;
  8 × 9, 4/2, 30/35/40: 5.23/5.12/4.95 → **5.62/5.50/5.31**;
  10 × 6, 3/4, 40: 5.36 → **5.63**; 10 × 6, 4/3, 40: 5.36 → **5.63**;
  10 × 7, 4/4, 40: 5.31 → **5.26**.
  Not corrected: 10 × 6, 2/4, 40 stays at the printed **4.83** (Sheet1 4.92), which the
  first author identified as the as-run value; Sheet1 differences of at most
  0.005 kg/m² at X = 10 m, Y = 9–10 m are rounding. The same release adds the
  per-direction mass record (above).
- 20 of the 675 stored rates carry more than two decimals (≤0.005 kg/m² from the
  paper's printed two-decimal values).
- Inter-study context: for the same slab system an independent ADAPT Builder study
  (Sadek, 2022) reported rates about 12% higher over the 108 overlapping cases (higher
  in every case; this grid is ~10% lower, 1–26%) — a one-sided software + modeller +
  code-edition offset; treat every value as carrying modelling uncertainty of that
  order in addition to the interpolation-sensitivity indicator.
- Provisional values (see the paper, Sections 4 and 5.3): the X = 10 m / Y = 6 m cell
  departs markedly from load-balancing expectation (cause not identified) and is
  flagged for re-analysis; for bays whose spans differ by 2 m or more, the released
  per-direction masses imply less than the ECP minimum average precompression
  (0.9 N/mm²) in the shorter-span direction, whereas the first author reports that the
  minimum was checked in each direction in every model — until the two are reconciled
  those rates are provisional and may be understated.

## Scope / disclaimer

Gravity loads only; two-way flat slabs WITH drop panels (not flat plates);
uniform-X/banded-Y tendons; regular column grids; spans 6–10 m; slab thickness per
the Lmax/45 rule; superimposed dead & live 2–4 kN/m² each; fcu 30–40 MPa; single analysis
package. Feasibility estimates only — outputs are screening-grade with
direction-balanced error tails (do NOT assume conservative); always verify by
detailed design. See `LICENSE` (MIT).

# ptaid — PT slab design-aid estimator

Dataset and estimator accompanying Kotb, Kamsheh & Abdallah, *Design Aid Curves for
Two-Way Post-Tensioned Flat Slabs (ECP 203)* (IOCCI 2026, MDPI *Engineering
Proceedings*; in press). It implements the paper's design aid curves for two-way
post-tensioned flat slabs per the Egyptian Code of Practice (ECP 203-2020) as a
programmatic interface.

**Please cite the paper.** The 675-case grid it is built on was produced for the
first author's M.Sc. research and is published in full as Appendix B of the paper.

Estimates, for a candidate bay and loading:
- **prestressing steel rate** (kg/m²),
- **preliminary slab thickness** (mm),
- **steel per interior panel** (kg),

by multilinear interpolation over the full 675-case parametric grid of the paper
(Appendix B, Tables B1–B5): spans 6–10 m both directions, DL/LL 2–4 kN/m²,
fcu 30–40 MPa, uniform tendons in X / banded in Y.

Each query also returns four **derived insights** (see paper §5.1–5.3):
- `uncertainty_kg_m2` / `uncertainty_pct` — a curvature-based interpolation-sensitivity
  indicator (0 at a grid node, larger near a curve minimum); magnitudes are consistent
  with the paper's leave-one-out errors, but no coverage guarantee is fitted or claimed;
- `sensitivity` — local kg/m² change per metre of span, per kN/m² of load, per 5 MPa fcu;
- `orientation` — the rate with the bay transposed (band the other direction), the aspect ratio,
  and a graded recommendation (immaterial / minor / significant — band the lower-rate
  orientation; no direction is universally better, per paper §5.2);
- in `estimate_extended`, `equation_kg_m2` — a second, structurally distinct estimate from
  the Lmax/Lmin screening regression (different functional form, fitted to the same grid); the
  proxy/equation spread is reported as a model-disagreement band, not a confidence interval.

## Use

```bash
# CLI
python3 -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40

# Python
from ptaid import estimate
r = estimate(x=9, y=7, dead=4, live=4, fcu=40)
print(r["rate_kg_m2"], r["thickness_mm"])
```

Run from this directory (or put `software/` on `PYTHONPATH`).

## Verification

The tests check the estimator against the **bundled `data.json`** — they verify
implementation fidelity (the interpolator returns the grid it was given), not an
independent re-derivation of the grid. Its fidelity to the tables published in the
paper is documented in `extract_data.py` (with the one `KNOWN_CORRECTIONS` override).

`python3 -m pytest tests/` — checks include:
- all 675 grid points reproduce the bundled `data.json`,
- the paper's worked application (Section 5.4: hospital, X=9 m, Y=7 m, fcu=40, DL=LL=4)
  returns 5.71 kg/m² (curve read: ~5.7; actual detailed design: 4.9 —
  the curve estimate was ~16% above the as-designed rate in that one example),
- interchanged DL/LL cases agree (median difference 0%, max 3.2% in the source data),
- out-of-domain inputs RAISE `OutOfDomainError` in `estimate()` (no silent clamping);
  `estimate_extended()` is the explicit research-use-only opt-in,
- the curves are deliberately screening-grade: signed-error tails are direction-balanced
  (see `analysis_extras.py signed_errors`), so outputs must not be assumed conservative.

## Scope / disclaimer

Gravity loads only; one tendon arrangement (uniform X / banded Y); regular grids;
ECP 203-2020; single analysis package (RAM Concept). Inside the studied grid
(spans 6–10 m, loads 2–4 kN/m², fcu 30–40 MPa) results reproduce the tables published
in the paper (with the one documented correction below and two-decimal rounding).
`estimate_extended()` (CLI: `--extended`) additionally handles inputs moderately
beyond the grid — spans to 13 m, loads to 7 kN/m² — by scaling the nearest grid
value with a load-balancing physics proxy (w·L²/8a with span-continued thickness);
such results are flagged `extrapolated` and `research_use_only` (UNVALIDATED — an
indication for research, never a design value), carry an indicative uncertainty
band, and far-outside inputs raise an error because the design regime changes
(punching shear, deflection, tendon congestion). The default `estimate()` REFUSES
out-of-domain inputs with `OutOfDomainError` — the applicability domain is spans
6–10 m, dead & live 2–4 kN/m² each, fcu 30–40 MPa (paper Table 3). Feasibility
estimates only — always verify by detailed design.

## Provenance & corrections

- **Authoritative source:** the grid as published in the paper (Appendix B,
  Tables B1–B5), which reproduces the tables of the underlying M.Sc. study. The
  author's working spreadsheet is internally inconsistent in a small number of
  cells (Sheet1 vs Sheet3 thickness entries) and is NOT the source of `data.json`.
- **Correction log (complete):** one documented override, applied in
  `extract_data.py` (`KNOWN_CORRECTIONS`): the source table prints 4.58 kg/m² at
  X=9 m, D3L3, Y=6 m, fcu=40 MPa — physically inconsistent (exceeds its 35 MPa neighbour
  3.77); the as-run value **3.40** was confirmed by the first author against the
  source workbook, Sheet1 (Jul 2026). The extraction script fails loudly if the source
  cell ever changes.
- **Precision:** 20 of the 675 stored rates carry more than two decimals
  (≤0.005 kg/m² from the printed two-decimal values in the paper's Appendix B).
- Cross-software context: RAM Concept returned on average ~5% less steel than
  ADAPT Builder (bays −16% to +2%) in the paper's §3 check — treat grid values
  as carrying modelling uncertainty of that order.

## Files

- `ptaid/data.json` — the 675-case grid (steel rates + slab thicknesses)
- `ptaid/__init__.py` — `estimate()` (5-D multilinear interpolation)
- `ptaid/__main__.py` — CLI
- `extract_data.py` — regenerates `data.json` from the source study's tables (provenance;
  sanity-checked). Needs the source PDF, which is not redistributed here.
- `digitize_thesis_fig.py` — recovers the plotted values behind the paper's Fig. 7 from
  the vector geometry of the source chart, calibrated on that chart's own axis labels,
  and cross-checks them against `data.json`; writes `thesis_fig_data.json`
- `thesis_fig_data.json` — those recovered values (the released grid holds only the
  total kg/m² rate, not the uniform/banded split)
- `plot_curves.py` — re-plots the paper's design-aid curve figures from `data.json`
- `build_web.py` — generates `../docs/index.html` from `index.template.html` + `data.json`
  (single source of truth; run after editing either). `export_source_pdf.py` bundles the
  source to a review PDF — a **separate reviewer artifact**, generated on demand and NOT
  part of this distributable, so the PDF-fingerprint test skips when it is absent.
- `tests/` — pytest suite (includes a guard that `docs/index.html` matches `data.json`)

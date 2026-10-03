# ptaid — PT slab design-aid estimator

Dataset and estimator accompanying Kotb, Kamsheh & Abdallah, *Design Aid Curves for
Two-Way Post-Tensioned Flat Slabs (ECP 203)* (IOCCI 2026, MDPI *Engineering
Proceedings*; in press). It implements the paper's design aid curves for two-way
post-tensioned flat slabs per the Egyptian Code of Practice (ECP 203-2020) as a
programmatic interface.

**Please cite the paper.** The 675-case grid it is built on was produced for the
first author's M.Sc. research and is published in full as Appendix B of the paper.

Estimates, for a candidate bay and loading:
- **prestressing steel rate** (kg/m²) — the 3 × 3-model average: total strand mass of
  the 3 × 3-panel model divided by its plan area (3X × 3Y), i.e. averaged over corner,
  edge and interior panels,
- **preliminary slab thickness** (mm) — the source study's rule, t = Lmax/45 rounded
  up to the next 10 mm (minimum 140 mm),
- **steel per bay (model average)** (kg) — `total_kg` = rate × X × Y: the steel for
  ONE X-by-Y bay at the model-average rate, *not* an interior-panel take-off,

by multilinear interpolation over the full 675-case parametric grid of the paper
(Appendix B, Tables B1–B5): spans 6–10 m both directions, DL/LL 2–4 kN/m²,
fcu 30–40 MPa, uniform tendons in X / banded in Y, for a two-way flat slab with
drop panels (see Scope). Every result also carries `design_basis` (the studied
system, thickness rule, tendons, rate definition and code basis — the module
constant `DESIGN_BASIS`) and `modelling_note`.

Each query also returns four **derived insights** (see paper §5.1–5.3):
- `uncertainty_kg_m2` / `uncertainty_pct` — a curvature-based interpolation-sensitivity
  indicator (0 at a grid node, larger near a curve minimum); magnitudes are consistent
  with the paper's leave-one-out errors, but no coverage guarantee is fitted or claimed;
- `sensitivity` — local kg/m² change per metre of span, per kN/m² of load, per 5 MPa fcu;
- `orientation` — the rate with the bay transposed (band the other direction), the aspect ratio,
  and a graded recommendation (immaterial / minor / significant — band the lower-rate
  orientation; no direction is universally better, per paper §5.2);
- in `estimate_extended`, `equation_kg_m2` — a second, structurally distinct estimate from
  the Lmax/Lmin screening equation (different functional form, fitted to the same grid); the
  proxy/equation spread is reported as a model-disagreement band (floored at 12%), not a
  confidence interval. **Refusal rule:** if the equation value is non-positive, or the two
  estimators disagree by more than 35% of the proxy value, research mode returns NO number
  and raises `ExtrapolationDisagreementError` (a `ValueError`) — no defensible indication
  exists there, and a project-specific analysis is required.

Advisory warnings (they never change `inside_grid`): proximity to a curve bend; any
query that draws on the **X = 10 m / Y = 6 m grid cell** — the one cell that departs
markedly from load-balancing expectation and from its neighbours (lengthening Y from 6 to
7 m at constant 230 mm thickness lowers the rate in all 27 of its cases, by 9.5–15%;
37 of the 41 worst span-axis leave-one-out errors involve it) — or whose orientation
comparison does (the transposed bay draws on it, e.g. 6 × 10 m; the orientation advice is
then marked provisional); and a **minimum-precompression note** for bays whose spans
differ by 1.5 m or more, and for the 7 × 6 m bay and its transpose (spans at least 1 m
apart with the shorter one below 6.5 m). ECP 203
(as reported in the source thesis) requires an average precompression of at least
0.9 N/mm² on any section perpendicular to a tendon group; the per-direction tendon masses
recorded at fcu = 40 MPa imply, for an assumed effective prestress of about 1200 MPa, less
than this in the shorter-span direction of bays whose spans differ by 2 m or more (as low
as about 0.2 N/mm² at 9 × 6 m), and marginally at 7 × 6 m. Whether the minimum was
enforced per direction is undocumented, so rates for such bays are provisional and may be
understated; a significant orientation recommendation on such a bay is marked provisional.

## Use

```bash
# CLI
python3 -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40
python3 -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40 --json      # machine-readable
python3 -m ptaid --x 12 --y 8 --dead 3 --live 3 --fcu 35 --extended  # research mode (opt-in)

# Python
from ptaid import estimate, provenance
r = estimate(x=9, y=7, dead=4, live=4, fcu=40)
print(r["rate_kg_m2"], r["thickness_mm"], r["design_basis"]["system"])
print(provenance())   # {'ptaid_version': ..., 'grid_sha256': sha256 of the bundled data.json}
```

Run from this directory (or put `software/` on `PYTHONPATH`).

CLI exit codes: **0** estimate returned; **2** outside the applicability domain (default
mode — nothing returned; argparse also uses 2 for usage errors); **3** research mode
refused (`--extended`: beyond the hard extrapolation limits, or the
`ExtrapolationDisagreementError` rule above). Refusal text goes to stderr, never a
traceback. `--json` prints one object to stdout — `{inputs, result, design_basis,
provenance}` on success, `{refused: true, reason, exit_code, inputs, provenance}` on a
refusal (same exit code) — where `provenance` = `{ptaid_version, grid_sha256}` and
`grid_sha256` is the SHA-256 of the raw bytes of the bundled `data.json`. The JSON is
strict (RFC 8259): a non-finite input (`nan`, `inf`) is refused and echoed as a string.
A default-mode refusal suggests `--extended` only when the input lies within the hard
extrapolation limits (beyond them research mode refuses too).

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
  `estimate_extended()` is the explicit research-use-only opt-in, and it refuses
  (`ExtrapolationDisagreementError`) whenever its two estimators disagree by more than 35%,
- the thickness rule reproduces all 225 thickness entries of `data.json`,
- the CLI exit codes (0/2/3), stderr refusals and the `--json` round trip,
- numeric JS/Python parity (tolerance-checked): the web calculator's numeric core is run
  in node and compared with this package,
- the curves are deliberately screening-grade: signed-error tails are direction-balanced
  (see `analysis_extras.py signed_errors`), so outputs must not be assumed conservative.

## Scope / disclaimer

**Studied system** (source thesis §4.2–4.3): a two-way flat slab **with drop panels**
(t/3 deep, span/3 long per the thesis, which describes them at the middle columns — the
exact extent is to be confirmed by the authors), **500 × 500 mm columns**, **3 × 3 equal
panels** without overhangs; slab thickness **t = Lmax/45 rounded up to the next 10 mm**
(minimum 140 mm: 6/7/8/9/10 m → 140/160/180/200/230 mm); **12.7 mm unbonded strand**,
uniform in X and banded in Y; passive steel fy 500 MPa (not included in the rate).
Analysis in RAM Concept on an ACI 318 analysis/strength basis with the ECP 203-2020
allowable stresses and deflection limit applied; the ACI flexural strength check was
reported satisfied; punching shear and one-way shear are NOT documented in the released
data and are not checked here. Results are not established for flat plates (no drop
panels) or other systems.

Gravity loads only; one tendon arrangement; regular grids; single analysis package and
modeller. Inside the studied grid (spans 6–10 m, loads 2–4 kN/m², fcu 30–40 MPa)
results match the tables published in the paper (with the one documented correction
below and two-decimal rounding). The default `estimate()` REFUSES out-of-domain inputs
with `OutOfDomainError` — the applicability domain is spans 6–10 m, dead & live
2–4 kN/m² each, fcu 30–40 MPa (paper Table 3); values within 1e-9 of an edge are
snapped onto it.

`estimate_extended()` (CLI: `--extended`) is an opt-in research mode for inputs
moderately beyond the grid — spans 4–13 m, loads 0–7 kN/m², fcu 20–60 MPa — that scales
the grid value at the clamped query with a load-balancing physics proxy (w·L²/8a, with
the smooth thickness Lmax/45 so the scaled rate has no 10 mm steps; the reported
thickness applies the rounded rule). Such results are flagged `extrapolated` and
`research_use_only` (UNVALIDATED — an indication for research, never a design value)
and carry a model-disagreement band of 12–35%; above 35% disagreement (or a non-positive
equation value) no number is returned, and inputs beyond the hard limits raise an error
because the design regime changes (punching shear, deflection, tendon congestion).
Beyond the studied 10 m span range deflection and punching shear are not assessed and
may govern; against Sadek's (2022) 11–12 m results for the same slab system, scaled by
the 8–10 m overlap ratio (0.90), research mode came out about 9% lower on average (median
about −8.5%, up to about 30% lower, at most about +4% higher; 192 cases) — it has tended
to understate there. Feasibility estimates only — always verify by detailed design.

## Provenance & corrections

- **Authoritative source:** the grid as published in the paper (Appendix B,
  Tables B1–B5), which matches the printed tables of the underlying M.Sc. study to
  two-decimal precision, with the one documented correction below. The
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
- Cross-model context (`modelling_note`): for the same slab system (3 × 3-panel
  drop-panel flat slab, same Lmax/45 thickness rule), an independent ADAPT Builder study
  (Sadek, 2022) reported rates on average about 12% HIGHER than this grid over the 108
  overlapping cells (X, Y = 8–10 m; SDL/LL 2/2, 2/3, 3/2, 3/3; fcu 30–40 MPa), higher in
  every case (by 1% to 36%) — equivalently this grid is about 10% lower (1–26%). The
  offset is one-sided and combines software, modeller and code-edition (ECP 203-2007/2017
  vs 2020) differences that cannot be apportioned; treat grid values as carrying
  modelling uncertainty of that order. (This replaces an earlier "RAM ~5% below ADAPT,
  −16% to +2%" note, which came from a thesis table whose "ADAPT" column is Sadek's
  published rates and whose "RAM" column is this grid scaled by 1.02–1.04.)

## Files

- `ptaid/data.json` — the 675-case grid (steel rates + slab thicknesses)
- `ptaid/__init__.py` — `estimate()` (5-D multilinear interpolation), `estimate_extended()`
  (opt-in research mode), `provenance()`, `DESIGN_BASIS`, `OutOfDomainError`,
  `ExtrapolationDisagreementError`
- `ptaid/__main__.py` — CLI (`--extended`, `--json`; exit codes 0/2/3)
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
  source to a review PDF.
- `tests/` — `test_ptaid.py`, 57 tests (includes a guard that `docs/index.html` matches
  `data.json` and the numeric JS/Python parity check); in this repository also
  `test_paper_pdf.py` (the typeset paper in `docs/paper/`) and `test_hatem_form.py`
  (the author query form), which are not part of the release package

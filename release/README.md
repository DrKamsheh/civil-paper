# Design Aids for Two-Way Post-Tensioned Flat Slabs (ECP 203-2020) — dataset & estimator

Public release of the dataset and software accompanying:

> Kotb, H. M., Kamsheh, R., & Abdallah, H. A. A. — *Design Aid Curves for Two-Way
> Post-Tensioned Flat Slabs (ECP 203)*, IOCCI 2026 (MDPI *Engineering Proceedings*;
> in press).

**Cite the paper above.** The 675-case grid was produced for the first author's
M.Sc. research and is published in full as Appendix B of that paper, which is the
authoritative printed source for every value here.

## What this contains

- **`software/ptaid/data.json`** — the complete 675-case parametric grid
  (prestressing-steel rate, kg/m², and slab thickness, mm): spans 6–10 m in both
  directions × 9 superimposed dead/live load combinations (2–4 kN/m² each) ×
  fcu 30/35/40 MPa; RAM Concept models, ECP 203-2020 serviceability limits with
  the ACI 318-based flexural strength check (see the paper's Section 2 for the hybrid basis).
- **`software/ptaid/`** — `ptaid`, a dependency-free Python estimator
  (5-D multilinear interpolation + derived insights). Out-of-domain queries raise
  `OutOfDomainError`; extrapolation exists only as an explicitly opted-into,
  UNVALIDATED research mode (`estimate_extended`, CLI `--extended`).
- **`docs/index.html`** — the self-contained web calculator (same data and
  algorithm, generated from `data.json`; live at
  https://kamsheh96.github.io/civil-paper/).
- **`software/analysis_extras.py`** — reproduces the grid-derived statistics
  quoted in the paper (leave-one-out and blocked two-axis holdouts, main-effect
  ranges, screening-equation fit + grouped CV, signed-error tails, curve
  monotonicity). Statistics that rest on external evidence — the scale-model
  deflections, the RAM/ADAPT cross-software runs, the designed-project check — are
  quoted from the paper's sources and are not recomputable from this repository.
- **`software/plot_curves.py`** — re-plots the paper's curve figures from the grid.
- **`software/extract_data.py`** — provenance: documents the extraction rules
  and the single correction (below). This release is a software + data
  SNAPSHOT: the grid cannot be regenerated from this repository alone (the
  source PDF and the RAM Concept models are not distributed).
- **`software/tests/`** + CI — grid fidelity, interpolation behaviour, domain
  gating, DL/LL symmetry, and byte-level JS/Python parity of the web calculator.

## Install / use

```bash
pip install ./software          # installs the dependency-free `ptaid` package
ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40

python -m pytest software/tests/    # 31 tests (needs pytest; node for the parity test)
```

## Provenance & corrections (complete log)

- Authoritative source: the grid as published in the paper (Appendix B, Tables B1–B5).
- One documented correction (`KNOWN_CORRECTIONS` in `extract_data.py`): the source
  Table 5.5 prints 4.58 kg/m² at X=9 m, SDL=LL=3 kN/m², Y=6 m, fcu=40 MPa —
  physically inconsistent (exceeds its 35 MPa neighbour 3.77); the as-run value **3.40** was
  confirmed by the first author against the source workbook, Sheet1 (Jul 2026).
- 20 of the 675 stored rates carry more than two decimals (≤0.005 kg/m² from the
  paper's printed two-decimal values).
- Cross-software context: RAM Concept returned on average ~5% less steel than
  ADAPT Builder (individual bays −16% to +2%) in the paper's cross-check — treat
  every value as carrying modelling uncertainty of that order in addition to the
  interpolation-sensitivity indicator.
- File integrity: see `SHA256SUMS`.

## Scope / disclaimer

Gravity loads only; uniform-X/banded-Y tendons; regular column grids; spans
6–10 m; superimposed dead & live 2–4 kN/m² each; fcu 30–40 MPa; single analysis
package. Feasibility estimates only — outputs are screening-grade with
direction-balanced error tails (do NOT assume conservative); always verify by
detailed design. See `LICENSE` (MIT).

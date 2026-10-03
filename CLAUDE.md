# civil-paper — project guide

Research paper derived from Hatem Kotb's M.Sc. thesis (Cairo University, 2025):
*Design Aids for Post-Tensioned Concrete Slabs According to the Egyptian Code*.
Target venue: **IOCCI 2026** (MDPI online conference). **Publication track = the FREE
Engineering Proceedings paper** (4–8 pp, Scopus-indexed CiteScore ≈1.8, no APC, peer-reviewed,
due 25 Dec 2026) — chosen over the paid *CivilEng* journal (IF 2.8/Q2, CHF ~1,120 after the 20%
discount) on 9 Jul 2026: a Scopus-indexed, citable, zero-cost output that fits a thesis-derived
design-aid paper. Abstract due 13 Jul 2026 (200–300 words, unchanged by this choice).
See `conferences-summer-2026.md`.

## Layout

- `Hatem Kotb Thesis.pdf` — source of truth for all technical claims and figures
- `abstract/iocci-2026-abstract.md` — conference abstract + submission checklist
- `paper/build_paper.py` — **single source** of the manuscript; generates the **typeset PDF**
  `docs/paper/PT-flat-slab-design-aids.pdf` (via `paper/render_pdf.py` → `paper/pdfprint.py`,
  headless Chromium) and the HTML reading edition `docs/paper/index.html` (`paper/render_html.py`),
  both from the one BLOCKS record. **The PDF is the deliverable** (user directive, 3 Oct 2026: "work
  directly on a pdf instead of a docx"). The .docx is no longer committed; `python3
  paper/build_paper.py --docx` still writes it (needed only for the MDPI Word template at the
  December condense). The PDF carries a `/SourceFingerprint`; `test_paper_pdf_fingerprint_is_current`
  fails if any paper input changed without a rebuild.
- `paper/build_hatem_form.py` — single source of the **fillable author-query form**
  `paper/hatem-query-form.pdf` (audit findings + questions + evidence requests for Hatem; AcroForm
  fields added with PyMuPDF). Replaced `paper/hatem-request-2026-07.md` (3 Oct 2026). Read a returned,
  filled form with `python3 paper/read_hatem_form.py <filled.pdf>` (Markdown, or `--json`).
- `paper/references.json` — verified APA 7 references with DOIs and per-entry verification status
- `paper/figures/` — figures extracted from the thesis PDF (PyMuPDF crops, 3× zoom)
- `software/` — ptaid estimator (675-case grid from thesis Tables 5.2–5.6 + 5-D interpolation);
  run `python3 -m pytest software/tests/` after touching it. Beyond the rate/thickness/panel,
  each query returns four **derived insights** (mirrored numerically in the web JS, tolerance-parity-
  checked): a curvature-based interpolation-uncertainty band (0 at a grid node, larger near the
  V-minima; a sensitivity INDICATOR consistent in magnitude with the §5.1 LOO errors — no coverage
  guarantee, per round-4 review), a local sensitivity readout (the Fig 8
  tornado at the query point), an orientation/transpose comparison — regime-graded
  (immaterial/minor/significant→band the lower-rate orientation) per the §5.2 aspect-ratio finding — and —
  when extrapolating — a second estimate from the §5.3 Lmax/Lmin screening equation whose agreement
  with the load-balancing proxy sizes the band (divergence is flagged). Because BOTH the proxy
  (x²+y²) and the equation (Lmax/Lmin) are orientation-symmetric, extended mode also warns that a
  strongly rectangular (aspect ≥ 1.4) extrapolation can't resolve which direction to band.
  Constants `_EQ` (equation coeffs) and the insight
  helpers are mirrored in `docs/index.template.html` between the `PARITY-CORE-START/END` markers;
  keep them in sync — the automated `test_js_python_numeric_parity` runs that JS block in node and
  asserts it matches Python to the decimal, so any one-sided change to the proxy/equation/constants
  fails CI. The chart shades the extrapolation region (>10 m), labelled "deflection/punching not assessed".
- `docs/index.html` — self-contained web calculator (same data/algorithm as ptaid, embedded);
  deployed by `.github/workflows/pages.yml` to GitHub Pages on push to main.
  **GENERATED — do not hand-edit.** Edit `docs/index.template.html` (markup/JS) or
  `ptaid/data.json` (the single source for the grid), then run `python3 software/build_web.py`.
  The `test_web_grid_matches_data_json` test fails if `index.html` drifts from `data.json`.
  Engineering constants for the extrapolation proxy are named in both `ptaid/__init__.py`
  (`_T_MIN_MM`, `_SPAN_DEPTH`, `_COVER_MM`, `_CONC_UNIT_WT`) and the template (mirror them).

## Workflow rules

- **Trunk-based: work directly on `main`, no feature branches.** Commit and push straight
  to `main` for every change (branch protection is off on this repo). Do NOT create working
  branches or open PRs for routine work — `main` is the single source of truth, and pushing
  to it auto-deploys the calculator via GitHub Pages. (Only branch if the user explicitly
  asks for a PR review of something risky.)
- **Never edit the PDF (or the reading edition) directly.** Edit `build_paper.py` (or
  `references.json`), then `python3 paper/build_paper.py`. One change → rebuild → verify →
  commit → push to main (which redeploys `/paper/` on GitHub Pages).
- **Always send the fresh PDF to the user** (SendUserFile `docs/paper/PT-flat-slab-design-aids.pdf`)
  after every rebuild. Layout CAN be checked here: render pages with PyMuPDF
  (`page.get_pixmap(dpi=90)`) and look at them before sending. Do NOT add "proof it yourself"
  reminders to replies (user directive, 5 Jul 2026).

## Hyperlinks in the paper (PDF, reading edition and optional .docx)

The PDF and the reading edition take their link spans from the same `_link_spans` and their anchors
from `render_html.anchor_for` (same names as the docx bookmarks), so the conventions below hold in all
three outputs; in the PDF, internal links are named destinations.

`build_paper.py` adds all hyperlinks on every build via `add_bookmarks_and_links(doc)`
(`register_reference` + `_linkify`). Two styles:
- **Internal** (cross-references and citations): blue **#1155CC**, *not* underlined.
- **External** (reference DOIs/URLs): **underlined** — the underline is the deliberate signal
  that the link leaves the document.

1. **Internal cross-references** — auto-detected in body *and* caption text and linked to a
   bookmark: `Section N`, `Section N.M`, `Figure N` / `Fig. N`, `Table N` (incl. `Table B1`–`B5`),
   `Appendix X`. For a single reference the whole phrase is the link ("Section 5.2", "Fig. 6").
   Enumerated lists are split — in "Figs 4–6", "Tables B1–B5", "Sections 5.2, 5.3 and 5.4" each
   number links to its own target, not just the first. (This paper has no design-point "DPn" targets.)
2. **In-text citations** — only the **year** is clickable. In "(Naser & Alavi, 2021)" only `2021`
   is the hyperlink; the surname stays plain and is used only to disambiguate *which* reference —
   `_linkify` scans the ~60 chars before the year for a matching first-author surname via `_cite_map`
   (keyed by surname + year, built in `register_reference`).
3. **Reference-list DOIs/URLs** — external, underlined; the list is flush-left with a hanging
   indent (APA 7). Reference entries are **DOI-only** — their own years are never citation-linked.

Bookmarks (placed automatically): heading `sec_N`, subheading `sec_N_M`, appendix `app_X`,
figure caption `fig_N`, table caption `tbl_N`, each reference entry `ref_i`.

Invariants (asserted-quality; re-verify after any trim): **no dangling anchors** (every internal
link resolves to a real bookmark), **no self-links** (a caption never links to its own anchor),
**rewording-safe** (bookmarks are keyed by *number*, not wording, so text trims keep every inbound
cross-reference working). These are literal hyperlinks, not Word auto-updating REF fields, so if
figures/tables are renumbered during MDPI reformatting the link *targets* stay correct but the
visible number won't auto-update — do a final pass at submission. To extend, edit `_XREF_RE`/`_NUM_RE`,
`_cite_key`/`_cite_map`, or `add_bookmarks_and_links` in `build_paper.py`.

## References policy

- Every reference lives in `paper/references.json` with a `verified` field. Do not add a
  reference without verifying it exists (Crossref `api.crossref.org/works?query.bibliographic=…`
  + web search). **Never fabricate or guess a DOI** — no DOI is better than a wrong one.
- When citing a work for a claim, the work must support *that specific claim*
  (topic overlap is not enough). Known traps already caught here: ACI 318-19 span/depth
  tables are for nonprestressed slabs; Padhiar 2017 compares PT-with-drop vs PT-without-drop
  (not RC vs PT); the Hemakom verification slab (CORRECTED 15 Jul 2026, reviewer-caught): it is
  the dissertation's **one-third-scale** distributed-tendon (70/30) Slab I published in Burns &
  Hemakom **1977** — nominal 2.75 in (thesis Fig 3.2 drawing) vs 2.9 in as-built (1977 journal
  account), 2.5-ft overhangs, 70-psf load stage. The **1985** Burns & Hemakom paper
  (DOI 10.1061/(ASCE)0733-9445(1985)111:9(1899), now in references.json) is the COMPANION
  one-half-scale BANDED slab (50 psf service) — a different specimen; do not conflate. The repo's
  earlier note here ("one-half-scale per Burns & Hemakom 1977") was itself wrong: the thesis's
  "one-third scale" was right and its thickness is the nominal value. Paper §3 now cites both
  papers and distinguishes the specimens.

## Revision checklist (apply on every substantive edit)

1. **Anti-drift (highest value):** after any change, grep `build_paper.py` for the old
   wording — it usually has a twin (abstract/body/conclusions must agree on numbers,
   terms, claims). Example caught here: "field-test" lingered in the intro after the
   abstract was fixed.
2. **Numbers reconcile to source:** every figure quoted must trace to the thesis, and
   thesis internal inconsistencies get flagged to the authors, not silently pick-one.
   Known: factorial grid = 675 design cases; thesis "≈750 runs" RESOLVED (Hatem, 1 Jul 2026:
   ~75 extra runs gave duplicative results and were removed — paper reports 675, §4 explains);
   statistics are **per curve family** (per fixed X). The thesis §5.3 statistics DID NOT reproduce
   from the grid (its two-predictor span+fcu fits print R² 0.406/0.645/0.545 for X = 8/9/10; the same
   fit on the grid gives 0.28/0.55/0.44 — see form finding F10; do not describe the thesis numbers as
   anything stronger than "not reproducible") — CORRECTED (Jul 2026) by recomputing from
   data.json: the full per-family regression (rate ~ span+SDL+LL+fcu) gives **R² 0.85–0.94** (a
   different, four-predictor model — not a like-for-like comparison with the thesis's fits); span coeff 0.16→0.69 kg/m²/m (X=6→9); fcu is **statistically SIGNIFICANT**
   (p<0.0001, not "insignificant") but small in effect size (0.15–0.23 kg/m² per 5 MPa as
   family-averaged regression coefficients — individual grid steps span 0.04–0.51, largest at
   the X=10 anomaly — ~7.9% over
   30→40); SDL≈LL coefficients (confirms near-symmetry); span-only r 0.33–0.73. Load effect ≈0.5–0.7
   kg/m² per kN/m² (~10–15%), not the thesis's "5–11.5%". Never present one family's numbers as global.
   Curve SHAPE (CORRECTED 13 Jul 2026; COUNT re-corrected 15 Jul 2026 — a reviewer caught that
   "220/225" reproduced from nothing): **130/135** rate–Y-span curves (5 X-families × 9 load cases
   × 3 fcu — the only defensible denominator; reproduce via `analysis_extras.py curve_monotonicity`)
   are **non-linear and non-monotonic**, but in TWO regimes — do NOT call them "close to linear"
   (over-correction) NOR "all dip at Y=7" (also wrong). Extreme families (X=6, X=10) have a true
   interior DIP with min at Y=7 (Y=6 elevated by the aspect-ratio anomaly; e.g. X=10 D4L4/30
   6.74→5.70→…→9.22 at constant 230 mm → aspect-ratio effect, not thickness). Mid families (X=7,8,9)
   instead RISE from Y=6 and HUMP/roll over near Y=8–9 (of the 135 curves: 76 have an interior max,
   66 an interior min; argmin is Y=6 for 81 curves vs Y=7 for 54). Paper §5.3 + abstract state this
   two-regime shape; abstract avoids pinning a dip location. Transposed-load rows are identical at X=8,9 and — to the printed 2-dp
   precision — X=10 (five underlying X=10 values differ by ≤0.1%; genuine near-symmetry, service
   governs — NOT a table-duplication bug; verified against the Excel). Reference list: every entry must
   be cited inline (removed orphaned ACI 318-19; do NOT cite ACI 318-19 for span/depth — nonprestressed). Load: dead and live enter **symmetrically**
   (interchanging DL/LL leaves the rate unchanged — service check responds to the *total*
   load); say "total superimposed load (dead + live)" as dominant, never "live load" alone.
   NUANCE (Hatem, Jul 2026): DL/LL are **nearly** — not strictly — symmetric. Interchanged pairs
   are exactly equal in 87% of cases (median diff 0%, max 3.2%), but the non-equal ones are
   systematic: dead-heavy needs marginally LESS steel (27/29 cases) because dead carries a lower
   ultimate load factor than live. Say "nearly equal effect, small residual (≤3.2%) favouring
   dead-heavy from different load factors" — do NOT reinstate flat "equal effect / only the sum
   matters." `_mech_proxy` still weights DL/LL equally (the ≤3.2% residual is immaterial for the
   rough extrapolation proxy). Do NOT infer a grid value from equal-total load cases — Hatem
   rejects that (different factors), so they need not match.
   Thesis Table 5.5 typo RESOLVED: X=9, D3L3, Y=6, fcu=40 prints 4.58 (impossible — can't exceed
   the 3.77 at 35 MPa). Correct as-run RAM value is **3.40**, confirmed by Hatem (Jul 2026) from
   the workbook Sheet1 — NOT the symmetry-inferred 3.56 (he rejected that reasoning). Applied as a
   documented `KNOWN_CORRECTIONS` override in `extract_data.py` (which also enforces strict per-cell
   fcu-monotonicity). Note: `Hatem Kotb Thesis data.xlsx` is internally inconsistent (Sheet1 vs
   Sheet3 differ in ~12 cells); our data.json faithfully matches the published thesis tables.
   Table 1 average ratio = 84.7% (true mean of the 21 tabulated ratios; a reviewer's "85.66%"
   does not reconcile — do not "round up").
   Tendon-orientation claim REFINED (Jul 2026, reviewer-prompted gap analysis): the effect is
   aspect-ratio-dependent, NOT one global number. Gaps 1–3 m (ratio ≤ 1.5): non-systematic
   (band-long lower in 36%/53%/28% of cases), mean |diff| 2.5%, median ~0 (percentages are (high−low)/high — the old,
   non-systematic" story holds THERE on average, BUT (added 15 Jul 2026, reviewer-caught) the tail
   is wide: 6×9 D2L2/40 differs 21.1% (2.98 band-long vs 2.35 band-short — band-SHORT lower, i.e.
   opposite sign to the 6×10 anomaly). "Non-systematic" = sign unpredictable, NOT always small;
   paper §5.2 now says so explicitly. Gap 4 m (6×10 only, ratio 1.67): band-LONG lower in 27/27
   cases, mean 19.1%, max 24.7% (4.58 vs 6.08 at D3L4/D4L3, 30 MPa; 23.4% at D4L4/30, 5.16 vs 6.74 — corrected Oct 2026) — large and one-directional, driven by
   the X=10/Y=6 aspect-ratio anomaly (same kink as the curve dip and the max fcu step 0.51).
   Paper §5.2/conclusions now state both regimes; the blanket thesis claim (p115 "band long is
   lower" as a GENERAL rule) is still wrong (p55 credits band-short) — do NOT reinstate it
   globally, and do NOT flatten back to "minor ~1.5%" either. The screening equation's worst
   19.7% errors are exactly these 6×10 corners (orientation-symmetric eq splits the difference).
   Flag to Hatem for his thesis record. Same bay in two orientations = transpose X and Y (tendons
   are banded in Y throughout).
3. **Gloss jargon on first use** for adjacent-field readers: banded vs uniform tendons,
   fcu (cube strength), whiffletree, hyperstatic, load-case step.
4. **No overclaiming:** "supported" not "corroborated/confirmed" for R² < 0.7; state
   limitations explicitly (gravity-only, one tendon layout, 6–10 m spans, ECP 203,
   single software) next to future work.
5. **Precision:** name referents (no bare "it/this"), attach units to every coefficient,
   prefer words over fragile glyphs in running text.
6. Word-count the abstract after edits (IOCCI form limit: 200–300 words, structured
   Introduction/Methods/Results/Conclusions, plain text, no template).
7. **Pre-submission gate (added 15 Jul 2026):** before ANY submission (incl. the Dec 2026
   proceedings condense), run `paper/presubmission-checklist.md` as a hostile-Reviewer-2
   audit (8 items, gap table, fix-or-accept each row). First run (15 Jul 2026) found and
   fixed: load-balancing undefined + Lin 1963 uncited; "primary" undefined; Sadek overlap
   gap unquantified in-paper (~12%, present rates lower — from ecp-edition-comparison.md);
   no signed (safety-direction) error reporting — now in §5.1/§5.3, reproduce via
   `analysis_extras.py signed_errors` (LOO 47% under/−15% worst; Eq.(1) 52%/−19.8%; chart
   43%/−19% — the screening aids are direction-BALANCED, not conservative; never claim
   they err on the safe side). Item 7 (reference recency) must be re-run at the condense:
   2 verified 2025 refs added 15 Jul (Yepes-Bellver 10.3390/infrastructures10020043;
   Gonçalves 10.1002/suco.70415 — early view, re-check volume/pages). Still open: item 8a
   = design-basis table (needs Hatem).

## October 2026 critical audit (2 Oct 2026) — READ FIRST

A full thesis-fidelity / mechanics / statistics / references / tool audit (8 parallel critics + adversarial
verifiers, then an independent Reviewer-2 pass) found and fixed the following. Reproduce the source-record
checks with `python3 paper/source_checks.py` (reads thesis PDF, workbook, Sadek PDF — NOT in release/) and the
grid statistics with `python3 software/analysis_extras.py` (sections 12–17 are new).

- **SYSTEM = FLAT SLAB WITH DROP PANELS** (thesis §4.2 p56/PDF p75, Figs 4.1–4.2): 3×3 equal panels, 500×500 mm
  columns, drops t/3 deep × span/3 long (text: interior columns; figures: all columns — Hatem query), no
  cantilevers, t = Lmax/45 ROUNDED UP to 10 mm (thesis text says "nearest" — erratum), 12.7 mm unbonded strand,
  fy 500. The 15 Jul "flat plate, no drop panels" gloss was WRONG (never checked against §4.2). NEVER call the
  parametric system a flat plate; 'flat plate' only for the Hemakom specimen and cited studies. Sadek 2022 uses
  the SAME system (his p108). Title kept ("Flat Slabs" is correct).
- **Thesis Table 3.5 "RAM vs ADAPT" is NOT a same-modeller cross-software check**: its 18 ADAPT values are
  Sadek's (2022) published tables (5.3/5.4/5.6, fcu 30) digit for digit, and its RAM column = released grid ×1.04
  (D2L2) / ×1.02 (D2L3, D3L3) (workbook 'models comparison' multiplies by 1.01992^k). Never again quote "RAM ≈95%
  of ADAPT (84–102%)" or "~5% less, −16..+2%". Paper §5.5 now: inter-study comparison from the released grid —
  six bays 92% (81–99%), lower 18/18; all 108 overlapping cells: present 10% lower (1–26%) / Sadek 12% higher
  (1–36%), one-sided, software+modeller+code-edition NOT apportionable. Hatem query (cause of the 1.01992 factor).
- **Rate definition** (verified, workbook x/y masses, median 1.001 over 180 cells): q = total strand mass of the
  3×3 model / (3X × 3Y). rate×X×Y = steel per bay at the MODEL-AVERAGE rate — never "per interior panel".
- **Per-direction masses exist** (workbook Sheet1 'x'/'y' rows, fcu 40, X 7–10) — the old DAS "spreadsheet not
  preserved" was false. They imply average precompression < 0.9 N/mm² (ECP min, thesis p39 §2.2.3.8) in the
  SHORTER-span direction of bays with spans differing ≥ 2 m (as low as ~0.2 at 9×6, fpe 1200), 7×6 marginal →
  those rates are PROVISIONAL (paper §4, Table 3, tool warning at |x−y| ≥ 1.5 m). Hatem query.
- **X=10/Y=6 cell** is the one large departure from load balancing (Y 6→7 at constant 230 mm LOWERS q in 27/27,
  −9.5..−15.4%; LB fit predicts +14–20%; cell 22% above fit; excess entirely in uniform-X steel 4.00→3.22). It
  drives the X=10 dip, the 6×10 orientation effect, the 0.51 fcu step and 37/41 worst LOO errors. FLAGGED, origin
  unknown. The X=6 "dip" is NOT an aspect-ratio anomaly (6×6 is square) — it coincides with the 140→160 mm step.
- **Load-balancing consistency fit** (analysis_extras §13; assumed drape t−65 mm, drop self-weight t/27): R² 0.960
  all, 0.989 without the cell; agrees with 88% (451/511) of Y-steps. Present as consistency, never as mechanism.
- Corrected numbers: Eq.(1) printed with the tool's 4-dp coefficients (fcu −0.0387, NOT −0.0388), worst 19.8% at
  6×9 (not 6×10); fcu 35→40 step LARGER than 30→35 (158/225, ~27%) — "no diminishing return", NOT "constant";
  load sensitivity 0.52–0.73 kg/m² per kN/m² (13–16% of family mean), levelling off from X=8; 6×9 "7.4%" is the
  mean over the 25 band-short-lower cases; DL/LL: 5 of the 29 nonzero diffs are below printed precision (both
  live-heavy exceptions among them; at printed precision 24/24 favour dead-heavy); 21 of 48 potentiometers.
- **References (trusted peer-reviewed only, user directive Oct 2026)**: REMOVED Kakadiya 2016 (IJSRSET), Padhiar
  2017 (IJCIET/IAEME, Beall), Padhiar 2018 (IJET/SPC, Beall), Sancheti 2014 (IASET, Beall), Shende 2019 (IJRASET,
  Beall), The Concrete Centre 2020 (trade magazine), Christov & Petrova 2000 (unindexed), FIP 1980 (orphan),
  Abdelaziz & Abdalla 2021 (co-author's low-tier non-Scopus proceedings — restore only if the authors object).
  ADDED (Crossref/ACI-portal verified): Kotb 2025 thesis (was cited but missing!), ACI 318-19 (ONLY §8.6.2.1 min
  precompression), Gilbert 1989, Zhou 2018, Kosut 1985, Ojo & Roberts-Wollmann 2022, Elsheshtawy 2023, Clément
  2013, Silva 2007, Cheung 1968, Aalami 1990, MacRae & Cohn 1987, Kuyucular 1991, Miller 2015, Jayasinghe 2021,
  Broyles & Hopper 2023, Rady 2024, Roberts 2017, Kim 2014, Yi 2026. Fixed: Gonçalves → 2026 27(3), Naser → 2023
  3(4), Lin pp 719–742, Yousif 'antenna', Farouk DOI, ECP title [in Arabic], Ors 'Maree, A. M. F.'. Fei 2024 is
  cited only for "embedding prior design knowledge" (the "6–400 samples" claim could not be re-verified).
  Novelty is scoped to ECP + drop-panel system + open dataset/tool; Goodchild charts + Concept tool (EC2,
  Jayasinghe 2021) and Broyles & Hopper 2023 (ACI-type factorial) are acknowledged precedents.
- Paper structure: new Table 2 = design basis (item + thesis section; unknowns "not documented"); new §5.5
  Sadek comparison; §5.3 renamed "Statistical and mechanics-consistency analysis"; Fig 10 → Fig. A1; new "Use of
  generative AI" statement — REMOVED again by the user (3 Oct 2026); do not reinstate it unasked (note: MDPI
  asks authors to disclose AI-tool use, so raise it once at submission). DAS says the repo is PRIVATE until
  publication; the user will make it public later (3 Oct 2026 — the Route A/B question is closed).
- Tool (same audit): thickness from the thesis rule (no interpolation), DESIGN_BASIS in every result, research
  mode REFUSES when proxy/equation disagree > 35% or the equation ≤ 0 (ExtrapolationDisagreementError), >10 m
  warning quotes the Sadek-scaled under-prediction (~9% mean, up to ~30%), flagged-cell and precompression
  warnings, CLI exit codes 0/2/3 + --json with provenance (grid sha256), web mirrors + a11y fixes.
  Final tool details: precompression warning fires at |x−y| ≥ 1.5 m OR (|x−y| ≥ 1 m and shorter span < 6.5 m)
  (covers 7×6/6×7); flagged-cell caveat also on the orientation comparison of 6×10-type queries; thickness
  ceil((Lmax·1000/45 − 1e-6)/10)·10 in BOTH languages; grid-node label "grid node (tabulated value, no
  interpolation)"; DESIGN_BASIS is read-only and copied per result; CLI sensitivities rounded half-up like JS
  toFixed. Web: page scrolls (warnings were squeezed at laptop heights), research=1 links never auto-tick,
  empty/invalid inputs refuse, hashchange, focus management, WCAG-AA tokens (--ink-muted #6b6963 light /
  #9a988f dark, --ok-ink, --accent-text). pages.yml now regenerates docs/index.html, requires no drift and runs
  the tests BEFORE deploying (since 3 Oct 2026 the WHOLE suite, no -k deselection). Tests (3 Oct 2026): 112 = test_ptaid 57 + test_paper_pdf 21 + test_hatem_form 34 (release: 55 + 2 skips). Known residual: the CLI prints the stored 3-dp
  rate rounded again to 2 dp, so ~5% of printed rates differ from the web by 0.01 (display only).
- Hatem queries: the fillable form paper/hatem-query-form.pdf (source paper/build_hatem_form.py; was hatem-request-2026-07.md §0). Submitted IOCCI abstract left unchanged
  (it says "flat slabs"); talk slides must follow the corrections (note in abstract/iocci-2026-abstract.md).

## PDF switch and author-query form (3 Oct 2026)

- User directives: remove the generative-AI statement (done); deliver the paper as a PDF, not a docx; replace the
  Hatem markdown with a fillable PDF that includes the findings; the user will make the repo public later;
  update the /paper Pages deployment (main deploys `docs/`, incl. `docs/paper/`).
- `paper/render_pdf.py` typesets the BLOCKS record (same anchors/links as the reading edition) and runs a
  LAYOUT PASS that may move a figure a few blocks from its source position to close large blank column feet
  (`render(optimize=False)` turns it off; a full re-typeset takes ~2 min, `--force` re-typesets an up-to-date
  PDF, otherwise an up-to-date PDF is kept so its bytes don't churn). Link annotations Chromium drops in
  paragraphs that cross a page are repaired and tagged; destinations are relocated onto their targets.
- Figures re-plotted 3 Oct (`software/plot_curves.py`): Fig. 3 boxes no longer overflow; end-of-axis markers
  no longer clipped; Fig. 1 crop trimmed. Re-run plot_curves.py, then build_paper.py, after any figure change.
- `paper/hatem-query-form.pdf` (28 pp, 246 fields): Part 1 findings F01–F17 (each with Agree/Partly/Disagree),
  Part 2 questions Q01–Q12, Part 3 evidence requests E01–E08, Part 4 Q13–Q15 (byline/funding/roles; repository
  consent incl. history clean-up — Q14 openly tells Hatem the notes once used stronger wording than the
  evidence supports; Q15 = the eight outdated phrases of the submitted Sciforum abstract for the talk). Fields are
  named `<ID>.<part>`; an embedded `form-schema.json` lets `read_hatem_form.py` label answers to older versions.
  Before the repo goes public: Hatem's Q14 answers decide whether the thesis PDF / xlsx stay and whether the
  history (unredacted thesis PDF, older note wording) is rewritten; /codes (copyrighted ECP PDFs) is the owner's call.

## Open items (authors)

- ~~Prof. Abdallah's email in the author block~~ RESOLVED: habdalla5@eng.cu.edu.eg.
- **Hany Abdallah author status:** parked 8 Jul 2026, then RE-ADDED 13 Jul 2026 (author decision,
  before the abstract submission). Byline is now H.M.K. + H.A.A. + R.K. (Hany 2nd), and the
  "supervision, review and editing: H.A.A." clause is restored in Author Contributions. Paper and
  IOCCI abstract match. Order: Hatem (lead), Rashad, Hany; presenter Hatem.
- **Peer-review response (15 Jul 2026, external major-revision feedback):** fixed same day —
  Hemakom specimen mis-citation (§3 + references.json, see known-traps), validation stats
  quantified (19% mean overprediction, max 40%, MAE 0.015 in — "slightly conservative" removed),
  deflection-validation ≠ quantity-validation stated in §3, curve count 220/225→130/135,
  §5.2 orientation 27% tail added, "banded span dominant" → both spans (Fig 8 has X 1.87 > Y 1.56),
  "first ECP aids" reframed to span/load-grid/tooling novelty, ACI≈ECP equivalence scoped,
  p-values framed as descriptive, Eq. (1) numbered with coefficient units, "optimum rate" defined,
  flat-plate gloss, stale "programming interface" future-work removed, LICENSE (MIT) +
  software/pyproject.toml + requirements.txt + tests.yml CI added, thesis PDF redacted (phones,
  home address, DOB on p4 — NOTE: unredacted version remains in git history; full scrub needs a
  history rewrite, user decision). NOT done (author decisions / needs Hatem): design-basis table
  (RAM inputs: tendon type/area/jacking/losses/drape/cover/band width, optimization procedure,
  mesh/BCs — reviewer point 2), removing the copyrighted /codes PDFs from the
  public repo, IEEE-format points (moot — venue is MDPI), release DOI (Zenodo) for the dataset.
- **Extrapolation gating RESOLVED (user decision, 15 Jul 2026, reviewer point 6):** extended mode
  is now OPT-IN everywhere. Python `estimate()` RAISES `OutOfDomainError` outside the Table 3
  domain (no more clamp-and-return); `estimate_extended()` is unchanged numerically but labelled
  `research_use_only: True` / "UNVALIDATED"; CLI exits 2 with a pointer to `--extended`; web
  calculator has an off-by-default "Research mode" checkbox (out-of-domain + unchecked → no
  number, refusal message; demo tour opts in for its own sweep and restores). PARITY-CORE JS
  `estimate()` intentionally still mirrors `estimate_extended` clamp+scale semantics (the parity
  test pins it to Python `estimate_extended`) — the gate is UI-layer only; do NOT "fix" the JS
  core to raise. Every result (Python + web footer) now also carries a **modelling note**:
  cross-software RAM-vs-ADAPT ≈95% (84–102%) → ~±6% modelling uncertainty independent of the
  interpolation band (which stays 0 at grid nodes — do not fold the ±6% into it). Paper
  Appendix A + §6 scope describe the gate; §1 "no primary design aids" twin fixed ("remain
  scarce: none covers 6–10 m + full load grid + tool"); Table 1 header row repeats on breaks.
- **Peer-review round 3 (15 Jul 2026, harshest + most rigorous — reviewer recomputed from
  data.json; their 20/675 rounding claim verified EXACT):** fix-now set applied same day —
  RAM-vs-ADAPT restated as the asymmetric offset it is (mean ~−5%, range −16%..+2%, mostly
  one-sided — NEVER again as "±6%"; tool note + web + Appendix A all updated); DL/LL residual
  causal claim softened to "direction consistent with lower dead-load ultimate factor, mechanism
  unconfirmed" (reviewer caught it contradicting "service always governs" — real; mechanism needs
  Hatem's governing-check exports); blocked two-axis span holdout added (§5.1: median 5.9%, p95
  11.6%, max 12.8%, 76% under-predict — double-step, reproduce via `analysis_extras.py
  multiaxis_holdout`); Eq.(1) 5-fold CV added (§5.3: out-of-fold median 2.6%/p95 12.2% ≈
  in-sample, via `equation_cv`); "ANOVA" language → deterministic main-effect ranges;
  "cost analysis"/"span optimisation" de-escalated to "PT-steel input to cost studies"
  (abstract/§1/§5.1/§6); "validated" → "benchmarked" in headline spots (§3 keeps the precise
  scope split); band renamed "interpolation-sensitivity band" (indicator, not guaranteed
  interval); "second independent estimate" → "structurally distinct (fitted to same grid)";
  §3 notes specimen layout mismatch (distributed/100% balanced vs banded/60–80%); §4 ECP claim
  tied to §2 hybrid basis; Data Availability now discloses: 20/675 values >2dp (≤0.005), the
  4.58→3.40 KNOWN_CORRECTIONS override, xlsx Sheet1/Sheet3 inconsistency (thesis tables
  authoritative); same in software/README (+ stale "clamps and warns" fixed); Appendix B tables
  got repeat-headers; figure() got keep_with_next (detached-caption fix); Faridmehr et al. 2021
  added (verified; the one relevant precedent of the reviewer's three). Consolidated
  Hatem package: `paper/hatem-request-2026-07.md` (design basis, governing checks/ULS+punching
  exports, ~75-run manifest, Hemakom dissertation checks, Farouk item, Zenodo/codes-folder).
- **Peer-review round 4 (19 Jul 2026) — CORRECTION: Farouk 2019 IS REAL.** Round 3's "likely
  hallucinated" call was wrong: "Evaluation of Post-Tensioned Concrete Slabs Design Software Using
  Different Tendons Schemes", ICASGE'19 → ASGE 4(2), 32–43, on the Egyptian Knowledge Bank
  (asge.journals.ekb.eg art. 270790). LESSON (corrected Oct 2026): **EKB journals deposit DOIs in Crossref under prefix 10.21608, often WITHOUT authors** (Farouk = 10.21608/asge.2020.270790) — for Egyptian/
  local literature, verify via EKB search too, never conclude non-existence from Crossref alone.
  Paper now cites Farouk 2019 (replacing the 2018 "behavior" RG companion — relationship TBD by
  Hatem) with a §1 structured comparison (ACI 318M-14 tables, no ECP calibration, no tool);
  novelty sentence reframed to the pairing (ECP 6–10 m factorial + open dataset/tool). Round-4
  fixes applied same day: grouped 5-fold CV replaces leaky row-split CV (225 unique predictor
  groups, sizes 1–6 rows, avg 3; out-of-group median 2.7%/p95 12.4%/max 20.3% — reproduce via
  `analysis_extras.py equation_cv_grouped`; NEVER quote the random-split CV as evidence);
  p-values/"statistically significant" stripped from §5.3 (deterministic grid); DL/LL residual
  now "empirical, governing mechanism unknown" (do NOT re-attach the ultimate-factor mechanism
  without Hatem's exports); "validated"→benchmark language swept (§3/§4/Fig 1); Fig 3 relabelled
  "Required (minimum passing) steel rate" (plot_curves.py); README stale bullets fixed
  (lines that survived round 3 because tests check numbers, not prose); "independent estimator"
  → "structurally distinct (same grid)" everywhere; band = curvature-based sensitivity indicator,
  "consistent in magnitude with LOO errors", NO coverage guarantee claimed; extrapolation ±% =
  model-disagreement band, not a confidence interval; web got a PROGRAMMATIC hard-limit refusal
  (spans 4–13 m, loads 0–7, fcu 20–60 — mirrors Python _EXT bounds; HTML min/max alone was
  bypassable via URL hash). OPEN (user/Hatem): **repo is PRIVATE** (unauthenticated 404) while
  Pages is public → Data Availability "openly available" is currently untrue for readers; going
  public requires removing /codes copyrighted PDFs + accepting/rewriting thesis-PDF history;
  then tag + Zenodo DOI. IEEE style: moot 4th time (venue = MDPI).
- **Peer-review round 5 (19 Jul 2026, convergence round — reviewer reproduced our stats again):**
  applied same day — §4/§6 now say "ECP 203-2020 serviceability limits with RAM Concept/ACI 318
  strength checks" (never "all ECP stress, strength and deflection checks"); DL/LL candidate
  mechanisms removed from the manuscript (pure "empirical, mechanism unknown"; candidates live
  only in the Hatem request); Farouk year corrected to **2020** (indexed record: Advances in
  Structural and Geotechnical Engineering 4(2), Special Issue for ICASGE'19, 32–43 + stable EKB
  link; EKB itself 503s from the container — Hatem confirms author list); "bounding" →
  "stress-testing" (two-axis holdout), "not an artefact of in-sample fitting" → "closely similar
  errors under grouped within-grid CV"; p-value computation/printing REMOVED from
  analysis_extras.py (scipy dependency dropped from requirements/pyproject/CI); grouped-CV
  docstring fixed (group sizes 1–6, avg 3 — NOT "3 each"). **Release package built:** `release/`
  = clean public-repo contents per the reviewer's clean-release-repo suggestion (dataset,
  ptaid, tests, CI, web calculator, LICENSE, README with full correction log, CITATION.cff,
  SHA256SUMS, PUBLISH.md owner guide). Self-contained: 28/28 tests pass run from inside
  release/. Excludes: thesis PDF, xlsx, /codes, sadek/, external studies, paper drafts,
  CLAUDE.md. After the public repo + Zenodo DOI exist: update the paper's Data Availability
  URL + Appendix A + CITATION.cff doi (PUBLISH.md step 8).
- **Peer-review round 6 (19 Jul 2026, "staging-ready" round — reviewer verified the docx matches
  b6cd2c9 and both suites pass):** all author-controlled items applied same day — the ECP/ACI
  sweep's four missed twins fixed (Fig 3 box now "ECP 203-2020 service limits + ACI 318 strength
  checks" — figures ARE greppable text in plot_curves.py, sweep them too; Table 3 design-basis
  row; §6 scope "all sized to the ECP 203-2020 serviceability limits with ACI 318-based strength
  checks"; conclusions bullet 4 + Appendix B intro no longer assert "governing service check" as
  settled); versions aligned at 1.0.0 (ptaid __version__ + pyproject + CITATION.cff); tool/web
  now say "applicability domain/range" (matching Table 3) and the last "interpolation-error band"
  docstring is gone; 3.40 correction attribution harmonized everywhere to "confirmed against the
  source workbook, Sheet1" (paper DAS previously said "analysis records" while extract_data said
  Sheet1); Farouk venue = **International Journal of** Advances in Structural and Geotechnical
  Engineering + §1 comparison qualified "per its indexed record, ranges await the full text";
  release/ hardened: .gitattributes (CRLF-proofs SHA256SUMS files), CI step `sha256sum -c`,
  README de-overclaimed ("grid-derived statistics", explicit software+data SNAPSHOT — grid not
  regenerable without thesis/RAM), PUBLISH.md step 2 = HARD GATE to swap the private-repo link in
  the About modal + rebuild + re-checksum before first push. Still open (unchanged): Hatem
  evidence package, public repo + DOI, blank-page/layout polish and MDPI-template conversion at
  the December condense.
- **Peer-review round 7 (19 Jul 2026, closeout round):** applied same day — §5.2 rewritten
  observation-first with exact counts (**225 swapped-load comparisons, 196 ties, 29 nonzero,
  27 dead-heavy** — never say "27 of 29 pairs" without the 225/196 context); abstract + §1
  objective now carry the hybrid-basis clause; §2 says "ACI-based flexural ultimate-strength
  check was reported satisfied" (never claim punching/one-way-shear evidence — none exists yet);
  CLI "OUTSIDE THE APPLICABILITY DOMAIN" + note reworded (no "service-governed"); web About
  reworded (models "sized by" the checks; margins unpublished; band "consistent in magnitude
  with" LOO); release CI got a PUBLICATION GATE (grep fails if github.com/DrKamsheh/civil-paper
  survives in docs/software/README/CITATION — dormant in the private repo, fires on first public
  push; PUBLISH.md step 3 explains a red first run = skipped step 2); root CI now also runs the
  release suite + checksums on every push; PUBLISH.md Zenodo order fixed (enable repo in Zenodo
  BEFORE tagging, set real date-released, v1.0.1 metadata correction or reserved DOI);
  Farouk re-characterized per the reviewer's full-text read: ACI 318M-14 basis WITH an
  **ECP 203-2017 minimum-prestress provision** — never call it "non-ECP" — and only the
  2018/2020 relationship still needs Hatem; hatem-request upgraded to the audit-grade spec
  (numerical results for every service check, model/report IDs + raw exports + checksums per
  row, precise kg/m² definition, 18 RAM-ADAPT pairs, hospital take-off, hashable Sheet1 record).
  PROCESS RULE (two stale-attachment strikes): deliverable files are re-sent AFTER the round's
  final commit, never mid-round.
- **Peer-review round 8, code-side fixes (19 Jul 2026; paper-side wording items pending user
  go-ahead):** reviewer's 6×9 orientation claim verified EXACT (band-SHORT lower in 25/27 cases,
  mean 7.7%, max 26.8% — vs band-LONG lower in 27/27 at 6×10): there is NO universal banding
  preference; the favourable direction REVERSES between bay shapes. Purged the "prefer banding
  the longer span" advice from ptaid's extended-mode warning + _orientation docstring (also
  fixed its stale "which is lower"), the web core warning, and software/README ("band the
  cheaper orientation"). _mech_proxy docstring rewritten observation-only (196/225 ties,
  residual ≤3.2%, mechanism unconfirmed — no more "governing service tensile-stress check
  explains symmetry"). Web: chart title now shows the ACTUAL values the curves use (research
  mode no longer displays clamped X/DL/fcu) + flags an out-of-family query LL; "±20%" captions
  → "12–35% model-disagreement band" (matches implementation). Release CI gate extended:
  also fails on "placeholder" in CITATION.cff or missing repository-code (PUBLISH step 2 now
  sets date+URL pre-push; v1.0.1 made THE DOI-backfill route — Zenodo's reserved-DOI docs are
  for manual deposits). Hatem request upgraded again (rounds 7–8 spec): per-case governing
  check location/strip/combination + demand/capacity/utilization, X/Y tendon quantities +
  effective force + achieved balancing %, actual RAM/ADAPT model files + automation + run
  instructions, exact ADAPT version + matched settings, mesh-convergence study, Hemakom RAM
  model + raw 21-location output + potentiometer mapping, Sadek ~12% matched-case arithmetic.
  ptaid-source.pdf regenerated from the updated sources.
- **Peer-review round 9 (19 Jul 2026, near-ready round):** applied same day — conclusion now
  reports the two interpolation checks SEPARATELY (one-axis LOO median 1.5% direction-balanced;
  blocked two-axis holdout median 5.9%/p95 11.6%/max 12.8%/76% under — never merge them under
  "1.5%"); Appendix A orientation advice de-blanketed ("band the cheaper orientation only where
  it matters — favourable direction reverses"); §1 "limits that govern the steel" → "size the
  steel"; Sadek "about half" → "part, cannot be apportioned precisely (different bay subsets)";
  "one built project"/"built-project check" → "designed" everywhere (paper + release README, no
  construction evidence); web demo "count equally; only their total matters" → "nearly equally
  within this grid; the total dominates". CODE: ptaid extended-mode warnings no longer say
  "clamped" (the old `.replace()` never matched the real warning text — extended results now say
  "physics-scaled extrapolation applied"); web chart query-marker uses the ACTUAL query LL (was
  snapping to nearest integer LL → marker disagreed with the result tiles) and is drawn neutral
  when off-family; export_source_pdf.py stamps a SOURCE FINGERPRINT (sha256 of bundled files),
  NOT git HEAD — a HEAD stamp is always one commit behind once the regenerated PDF is committed
  (self-reference paradox the reviewer caught); its cover no longer claims the grid "reproduces
  the thesis tables exactly" (now "with one documented correction and 2-dp rounding"). New test
  `test_orientation_preference_reverses_between_bay_shapes` (29 tests now). PROCESS: all three
  deliverables (docx, ptaid-source.pdf, hatem-request) re-sent from THIS one commit — the round-8
  send spanned three commits, which the reviewer flagged; from now, regenerate + re-send every
  deliverable from the round's final commit, no exceptions.
- **Peer-review round 10 (19 Jul 2026, consistency-sweep round):** applied same day — API docstring
  no longer says "for lowest steel rates the longer span should be Y" (no universal rule; the
  favourable orientation reverses); orientation regression test STRENGTHENED to assert the two
  regimes recommend OPPOSITE bands ("longer" vs "shorter"), not merely both significant (a weak
  test would let a universal-rule prose regression stay green). PAPER: Sec 2 "governed by/set" →
  "sized to/size" the steel (service-governance not claimed while margins pending); directional
  mechanism DEFERRED (§5.2/§5.3/conclusions no longer say "banded Y / uniform X tendons govern" —
  released grid is total kg/m² only, so which direction drives it is future work; keep the
  empirical transpose-rate finding); Appendix A "deflection/punching likely to govern >11 m" →
  "not assessed and may govern"; "more economical"/"cheaper orientation" → "lower PT steel rate"/
  "lower-rate orientation" (study compares steel rate, not floor cost). CODE: ptaid extended
  warning "typically govern" → "not assessed and may govern"; ±20% docstring/comment → "12-35%
  model-disagreement band"; web proxy comment observation-only (196/225, mechanism unknown — no
  service-check causation); web chart marker now HIDDEN when the query is off-frame (Y<6 or rate
  outside the vertical scale) instead of clamping X to 6 m or vanishing; source_fingerprint()
  normalizes CRLF→LF so a Windows checkout fingerprints identically. README: "reproduce the thesis
  exactly" → "published thesis tables (one documented correction + 2-dp rounding)"; "deliberately
  ~16% conservative" → "~16% above the as-designed rate in that one example" (removes the
  contradiction with the direction-balanced signed-error note). Hatem request header de-dated
  ("current through the latest round"). 29 tests. Deliverables re-sent from one commit.
- **Peer-review round 11 (19 Jul 2026, representation-consistency closeout):** applied same day —
  §5.3 "the direction that governs switches at the square bay" → observation-only ("longer/shorter
  roles swap; which tendon direction this reflects is not identifiable from the released total-rate
  grid"); the LAST directional-mechanism claim in the paper. ptaid: extended docstring + the
  _DEFLECTION_SPAN comment "typically govern" → "not assessed here … may govern"; _EQ comment
  "Independent of the load-balancing proxy" → "Structurally distinct … (though fitted to the same
  grid)". PAPER: Hemakom "consistent conservative bias" → "consistent over-prediction on this
  benchmark specimen"; "calibrated modelling procedure" → "benchmarked"; two-axis holdout
  "deliberately conservative test" → "coarser (double-step) stress test" (not a proven bound);
  "efficient span lengths" → "PT-steel-efficient"/"candidate" (study compares steel rate, not cost);
  ECP-edition claim "unchanged across 2017–2020" → "on our comparison of the 2017 and 2020 editions,
  unchanged" + new Hatem item 7 to confirm (soften-or-verify, did both). REPRO: analysis_extras.py
  ADDED to export_source_pdf FILES bundle (it generates the two-axis holdout, grouped CV, signed
  errors — was missing from the "full source" PDF, now 730 KB); its docstring drops stale
  "significance" (p-values were removed round-4); release README "28 tests" → "29". Deliverables
  re-sent from one commit.
- **Peer-review round 12 (19 Jul 2026):** applied same day — reviewer's 85/324 claim verified
  EXACT (in 85 of 324 comparisons where one direction stays strictly the longer, lengthening it
  LOWERS the rate — 37 Y-long, 48 X-long; e.g. X=7 D2L3/30 Y=9→10: 4.10→3.97). So the rate is
  NOT a monotonic function of the longer span — §5.2/§5.3/conclusions no longer say "tracks the
  longer span"; §5.3 "arise from" → "coincide with", "acts alone" → "cannot be isolated";
  re-expression "reduces aggregate non-monotonicity, does not identify a controlling tendon
  direction". ECP edition: "not itself a source" → "demonstrated no material edition effect …
  though a zero effect cannot be excluded without matched-case calculations" (+ Hatem item 7).
  Wording sweep: "valid domain" → "applicability domain"; **11 m threshold KILLED** (unsupported)
  — _DEFLECTION_SPAN_M 11→10, DEFLECTION_SPAN 11→10, all "beyond ~11 m" → "beyond the studied
  10 m range", chart red 11 m line removed (folded into the "extrapolated — deflection/punching
  not assessed" region label); "ANOVA-style" docstring dropped; "none covers"/"no existing ECP
  aid" → "to the authors' knowledge none…"; "PT-steel-efficient span lengths" → "compare candidate
  spans by estimated PT-steel rate". PDF: retitled "Source-Code Listing" (not "full source" — it
  elides data.json + rounds appendix), now prints a FULL per-file SHA-256 manifest INCLUDING
  data.json (fingerprint stays source-only, labelled so); exporter resolves Chromium via
  PTAID_CHROME/PATH and exits 1 (not 0) if none found; root CI release step sets PYTHONPATH to
  release/software so it tests the release package, not the root-installed one. test_large_span
  updated to the 10 m threshold. Trailing empty para removed (blank-page attempt; verifies in
  Word). 29 tests. Deliverables re-sent from one commit.
- **Peer-review round 13 (19 Jul 2026):** applied same day — reviewer's orientation-% and
  classification-flip claims verified EXACT. Orientation magnitude was (high−low)/**low** (or the
  as-entered rate), so BOTH the % and the immaterial/minor/significant class depended on which
  orientation was typed — 5 pairs flipped class on transpose. FIXED to transpose-invariant
  (high−low)/**high** in ptaid `_orientation`, the web `orientation()`, and `analysis_extras`
  orientation_by_gap; new `test_orientation_magnitude_and_class_are_transpose_invariant` (30 tests).
  Corrected numbers everywhere: 6×10 band-long lower 19% avg / 25% max (was 24/33); 6×9 band-short
  lower 7.4% avg / 21.1% max (was 7.7/26.8). ECP sentence had a logic error ("zero effect cannot
  be excluded" → the tables "appear unchanged; net edition effect on the rate not isolated,
  unknown pending matched-case calculations"); Hatem §7 upgraded to request the matched-case calc.
  §2 now explicitly states the grid establishes ONLY the flexural check — punching/one-way shear
  not established, project-specific. Conclusion LOO split: all-axis pooled 1.5% vs span-only
  median 3.0%/p95 14.7%/max 21.0%. "governing (longer) span"/"governing-span equation" →
  "Lmax/Lmin screening equation" EVERYWHERE (paper, ptaid, CLI, web, README, analysis). "reproduces
  all values exactly"/"without change" → "matches all printed entries to two-decimal precision".
  Table 3 header "Valid domain" → "Applicability domain". WEB: chart now tints the WHOLE plot when
  a non-Y axis is extrapolated (was only Y>10 — out-of-range X/load/fcu left curves looking solid);
  how-to "~11 m marker" text removed; demo caption 1 observation-first (rise-and-fall, not "flatten
  after 8 m"); ptaid warning dropped "before service stresses" (unknown hierarchy). RELEASE:
  PUBLISH step 2 now also swaps the private URL in export_source_pdf.py + regenerates the PDF; the
  release CI URL gate already greps software/ so it enforces this. 30 tests. Deliverables from one commit.
- **Peer-review round 14 (19 Jul 2026, tail-consistency round):** applied same day — one old-
  denominator number missed in round 13 corrected (§5.2 aspect≤1.5 "2.7%"→"2.5%"; median 1.5% was
  right); §2 "released grid establishes only the flexural check" → "the STUDY reports only this
  flexural check; the released grid contains rates/thicknesses not utilizations, so it does not
  document margins nor establish punching/one-way-shear adequacy"; Sadek remainder now "may reflect
  modeller assumptions AND/OR the unisolated edition effect" (was silently excluding the edition
  effect). CODE: ptaid+web "~30%" orientation warning → "~25%" (true max 24.7%); _EQ comment
  "Governing-span"→"Lmax/Lmin"; _DEFLECTION comment de-mechanised ("proxy models a service-stress
  balance", not "governing limit state is service tensile stress"). WEB CHART: famExtrap now judged
  from the SERIES' shared axes (X, DL, fcu) — NOT query LL (its curves plot at in-grid LL 2/3/4;
  query LL only annotates the title/marker) — and out-of-grid families are drawn fully DASHED (help
  says dashed=extrapolated; fixed-axis extrapolated curves were solid). TESTS (31): transpose-
  invariance expanded to all **270** non-square pairs + asserts the immaterial/minor/significant
  CLASS token (not just the significant bool); JS/Python parity now also compares the orientation %;
  new `test_source_pdf_fingerprint_matches_current_source` (fitz reads the PDF cover, asserts its
  stamped fingerprint == current source_fingerprint() — catches a stale PDF with an old URL). REPRO:
  `analysis_extras.py longer_span_nonmonotonic` reproduces the 85/324 claim. Hatem 4b: if RAM added
  passive/punching steel, request amount/type/location/detailing + affected-row mapping. release
  README 29→31. Deliverables from one commit.
- **Ask Hatem next round:** check the Hemakom 1975 dissertation (his ref [25]) — confirm Slab I
  scale (one-third), as-built vs nominal thickness (2.9 vs 2.75 in), and that the 70-psf stage is
  the dissertation's service level (Burns & Hemakom 1985's banded companion slab reports 50 psf);
  RAM Concept version to state (thesis mixes "V8", "Version 2015",
  "V8i"); confirm the Y ≈ 8 m curve flattening is the slab-thickness step (paper §5.3 states
  this — needs his sign-off); confirm regression units read as kg/m² per metre of span;
  [Oct 2026: the per-direction x/y masses ARE in the workbook Sheet1 — see the Oct 2026 audit entry] the underlying absolute-kg data behind Fig 7 (banded
  steel) if we want to re-plot it natively in kg/m² for metric consistency with Figs 4–6.
  **ULS margins (reviewer-requested):** export the per-model flexural (and punching) ultimate-
  strength utilization ratios from RAM — especially the worst case at the long-span/high-load
  corners — to back the "service governs, ULS satisfied without adding steel" claim with a
  minimum margin. Not derivable from data.json (service steel rates only); needs the RAM models.
- Curve figures (Figs 4–6, and Fig 10 the 40 MPa strength-comparison) plus the study-plan
  schematic (Fig 3) are now **re-plotted natively** from `software/plot_curves.py` (reads
  `ptaid/data.json`), not thesis PDF crops — this resolved the lost-Excel-originals problem,
  fixed the "SPAN AT Y-DIRECTIO" typo, and fixed Fig 3's "kn/m²"/"Mpa" unit-casing typos and
  "Dead"→"SDL" mislabel a reviewer flagged. Figs 1, 2, 7 remain crops.
- Derived-stats additions (Jul 2026, all reproduced by `software/analysis_extras.py` from
  data.json — rerun it after any grid change and reconcile the quoted numbers): §5.1
  leave-one-out interpolation check (loads 0.9%/5.8%, fcu 0.7%/3.5%, spans median 3.0%,
  p95 15%, worst 21% — conservative 2-step test); Fig 8 tornado = whole-grid ANOVA-style
  main-effect ranges (W 2.67 > X 1.87 > Y 1.56 > L 1.34 ≈ D 1.33 ≫ fcu 0.39 kg/m²);
  §5.3 Lmax/Lmin screening equation (R² 0.968, median 2.6%, p95 12%,
  max 19.8% (4-dp printed coefficients) at the 6×9 bay D2L2/40 [corrected Oct 2026; 22 of the 27 largest are at the 6×10 pair, max 16.6%] — where the orientation asymmetry is largest, see the
  refined orientation note above);
  Fig 9 design chart = exact D3L3/35 contours + corrections (+0.496+0.0195·Lmax per kN/m²,
  −0.194 per 5 MPa) → median 1.6%, p95 8.1%. Equation/chart are *screening aids* — curves,
  tables and software stay authoritative; do not present them as replacements. Table 3 =
  applicability-domain box (§5.1). QR code (paper/figures/qr_calculator.png, segno) links
  the calculator in Appendix A. Appendix strength-comparison figure renumbered Fig 8→10 (Oct 2026: now Fig. A1, MDPI appendix numbering; regexes accept A/B prefixes)
  (tornado=8, design chart=9).
- [Oct 2026: Table 2 is now the DESIGN-BASIS table; thickness is its 'Slab thickness' row] Table 2 (slab thickness vs. governing/longer span, 140–230 mm for 6–10 m) is generated in
  `build_paper.py` from the same span/depth logic reflected in `data.json`.
- Appendix B (Tables B1–B5, full page width via a 1-column continuous section) tabulates the
  complete 675-case grid — one table per X-span, cells are the fcu = 30/35/40 MPa triplet —
  generated in `build_paper.py` directly from `ptaid/data.json` so the paper is self-contained
  and byte-identical to the software. The Data Availability Statement references these tables.
- **Final format (proceedings track):** the current IEEE double-column draft (~6,200 words +
  full Appendix B grid) is the comprehensive working/review version. The DELIVERABLE is a
  **4–8 page Engineering Proceedings paper** on `IOCCI2026_proceeding_paper-template.dot`, due
  **25 Dec 2026** (post-conference). This requires a substantial CONDENSE pass: keep the core
  narrative + a few key figures (curves, tornado or design chart, validation), drop/trim the full
  675-case Appendix B table (point to the open dataset/DOI instead), and tighten the statistics.
  The abstract must be cited on the paper's first page. Do this after the conference; the IEEE
  draft stays the source of truth to distil from. (Avoid duplicate-publication: if a fuller
  journal version is ever pursued, it must add material beyond this proceedings paper.)

Resolved (3 Jul 2026): Sadek (2022) scope mined from `sadek/Sadek_2022_thesis_compressed-1.pdf`
(§5.2 schedule) — 375 ADAPT Builder models: spans 8–12 m (5×5), 5 selected DL/LL combos
(2–5 kN/m²), fcu 30/35/40, ECP 203-2007/2017, same uniform-X/banded-Y layout. Intro now contrasts
this against our 6–10 m / 9-load-case / ECP 203-2020 / RAM / 675-case grid (complementary, not a repeat).

Resolved (4 Jul 2026): ECP-edition vs software analysis of the ~12% Sadek-vs-Kotb overlap gap
(see `paper/ecp-edition-comparison.md`, codes under `/codes`). Editions 2007/2017/2018/2020 compared
directly: prestressed service stresses (Table 5-1/5-2) identical 2017=2018=2020; only the 2017
deflection *formula* differs (incremental α1/α2 vs single-α) — but MOOT because **RAM Concept has no
ECP module** (codes: ACI 318, EC2, BS8110, AS3600, CSA, IS). Hatem CONFIRMED he ran RAM on **ACI 318**
base with ECP 203-2020 stresses/deflection limits applied manually (standard Egyptian practice; steel
governed by SERVICE, ultimate satisfied w/o extra steel). [SUPERSEDED Oct 2026: the '~6% software' share came from thesis Table 3.5, whose ADAPT column is Sadek's published values and whose RAM column is the grid x1.02-1.04 — no separate software share can be isolated; see the Oct 2026 audit entry] So code≈0; the ~12% = ~6% software (RAM vs
ADAPT, both ACI-based) + ~6% modeller. Paper §2 now states the ACI-base/ECP-limits method explicitly.
Merge calibration (~0.895 factor) = software+modeller offset, well-founded. Hatem's reruns → 11–12 m
extension anchors only (no code rerun — not feasible in RAM, and immaterial). No Sadek contact.

Resolved (1 Jul 2026): Ghoneim & El-Mihilmy cited as 2023 (Hatem holds the 2023 hard copy);
[SUPERSEDED Oct 2026: Christov & Petrova REMOVED (unindexed colloquium) — replaced by Cheung 1968 J. Eng. Mech. Div.] Christov & Petrova kept as the Weimar-repository-verified IKM 2000 record (Hatem's original
PDF is lost); Hatem confirmed as Sciforum submitter/live presenter, session
"Structural and Earthquake Engineering"; ~750→675 model count (duplicative runs removed).

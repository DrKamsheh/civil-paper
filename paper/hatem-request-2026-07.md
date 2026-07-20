# Consolidated request to Hatem (July 2026, current through the latest review round)

Everything below needs your RAM models, analysis records, or local-literature
knowledge. It is the complete remaining critical path for the paper: with this
package all external review rounds to date are fully answered. The unifying
principle the reviewers converged on: move each claim from "trust me" to
"audit me" — every number should trace to an identifiable, hashable artifact.

## 1. Design-basis / reproducibility package (top ask, repeated in every round)

For the **parametric models** (not the Hemakom verification slab), a table of:

- RAM Concept exact version (thesis mixes "V8", "Version 2015", "V8i" — which one?)
- ACI 318 edition used as base code; fcu → f'c conversion applied
- ECP 203-2020 limits imposed manually: exact numerical allowable stresses at
  transfer and service (with clause numbers), tendon stress limits, deflection limit
- Load combinations used (service and ultimate), incl. any sustained-load /
  long-term deflection factors
- Tendon system: strand type & diameter (12.7 mm per thesis §4.3.1 — grade/area?),
  jacking stress, assumed immediate + long-term losses (values), effective stress
- Cover, drape rule, band width in the banded (Y) direction
- Column dimensions, storey height / boundary conditions, design-strip widths,
  mesh size / element type
- Passive (bonded) reinforcement assumption; tendon-number rounding rule
- **The precise definition of the reported kg/m² rate**: what is included/excluded
  (banded + uniform tendons? anchorage dead-ends? overlaps/waste? panel area
  basis?) and the iteration procedure defining the "lowest passing rate" (what
  was stepped, by how much, stop criterion)

## 2. Per-model check evidence for ALL 675 models (round-7 upgraded spec)

Reviewers explicitly rejected a corners-only subset AND a governing-check label
alone. For each of the 675 models (staged is fine — X=10 / Y=9–10 / D4L4 corners
first — but the target is all 675):

- **Numerical results for every service check** (transfer + service stresses,
  deflection), not just which check governed — including, per case, the
  governing check's location / design strip / load combination, and its
  demand, capacity and utilization
- ACI-based flexural ultimate utilization; punching-shear utilization at
  interior / edge / corner columns; one-way shear
- **Model/report IDs, raw RAM exports, and checksums** linking each dataset row
  to its RAM evidence file — so any grid value can be traced to a specific
  archived report
- Per case: X- and Y-direction tendon quantities, tendon count and effective
  force, and the achieved balanced-load percentage
- The **actual RAM (and ADAPT) model or template files**, any automation
  scripts, and executable run instructions — the target is that a third party
  with licences could regenerate a grid value end-to-end
- **Mesh-convergence evidence** for the parametric mesh (one refinement study
  on a representative bay suffices)
- This also settles the **DL/LL residual**: which check produces the ≤3.2%
  dead-heavy advantage in the 29 non-tied swapped-load comparisons (of 225;
  27 favour dead-heavy)? Candidates we deliberately do NOT name in the paper:
  an ultimate check binding in a few cases, sustained-load deflection, strand
  discretisation.

## 3. Benchmark-evidence records (rounds 7–8)

- The **18 RAM–ADAPT comparison pairs** (6 bays × 3 load cases): the paired
  outputs/reports behind §3's 95% (84–102%) figure, plus the **exact ADAPT
  Builder version and the matched settings** used for the comparison
- The **hospital worked example**: the take-off evidence behind the 4.9 kg/m²
  as-designed rate (drawings/BOQ extract, redactable)
- A **redacted/hashable record of workbook Sheet1** showing the 3.40 value that
  corrects thesis Table 5.5's 4.58 misprint (the paper now attributes the
  correction to Sheet1 — the record should be archivable)
- The **Hemakom verification RAM model** plus the raw 21-location deflection
  output and the mapping from potentiometer numbers to model locations
  (Table 1's evidence trail)
- The **matched-case calculation behind the ~12% Sadek-overlap figure** quoted
  in §1 (which cases were compared, and the arithmetic)

## 4. The ~75 excluded runs

A per-run manifest, not just a count: model/report ID, the parameter vector
(X, Y, SDL, LL, fcu) and the specific exclusion reason for every discarded run
("duplicative" — duplicative of which retained run, and by what measure?).

## 4b. Per-case check details (round-12 additions)

To make the strength-adequacy and service claims fully auditable, for each model:

- for flexure, punching and one-way shear: the demand, capacity and utilization,
  plus the governing location / design strip / load combination;
- whether RAM introduced any case-varying passive reinforcement or punching
  shear reinforcement (i.e. is the steel rate purely PT, or does it co-vary with
  added passive/shear steel in some cases?). If it did, its amount, type,
  location/detailing and the mapping to the affected dataset rows — so a reader
  can tell whether a given kg/m² value is PT-only or bundles other steel.

## 5. Hemakom dissertation checks (from round 2, still open)

- Confirm Slab I is one-third scale; nominal 2.75 in vs 2.9 in as-built
- Confirm the 70-psf deflection stage is the dissertation's service level
  (the 1985 banded companion paper reports 50 psf service)

## 6. Farouk et al. — one remaining question

The 2020 journal record is confirmed (International Journal of Advances in
Structural and Geotechnical Engineering 4(2), 32–43, ICASGE'19 special issue;
ACI 318M-14 basis with an ECP 203-2017 minimum-prestress provision; authors,
pages and software verified from the full text by an external reviewer). The
paper cites and compares it. The only open question for you: **the relationship
to the 2018 "…Slabs BEHAVIOR…" item** (ResearchGate 328809237) — earlier
version of the same work, or a separate companion paper?

## 7. ECP edition matched-case calculation

§2/§1 now state only that the prestressed service-stress TABLES appear unchanged
between the 2017 and 2020 editions and that the net edition effect on the final
steel rate is unknown pending matched-case calculations (the code comparison
lives in `paper/ecp-edition-comparison.md`). To move from "unknown" to a
quantified statement we need: (a) confirmation that the 2017 and 2020 prestressed
service-stress tables you worked from are identical and that ECP deflection was
applied as a manual limit, not a solver formula; and (b) at least one MATCHED-CASE
calculation — the same bay sized under the 2017 vs 2020 provisions — so the net
edition effect on the reported kg/m² rate can actually be measured, not just
argued from the code text.

## 8. Archival items (quick)

- Release route decision (needed before we can mint a DOI). Two options in
  release/PUBLISH.md — please pick one:
    - **Route A** — create a public GitHub repo from the clean release package,
      then let Zenodo archive a tagged release (needs the repo made public).
    - **Route B (keeps the working repo private)** — deposit only the release
      zip to Zenodo via a reserved DOI; the code becomes openly citable from the
      DOI landing page while the private repo (thesis PDF, /codes) stays private.
  Either way the whole sequence is ~15 minutes; if in doubt, Route B is the
  lowest-exposure path.
- The `/codes` folder holds copyrighted ECP PDFs in the (private) working repo —
  they are excluded from the public release package; confirm they should also be
  purged from the private repo, or kept private-only.
- Fig 7's underlying banded-steel data (absolute kg) so we can re-plot it
  natively like Figs 4–6 (its crop remains the paper's one low-resolution figure).

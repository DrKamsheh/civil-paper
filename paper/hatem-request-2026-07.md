# Consolidated request to Hatem (round-3 review response) — July 2026

Everything below needs your RAM models, analysis records, or local-literature
knowledge. It is the complete remaining critical path for the paper: with this
package the last three reviewer rounds are fully answered.

## 1. Design-basis / reproducibility package (reviewers' top ask, 3× repeated)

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
- The iteration procedure defining the "lowest passing rate" (what was stepped,
  by how much, stop criterion)

## 2. Per-model governing checks + ULS margins (reviewer round 1 & 3)

Export from RAM for each model (or at minimum the worst corners: X=10 with
Y=9/10 at D4L4, all three fcu):

- Which check governed the final steel (service stress? deflection?)
- Flexural ultimate utilization; punching-shear utilization at interior /
  edge / corner columns; one-way shear
- This also settles the **DL/LL residual question**: reviewers caught that
  "service always governs" and "dead-heavy needs less steel because of ultimate
  load factors" cannot both be true. Which check actually produces the ≤3.2%
  dead-heavy advantage? (Candidates: an ultimate check binding in a few cases,
  sustained-load deflection, strand discretisation.)

## 3. The ~75 excluded runs

A short manifest: what the ~750 total runs were, which ~75 were excluded and by
what objective criterion ("duplicative" — duplicative of what, exactly?).

## 4. Hemakom dissertation checks (from round 2, still open)

- Confirm Slab I is one-third scale; nominal 2.75 in vs 2.9 in as-built
- Confirm the 70-psf deflection stage is the dissertation's service level
  (the 1985 banded companion paper reports 50 psf service)

## 5. Literature question (round 3, reviewer may be wrong — please check)

The round-3 reviewer claims Farouk et al. published a **2019** paper with
"PT-rate design tables versus spans, loads and span/depth ratio, plus software
and economic comparisons," and says our 2018 Ain Shams citation is the wrong
paper. **We can find no trace of any such 2019 paper in Crossref or on the open
web** — it may be an AI-tool hallucination on their side. You know this group
(Ain Shams): did Farouk/Elafandy/Abdelmosen/Nafie publish a 2019 journal version
with design tables? If yes we must cite and discuss it; if no, we will say so in
the response letter.

## 6. Archival items (quick)

- OK to mint a Zenodo DOI for the repo/dataset release? (One click with your
  GitHub login; makes the "openly released dataset" claim archival.)
- The `/codes` folder still holds copyrighted ECP PDFs in the public repo —
  confirm removal.
- Fig 7's underlying banded-steel data (absolute kg) so we can re-plot it
  natively like Figs 4–6.

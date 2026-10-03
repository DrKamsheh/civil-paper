# IOCCI 2026 Abstract — DRAFT v1

**Venue:** 1st International Online Conference on CivilEng (IOCCI 2026), 12–13 Nov 2026, online
**Deadline:** 13 July 2026, via https://sciforum.net/event/IOCCI2026
**Format:** 200–300 words, structured (Introduction, Methods, Results, Conclusions), original & unpublished
**Session:** Structural and Earthquake Engineering
*(alternative: Construction and Material Engineering — but the work is slab design/analysis, so Structural fits best)*

---

## Title

**Design Aid Curves for Two-Way Post-Tensioned Flat Slabs (ECP 203)**

## Authors & Affiliations

Hatem Mohamed Kotb Abdu Elsayed¹, Rashad Kamsheh², Hany Ahmed Ali Abdallah¹
¹ Faculty of Engineering, Cairo University, Giza, Egypt
² Independent Researcher

*(Byline matches the paper. Order: Hatem (lead), Rashad, Hany Abdallah. Presenter: Hatem.
Hany re-added to the author list 13 Jul 2026 per author decision.)*

## Abstract (draft v2 — creative rewrite, 275 words, 8 Jul 2026)

*(v2 also fixes five claims that had drifted from the corrected paper: "live load dominant" → total
superimposed load with dead ≈ live; "identical" interchange → nearly identical; "diminishing
returns" → small ≈8% effect; orientation "consistently lowered" → removed (minor, non-systematic);
"calibrated against simplified numerical models" → validated against the one-half-scale test.)*

> **POST-SUBMISSION CORRECTION (15 Jul 2026, do NOT carry into the proceedings paper):** the
> submitted Methods sentence says "one-half-scale PT flat-plate test" — the verification specimen
> is actually the **one-third-scale** distributed-tendon slab of Hemakom (1975) / Burns & Hemakom
> (1977); "one-half-scale" was a repo-side error (see CLAUDE.md known-traps). The proceedings
> paper says one-third-scale; if Sciforum allows abstract edits before publication, fix it there too.
>
> **POST-SUBMISSION NOTE (2 Oct 2026, for the 12–13 Nov talk and the proceedings paper):** the
> parametric models are flat slabs **with drop panels** (thesis §4.2: t/3 deep, span/3 long, 500 mm
> columns, 3 × 3 panels). The submitted abstract says "flat slabs", which is correct, but the slides
> must not call the system a flat plate; and the "cross-checked against an independent analysis
> package" phrase must become "compared with an earlier ADAPT Builder study of the same system
> (Sadek, 2022)" — the thesis's ADAPT values are Sadek's published rates (see CLAUDE.md, Oct 2026 audit).

**Introduction.** Every feasibility study of a post-tensioned (PT) floor asks the same two questions: how far can the slab span, and how much prestressing steel will it need? Answering them still requires a full finite-element model for every candidate geometry, and no primary design aids calibrated to the Egyptian Code of Practice (ECP 203-2020) exist. This study condenses 675 code-compliant designs into curves, a screening equation and a free calculator that answer both questions in seconds.

**Methods.** A full-factorial parametric grid of two-way PT flat slabs was analysed in RAM Concept, first validated against published deflection measurements of a one-half-scale PT flat-plate test and cross-checked against an independent analysis package. Spans varied from 6.0 to 10.0 m in both directions in 1.0 m steps, with nine superimposed dead/live load combinations (2.0–4.0 kN/m² each) and three concrete strengths (30, 35 and 40 MPa); tendons were uniform in one direction and banded in the other, with the ECP 203-2020 allowable stresses and deflection limits governing the design.

**Results.** The steel rate is governed by the spans and the total superimposed load — dead and live load contribute almost equally — whereas raising the concrete grade from 30 to 40 MPa reduces it by only about 8%. Plotted against span, the rate is non-linear and non-monotonic, turning over within the studied range rather than following a straight line. Re-expressed in terms of the governing (longer) and shorter span, however, the whole grid is captured by a single screening equation (R² = 0.97, median error 2.6%).

**Conclusions.** The curves, tabulated grid, screening equation and an open-source estimator with a web calculator let designers select efficient spans, estimate prestressing steel and compare floor options at the feasibility stage without building a single finite-element model.

## Keywords

Post-tensioned flat slabs; design aid curves; Egyptian Code ECP 203; prestressing steel rate; RAM Concept

---

### Templates by stage (verified 1 Jul 2026 on sciforum event page)
- **Abstract (13 Jul):** no template — plain text, 200–300 words, Introduction/Methods/Results/Conclusions, pasted into the Sciforum form.
- **Slides (conference, 12–13 Nov):** no template, but IMRaD structure expected; must be converted to **PDF**; 12 min + 3 min Q&A.
- **Poster (optional):** template `2026-Poster-Template.pptx` from the event page — A0 portrait, 300 dpi, font ≥ 24.
- **Proceedings paper (after conference, due 25 Dec):** template `IOCCI2026_proceeding_paper-template.dot` from the event page — 4–8 pages, *Engineering Proceedings*, free of charge, standard MDPI peer review. The abstract must be cited on the paper's first page.
- Contact: iocci2026@mdpi.com

### Submission checklist
- [x] Thesis pushed to repo; abstract drafted from it
- [x] Word count 200–300, all four sections present (v2: 275 words incl. section labels)
- [x] Author list (13 Jul 2026): **Hatem (lead), Rashad, Hany Abdallah**; matches the paper.
      Presenter: Hatem. (Hany parked 8 Jul, re-added 13 Jul per author decision.)
- [x] Session topic selected: Structural and Earthquake Engineering (Hatem confirmed, 1 Jul 2026)
- [x] Presenter confirmed: Hatem — submits on Sciforum and presents live 12–13 Nov (1 Jul 2026)
- [ ] Supervisor (Prof. Hany Abdallah) approval of draft + author list
- [x] Sciforum account created
- [x] **SUBMITTED 13 July 2026** ✅ (title: "Design Aid Curves for Two-Way Post-Tensioned Flat
      Slabs (ECP 203)"; authors Hatem/Rashad/Hany; presenter & corresponding author Hatem;
      session S3; 289 words). Acceptance notification expected 14 Aug 2026. Save the Sciforum
      confirmation email / submission ID here: __________

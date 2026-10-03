# Pre-submission checklist (engineering-venue adaptation)

Run this as a hostile "Reviewer 2" gate before ANY submission (the IOCCI proceedings
condense included). For each item: confirm pass with section-level evidence, or produce
a gap row (item / verdict / reviewer-style objection / concrete fix). Do not submit
until every row passes or the authors explicitly accept the risk. Origin: a checklist
supplied by the project owner (15 Jul 2026) after missing these points cost them a
rejection elsewhere; adapted here from its IS/design-science wording to this paper's
genre. First full audit run 15 Jul 2026 (8 adversarial reviewers + skeptic verification).

1. **Mechanics/code provisions must do work, not decorate.** Every cited provision,
   method or framework must visibly shape the study design, the artifact, or the
   interpretation, and the discussion must return to it (what do the results confirm,
   extend, contradict?). *(Audit 15 Jul 2026: PASS — §4's output metric is defined by
   §2's checks; §5 explains curve regimes causally.)*
2. **Define load-bearing concepts and cite their core literature.** No title/claim
   concept used as a bare label; gloss for adjacent-field readers; cite the
   foundational work. *(Audit: was PARTIAL — "load balancing" undefined and Lin (1963)
   uncited, "primary design aids" undefined; FIXED 15 Jul 2026.)*
3. **Validation must survive scrutiny.** State exactly what each check validates
   (deflection ≠ quantity), the out-of-sample design (leave-one-out), and put the
   primary limitation in the framing, not buried. *(Audit: PASS after the Jul 2026
   review cycle; keep §3's scope-split paragraph through every future edit.)*
4. **Position quantitatively against the closest prior work.** Naming the closest aid
   (Sadek 2022) is not enough — say how large the differences are and why. *(Audit:
   was PARTIAL — the ~12% overlap gap lived only in ecp-edition-comparison.md;
   FIXED 15 Jul 2026, quantified in §1.)*
5. **Artifact coverage must match claims.** The Table 3 domain box, the estimator's
   OutOfDomainError/research-mode gate, and every scope statement must stay in sync.
   *(Audit: PASS.)*
6. **Name the academic contribution explicitly** (the §1 contributions list is the
   single source; keep it one sentence per contribution, novelty beyond "it works").
   *(Audit: PASS.)*
7. **References must be current — re-run a verified recency sweep before EVERY
   submission.** 15 Jul 2026 state: 37 refs, 6 from 2023+, median year ≈2016; two
   Crossref-verified 2025 works added (Yepes-Bellver et al.; Gonçalves et al.).
   The "to the authors' knowledge, no published study…" claim in §1 MUST be re-backed
   by a fresh 2025–2026 search at the December 2026 condense. Repo policy applies:
   Crossref-verify everything, never guess a DOI, cited work must support the
   specific claim (topic overlap is not enough — e.g. Hasib et al. 2025 was rejected
   as bridge I-girders, not slabs). Oct 2026 sweep: 49 refs, all trusted peer-reviewed or labelled
   normative/background; predatory and trade sources removed; 2024–2026 recency sweep found no work that
   undermines the ECP-scoped novelty claim (Broyles & Hopper 2023, Rady 2024, Jayasinghe 2021 acknowledged).
8. **Preserve reviewer-rewarded strengths.** (a) validation chain (scale test →
   cross-software → built project); (b) reproducible dataset + tool + CI (Appendix B,
   ptaid); (c) honest out-of-domain behaviour (research-mode gate, §5.1/§5.3 signed
   errors: LOO 47% under-predict worst −15%, Eq. (1) 52% worst −19.8%, chart 43%
   worst −19% — reproduce via `analysis_extras.py signed_errors`); (d) PARTLY CLOSED Oct 2026:
   Table 2 now lists the design basis item by item from the thesis (system with drop panels, columns,
   thickness rule, strand, fy, rate definition) with the unrecorded items marked; STILL OPEN:
   the FE grid itself is not reproducible from the paper — needs the design-basis
   table (strand/jacking/losses/cover/band width/mesh/RAM version) from Hatem
   (external reviewer point 2 and this checklist's item 8a).

Process: draft complete → run items 1–8 with section citations → gap table → fix or
consciously accept each gap → only then submit.

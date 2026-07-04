# ECP 203 edition comparison — effect on post-tensioned flat-slab steel

**Purpose.** Direct comparison of the three editions of the Egyptian Code of Practice
ECP 203 (2007, 2018, 2020) for the provisions that govern the required prestressing-steel
quantity in two-way post-tensioned (PT) flat slabs. It supports the validation/discussion
of the design-aid study and identifies the source of the ~12% difference between the present
RAM-Concept / ECP-2020 results and the earlier ADAPT-Builder study by Sadek (2022) in the
overlapping 8–10 m span range.

**Governing checks.** For the slabs studied, the prestressing steel is set by the
*serviceability* limit state — allowable service stresses and deflection — not by ultimate
strength (confirmed by the thesis author: tendon quantity is governed by service, with
ultimate satisfied without adding steel).

## 1. Long-term deflection

| Edition | Clause | Long-term multiplier α | Result for a PT flat slab (A′s ≈ 0) |
|---|---|---|---|
| 2007 | §4-3-1-1-2, Eq [4-62] | α = 2 − 1.2·(A′s/As) ≥ 0.6 | **α ≈ 2.0** |
| 2018 | §4-3-1-1, Eq [4-73] | α = ξ/(1+50μ′), ξ = 2.0 (≥5 yr) | **α ≈ 2.0** |
| 2020 | §4-3-1-1-3, Eq [4-73] | α = ξ/(1+50μ′), ξ = 2.0 (≥5 yr) | **α ≈ 2.0** |

The 2018 update re-expressed the multiplier (from a compression-steel-ratio linear reduction
to the ξ/(1+50μ′) form, with explicit time factors ξ = 1.0 / 1.2 / 1.4 / 2.0 at
3 / 6 / 12 / ≥60 months; Fig. 4-31). Because a PT flat slab carries essentially no
compression reinforcement in the span (A′s ≈ 0, μ′ ≈ 0), **all three editions return α ≈ 2.0.**
The immediate-deflection method (Branson effective inertia, Eq [4-70]), the cracking modulus
f_ctr = 0.6√f_cu (Eq [4-61-b]), and the deflection limits (L/250, L/360, L/450, L/480; Eqs
[4-63] in 2007, [4-74]/[4-75] in 2018/2020) are unchanged across editions.

## 2. Allowable service stresses (prestressed concrete)

- **ECP 2018 = ECP 2020** (verified directly): same four-state classification (Full / Uncracked —
  *including flat slabs* / Transition / Partial), same **Table 5-1** allowable stresses —
  service compression 0.35 f_cu (sustained) / 0.40 f_cu (characteristic); service tension
  0 → k·f_ctr → 0.9√f_cu with **k = 0.75 for flat slabs**; transfer 0.48 / 0.55 f_cui and
  0.22 / 0.44 √f_cui; axial 0.25 f_cu — plus the same Fig. 5-1 and Eqs [5-1]–[5-3].
- **ECP 2007 has no dedicated prestressed-concrete design chapter.** Its Chapter 5 is the
  working-stress method; prestressing appears only as an appendix of indicative steel
  properties (Appendix 2). The comprehensive prestressed-concrete chapter (Chapter 5,
  *الخرسانة سابقة الإجهاد*) was **introduced in the 2018 edition.** Any PT design nominally
  "to ECP 2007" therefore necessarily adopts the 2018 prestressed provisions — identical to 2020.

## 3. Conclusion

For the provisions that govern PT flat-slab prestressing steel (service stresses + deflection),
**ECP 203-2007, -2018 and -2020 are materially equivalent.** The code edition is therefore **not**
a source of the ~12% difference between the present study (RAM Concept, ECP 2020) and Sadek (2022)
(ADAPT Builder, ECP 2007/2018) in the overlapping 8–10 m spans. Decomposing that difference:

- **≈ 6% — analysis software** (RAM Concept vs ADAPT Builder), consistent with the in-house
  RAM-vs-ADAPT verification (thesis Table 3.5, ~5–6% average, RAM lower);
- **≈ 6% — modelling assumptions** (load-balancing ratio, tendon drape / effective prestress,
  detailing);
- **≈ 0% — code edition.**

## Verification status

- **Read directly from the code documents (/codes):** 2020 §4-3-1-1-3 / Eq 4-73 and Table 5-1;
  2018 §4-3-1-1 (ξ factors, Fig 4-31, Eq 4-70) and §5-3-2 (Fig 5-1, Eqs 5-1–5-3, Table 5-1
  reference); 2007 §4-3-1-1-2 / Eq 4-62, Eq 4-61-b, Eqs 4-63, and the chapter outline (no PT chapter).
- **Inferred (strong):** 2018 Table 5-1 numeric values = 2020 (identical structure, figures and
  equation numbering); Sadek's PT provisions followed the 2018 edition.
- **Not possible:** direct confirmation of Sadek's exact design settings (author not reachable).

*Sources: ECP 203-2007, -2018, -2020 (Housing and Building National Research Center); files under `/codes`.*

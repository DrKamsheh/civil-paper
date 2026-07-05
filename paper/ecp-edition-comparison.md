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

Four editions are available (2007, 2017, 2018, 2020). Sadek (2022) cited **2007 and 2017**;
Kotb (2025) used **2020**.

## 1. Long-term deflection — the one provision that DIFFERS

| Edition | Clause | Long-term method | Deflection limits |
|---|---|---|---|
| 2007 | §4-3-1-1-2, Eq [4-62] | single factor α = 2 − 1.2·(A′s/As) ≥ 0.6 (→ ≈2.0 for a PT slab) | L/250, 360, 450, 480 |
| **2017** | §4-3-1-1, Eqs [4-76…4-80] | **incremental**: Δ_incr = [ΔD + Δ_Ls](α1 − α2) + (ΔL − Δ_Ls), with two time-factors (α1 at final, α2 at finish-installation) | L/360, **240**, 480 |
| 2018 | §4-3-1-1, Eqs [4-70, 4-73] | single factor α = ξ/(1+50μ′), ξ = 2.0/1.4/1.2/1.0 | L/250, 450 |
| 2020 | §4-3-1-1-3, Eq [4-73] | single factor α = ξ/(1+50μ′) (identical to 2018) | L/250, 450 |

**2018 = 2020** (verified identical: equations, ξ factors, Fig. 4-31, limits). **2007** reduces to
α ≈ 2.0 for a PT slab (no compression steel), close to 2018/2020. **2017 is the outlier**: it
carries a more elaborate *incremental* long-term-deflection method (deflection occurring **after**
finishes, using two time-factors and an L/240 or L/480 acceptance limit) that the 2018 edition
**simplified** back to the single-α total-deflection check.

**However, this 2017-vs-2020 deflection-formula difference cannot enter either study's results,
because neither analysis package runs the ECP 203 code natively.** RAM Concept's design codes are
ACI 318 (1999–2019), AS 3600, Eurocode 2, BS 8110, CSA A23.3 and IS 456 — there is no ECP module
(confirmed by the author, H. Kotb, who ran ACI 318 as the base with ECP limits applied manually).
ADAPT Builder is likewise ACI/Eurocode-based, and Sadek's own methodology confirms the same
manual-overlay workflow rather than a native ECP module: §4.5.1 selects a *design code* (for its
strength-reduction factors) from the software's built-in list, then §4.5.3 requires the designer to
**calculate** the allowable compressive and tensile concrete stresses at transfer and service and
input them — a step that would be automatic if an ECP module existed. "Design to ECP 203" is
therefore achieved in both studies by running a built-in base code and applying ECP's *allowable
stresses and deflection limits* as manually-computed acceptance criteria. Each tool computes deflection with its own (ACI) long-term method; the ECP
deflection *formula* (α1/α2 incremental vs single-α) is never used. Only the ECP deflection *limit*
(L/250 vs L/240, a small and finish-dependent difference) and the ECP stress limits are applied —
and the stress limits are edition-independent (2017 = 2018 = 2020). The code edition thus has no
meaningful pathway to the computed steel.

## 2. Allowable service stresses (prestressed concrete)

- **ECP 2017 = 2018 = 2020** (verified directly): same four-state classification (Full / Uncracked —
  *including flat slabs* / Transition / Partial), same **Table 5-1** concrete allowable stresses —
  service compression 0.35 f_cu (sustained) / 0.40 f_cu (characteristic); service tension
  0 → k·f_ctr → 0.9√f_cu with **k = 0.75 for flat slabs**; transfer 0.48 / 0.55 f_cui and
  0.22 / 0.44 √f_cui — and the same **Table 5-2** prestressing-steel limits (0.9 f_py/0.75 f_pu
  jacking, 0.70 f_pu at transfer). The prestressed **service-stress** check is therefore
  edition-independent across 2017/2018/2020.
- **ECP 2007 has no dedicated prestressed-concrete design chapter.** Its Chapter 5 is the
  working-stress method; prestressing appears only as an appendix of indicative steel
  properties (Appendix 2). The comprehensive prestressed-concrete chapter (Chapter 5,
  *الخرسانة سابقة الإجهاد*) first appears in the **2017 edition.** Any PT design nominally
  "to ECP 2007" necessarily adopts the 2017 prestressed provisions.

## 3. Conclusion

The code edition is **ruled out** as a source of the Sadek-vs-Kotb difference, for two independent reasons:

1. **The governing provisions barely differ.** The prestressed service-stress limits (Table 5-1
   concrete, Table 5-2 steel) are *identical* across 2017/2018/2020; only the Chapter-4 deflection
   *formula* changed (2017 incremental → 2018/2020 single-α), with near-identical limits.
2. **Neither package runs ECP 203 natively.** RAM Concept (ACI 318 / Eurocode / BS / AS / CSA / IS,
   confirmed ACI base by H. Kotb) and ADAPT Builder (ACI / Eurocode / AS 3600; Sadek §4.5.1/§4.5.3
   describe selecting a built-in base code and *manually calculating* the allowable stresses) both
   run a non-ECP engine, with ECP applied as manual stress/deflection *limits*. The ECP deflection
   *formula* is never executed, so its 2017-vs-2020 difference cannot reach the result at all.

Bounding the ~12% difference in the 8–10 m overlap:

- **≈ 6% — analysis software (measured).** RAM Concept vs ADAPT Builder, from the in-house
  RAM-vs-ADAPT verification (thesis Table 3.5, mean ADAPT/RAM ≈ 1.06, RAM lower). This isolates
  *pure software* because it is the same modeller running both packages; note the sample is small
  and noisy (6 bays, cell ratios 0.98–1.19), so ~6% is indicative, not precise.
- **≈ 6% — residual (inferred, cause unconfirmed).** The part of the ~12% not explained by the
  measured software term, with the code term ruled out. Because Table 3.5 is *same-modeller* RAM-vs-
  ADAPT while the Sadek gap is *Kotb's RAM vs Sadek's ADAPT*, this residual bundles the
  *different-modeller* effect (and any software-usage differences) and cannot be itemised without
  Sadek's design settings — which are not available (author not reachable). Plausible *candidate*
  mechanisms only: load-balancing ratio, tendon drape / effective prestress, detailing, and how the
  ECP stress limits were applied. It is **not** established which of these, or in what proportion.
- **≈ 0% — code edition** (see reasons 1–2 above).

*Note (method, confirmed):* RAM Concept has no ECP module, so the parametric study was run with
**ACI 318 as the base code** (confirmed by the author, H. Kotb) and ECP 203 allowable stresses and
deflection limits imposed manually as the governing serviceability criteria — standard Egyptian
practice. The paper's methods section states this explicitly (§2).

## Verification status

- **Read directly from the code documents (/codes):** 2020 §4-3-1-1-3 / Eq 4-73 and Table 5-1;
  2018 §4-3-1-1 (ξ factors, Fig 4-31, Eq 4-70) and §5-3-2; 2017 §4-3-1-1 (Eqs 4-76–4-80 incremental
  method, α1/α2, L/240, span/depth table, modifier 0.40+f_y/700), Table 5-1 and Table 5-2 (both =
  2020); 2007 §4-3-1-1-2 / Eq 4-62, Eq 4-61-b, Eqs 4-63, and the chapter outline (no PT chapter).
- **From Sadek (2022) directly:** ADAPT does not run ECP natively — §4.5.1 selects a built-in
  design code for its strength-reduction factors and §4.5.3 requires the designer to *calculate*
  the allowable transfer/service stresses and input them (a manual overlay, not an ECP module).
  Sadek does not name which base code he selected.
- **Inferred (strong):** 2018 Table 5-1 numeric values = 2020 (identical structure, figures and
  equation numbering); Sadek's prestressed provisions followed the 2017 edition (the edition he cites
  that first contains the PT chapter).
- **Not determinable from the code text:** the net direction/magnitude of the 2017-vs-2020 deflection
  difference on required steel (needs a same-slab calculation); Sadek's exact design settings
  (author not reachable).

*Sources: ECP 203-2007, -2018, -2020 (Housing and Building National Research Center); files under `/codes`.*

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
**simplified** back to the single-α total-deflection check. The immediate-deflection method
(Branson Ie) and f_ctr = 0.6√f_cu are common to all. So Sadek's 2017 basis differs from Kotb's
2020 basis **on the deflection check only**; whether this changes the required steel depends on
how often deflection (rather than stress) governs, and in which direction — not determinable from
the code text alone.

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

Of the two serviceability checks that govern PT flat-slab prestressing steel:

- **Service stresses — edition-independent.** The prestressed concrete Table 5-1 and steel
  Table 5-2 are identical across 2017/2018/2020, so this check contributes **no** edition effect.
- **Deflection — differs for Sadek's 2017 vs Kotb's 2020.** 2018/2020 use a single-α total-deflection
  check; 2017 uses a more elaborate incremental method. This is the **only** provision that could
  introduce a code-edition effect, and only for cases where deflection (not stress) is the binding
  constraint. Its direction and magnitude cannot be read from the code text — it needs a
  same-slab, both-editions calculation.

Bounding the ~12% Sadek-vs-Kotb difference in the 8–10 m overlap:

- **≈ 6% — analysis software** (RAM Concept vs ADAPT Builder), consistent with the in-house
  RAM-vs-ADAPT verification (thesis Table 3.5, ~5–6% average, RAM lower) — the dominant, measured term;
- **≈ 6% — remaining**, from modelling assumptions (load-balancing ratio, tendon drape / effective
  prestress, detailing) **and possibly the 2017-vs-2020 deflection-method difference** on the
  deflection-governed subset. These two are not separable from published data alone.

The code edition is therefore **largely, but not entirely, ruled out**: the service-stress check is
identical, and only the deflection method changes (2017 → 2018). A one-slab RAM run under the 2017
vs the 2020 deflection provisions would isolate that remaining term.

## Verification status

- **Read directly from the code documents (/codes):** 2020 §4-3-1-1-3 / Eq 4-73 and Table 5-1;
  2018 §4-3-1-1 (ξ factors, Fig 4-31, Eq 4-70) and §5-3-2; 2017 §4-3-1-1 (Eqs 4-76–4-80 incremental
  method, α1/α2, L/240, span/depth table, modifier 0.40+f_y/700), Table 5-1 and Table 5-2 (both =
  2020); 2007 §4-3-1-1-2 / Eq 4-62, Eq 4-61-b, Eqs 4-63, and the chapter outline (no PT chapter).
- **Inferred (strong):** 2018 Table 5-1 numeric values = 2020 (identical structure, figures and
  equation numbering); Sadek's prestressed provisions followed the 2017 edition (the edition he cites
  that first contains the PT chapter).
- **Not determinable from the code text:** the net direction/magnitude of the 2017-vs-2020 deflection
  difference on required steel (needs a same-slab calculation); Sadek's exact design settings
  (author not reachable).

*Sources: ECP 203-2007, -2018, -2020 (Housing and Building National Research Center); files under `/codes`.*

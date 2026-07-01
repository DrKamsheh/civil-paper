#!/usr/bin/env python3
"""Build the CivilEng full-paper draft v1 as .docx."""
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

# Base style
style = doc.styles["Normal"]
style.font.name = "Palatino Linotype"
style.font.size = Pt(10)

def h(level, text):
    p = doc.add_heading(text, level=level)
    return p

def para(text, bold=False, italic=False, align=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    if align:
        p.alignment = align
    return p

def placeholder(text):
    p = doc.add_paragraph()
    r = p.add_run("[" + text + "]")
    r.italic = True
    r.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
    return p

# ---------------- Front matter ----------------
t = doc.add_paragraph()
r = t.add_run("Design Aid Curves for Two-Way Post-Tensioned Flat Slabs According to the Egyptian Code of Practice (ECP 203)")
r.bold = True
r.font.size = Pt(16)
t.alignment = WD_ALIGN_PARAGRAPH.LEFT

para("Hatem Mohamed Kotb Abdu Elsayed 1,* and Hany Ahmed Ali Abdallah 1", bold=True)
para("1  Department of Structural Engineering, Faculty of Engineering, Cairo University, Giza, Egypt")
para("*  Correspondence: Hat3m96@gmail.com")
placeholder("DRAFT v1 — for transfer into the MDPI CivilEng Word template before submission. "
            "Figure/table placeholders reference the thesis; export the final figures as high-resolution images.")

h(1, "Abstract")
para(
    "Two-way post-tensioned (PT) flat slabs are among the most widely used floor systems in modern "
    "construction, yet preliminary sizing and estimation of prestressing steel typically require iterative "
    "finite-element modelling, and no primary design aids calibrated to the Egyptian Code of Practice "
    "(ECP 203-2020) are currently available. This paper develops primary design aid curves that allow "
    "designers to select efficient span lengths and estimate the required prestressing steel rate directly. "
    "A parametric study of approximately 750 models was performed using RAM Concept, first validated "
    "against published field-test measurements of a post-tensioned flat plate with unbonded tendons. Spans "
    "in both directions were varied from 6.0 m to 10.0 m in 1.0 m increments; nine dead/live load "
    "combinations (2.0–4.0 kN/m² each) and three concrete compressive strengths (30, 35 and 40 MPa) "
    "were analysed, with tendons distributed uniformly in one direction and banded in the other. The "
    "resulting curves relate span, loading and concrete strength to the required prestressing steel rate "
    "(kg/m²). Span length in the banded direction and live load were the dominant parameters, whereas "
    "increasing concrete strength reduced steel demand only marginally. Statistical analysis (ANOVA, "
    "multiple regression and correlation) corroborated the static results. The proposed curves enable rapid "
    "span optimisation, prestressing steel estimation and cost analysis without full finite-element modelling."
)
para("Keywords: post-tensioned flat slabs; design aid curves; Egyptian Code ECP 203; prestressing steel rate; parametric study; RAM Concept", italic=True)

# ---------------- 1. Introduction ----------------
h(1, "1. Introduction")
para(
    "Post-tensioning is a prestressed concrete technology widely used in construction, maintenance and "
    "restoration applications. It employs prestressing steel with roughly four times the tensile strength of "
    "conventional reinforcing steel and balances the compressive and tensile stresses induced by external "
    "loads by mobilising the full concrete cross-section. Post-tensioned floors are applied in multipurpose "
    "facilities, parking garages, commercial and residential buildings, bridges and storage structures; the "
    "two-way post-tensioned flat slab is among the most common configurations owing to its economy, "
    "reduced structural depth and construction speed."
)
para(
    "At the feasibility stage, however, engineers must estimate slab thickness, efficient span lengths and "
    "the quantity of prestressing steel before any detailed model exists. International guidance (e.g., the "
    "Concrete Society TR-43, the Post-Tensioning Institute manual, and economic frame element studies) "
    "offers span-to-depth recommendations, but no primary design aids are calibrated to the Egyptian Code "
    "of Practice ECP 203-2020. In Egyptian practice this gap forces designers into iterative finite-element "
    "cycles for every candidate geometry, which is time-consuming for feasibility and cost studies."
)
para(
    "Several studies have examined PT flat slabs numerically. Hufnagel and Kang assessed secondary "
    "(hyperstatic) effects in post-tensioned flat plates; Sancheti et al. predicted deflections of PT slabs at "
    "the conceptual design stage; Kakadiya et al. and Padhiar et al. compared RC and PT flat slabs with and "
    "without drops; Farouk et al. evaluated PT slab behaviour under different tendon schemes; Shrawani and "
    "Patil compared RC and PT slab systems under IS and ACI provisions; Abdelaziz and Abdalla evaluated "
    "the cost of PT slabs in multi-storey buildings considering seismic effects; and Sadek proposed design "
    "aid curves for two-way PT flat slabs according to the Egyptian code for a limited parameter set. "
    "Collectively, this literature demonstrates the maturity of finite-element design workflows for PT "
    "floors — particularly with the RAM Concept package over the past fifteen years — but it does not "
    "provide a systematic, code-calibrated family of design aid curves covering the span, load and material "
    "ranges of common Egyptian practice."
)
para(
    "The objective of this study is therefore to conduct a comprehensive parametric investigation of "
    "two-way PT flat slabs under gravity loads according to ECP 203-2020 and to condense its results into "
    "primary design aid curves. The curves give the required prestressing steel rate (kg/m²) as a function "
    "of span in each direction, dead and live load, and concrete compressive strength, enabling rapid span "
    "selection, steel quantity estimation and cost analysis. The numerical procedure is first validated "
    "against published field-test measurements before the parametric study is executed."
)

# ---------------- 2. Design provisions ----------------
h(1, "2. Design Provisions and Analysis Approach")
para(
    "The analysis and design follow the Egyptian Code of Practice ECP 203-2020 for prestressed flat "
    "slabs, covering allowable concrete stresses at transfer and service, permissible prestressing steel "
    "stresses, minimum bonded reinforcement, and the treatment of prestress losses. Immediate losses "
    "comprise anchorage slip, elastic shortening and friction (jack internal, wobble and curvature "
    "components); long-term losses comprise shrinkage, creep and steel relaxation."
)
para(
    "Slab systems may be analysed by yield-line theory, the equivalent frame method, the finite strip "
    "method or the finite element method. The finite element method is adopted here, as implemented in the "
    "RAM Concept package, which couples a plate finite-element solver with code-based PT design checks "
    "and supports the full workflow from geometry definition to shop drawings. Tendon design parameters "
    "follow accepted practice: the balanced share of dead load is kept within the customary 60–80% range, "
    "and average precompression and tendon profiles (parabolic, with drape set by cover requirements) are "
    "selected accordingly."
)
placeholder("Optional: add Table with ECP 203 allowable stresses used (transfer/service, tension/compression) from thesis Ch. 2")

# ---------------- 3. Model verification ----------------
h(1, "3. Model Verification")
para(
    "The numerical procedure was validated against the field tests reported by Hemakom (1975), who "
    "tested a one-third-scale post-tensioned flat plate with unbonded tendons: three interconnected panels "
    "spanning 10.0 ft in each direction with 2.5 ft cantilever overhangs, an overall thickness of 2.75 in, and "
    "a span-to-depth ratio of approximately 44. The slab was prestressed with 68 tendons per direction "
    "(0.25 in seven-wire stress-relieved strands, ASTM A-416), distributed 70% in the column strips and "
    "30% in the middle strips to balance 100% of the dead load, and loaded through a whiffletree system "
    "producing sixteen load points per main panel at a service load of 70 psf."
)
para(
    "The same geometry, materials, tendon layout and bonded reinforcement were reproduced in RAM "
    "Concept with a fine quadrilateral mesh, and the whiffletree loading was converted to equivalent point "
    "loads. Computed vertical deflections at the potentiometer locations ranged between about 75% and "
    "99% of the measured values across the 21 instrumented positions, an agreement considered adequate "
    "for service-level design purposes; a companion comparison against the ADAPT package showed "
    "consistent results. The calibrated modelling procedure was then carried unchanged into the parametric "
    "study."
)
placeholder("Insert Table: measured vs. computed deflections (thesis Table 3.4) and Figure: verification model plan (thesis Figs. 3.7–3.12)")

# ---------------- 4. Parametric study ----------------
h(1, "4. Parametric Study")
para(
    "A parametric study of approximately 750 models was conducted with the validated procedure. The "
    "investigated variables were: (1) span length in both directions, from 6.0 m to 10.0 m in 1.0 m "
    "increments; (2) tendon configuration, with uniformly distributed tendons in the X-direction and banded "
    "tendons in the Y-direction throughout; (3) nine dead/live load combinations, with each of DL and LL "
    "taking values of 2.0, 3.0 and 4.0 kN/m² in addition to self-weight; and (4) concrete compressive "
    "strength fcu of 30, 35 and 40 MPa. Slab thicknesses follow the span-to-depth guidance reviewed in "
    "Section 2, and every model was designed to satisfy all ECP 203-2020 stress, strength and deflection "
    "checks. The output recorded from each model is the optimum prestressing steel rate (kg/m²)."
)
placeholder("Insert Figure: parametric study plan flowchart (thesis Fig. 4.3) and Table: parametric study matrix (thesis Table 4.1)")

# ---------------- 5. Results ----------------
h(1, "5. Results and Discussion")
h(2, "5.1. Design Aid Curves")
para(
    "The results are condensed into families of design aid curves giving the prestressing steel rate as a "
    "function of the varied span for each load case and concrete strength, with one span direction held "
    "constant per family (e.g., X = 7.0, 8.0 and 9.0 m with Y varied from 6.0 to 10.0 m). The curves allow "
    "a designer to read off, for a candidate bay size and loading, the expected prestressing steel quantity "
    "and thus to compare floor-system options and run cost analyses without building a finite-element "
    "model."
)
placeholder("Insert selected curve families (thesis Figs. 5.1–5.24, Tables 5.2–5.6); choose 4–6 representative figures for the paper")
h(2, "5.2. Parameter Effects")
para(
    "Span in the banded (Y) direction and live load emerged as the primary determinants of the "
    "prestressing steel requirement. Load cases with interchanged dead and live loads (e.g., DL = 2 with "
    "LL = 3 kN/m² versus DL = 3 with LL = 2 kN/m²) produced identical steel rates, as expected from the "
    "service-level stress checks that govern the design. Increasing concrete compressive strength reduced "
    "the steel demand, but with diminishing returns compared with span and load adjustments. For span "
    "aspect ratios Z = x/y below unity, the steel quantity is governed by the banded tendons along the "
    "Y-direction, whereas for Z above unity the uniform tendons in the X-direction govern, in both cases "
    "reflecting the higher tendon demand over the interior columns. Placing the banded tendons along the "
    "long direction and the uniform tendons along the short direction consistently improved performance "
    "and lowered the prestressing rate. Averaged over the studied cases, load variations raised the "
    "post-tensioning steel rate by roughly 8% per load-case step."
)
h(2, "5.3. Statistical Analysis")
para(
    "ANOVA, multiple regression and correlation analyses were performed on the model results to "
    "corroborate the static findings. The regression model explained 40.6% of the variability in steel "
    "requirements (R² = 0.406); span length was the most significant predictor, each 1.0 m increase raising "
    "the steel requirement by 0.374 units (p < 0.001), and span length correlated strongly with steel demand "
    "(r = 0.613). Concrete compressive strength had a statistically insignificant effect (p = 0.152; "
    "r = −0.173), each 5 MPa increment reducing steel usage by only 0.037 units. These results confirm "
    "that span selection and load estimation, rather than concrete grade, are the effective levers for "
    "optimising prestressing steel quantities."
)
h(2, "5.4. Worked Application")
para(
    "To illustrate the intended use of the curves, an existing designed project was reviewed using the "
    "generated graphs to estimate its prestressing steel rate, showing that the curves reproduce the "
    "quantities of a full design workflow with accuracy adequate for feasibility purposes."
)
placeholder("Summarise thesis Appendix A example with the key numbers: given spans/loads, curve estimate vs. actual design quantity")

# ---------------- 6. Conclusions ----------------
h(1, "6. Conclusions")
para(
    "A validated parametric study of approximately 750 two-way post-tensioned flat slab models designed "
    "to ECP 203-2020 was condensed into primary design aid curves for the prestressing steel rate. The "
    "main conclusions are:"
)
for c in [
    "The Y-direction (banded) span and the live load are the primary determinants of the prestressing "
    "steel requirement; accurate estimation of these two parameters matters most for material optimisation "
    "and structural safety.",
    "Increasing concrete compressive strength reduces steel demand only marginally and with diminishing "
    "returns; it is not an effective substitute for span and load optimisation.",
    "For span aspect ratios below unity the banded Y-direction tendons govern the steel quantity, while "
    "for ratios above unity the uniform X-direction tendons govern, reflecting the tendon demand over "
    "interior columns.",
    "Load cases with interchanged dead and live loads yield identical prestressing steel rates under the "
    "governing service-level checks.",
    "Banded tendons along the long direction combined with uniform tendons along the short direction "
    "give the lowest prestressing rates among the studied arrangements.",
    "The proposed curves enable rapid span optimisation, steel quantity estimation and cost analysis for "
    "feasibility studies without recourse to full finite-element modelling.",
]:
    doc.add_paragraph(c, style="List Bullet")
para(
    "Future work should extend the curves to additional tendon arrangements (distributed–distributed, "
    "banded–banded and mixed), lateral (seismic and wind) load effects, other analysis packages for "
    "cross-verification, PT slabs with beams, and automation of the steel-rate estimation through a "
    "programming interface; application to built projects would allow correction factors to be calibrated."
)

# ---------------- Back matter ----------------
h(1, "Author Contributions")
para("Conceptualization, methodology, software, validation, formal analysis, investigation, writing—original draft: H.M.K.; "
     "supervision, review and editing: H.A.A. All authors have read and agreed to the published version of the manuscript.")
h(1, "Funding")
para("This research received no external funding.")
h(1, "Data Availability Statement")
para("The model results and design aid curves are available from the corresponding author on reasonable request.")
h(1, "Conflicts of Interest")
para("The authors declare no conflict of interest.")

h(1, "References")
refs = [
    "The Concrete Society. Post-Tensioned Concrete Floors: Design Handbook; Technical Report No. 43; Concrete Society: Camberley, UK, 2005.",
    "Goodchild, C.H.; Webster, R.M.; Elliott, K.S. Economic Concrete Frame Elements to Eurocode 2; The Concrete Centre: Camberley, UK, 2009.",
    "Gupta, P.R. Post-Tensioning Manual; Post-Tensioning Institute: Farmington Hills, MI, USA, 2006.",
    "Post-Tensioning Institute. Post-Tensioning Manual, 6th ed.; PTI: Farmington Hills, MI, USA, 2012.",
    "FIP. Recommendations for the Design of Flat Slabs in Post-Tensioned Concrete; Cement & Concrete Association: Wexham Springs, UK, 1980.",
    "fib. Post-Tensioning in Building; Bulletin No. 31; fédération internationale du béton: Lausanne, Switzerland, 2005.",
    "American Concrete Institute. Building Code Requirements for Structural Concrete (ACI 318-19) and Commentary; ACI: Farmington Hills, MI, USA, 2019.",
    "VSL International Ltd. Post-Tensioned Slabs: Design and Construction; VSL Report Series 4.2; VSL: Bern, Switzerland, 2010.",
    "The Concrete Centre. High Tension: An Introduction to Specifying Post-Tensioned Slabs; Mineral Products Association: London, UK, 2020.",
    "Taranath, B.S. Reinforced Concrete Design of Tall Buildings; CRC Press: Boca Raton, FL, USA, 2009.",
    "ECP Committee 203. Egyptian Code of Practice for Design and Construction of Reinforced Concrete Structures (ECP 203-2020); HBRC: Giza, Egypt, 2020.",
    "Ghoneim, M.A. Design of Reinforced Concrete Structures, Vol. 3; Cairo, Egypt, 2023.",
    "Cheung, Y.; Neal, B. Finite Strip Method in Structural Analysis; Pergamon: Oxford, UK, 2013.",
    "Christov, C.T.; Petrova, L.B. Comparison of Some Variants of the Finite Strip Method for Analysis of Complex Shell Structures; 2005.",
    "Ingerslev, A. The strength of rectangular slabs. J. Inst. Struct. Eng. 1923, 1, 3–14.",
    "Hufnagel, A.; Kang, T.H.K. Assessment of secondary effects in post-tensioned flat plates. PTI J. 2012, 8, 26–42.",
    "Sancheti, G.; Nagar, R.; Agrawal, V. Prediction of deflection in post-tensioned slabs at conceptual stage of design by applying resubstitution validation technique. IJSET 2014, 3, 55–62.",
    "Kakadiya, M.G.; Dhamaliya, H.K.; Gadhiya, J. A research on comparison of RCC and post-tensioned flat slab with or without drop using software. IJSRSET 2016, 2.",
    "Padhiar, K.; Modhera, C.D.; Desai, A. Comparative parametric study for post-tension flat slab and flat slab with drop system. IJCIET 2017, 8, 33–41.",
    "Farouk, K.; Elafandy, T.; Abdelmohsen, M.; Nafie, A. Evaluation of post-tensioned concrete slabs behavior using different tendon schemes. In Proceedings of the Ain Shams University Conference, Cairo, Egypt, 2018.",
    "Padhiar, K.; Modhera, C.D.; Desai, A.K.; Vasanwala, S.A. Effect of load balancing on punching shear stress and deflection of post-tensioning flat slab with different grade of concrete. IJET 2016, 7, 157–160.",
    "Shende, S.A.; Patil, A.V. Comparative study of reinforced cement concrete slab system v/s post-tensioned slab system with reference to IS and ACI standards. IJRASET 2019, 7, 3047–3054.",
    "Abdelaziz, O.K.; Abdalla, H.A. Cost evaluation of post-tensioned slabs in multi-storey buildings considering seismic effect. In Proceedings of ICCAUA, 2021; Vol. 4, pp. 742–750.",
    "Sadek, A.G.E.G. Proposed Design Aid Curves for Two-Way Post-Tensioned Flat Slabs According to the Egyptian Code of Practice. Master's Thesis, Faculty of Engineering, Cairo University, Giza, Egypt, 2022.",
    "Hemakom, R. Strength and Behavior of Post-Tensioned Flat Plates with Unbonded Tendons. Ph.D. Thesis, The University of Texas at Austin, Austin, TX, USA, 1975.",
]
for i, r_ in enumerate(refs, 1):
    doc.add_paragraph(f"{i}. {r_}")

out = "/home/user/civil-paper/paper/CivilEng-PT-slab-design-aids-draft-v1.docx"
import os
os.makedirs(os.path.dirname(out), exist_ok=True)
doc.save(out)

# quick word count of body text
words = sum(len(p.text.split()) for p in doc.paragraphs)
print("saved:", out, "| total words in doc:", words)

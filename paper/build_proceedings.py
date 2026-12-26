#!/usr/bin/env python3
"""Build the 8-page Engineering Proceedings paper (IOCCI 2026) on MDPI's Word template.

    python3 paper/proceedings_figures.py   # only when data.json or a figure changes
    python3 paper/build_proceedings.py

Writes  docs/paper/PT-flat-slab-design-aids-proceedings.pdf   the public PDF (no MDPI branding)
        paper/build/PT-flat-slab-design-aids-proceedings.docx  the submission file (not committed)
        paper/build/PT-flat-slab-design-aids-proceedings.pdf   the submission file as PDF (not committed)

This is the condensed edition. The comprehensive one (paper/build_paper.py) is its supplementary
material, and every number printed here must agree with it (software/tests/test_proceedings.py).
The template is MDPI's, so it is downloaded rather than committed. The PDFs are made by LibreOffice;
Palatino Linotype is replaced by the metric-compatible P052 (Debian: fonts-urw-base35) where absent.

Inline markup: <i> <b> <sub> <sup>, [[key,key]] = numbered citation, {{url}} = link.
"""
import copy
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STEM = "PT-flat-slab-design-aids-proceedings"
PUBLIC_PDF = os.path.join(ROOT, "docs", "paper", STEM + ".pdf")
BUILD = os.path.join(HERE, "build")
TEMPLATE_URL = "https://www.mdpi.com/files/word-templates/engproc-template.dot"
FIGURES = ("proc_system.png", "proc_curves.png", "proc_effects.png")
MAX_PAGES, MAX_ABSTRACT_WORDS = 8, 200
CALC = "https://drkamsheh.github.io/civil-paper/"
REPO = "https://github.com/DrKamsheh/civil-paper"
EXTENDED = CALC + "paper/"

TITLE = "Design Aid Curves for Two-Way Post-Tensioned Flat Slabs (ECP 203)"
AUTHORS = ("Hatem Mohamed Kotb Abdu Elsayed <sup>1,</sup>*, Rashad Kamsheh <sup>2,</sup>* "
           "and Hany Ahmed Ali Abdallah <sup>1</sup>")
AFFILIATIONS = [
    ("<sup>1</sup>", "Department of Structural Engineering, Faculty of Engineering, Cairo University, "
                     "Giza 12613, Egypt; habdalla5@eng.cu.edu.eg"),
    ("<sup>2</sup>", "Independent Researcher, Gothenburg, Sweden"),
    ("*", "Correspondence: hatem.202110341@eng-st.cu.edu.eg (H.M.K.); rashad.kamsheh@outlook.com (R.K.)"),
    ("<sup>†</sup>", "Presented at the 1st International Online Conference on CivilEng (IOCCI 2026), online, "
                     "12–13 November 2026."),
]
ABSTRACT = (
    "Estimating the prestressing steel of two-way post-tensioned (PT) flat slabs at the feasibility stage usually "
    "requires a finite-element model per candidate geometry, and design aids calibrated to the Egyptian Code of "
    "Practice (ECP 203) remain scarce. This paper condenses a factorial grid of 675 RAM Concept designs of a 3 × "
    "3-panel flat slab with drop panels into design aid curves, a screening equation, and an open estimator and "
    "web calculator of the prestressing steel rate (kg/m²). Tendons were uniform in X and banded in Y; spans were "
    "6–10 m, superimposed dead and live loads 2–4 kN/m² each and concrete cube strengths 30–40 MPa; the steel was "
    "sized to ECP 203-2020 serviceability limits with an ACI 318-based flexural check. The modelling procedure "
    "was benchmarked against published deflections of a one-third-scale flat plate. Both spans and the total "
    "superimposed load dominated the rate, dead and live load acted almost symmetrically, and raising the "
    "strength from 30 to 40 MPa lowered it by only about 8%. The equation reproduced the grid with R² = 0.97 and "
    "a median error of 2.5%. An earlier study in other software reported rates about 12% higher in the overlap. "
    "Punching and per-direction precompression margins are undocumented.")
KEYWORDS = ("post-tensioned concrete; flat slabs; drop panels; design aids; Egyptian Code ECP 203; prestressing "
            "steel rate; load balancing; parametric study")

LM, LN, FCU = "<i>L</i><sub>max</sub>", "<i>L</i><sub>min</sub>", "<i>f</i><sub>cu</sub>"
BODY = [
("h1", "1. Introduction"),
("p", "Post-tensioned (PT) flat slabs allow thinner floors and economical long spans [[clement]], with "
      "lower embodied energy than reinforced alternatives [[miller]]. At the "
      "feasibility stage, engineers must choose spans and estimate slab thickness and prestressing steel before a "
      "detailed model exists. Span-to-depth guidance is available [[tr43,fib31,pti,gilbert]], and span-indexed charts "
      "exist for Eurocode 2 [[goodchild,jayasinghe]]. For the Egyptian Code of Practice ECP 203 [[ecp]] such aids "
      "remain scarce: the closest peer-reviewed ECP 203-2020 quantity guidance we found addresses reinforced, not "
      "post-tensioned, flat slabs [[rady]]."),
("p", "Two studies tabulate PT steel rates for Egyptian practice. Farouk et al. [[farouk]] compared design software "
      "and tendon schemes on an ACI 318M-14 basis with an ECP 203-2017 minimum-prestress provision. Sadek [[sadek]], "
      "the closest prior work, derived ECP-based curves for the same structural system as here from 375 ADAPT "
      "Builder models with spans of 8–12 m and five selected load cases, to ECP 203-2007/2017. Other work optimises "
      "the prestressing of a given slab [[macrae,kuyucular,yousif,zelickman]] or sweeps span, load and strength for "
      "embodied-carbon comparisons of PT plates [[broyles]]. To the authors’ knowledge, no published study provides a "
      "full factorial of spans, dead and live loads and concrete strengths for two-way PT flat slabs with drop panels "
      "sized to ECP 203-2020 limits, with an open dataset and estimation tool."),
("p", "This paper condenses and extends the first author’s M.Sc. thesis [[kotb]], whose RAM Concept models supply a "
      "675-case grid for spans of 6–10 m. It contributes (i) design aid curves for the prestressing steel rate; (ii) a "
      "screening equation and a design chart with their errors stated; (iii) a load-balancing consistency check that "
      "identifies where the grid departs from expectation; and (iv) an open dataset, with a Python estimator and a web "
      "calculator that estimate the amount of prestressing steel [[ptaid]]. All grid statistics were recomputed from the released data and supersede those of the "
      "thesis where they differ."),
("h1", "2. Materials and Methods"),
("h2", "2.1. Structural System and Design Basis"),
("p", f"The system is a two-way flat slab with drop panels at all 16 columns of a 3 × 3-panel floor (Figure 1; Table "
      f"1). Drop panels change the stiffness and equivalent prestress loads of the column regions [[zhou]], so the "
      f"results do not apply to flat plates. The slab thickness <i>t</i> is the longer span {LM} divided by 45, rounded "
      f"up to 10 mm: 140, 160, 180, 200 and 230 mm for {LM} = 6, 7, 8, 9 and 10 m. Every rate reported here is "
      f"conditional on this rule. In every model the tendons are uniformly distributed in the X direction and banded along "
      f"the column lines in the Y direction."),
("fig", "proc_system.png", 5.45, "Figure 1. Schematic of the parametric system: (<b>a</b>) plan, with uniform tendons in X "
      "(thin lines), banded tendons in Y (dashed), columns (black) and drop panels (grey); (<b>b</b>) section at a column. "
      "Band width and tendon drape were not recorded and are indicative only.", False),
("p", "RAM Concept implements ACI 318 [[aci]] but not ECP 203. Following Egyptian practice, the models therefore used "
      "ACI 318 as the analysis and ultimate-strength basis, while the prestressing steel was sized to ECP 203-2020 "
      "limits imposed on every model: allowable concrete stresses at transfer and service, permissible tendon "
      "stresses and the deflection limit [[ecp,ghoneim]]. Tendons were laid out by load balancing [[lin,aalami]], with "
      "60–80% of the dead load as guidance [[jurgens,samarakoon]]. The flexural "
      "strength check was also satisfied without additional prestressing steel, so the rates include no "
      "ultimate-strength increment. The first author reports that the models were also designed to satisfy punching "
      "shear, but no punching or one-way-shear utilizations are documented. Because punching often governs the ultimate "
      "limit state of PT flat slabs [[silva,elsheshtawy]], it must be checked at the column and at the drop-panel "
      "perimeter in every project."),
("table", "Table 1. Design basis and applicability domain. Outside this domain, project-specific analysis is required.",
  (2050, 5807), ["Item", "Basis"], [
   ["Spans <i>X</i>, <i>Y</i>", "6, 7, 8, 9, 10 m each; 3 × 3 equal panels; no cantilevers"],
   ["Columns; drop panels", f"500 × 500 mm; {LM}/3 × {LM}/3 in plan, projecting <i>t</i>/3 below the soffit <sup>1</sup>"],
   ["Superimposed loads", "dead (SDL) and live (LL) 2, 3, 4 kN/m² each: nine load cases; gravity only"],
   ["Concrete", f"cube strength {FCU} = 30, 35, 40 MPa, entered as converted cylinder strength <sup>1</sup>"],
   ["Tendons", "12.7 mm unbonded strand; uniform in X, banded in Y"],
   ["Checks", "ECP 203-2020 stress and deflection limits; ACI 318 flexural strength"],
   ["Not recorded", "effective prestress and losses, drape, band width, achieved balanced share, software build, and "
                    "utilizations for flexure, punching and precompression"],
  ], "<sup>1</sup> As reported by the first author; the cube-to-cylinder conversion factor was not recorded."),
("h2", "2.2. Benchmark of the Modelling Procedure"),
("p", "The procedure was benchmarked against a published one-third-scale test of a nine-panel PT flat plate with "
      "unbonded, distributed tendons [[hemakom,burns]]. At the 70 psf (3.35 kN/m²) service-level load stage, the model "
      "over-predicted the deflection at all 21 gauges with reported readings, by 19% of the measured value on average "
      "and by up to 40% (mean absolute error 0.015 in, i.e., 0.38 mm). This tests the prediction of deflection for a "
      "plate of uniform thickness. It validates neither the modelling of drop panels nor the steel quantities, for "
      "which the only external comparison is that of Section 4.1."),
("h2", "2.3. Parametric Grid and Output"),
("p", "The grid is a full factorial of 25 span combinations, nine load cases and three concrete strengths, i.e., 675 "
      "designs. The output is the prestressing steel rate <i>q</i> (kg/m²): the total strand mass of the nine-panel "
      "model divided by 3<i>X</i> × 3<i>Y</i>, at the lowest rate that passed the checks under the fixed layout rules. It "
      "averages corner, edge and interior panels, excludes passive reinforcement and is not a formal optimum."),
("p", "Two groups of values are provisional. First, the minimum average precompression of ECP 203 (0.9 N/mm²) was, "
      "according to the first author, checked in each direction in every model. The strand masses recorded per "
      "direction at 40 MPa nevertheless imply lower values in the shorter-span direction of bays whose spans differ by "
      "2 m or more, for an assumed effective prestress of about 1200 MPa. Until this discrepancy is resolved, the rates "
      "of such bays may be understated. Second, the cell at <i>X</i> = 10 m, <i>Y</i> = 6 m is flagged for re-analysis "
      "(Section 3.4)."),
("h1", "3. Results"),
("h2", "3.1. Design Aid Curves"),
("p", f"Figure 2 shows the curves for {FCU} = 30 MPa; the complete grid is tabulated in the Supplementary Materials. For "
      "a candidate bay, the designer reads <i>q</i> directly and interpolates linearly between curves. The curves are not "
      "linear in span, and 130 of the 135 rate–<i>Y</i> curves are non-monotonic. For <i>X</i> = 6 and 10 m the minimum lies "
      "at <i>Y</i> = 7 m, whereas for <i>X</i> = 7–9 m the rate rises from the shortest span and rolls over near "
      "<i>Y</i> = 8–9 m. Lengthening the longer span lowers the rate in 91 of 324 comparisons, so <i>q</i> is not a "
      "monotonic function of the longer span either."),
("fig", "proc_curves.png", 7.2, f"Figure 2. Design aid curves: prestressing steel rate <i>q</i> against span <i>Y</i> at "
      f"{FCU} = 30 MPa for <i>X</i> = 6, 8 and 10 m (columns) and SDL = 2, 3 and 4 kN/m² (rows). Dotted boxes mark the "
      "flagged cell at <i>X</i> = 10 m, <i>Y</i> = 6 m (Section 3.4).", True),
("h2", "3.2. Effect of Load, Span and Concrete Strength"),
("p", "The total superimposed load has the largest main effect, followed by the two spans (Figure 3a). Each additional "
      "1 kN/m² raises <i>q</i> by 0.52–0.73 kg/m², i.e., by 13–16% of the family mean. Dead and live load act almost "
      "symmetrically: interchanging them leaves <i>q</i> unchanged in 196 of 225 comparisons and changes it by at most "
      "3.2% in the others, 27 of which favour the dead-heavy case. The mechanism of this small residual is not known. "
      "Concrete strength is a weak lever: raising it from 30 to 40 MPa lowers <i>q</i> by about 8%, without a diminishing "
      "return per 5 MPa step."),
("h2", "3.3. Tendon Orientation"),
("p", "Because tendons are banded in Y throughout, transposing X and Y compares a bay banded along its longer span with "
      "the same bay banded along its shorter span. For aspect ratios up to 1.5 the two differ by 2.4% on average, but the "
      "sign changes between bay shapes and the tail is wide: at 6 × 9 m, banding the shorter span needs less steel in 25 "
      "of 27 cases, by up to 21.1%. At 6 × 10 m the opposite holds: banding the longer span needs less in all 27 cases, by "
      "19% on average and up to 25%. No universal banding rule follows. Both bays belong to the provisional groups of "
      "Section 2.3, so rectangular bays should be checked in both orientations and confirmed by analysis."),
("fig", "proc_effects.png", 7.2, "Figure 3. (<b>a</b>) Range of the mean steel rate as each parameter sweeps its studied "
      "range, averaged over all other cases. (<b>b</b>) Design chart at the reference case; dots are computed designs. For other "
      f"cases, add (0.49 + 0.02{LM})(<i>w</i> − 6) and −0.19({FCU} − 35)/5 kg/m², with <i>w</i> = SDL + LL in kN/m², "
      f"{LM} in m and {FCU} in MPa.", True),
("h2", "3.4. Load-Balancing Consistency Check"),
("p", "Load balancing [[lin]] implies a rate proportional to <i>w</i><sub>s</sub>(<i>X</i>² + <i>Y</i>²)/<i>a</i>, where "
      "<i>w</i><sub>s</sub> is the service load including self-weight and <i>a</i> the tendon drape, here assumed as "
      f"<i>t</i> − 65 mm. Fitted to the grid with two further constants (an intercept and a √{FCU} term), this form gives "
      "R² = 0.96 and, outside the flagged cell, reproduces the direction of 88% of the changes between adjacent <i>Y</i> spans, "
      "including the minimum "
      "at <i>Y</i> = 7 m for <i>X</i> = 6 m, where the slab thickens from 140 to 160 mm. Much of the curve shape is thus "
      "consistent with the stepped thickness rule. One cell departs clearly: at <i>X</i> = 10 m, <i>Y</i> = 6 m the rates lie "
      "a median 21% above the fit, and lengthening <i>Y</i> to 7 m at constant thickness lowers them in all 27 cases, whereas "
      "the fit predicts a rise. Without this cell R² is 0.99. Its origin, mechanical or procedural, is unknown. It drives the "
      "dip at <i>X</i> = 10 m, the orientation effect at 6 × 10 m and most of the largest interpolation errors."),
("h2", "3.5. Screening Equation and Error of the Aids"),
("p", f"Expressed in the longer and shorter spans, {LM} and {LN}, the whole grid is summarised by"),
("eq", f"<i>q</i> = −6.9631 + 0.5576{LM} + 0.0878{LM}² + 1.0915{LN} + 0.1668{LN}² − 0.3050{LM}{LN} + (0.4921 + "
       f"0.0200{LM})<i>w</i> − 0.0385{FCU},", "(1)"),
("p0", f"with <i>q</i> in kg/m², spans in m, <i>w</i> = SDL + LL in kN/m² and {FCU} in MPa (R² = 0.968). Table 2 lists the "
       "errors. The grid is deterministic, so they are descriptive, not inferential. The cross-validation holds out whole "
       "groups of cases with identical predictors to avoid leakage [[roberts]]. The interpolation tests remove a grid value "
       "and re-predict it across twice the grid step, which is coarser than actual use. All aids err on both sides and must "
       "not be taken as conservative. Equation (1) cannot distinguish orientation, and its largest errors occur at the "
       "6 × 9 m and 6 × 10 m bays."),
("table", "Table 2. Absolute errors of the design aids relative to the 675-case grid (%); the last column is the share of "
  "cases under-predicted.",
  (3457, 1000, 1300, 1000, 1100), ["Aid or test", "Median", "95th Percentile", "Max.", "Under-Predicted"], [
   ["Equation (1), all cases", "2.5", "12.1", "19.5", "51"],
   ["Equation (1), grouped 5-fold cross-validation", "2.6", "12.9", "20.2", "–"],
   ["Design chart (Figure 3b) with corrections", "1.5", "7.8", "18.8", "43"],
   ["Interpolation over load (one axis)", "0.9", "3.4", "8.8", "–"],
   ["Interpolation over span (one axis)", "3.0", "14.8", "21.0", "47"],
   ["Interpolation over both spans together", "5.8", "11.6", "12.8", "77"],
  ], None),
("h1", "4. Discussion"),
("h2", "4.1. Comparison with an Earlier ECP Study"),
("p", f"Sadek [[sadek]] analysed the same system, with the same thickness rule, in ADAPT Builder to ECP 203-2007/2017. The two "
      "grids share 108 cases with spans of 8–10 m and identical slab thicknesses. Sadek’s rates are higher in every one, by "
      "12% on average (1–36%). The offset combines software, modeller assumptions and code edition, which cannot be "
      "separated without matched-case calculations. It does not validate either set, but it indicates the uncertainty to be "
      "attached to any single value."),
("h2", "4.2. Use of the Aids"),
("p", "The estimator ptaid and the web calculator [[ptaid]] interpolate the grid, compare both tendon orientations, flag the "
      "provisional bays and return no value outside the domain of Table 1 unless an explicitly labelled research mode is "
      "selected. As an illustration, a completed hospital floor with average spans of 9.0 × 7.0 m, "
      f"{FCU} = 40 MPa and SDL = LL = 4 kN/m² gives <i>q</i> = 5.7 kg/m², about 16% above the as-designed 4.9 kg/m². Its "
      "grid is irregular and its slab system and thickness differ from Table 1, so this single example is not a validation. "
      "The aids supply the prestressing steel input to a cost study; they do not replace design."),
("h2", "4.3. Limitations"),
("p", "The results rest on one modeller, one software package, one tendon layout and one thickness rule, under gravity load. "
      "Strength, punching and precompression utilizations are not documented, and we found no publicly available full-scale "
      "test of an ECP-designed PT flat slab for comparison. Future work should re-analyse the flagged cell, resolve the "
      "per-direction precompression of strongly rectangular bays, and extend the grid to other tendon layouts, longer spans "
      "and lateral loading."),
("h1", "5. Conclusions"),
("p", "A grid of 675 two-way PT flat slabs with drop panels, sized to ECP 203-2020 serviceability limits with an ACI "
      "318-based flexural check, was condensed into feasibility-stage design aids. The main findings are as follows:"),
("ul", [
    "Total superimposed load and both spans dominate the steel rate. Dead and live load are almost interchangeable, and "
    "raising the concrete strength from 30 to 40 MPa saves only about 8%.",
    "The rate is not monotonic in span. A load-balancing fit that includes the stepped thickness rule reproduces most of the "
    "curve shapes (R² = 0.96), except at one flagged cell.",
    "No universal banding preference exists; the orientation that needs less steel reverses between 6 × 9 m and 6 × 10 m bays.",
    "Equation (1) and the design chart reproduce the grid with median errors of 2.5% and 1.5%, on both sides; the tabulated "
    "grid and the software remain the reference values.",
    "An earlier study of the same system gave rates about 12% higher, and the rates of strongly rectangular bays are "
    "provisional. The aids support the comparison of candidate spans, not final design."]),
]
BACK = [
    ("Supplementary Materials", "The extended edition of this paper, with the "
     "complete 675-case grid (Tables B1–B5), the itemised design basis, the measured and computed benchmark deflections, the "
     "per-direction strand-mass analysis and a description of the software, is available at {{" + EXTENDED + "}}."),
    ("Author Contributions", "Conceptualization, methodology, software, formal analysis, investigation and writing—original "
     "draft preparation, H.M.K.; validation and writing—review and editing, R.K.; supervision and writing—review and "
     "editing, H.A.A. All authors have read and agreed to the published version of the manuscript."),
    ("Funding", "This research received no external funding."),
    ("Institutional Review Board Statement", "Not applicable."),
    ("Informed Consent Statement", "Not applicable."),
    ("Data Availability Statement", "The original data presented in the study are openly available on GitHub at {{" + REPO +
     "}}: the 675-case dataset, the per-direction strand masses, the ptaid source code and tests, and the analysis "
     "scripts. Thirteen values printed in the source thesis were replaced by the as-run values, each logged in the "
     "repository. The source thesis and spreadsheet are available from the first author on request."),
    ("Conflicts of Interest", "The authors declare no conflicts of interest."),
]
# MDPI (ACS-type) reference style. The DOI ties each entry to its verified record in references.json.
REFS = {
 "clement": "Clément, T.; Ramos, A.P.; Fernández Ruiz, M.; Muttoni, A. Design for punching of prestressed concrete slabs. <i>Struct. Concr.</i> <b>2013</b>, <i>14</i>, 157–167. {{https://doi.org/10.1002/suco.201200028}}.",
 "miller": "Miller, D.; Doh, J.-H.; Mulvey, M. Concrete slab comparison and embodied energy optimisation for alternate design and construction techniques. <i>Constr. Build. Mater.</i> <b>2015</b>, <i>80</i>, 329–338. {{https://doi.org/10.1016/j.conbuildmat.2015.01.071}}.",
 "tr43": "The Concrete Society. <i>Post-Tensioned Concrete Floors: Design Handbook</i>, 2nd ed.; Technical Report 43; The Concrete Society: Camberley, UK, 2005.",
 "fib31": "International Federation for Structural Concrete. <i>Post-Tensioning in Buildings</i>; fib Bulletin No. 31; fib: Lausanne, Switzerland, 2005. {{https://doi.org/10.35789/fib.BULL.0031}}.",
 "pti": "Post-Tensioning Institute. <i>Post-Tensioning Manual</i>, 6th ed.; Post-Tensioning Institute: Phoenix, AZ, USA, 2006.",
 "gilbert": "Gilbert, R.I. Determination of slab thickness in suspended post-tensioned floor systems. <i>ACI Struct. J.</i> <b>1989</b>, <i>86</i>, 602–607. {{https://doi.org/10.14359/3292}}.",
 "goodchild": "Goodchild, C.H.; Webster, R.M.; Elliott, K.S. <i>Economic Concrete Frame Elements to Eurocode 2</i>; CCIP-025; The Concrete Centre: Camberley, UK, 2009.",
 "jayasinghe": "Jayasinghe, A.; Orr, J.; Ibell, T.; Boshoff, W.P. Comparing the embodied carbon and cost of concrete floor solutions. <i>J. Clean. Prod.</i> <b>2021</b>, <i>324</i>, 129268. {{https://doi.org/10.1016/j.jclepro.2021.129268}}.",
 "ecp": "Egyptian Code of Practice Committee 203. <i>Egyptian Code for Design and Construction of Concrete Structures (ECP 203-2020)</i>; Housing and Building National Research Center: Giza, Egypt, 2020. (In Arabic)",
 "rady": "Rady, M. Application of evolutionary algorithms to design economic flat slab buildings based on the intended function. <i>Sci. Rep.</i> <b>2024</b>, <i>14</i>, 8826. {{https://doi.org/10.1038/s41598-024-58763-8}}.",
 "farouk": "Farouk, K.; Elafandy, T.; Abdelmosen, M.; Nafie, A. Evaluation of post-tensioned concrete slabs design software using different tendons schemes. <i>Int. J. Adv. Struct. Geotech. Eng.</i> <b>2020</b>, <i>4</i>, 32–43. {{https://doi.org/10.21608/asge.2020.270790}}.",
 "sadek": "Sadek, A.G.E.G. Proposed Design Aid Curves for Two Way Post-Tensioned Flat Slabs According to the Egyptian Code of Practice. Master’s Thesis, Cairo University, Giza, Egypt, 2022.",
 "macrae": "MacRae, A.J.; Cohn, M.Z. Optimization of prestressed concrete flat plates. <i>J. Struct. Eng.</i> <b>1987</b>, <i>113</i>, 943–957. {{https://doi.org/10.1061/(ASCE)0733-9445(1987)113:5(943)}}.",
 "kuyucular": "Kuyucular, A. Prestressing optimization of concrete slabs. <i>J. Struct. Eng.</i> <b>1991</b>, <i>117</i>, 235–254. {{https://doi.org/10.1061/(ASCE)0733-9445(1991)117:1(235)}}.",
 "yousif": "Yousif, S.; Saka, M.P. Optimum design of post-tensioned flat slabs with its columns to ACI 318-11 using population based beetle antenna search algorithm. <i>Comput. Struct.</i> <b>2021</b>, <i>256</i>, 106520. {{https://doi.org/10.1016/j.compstruc.2021.106520}}.",
 "zelickman": "Zelickman, Y.; Amir, O. Optimization of post-tensioned concrete slabs for minimum cost. <i>Eng. Struct.</i> <b>2022</b>, <i>259</i>, 114132. {{https://doi.org/10.1016/j.engstruct.2022.114132}}.",
 "broyles": "Broyles, J.M.; Hopper, M.W. Assessment of the embodied carbon performance of post-tensioned voided concrete plates as a sustainable floor solution in multi-story buildings. <i>Eng. Struct.</i> <b>2023</b>, <i>295</i>, 116847. {{https://doi.org/10.1016/j.engstruct.2023.116847}}.",
 "kotb": "Kotb, H.M. Design Aids for Post-Tensioned Concrete Slabs According to the Egyptian Code. Master’s Thesis, Cairo University, Giza, Egypt, 2025.",
 "ptaid": "Kotb, H.M.; Kamsheh, R.; Abdallah, H.A.A. ptaid: Dataset, Estimator and Web Calculator for Two-Way Post-Tensioned Flat Slabs, Version 1.1.0. Available online: {{" + CALC + "}} (accessed on 22 December 2026).",
 "zhou": "Zhou, W. Analysis of non-prismatic two-way post-tensioned slabs. <i>KSCE J. Civ. Eng.</i> <b>2018</b>, <i>22</i>, 1782–1791. {{https://doi.org/10.1007/s12205-017-1129-1}}.",
 "aci": "American Concrete Institute. <i>Building Code Requirements for Structural Concrete (ACI 318-19) and Commentary (ACI 318R-19)</i>; American Concrete Institute: Farmington Hills, MI, USA, 2019. {{https://doi.org/10.14359/51716937}}.",
 "ghoneim": "Ghoneim, M.A.; El-Mihilmy, M.T. <i>Design of Reinforced Concrete Structures</i>; Cairo University: Giza, Egypt, 2023; Volume 3.",
 "lin": "Lin, T.Y. Load-balancing method for design and analysis of prestressed concrete structures. <i>ACI J. Proc.</i> <b>1963</b>, <i>60</i>, 719–742. {{https://doi.org/10.14359/7874}}.",
 "aalami": "Aalami, B.O. Load balancing: A comprehensive solution to post-tensioning. <i>ACI Struct. J.</i> <b>1990</b>, <i>87</i>, 662–670. {{https://doi.org/10.14359/2970}}.",
 "jurgens": "Aalami, B.O.; Jurgens, J.D. Guidelines for the design of post-tensioned floors. <i>Concr. Int.</i> <b>2003</b>, <i>25</i>, 77–83.",
 "samarakoon": "Samarakoon, S.M.S.M.K.; Hodne, B. Parametric study of different unbonded tendon layouts in pre-stressed concrete flat plates. <i>Int. J. Concr. Struct. Mater.</i> <b>2020</b>, <i>14</i>, 56. {{https://doi.org/10.1186/s40069-020-00433-w}}.",
 "silva": "Silva, R.J.C.; Regan, P.E.; Melo, G.S.S.A. Punching of post-tensioned slabs—Tests and codes. <i>ACI Struct. J.</i> <b>2007</b>, <i>104</i>, 123–132. {{https://doi.org/10.14359/18524}}.",
 "elsheshtawy": "Elsheshtawy, S.S.; Shoeib, A.K.; Hassanin, A.; Ors, D.M. Influence of the distribution and level of post-tensioning force on the punching shear of flat slabs. <i>Designs</i> <b>2023</b>, <i>7</i>, 1. {{https://doi.org/10.3390/designs7010001}}.",
 "hemakom": "Hemakom, R. Strength and Behavior of Post-Tensioned Flat Plates with Unbonded Tendons. Ph.D. Thesis, The University of Texas at Austin, Austin, TX, USA, 1975.",
 "burns": "Burns, N.H.; Hemakom, R. Test of scale model post-tensioned flat plate. <i>J. Struct. Div.</i> <b>1977</b>, <i>103</i>, 1237–1255. {{https://doi.org/10.1061/jsdeag.0004650}}.",
 "roberts": "Roberts, D.R.; Bahn, V.; Ciuti, S.; Boyce, M.S.; Elith, J.; Guillera-Arroita, G.; Hauenstein, S.; Lahoz-Monfort, J.J.; Schröder, B.; Thuiller, W.; et al. Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. <i>Ecography</i> <b>2017</b>, <i>40</i>, 913–929. {{https://doi.org/10.1111/ecog.02881}}.",
}
PREPRINT_NOTE = "Manuscript prepared for Engineering Proceedings (IOCCI 2026) · not peer reviewed"


# ------------------------------------------------------------------ text helpers (stdlib only)
def strings():
    """Every printed string in document order (the source of the citation order)."""
    out = [ABSTRACT]
    for b in BODY:
        for part in b[1:]:
            stack = [part]
            while stack:
                v = stack.pop(0)
                if isinstance(v, str): out.append(v)
                elif isinstance(v, (list, tuple)): stack = list(v) + stack
    return out + [t for _, t in BACK]


def citation_order():
    order = []
    for s in strings():
        for m in re.finditer(r"\[\[(.+?)\]\]", s):
            order += [k for k in m.group(1).split(",") if k not in order]
    return order


def cite(keys, order):
    """[1], [1,2], [3–6]: MDPI's numbered form."""
    n, runs = sorted(order.index(k) + 1 for k in keys.split(",")), []
    for i in n:
        if runs and i == runs[-1][1] + 1: runs[-1][1] = i
        else: runs.append([i, i])
    return "[" + ",".join(str(a) if a == b else f"{a}–{b}" if b > a + 1 else f"{a},{b}" for a, b in runs) + "]"


def plain(s):
    order = citation_order()
    s = re.sub(r"\[\[(.+?)\]\]", lambda m: cite(m.group(1), order), s)
    return re.sub(r"</?(?:i|b|sub|sup)>|\{\{|\}\}", "", s)


def source_fingerprint():
    h = hashlib.sha256()
    for rel in ("build_proceedings.py",) + tuple("figures/" + f for f in FIGURES):
        with open(os.path.join(HERE, rel), "rb") as f: data = f.read()
        if rel.endswith(".py"): data = data.replace(b"\r\n", b"\n")
        h.update(rel.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


# ------------------------------------------------------------------ Word document
def template():
    """MDPI's .dot, cached in paper/build/, as a python-docx document."""
    import docx
    path = os.path.join(BUILD, "engproc-template.dot")
    if not os.path.exists(path):
        req = urllib.request.Request(TEMPLATE_URL, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=60).read()
        with open(path, "wb") as f: f.write(data)
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zi.namelist():
            d = zi.read(n)
            if n == "[Content_Types].xml":
                d = d.replace(b"wordprocessingml.template.main+xml", b"wordprocessingml.document.main+xml")
            zo.writestr(n, d)
    buf.seek(0)
    return docx.Document(buf)


def build_docx(out, preprint):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Inches, Pt
    from docx.table import Table
    d = template(); body = d.element.body; order = citation_order()
    editor_box = copy.deepcopy(next(body.iterchildren(qn("w:tbl"))))
    eq_box = next(copy.deepcopy(t) for t in body.iterchildren(qn("w:tbl")) if "(1)" in "".join(t.itertext()))
    for el in list(body):
        if el.tag != qn("w:sectPr"): body.remove(el)
    sect = body.find(qn("w:sectPr"))

    def add_runs(p, text, size=None):
        text = re.sub(r"\[\[(.+?)\]\]", lambda m: cite(m.group(1), order), text)
        st = dict(i=False, b=False, sub=False, sup=False); url = None
        for tok in re.split(r"(</?(?:i|b|sub|sup)>|\{\{|\}\})", text):
            m = re.fullmatch(r"<(/?)(i|b|sub|sup)>", tok)
            if m: st[m.group(2)] = not m.group(1); continue
            if tok in ("{{", "}}"): url = tok == "{{"; continue
            if not tok: continue
            r = p.add_run(tok)
            if st["i"]: r.italic = True
            if st["b"]: r.bold = True
            if st["sub"]: r.font.subscript = True
            if st["sup"]: r.font.superscript = True
            if size: r.font.size = Pt(size)
            if url:
                h = OxmlElement("w:hyperlink")
                h.set(qn("r:id"), p.part.relate_to(tok, RT.HYPERLINK, is_external=True))
                r._r.addprevious(h); h.append(r._r)
        return p

    def P(style, text="", **kw):
        p = d.add_paragraph(style=style); add_runs(p, text, **kw); return p

    P("MDPI_1.1_article_type", "<i>Proceeding Paper</i>")
    P("MDPI_1.2_title", TITLE + " <sup>†</sup>")
    P("MDPI_1.3_authornames", AUTHORS)
    if not preprint: sect.addprevious(editor_box)
    for mark, t in AFFILIATIONS: P("MDPI_1.6_affiliation", mark + "\t" + t)
    P("MDPI_1.7_abstract", "<b>Abstract</b>").alignment = WD_ALIGN_PARAGRAPH.LEFT
    P("MDPI_1.7_abstract", ABSTRACT).paragraph_format.space_before = Pt(0)
    P("MDPI_1.8_keywords", "<b>Keywords:</b> " + KEYWORDS)
    P("MDPI_1.9_line")
    bullet_num = "4"
    for b in BODY:
        k = b[0]
        if k == "h1": P("MDPI_2.1_heading1", b[1]).paragraph_format.keep_with_next = True
        elif k == "h2": P("MDPI_2.2_heading2", b[1]).paragraph_format.keep_with_next = True
        elif k == "p": P("MDPI_3.1_text", b[1])
        elif k == "p0": P("MDPI_3.2_text_no_indent", b[1])
        elif k == "ul":
            for t in b[1]:
                p = P("MDPI_3.8_bullet", t)
                if p.style.element.find(".//" + qn("w:numPr")) is None:
                    p._p.get_or_add_pPr().append(parse_xml(
                        f'<w:numPr {nsdecls("w")}><w:ilvl w:val="0"/><w:numId w:val="{bullet_num}"/></w:numPr>'))
        elif k == "eq":
            t = copy.deepcopy(eq_box); sect.addprevious(t); tab = Table(t, d)
            for c, txt in zip(tab.rows[0].cells, b[1:]):
                p = c.paragraphs[0]
                for r in list(p.runs): r._r.getparent().remove(r._r)
                add_runs(p, txt)
        elif k == "fig":
            p = P("MDPI_5.2_figure"); p.paragraph_format.keep_with_next = True
            if not b[4]: p.paragraph_format.left_indent = Pt(130.4)
            p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(4)
            p.add_run().add_picture(os.path.join(HERE, "figures", b[1]), width=Inches(b[2]))
            pr = p._p.find(".//" + qn("wp:docPr")); pr.set("descr", plain(b[3]))
            p = P("MDPI_5.1_figure_caption", re.sub(r"^(Figure \d+\.)", r"<b>\1</b>", b[3]))
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(9)
        elif k == "table":
            _, cap, widths, head, rows, foot = b
            p = P("MDPI_4.1_table_caption", re.sub(r"^(Table \d+\.)", r"<b>\1</b>", cap))
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(4)
            t = parse_xml(
                f'<w:tbl {nsdecls("w")}><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblInd w:w="2608" '
                'w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="auto"/><w:bottom '
                'w:val="single" w:sz="8" w:space="0" w:color="auto"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:left w:w="40" w:type="dxa"/><w:right w:w="40" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                '<w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid></w:tbl>")
            for ri, row in enumerate([head] + rows):
                tr = OxmlElement("w:tr")
                tr.append(parse_xml(f'<w:trPr {nsdecls("w")}><w:cantSplit/>' + ("<w:tblHeader/>" if not ri else "") + "</w:trPr>"))
                for w in widths:
                    tr.append(parse_xml(
                        f'<w:tc {nsdecls("w")}><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>' +
                        ('<w:tcBorders><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tcBorders>'
                         if not ri else "") + '<w:vAlign w:val="center"/></w:tcPr><w:p/></w:tc>'))
                t.append(tr)
            sect.addprevious(t); tab = Table(t, d)
            for ri, row in enumerate([head] + rows):
                for ci, txt in enumerate(row):
                    p = tab.rows[ri].cells[ci].paragraphs[0]; p.style = d.styles["MDPI_4.2_table_body"]
                    if ci == 0 or len(head) == 2: p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(1.2)
                    if ri < len(rows): p.paragraph_format.keep_with_next = True
                    add_runs(p, f"<b>{txt}</b>" if ri == 0 else txt, size=9)
            p = P("MDPI_4.3_table_footer", foot or "")
            p.paragraph_format.space_after = Pt(8 if foot else 0)
    for i, (h, t) in enumerate(BACK):
        p = P("MDPI_6.2_back_matter", f"<b>{h}:</b> {t}")
        if not i: p.paragraph_format.space_before = Pt(12)
    P("MDPI_2.1_heading1", "References")
    for key in order:
        P("MDPI_8.1_references", REFS[key]).alignment = WD_ALIGN_PARAGRAPH.LEFT
    if not preprint:
        P("MDPI_6.3_notes", "<b>Disclaimer/Publisher’s Note:</b> The statements, opinions and data contained in all "
          "publications are solely those of the individual author(s) and contributor(s) and not of MDPI and/or the "
          "editor(s). MDPI and/or the editor(s) disclaim responsibility for any injury to people or property resulting "
          "from any ideas, methods, instructions or products referred to in the content.")

    for tag in ("w:bidi",):
        for el in sect.findall(qn(tag)): sect.remove(el)
    sec = d.sections[0]
    if preprint:
        for tag in ("w:lnNumType", "w:headerReference", "w:footerReference", "w:titlePg"):
            for el in sect.findall(qn(tag)): sect.remove(el)
        sec.header.is_linked_to_previous = False; sec.footer.is_linked_to_previous = False
        hp = sec.header.paragraphs[0]; hr = hp.add_run(PREPRINT_NOTE); hr.font.size = Pt(8); hr.italic = True
        hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run(); r.font.size = Pt(8)
        for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            el = OxmlElement("w:fldChar" if typ else "w:instrText")
            if typ: el.set(qn("w:fldCharType"), typ)
            else: el.text = txt
            r._r.append(el)
    else:       # the template still carries last year's running head
        for part in (sec.header, sec.first_page_header, sec.footer, sec.first_page_footer, sec.even_page_header):
            for t in part._element.iter(qn("w:t")):
                if t.text and "2025" in t.text: t.text = t.text.replace("2025", "2026")
        for t in body.iter(qn("w:t")):
            if t.text and "© 2025" in t.text: t.text = t.text.replace("2025", "2026")
    cp = d.core_properties
    cp.title, cp.author, cp.keywords = TITLE, re.sub(r"\s*<sup>.*?</sup>\*?", "", AUTHORS).replace(" and ", ", "), KEYWORDS
    cp.subject, cp.comments, cp.last_modified_by = "IOCCI 2026 proceeding paper", "", ""
    import datetime
    cp.created = cp.modified = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)
    d.save(out)


def to_pdf(docx_path, outdir):
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run(["soffice", f"-env:UserInstallation=file://{prof}", "--headless", "--convert-to",
                        "pdf:writer_pdf_Export", "--outdir", outdir, docx_path], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    return os.path.join(outdir, os.path.splitext(os.path.basename(docx_path))[0] + ".pdf")


def main():
    import pymupdf
    n = len(plain(ABSTRACT).split())
    if n > MAX_ABSTRACT_WORDS: sys.exit(f"abstract has {n} words (limit {MAX_ABSTRACT_WORDS})")
    order = citation_order()
    if set(order) != set(REFS): sys.exit(f"cited/listed mismatch: {set(order) ^ set(REFS)}")
    if "P052" not in (f := subprocess.run(["fc-match", "Palatino Linotype"], capture_output=True, text=True).stdout) \
            and "Palatino" not in f:
        sys.exit("no Palatino Linotype or P052: install fonts-urw-base35 and alias it, or the page count is wrong")
    os.makedirs(BUILD, exist_ok=True)
    sub = os.path.join(BUILD, STEM + ".docx")
    build_docx(sub, preprint=False)
    sub_pdf = to_pdf(sub, BUILD)
    with tempfile.TemporaryDirectory() as tmp:
        pre = os.path.join(tmp, STEM + ".docx"); build_docx(pre, preprint=True)
        doc = pymupdf.open(to_pdf(pre, tmp))
        info = int(doc.xref_get_key(-1, "Info")[1].split()[0])
        doc.xref_set_key(info, "SourceFingerprint", pymupdf.get_pdf_str(source_fingerprint()))
        doc.save(os.path.join(tmp, "out.pdf"), garbage=3, deflate=True); pages = len(doc); doc.close()
        shutil.move(os.path.join(tmp, "out.pdf"), PUBLIC_PDF)
    sub_pages = len(pymupdf.open(sub_pdf))
    words = sum(len(plain(s).split()) for s in strings())
    print(f"abstract {n} words | text {words} words | {len(order)} references | "
          f"submission {sub_pages} pages | public PDF {pages} pages")
    if max(pages, sub_pages) > MAX_PAGES: print(f"TOO LONG: the limit is {MAX_PAGES} pages"); sys.exit(1)


if __name__ == "__main__":
    main()

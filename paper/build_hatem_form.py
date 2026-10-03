#!/usr/bin/env python3
"""Build the fillable author-query form for the first author — single source.

    python3 paper/build_hatem_form.py            # writes paper/hatem-query-form.pdf
    python3 paper/build_hatem_form.py --html X   # also keep the print HTML at X

The form carries the findings of the October 2026 audit of the paper against the
first author's thesis, his working spreadsheet and Sadek (2022), the questions only
he can answer, and the evidence package the reviewers asked for. It replaces the
former paper/hatem-request-2026-07.md. Read a returned, filled copy with
paper/read_hatem_form.py.

How the PDF is made
-------------------
The content below (FINDINGS, ITEMS) is rendered to print-styled HTML and typeset by
headless Chromium through pdfprint.html_to_pdf (page geometry, the running footer
and the outline all live in CSS). The page is typeset twice: the item index (page 2)
gets its page numbers from the first pass's outline, and the second pass must
paginate identically. Every answer box is an empty block-level <a>
whose href is a placeholder URL naming the field (FIELD_URL + name); Chromium turns
each one into a link annotation whose /Rect is exactly the box's border box. The
post-processing step then

  * replaces each placeholder link by an AcroForm widget of the right type over the
    same rectangle (multi-line text, single-line text, combo box or check box), with
    a light fill, a 1 pt grey border (a whole number: PDFium, i.e. Chrome and Edge,
    reads the border width as an integer), Helvetica at a fixed 9 pt in every box (a
    long answer scrolls rather than shrinking to an unreadable size), a tooltip and an
    appearance stream whose text is inset TEXT_INSET_PT from the border;
  * re-points the tagged-PDF structure element of the link at the widget (and
    retypes it /Form), so the structure tree has no dangling references;
  * builds a proper field hierarchy, so the dotted names (Q04.answer.a) are
    spec-compliant fully-qualified names rather than partial names with periods;
  * names the item at the top of every page that continues one ("Q02 · ... (continued)",
    a pagination artifact in the top margin);
  * embeds the field and question schema (form-schema.json), so a returned form can be
    read with its own questions even after this builder has changed;
  * stamps /SourceFingerprint (sha256 of this file + pdfprint.py, CRLF-normalised) and
    /SchemaFingerprint (sha256 of the schema) in the Info dictionary;
  * opens on the bookmarks (/PageMode /UseOutlines): PyMuPDF's save() forces
    /UseAttachments on any file with embedded files, so the saved file is patched in
    place (same length, offsets unchanged) and re-checked.

A box that the layout split across two pages would show up as two link rectangles
for one field; the build refuses that, so no answer box can straddle a page break.
No JavaScript and no XFA are written: plain AcroForm fields, fillable and saveable in
Adobe Acrobat Reader, macOS Preview and Chrome/Edge.

Every number printed here was reproduced from the records first: by
python3 paper/source_checks.py (thesis PDF, workbook, Sadek's thesis) and
python3 software/analysis_extras.py (grid statistics), or, for the few workbook and grid
figures those scripts do not print (the 'models comparison' factor, the per-bay
precompression counts, the Q05 'From masses' column, the 28-of-75 count), directly from
the workbook sheets and the grid; software/tests/test_hatem_form.py re-derives those
whenever the workbook is present, and the form says which figures a script prints.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PDF = os.path.join(HERE, "hatem-query-form.pdf")
FINGERPRINT_FILES = ("build_hatem_form.py", "pdfprint.py")
FIELD_URL = "https://form.invalid/"        # placeholder link target that marks an answer box
FOOTER = "Hatem query form"
PAPER_TITLE = "Design Aid Curves for Two-Way Post-Tensioned Flat Slabs (ECP 203)"

SELECT = "— select —"
# Item status: question items (answers typed in the form) and delivery items (answers plus files).
# An item whose every ask is a file request has no item status: each request row has its own
# "Can provide" box, which would only be duplicated.
STATUS_OPTIONS = [SELECT, "Confirmed as stated", "Correction given in the answers above",
                  "Partly — see the answers above", "Don't know / not recorded", "Will send files"]
DELIVERY_OPTIONS = [SELECT, "All answered or sent", "Some sent — rest to follow", "Will send later",
                    "Not available"]
CAN_OPTIONS = [SELECT, "Yes — attached", "Yes — will send later", "Partly",
               "No — not available"]
VIEW_OPTIONS = [SELECT, "Agree", "Partly — see comments", "Disagree — see comments"]
PRIORITY = {"A": "A · answer first", "B": "B · audit records", "C": "C · background"}
PRIORITY_MEANING = {
    "A": "decides what the paper, the public repository or the conference talk says",
    "B": "records that let readers audit a value; staged delivery is fine",
    "C": "context and record-keeping; nothing in the paper depends on it",
}
LINE_PT, PAD_PT, SINGLE_PT = 11.0, 6.0, 16.0   # answer-box geometry (points)
TEXT_PT = 9           # every text field and combo box, multi-line included: a fixed size, so a short answer
                      # is not blown up to 12 pt and a long one not shrunk to 4-6 pt (Chrome); a box scrolls
                      # when its text outgrows it, and the reader always gets the full value
BORDER_PT = 1         # widget border: a whole number, because PDFium (Chrome, Edge) reads /BS /W as an
                      # integer and would draw a 0.75 pt border as none once a field is edited
MIN_NOTE_LINES = 3    # every multi-line answer, notes and comment box is at least this many lines tall
FILES_LINES = 3       # 'Files sent' box of an item that requests files (one file name per line)
TEXT_INSET_PT = 3.0   # left inset of the text in the stored appearance streams
COMMENT_LINES = 6     # height of the general 'Comments on the findings' box at the end of Part 1
# sha256 of the working spreadsheet the source checks read (E03 asks Hatem to confirm it is his
# authoritative record); test_hatem_form checks it against the file when the file is present.
WORKBOOK_NAME = "Hatem Kotb Thesis data.xlsx"
WORKBOOK_SHA256 = "7f8aa7d2f611e27c801d9f047728faf26d5a876a067f74db75097af5681bad54"


def source_fingerprint():
    """sha256 of the CRLF-normalised bytes of this builder + the shared print helper."""
    h = hashlib.sha256()
    for name in FINGERPRINT_FILES:
        with open(os.path.join(HERE, name), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


# --------------------------------------------------------------------------- content
# Ask constructors. Each ask gets a letter (a, b, ...) inside its item and one or more
# fields named from the item id and that letter (Q04.answer.a). The letters are positional, so
# inserting or reordering an ask renames the fields after it; a returned form therefore carries
# its own schema (field names, question texts, item titles; embedded at build time) and the
# reader labels the answers from that, not from the current builder.
_SEE_NOTES = re.compile(r"\b(see|in) (notes|comments)\b")


def _note_lines(n):
    """Height in lines of a notes box: none, or at least MIN_NOTE_LINES."""
    return max(n, MIN_NOTE_LINES) if n else 0


def text(q, lines=3, tip=None):
    return dict(kind="text", q=q, lines=_note_lines(lines), tip=tip)


def choice(q, options, notes=2, tip=None):
    # an option that points at the notes ("Other — see notes") needs a notes box to point at
    if not notes and any(_SEE_NOTES.search(o) for o in options):
        raise ValueError(f"choice with a 'see notes' option but no notes box: {q[:60]}")
    return dict(kind="choice", q=q, options=[SELECT] + list(options), notes=_note_lines(notes), tip=tip)


def request(q, notes=3, tip=None):
    return dict(kind="request", q=q, notes=_note_lines(notes), tip=tip)


def cells(q, columns, rows, options, label, ask, notes=3, num=(), box_w=175):
    """A table with one combo box per row.

    columns: header texts of the data columns (the combo-box column is headed `ask`); rows: (key, (cell
    texts...), flagged); label(cells) -> the field label the reader prints; num: indexes of right-aligned
    numeric columns; a flagged row gets " *" after its first cell."""
    return dict(kind="cells", q=q, columns=list(columns), rows=rows, options=[SELECT] + list(options),
                label=label, ask=ask, notes=_note_lines(notes), num=tuple(num), box_w=box_w)


def basis(q, rows):
    """Labelled design-basis fields: (key, label, lines) or (None, label, 'Qnn')."""
    return dict(kind="basis", q=q, rows=rows)


FINDINGS = [
    dict(id="F01", title="The parametric system is a flat slab with drop panels",
         records="Three by three identical panels on 500 × 500 mm columns, drop panels t/3 deep and "
                 "span/3 long, no cantilevers. The earlier draft of the paper called the models flat plates.",
         evidence="Thesis §4.2, p. 56 (PDF p. 75) and Figs 4.1–4.2. The text places the drops at the "
                  "“middle columns”; Fig. 4.2 shows them at all 16 columns.",
         paper="“Two-way flat slab with drop panels” throughout; “flat plate” only for the "
               "Hemakom specimen and cited studies; Table 2 records the drop location as not documented.",
         goto="Q01"),
    dict(id="F02", title="The thickness rule rounds up",
         records="Every thickness is Lmax/45 rounded up to the next 10 mm: 140, 160, 180, 200 and 230 mm for "
                 "Lmax = 6–10 m (6000/45 = 133.3 mm gives 140 mm, where “nearest” would give 130 mm; "
                 "10 000/45 = 222.2 mm gives 230 mm).",
         evidence="Thesis §4.2, p. 56 says “with 10.0 mm as the nearest value”; all 225 thickness "
                  "entries of the released grid follow the round-up rule.",
         paper="t = Lmax/45 rounded up to the next 10 mm (§4, Table 2).", goto="Q08"),
    dict(id="F03", title="Definition and area basis of the kg/m² rate",
         records="q = total strand mass of the nine-panel model (uniform X + banded Y) ÷ plan area between "
                 "outer column centrelines (3X × 3Y). So q × X × Y is one bay at the model-average "
                 "rate, not an interior-panel take-off.",
         evidence="Workbook Sheet1 ‘x’/‘y’ rows (fcu = 40 MPa, X = 7–10 m, 180 cells): "
                  "(x + y)/(q × 3X × 3Y) has a median of 1.001; 13 cells deviate by more than 5%. "
                  "Reproduce: `python3 paper/source_checks.py workbook`.",
         paper="§4 defines q this way, calls it a nine-panel average and gives one full-length 12.7 mm "
               "strand as 0.026–0.043 kg/m².", goto="Q07"),
    dict(id="F04", title="Provenance of thesis Table 3.5 (“RAM vs ADAPT”)",
         records="The 18 “ADAPT” values equal Sadek’s (2022) published ADAPT Builder rates (his "
                 "Tables 5.3, 5.4 and 5.6, fcu = 30 MPa) digit for digit. The “RAM” values equal the "
                 "released grid × 1.04 (SDL/LL = 2/2) or × 1.02 (2/3 and 3/3 kN/m²).",
         evidence="Thesis p. 54 (PDF p. 72); `python3 paper/source_checks.py table35` reproduces the match with "
                  "Sadek and the × 1.04/× 1.02 ratios. Workbook sheet ‘models comparison’ (computed from the "
                  "sheet itself): 15 of its 18 RAM cells are the grid × 1.01992 or × 1.01992².",
         paper="No RAM-to-ADAPT ratio is quoted. §5.5 compares the two studies from the released grid: over "
               "the 108 overlapping cells the present rates are 10% lower (1–26%), i.e. Sadek’s are 12% "
               "higher (1–36%), a combined software, modeller and code-edition difference.", goto="Q02"),
    dict(id="F05", title="Minimum average precompression in each direction",
         records="At an assumed effective prestress of about 1200 N/mm², the recorded per-direction strand "
                 "masses imply less than the ECP 203 minimum of 0.9 N/mm² in the shorter-span direction of "
                 "every recorded bay whose spans differ by 2 m or more (as low as about 0.2 N/mm²), and in 2 "
                 "of 9 load cases at 7 × 6 m.",
         evidence="Workbook Sheet1 per-direction masses (fcu = 40 MPa, X = 7–10 m); ECP minimum quoted in "
                  "thesis §2.2.3.8, p. 21 (PDF p. 39). `python3 paper/source_checks.py workbook` prints the totals "
                  "and the lowest value; the per-bay breakdown (Q03) is computed from the same masses.",
         paper="Per-direction enforcement “not documented”; the rates of strongly rectangular bays are "
               "provisional (§4, Table 3) and the estimator warns for them.", goto="Q03"),
    dict(id="F06", title="The X = 10 m, Y = 6 m cell",
         records="Lengthening Y from 6 to 7 m at a constant 230 mm lowers the rate in all 27 cases "
                 "(−9.5% to −15.4%), the only constant-thickness Y-span step in the grid that does so. "
                 "A load-balancing consistency fit has R² = 0.960 (0.989 without this cell), and the cell’s "
                 "rates lie a median 22% above the fit made without it (19–23%).",
         evidence="`python3 software/analysis_extras.py` (sections 13, 6 and 16). The cell coincides with the X = 10 m "
                  "curve dip, the 6 × 10 m orientation effect, the largest fcu step (0.51 kg/m², 35 → "
                  "40 MPa at 3/4 and 4/3 kN/m²; its 40 MPa value is one of the six cells flagged in Q05, "
                  "and with the Sheet1 value the step is 0.24 kg/m²) and 37 of the 41 largest span-axis "
                  "interpolation errors.",
         paper="Flagged for re-analysis; origin, mechanical or procedural, stated as unknown (§5.3).",
         goto=["Q04", "Q05"]),
    dict(id="F07", title="Workbook Sheet1 values that differ from the printed tables",
         records="Besides the Table 5.5 correction (F09), Sheet1 differs from the printed thesis tables in 13 "
                 "rate cells. In six 40 MPa cells the masses recorded beside them support the Sheet1 value, "
                 "2–7% above the print.",
         evidence="Sheet1 vs thesis Tables 5.2–5.6; all 13 cells are listed in Q05. "
                  "`python3 paper/source_checks.py workbook` counts 14, one of which is a rounding tie "
                  "(8.955 vs 8.96 kg/m² at X = Y = 10 m, 4/4 kN/m², 35 MPa).",
         paper="Printed values retained; the six cells are flagged pending your confirmation (Data Availability "
               "Statement, Appendix B).", goto="Q05"),
    dict(id="F08", title="Workbook row 74: an X = 10 m, Y = 11 m model",
         records="Sheet1 row 74 holds 19 rates for an 11 m model that is not in the thesis, without "
                 "per-direction masses.",
         evidence="Sheet1 row 74 (“X=10,Y=11”, model 26). The research mode of the estimator "
                  "under-predicts these 19 values by 19–22% (`python3 paper/source_checks.py research`).",
         paper="Not used; the beyond-10 m check uses Sadek’s 11–12 m results instead (Appendix A).",
         goto="Q06"),
    dict(id="F09", title="Table 5.5 misprint (record only)",
         records="Table 5.5 prints 4.58 kg/m² at X = 9 m, SDL/LL = 3/3 kN/m², Y = 6 m, fcu = 40 MPa, "
                 "above its 35 MPa neighbour (3.77 kg/m²). You confirmed in July 2026 that the as-run value "
                 "is 3.40 kg/m² (Sheet1); the recorded masses give 3.40 kg/m² as well.",
         evidence="Workbook Sheet1; software/extract_data.py (KNOWN_CORRECTIONS).",
         paper="3.40 kg/m² is used and the correction is logged (Data Availability Statement).",
         goto="E03"),
    dict(id="F10", title="Statistics recomputed from the grid",
         records="The thesis regressions of the rate on span and fcu for the X = 8, 9 and 10 m families "
                 "(R² = 0.406, 0.645 and 0.545; span coefficients 0.374, 0.626 and 0.546 kg/m² per m; "
                 "fcu 0.037–0.043 kg/m² per 5 MPa, reported as “statistically insignificant”) do not "
                 "reproduce. The same two-predictor model fitted to the grid gives R² = 0.28, 0.55 and 0.44, "
                 "span coefficients 0.41, 0.69 and 0.59 kg/m² per m and fcu coefficients 0.19–0.23 kg/m² "
                 "per 5 MPa (0.039–0.046 per 1 MPa, close to the printed values). Adding SDL and LL raises "
                 "R² to 0.848–0.944 (X = 6–10 m); the span coefficient rises from 0.16 kg/m² per m at "
                 "X = 6 m to 0.69 at X = 9 m (0.59 at X = 10 m); SDL and LL coefficients are almost equal; "
                 "each 1 kN/m² of load adds 0.52–0.73 kg/m² (13–16% of the family mean). Raising fcu "
                 "from 30 to 40 MPa lowers q by 7.9% (ratio of means; 3.7–15.6% by case), and the "
                 "35→40 MPa step is larger than the 30→35 MPa step in 158 of 225 cells. Whole-grid main "
                 "effects: total load 2.67, X span 1.87, Y span 1.56, LL 1.34, SDL 1.33, fcu 0.39 kg/m².",
         evidence="Thesis pp. 79, 84 and 89 (PDF pp. 99, 104 and 109). `python3 software/analysis_extras.py` "
                  "(sections 2, 12, 15) prints the coefficients and the four-predictor R²; the grid is a "
                  "balanced full factorial, so the span and fcu coefficients are the same with or without "
                  "SDL and LL, and the two-predictor R² is the same least-squares fit on Y and fcu only.",
         paper="§5.3 reports the recomputed values (descriptive only: the grid is deterministic, so no "
               "p-values) and states that they revise three thesis conclusions (§6.2): the dominant "
               "parameters (both spans and the total load, not the Y span and live load), the concrete-strength "
               "effect (no diminishing return) and the banding preference (F12).", goto=None),
    dict(id="F11", title="Dead and live load act nearly symmetrically",
         records="Interchanging SDL and LL (2/3 with 3/2, 2/4 with 4/2, 3/4 with 4/3 kN/m²) leaves the rate "
                 "unchanged in 196 of the 225 swapped-load comparisons. The 29 nonzero differences are small "
                 "(0.002–0.13 kg/m², at most 3.2%) but one-directional: 27 favour dead-heavy loading, and "
                 "the two exceptions are below the printed precision.",
         evidence="Released grid; `python3 software/analysis_extras.py` (section 14).",
         paper="“Nearly symmetric”, with the residual reported as an observation whose governing "
               "mechanism is unknown pending per-model check exports (§5.2).", goto="E02"),
    dict(id="F12", title="Tendon orientation: two regimes, no universal rule",
         records="Transposing a bay (tendons are banded in Y throughout) changes the rate by 2.5% on average "
                 "(median 1.5%) for aspect ratios up to 1.5, with a sign that varies between bay shapes. At "
                 "6 × 9 m banding the shorter span is lower in 25 of 27 cases (7.4% on average in those "
                 "cases, up to 21.1%: 2.98 vs 2.35 kg/m² at 2/2 kN/m² and 40 MPa); at 6 × 10 m "
                 "banding the longer span is lower in all 27 (19% on average, up to 25%: 4.58 vs "
                 "6.08 kg/m² at 3/4 or 4/3 kN/m² and 30 MPa). Percentages are (higher − lower)/higher.",
         evidence="`python3 software/analysis_extras.py` (section 5). Thesis §6.2, p. 95 (PDF p. 116) states "
                  "as a general rule that banding along the long direction gives the lower rate.",
         paper="No universal banding preference; rectangular bays should be checked in both orientations "
               "(§5.2, conclusions).", goto="Q04"),
    dict(id="F13", title="The Hemakom benchmark",
         records="The specimen is the one-third-scale, distributed-tendon (70/30) Slab I of Hemakom (1975), "
                 "published by Burns & Hemakom (1977), not the one-half-scale banded slab of their 1985 paper. "
                 "At the 21 reported potentiometer locations (of 48) the model over-predicts the 70 psf deflection "
                 "everywhere: by 19% of the measured value on average and by up to 40% (measured/computed "
                 "71.5–98.6%, mean 84.7%; mean absolute error 0.015 in).",
         evidence="Thesis §3.2–3.3 and Table 3.4, pp. 43–53 (PDF pp. 61–71).",
         paper="§3 calls this a deflection benchmark only: it does not show that the tabulated steel "
               "quantities are conservative, and the specimen’s layout differs from the parametric models.",
         goto=["Q11", "E05"]),
    dict(id="F14", title="The hospital worked example",
         records="The curve gives 5.7 kg/m² for the hospital floor (average spans X = 9 m, Y = 7 m; "
                 "4/4 kN/m²; 40 MPa) against 4.9 kg/m² as designed, which “eliminated the waste and "
                 "protrusions”. The estimator returns 5.71 kg/m² at that grid node.",
         evidence="Thesis appendix, p. 98 (PDF p. 119).",
         paper="§5.4: about 16% above the as-designed rate in this one example; the floor’s slab system "
               "and thickness “were not reported in the source”.", goto=["Q10", "E03"]),
    dict(id="F15", title="Design-basis items not recorded",
         records="Several items needed to reproduce a grid value are not in the thesis: jacking stress, losses "
                 "and effective prestress; drape and cover; band width; column height and fixity; the parametric "
                 "mesh; fcui; the tension class and deflection-limit value; the exact RAM Concept build (the "
                 "thesis cites “V8” on p. 59 and “Version 2015” on p. 94); ULS and punching "
                 "utilizations.",
         evidence="Thesis Ch. 4, pp. 56–60 (PDF pp. 75–79).",
         paper="Table 2 lists each design-basis item with its thesis section and marks the rest “not "
               "documented” or “not recorded”.", goto=["E01", "E02"]),
    dict(id="F16", title="Reference list clean-up",
         records="Under a trusted, peer-reviewed-sources rule, entries in venues that reviewers do not "
                 "accept as peer-reviewed (not indexed, or on predatory-publisher watch lists), a trade magazine, an unindexed colloquium paper "
                 "and one uncited entry were removed: Kakadiya (2016), Padhiar (2017, 2018), Sancheti (2014), "
                 "Shende (2019), The Concrete Centre (2020), Christov & Petrova (2000), FIP (1980) and Abdelaziz "
                 "& Abdalla (2021). Peer-reviewed sources were added, each checked against Crossref or the ACI "
                 "portal; your thesis, cited but missing from the list, is now listed as Kotb (2025); Farouk "
                 "et al. is cited as its 2020 journal record.",
         evidence="paper/references.json (a verification note for every entry).",
         paper="49 references. Goodchild et al. (2009) and Broyles & Hopper (2023) are acknowledged as "
               "precedents, and the novelty claim is scoped to ECP 203, the drop-panel system and the open "
               "dataset and tool.",
         goto=["Q13", "E06"]),
    dict(id="F17", title="Wording shared with Sadek (2022)",
         records="Two thesis passages closely follow Sadek (2022): the mesh sentence of §3.3.1 (p. 51, "
                 "PDF p. 69: “…we recommend a cell size of 0.1 feet”) parallels his §3.3.2 "
                 "(p. 62), written for ADAPT-Mesher, and the geometry paragraph of §4.2 (p. 56) parallels his "
                 "§4.2 (p. 71), including the wording “quotient of the critical (…) span in any direction "
                 "to 45.0” (“largest” in the thesis, “biggest” in Sadek).",
         evidence="Text of the two theses (PDF).",
         paper="Reuses neither passage; it cites the 0.1 ft cell size only as the thesis’s recommendation "
               "for the benchmark model.", goto="Q12"),
]

_Q05_COLUMNS = ["X × Y (m)", "SDL/LL (kN/m²)", "fcu (MPa)", "Sheet1", "Printed", "From masses"]
_Q05_ROWS = [  # key, (bay X x Y (m), SDL/LL (kN/m2), fcu (MPa), Sheet1, printed, from masses), flagged
    ("X8Y9-D2L4-40", ("8 × 9", "2/4", "40", "5.31", "4.95", "5.32"), True),
    ("X8Y9-D4L2-40", ("8 × 9", "4/2", "40", "5.31", "4.95", "5.32"), True),
    ("X10Y6-D2L4-40", ("10 × 6", "2/4", "40", "4.92", "4.83", "4.93"), True),
    ("X10Y6-D3L4-40", ("10 × 6", "3/4", "40", "5.63", "5.36", "5.64"), True),
    ("X10Y6-D4L3-40", ("10 × 6", "4/3", "40", "5.63", "5.36", "5.64"), True),
    ("X7Y9-D3L3-40", ("7 × 9", "3/3", "40", "4.37", "4.29", "4.37"), True),
    ("X10Y7-D4L4-40", ("10 × 7", "4/4", "40", "5.26", "5.31", "4.55"), False),
    ("X8Y9-D2L4-30", ("8 × 9", "2/4", "30", "5.62", "5.23", "—"), False),
    ("X8Y9-D2L4-35", ("8 × 9", "2/4", "35", "5.50", "5.12", "—"), False),
    ("X8Y9-D4L2-30", ("8 × 9", "4/2", "30", "5.62", "5.23", "—"), False),
    ("X8Y9-D4L2-35", ("8 × 9", "4/2", "35", "5.50", "5.12", "—"), False),
    ("X6Y6-D2L3-30", ("6 × 6", "2/3", "30", "3.27", "3.25", "—"), False),
    ("X6Y6-D2L4-30", ("6 × 6", "2/4", "30", "3.71", "3.69", "—"), False),
]


def _q05_label(c):
    return f"X × Y = {c[0]} m, SDL/LL = {c[1]} kN/m², fcu = {c[2]} MPa: Sheet1 {c[3]} vs printed {c[4]} kg/m²"


# Q15 (b): phrases of the submitted Sciforum abstract (abstract/iocci-2026-abstract.md, Introduction to
# Conclusions in order) that no longer match the paper, with the paper's wording. Applying all eight gives
# 299 words by the count that gives 289 for the submitted text (form limit 300).
_Q15_COLUMNS = ["Submitted abstract", "Wording the paper now uses", "Why"]
_Q15_ROWS = [  # key, (submitted phrase, replacement, reason), flagged
    ("code_compliant", ("“675 code-compliant designs”", "“675 design cases”",
                        "F05; punching not documented (§2)"), False),
    ("no_aids", ("“no primary design aids calibrated to the Egyptian Code of Practice (ECP 203-2020) exist”",
                 "“design aids calibrated to the Egyptian Code of Practice (ECP 203-2020) remain scarce”",
                 "§1: absolute claim; the paper says “to the authors’ knowledge”"), False),
    ("validated", ("“first validated against published deflection measurements”",
                   "“first benchmarked against published deflection measurements”",
                   "F13: deflection benchmark only"), False),
    ("scale", ("“a one-half-scale PT flat-plate test”", "“a one-third-scale PT flat-plate test”", "F13"), False),
    ("independent", ("“cross-checked against an independent analysis package”",
                     "“compared with an earlier ADAPT Builder study of the same system (Sadek, 2022)”",
                     "F04, Q02"), False),
    ("limits", ("“with the ECP 203-2020 allowable stresses and deflection limits governing the design”",
                "“with the steel sized to the ECP 203-2020 serviceability limits and an ACI 318-based "
                "flexural strength check”", "§2 (hybrid ECP/ACI basis), E01"), False),
    ("governing_span", ("“Re-expressed in terms of the governing (longer) and shorter span”",
                        "“Re-expressed in terms of the longer and shorter span”",
                        "§5.3: no span is shown to govern"), False),
    ("efficient_spans", ("“let designers select efficient spans”", "“let designers screen candidate spans”",
                         "§6: steel rate compared, not cost"), False),
]


def _q15_label(c):
    return f"{c[0]} → {c[1]}"

ITEMS = [
    # ------------------------------------------------------------------ Part 2
    dict(id="Q01", part=2, prio="A", title="Slab system: flat slab with drop panels",
         ctx=[("Records", "Thesis §4.2, p. 56 (PDF p. 75): “The middle columns include drop panels "
                               "that measure t/3 in depth and span/3 in length.” Figs 4.1–4.2 show drop "
                               "panels at all 16 columns."),
              ("Paper now", "Two-way flat slab with drop panels on 500 × 500 mm columns, 3 × 3 equal "
                            "panels, no cantilevers (Table 2); drop location “not documented” (F01).")],
         asks=[choice("Where were the drop panels modelled?",
                      ["At all 16 columns (as in Figs 4.1–4.2)", "At the 4 interior columns only (as in the text)",
                       "Other — see notes"], notes=2),
               text("Is t/3 the projection below the slab soffit (total depth at the drop = 4t/3) or the total "
                    "depth at the drop?", 2),
               text("Is “span/3” the total drop length (span/6 each side of the column centreline)? For "
                    "rectangular bays, is the drop X/3 by Y/3?", 2),
               text("Is the slab edge at the outer column centreline or at the outer column face (any edge "
                    "overhang)?", 2)]),
    dict(id="Q02", part=2, prio="A", title="Thesis Table 3.5 and the ADAPT comparison", files=True,
         ctx=[("Records", "The 18 “ADAPT” values of Table 3.5 (p. 54, PDF p. 72) equal Sadek’s "
                               "(2022) published ADAPT Builder rates (his Tables 5.3, 5.4, 5.6; fcu = 30 MPa) digit "
                               "for digit. The “RAM” values equal the released grid × 1.04 (2/2 kN/m²) "
                               "or × 1.02 (2/3, 3/3 kN/m²). The workbook sheet ‘models comparison’ "
                               "holds the grid × 1.01992 or × 1.01992² in 15 of its 18 RAM cells, and "
                               "its X = 9 m, Y = 9 m row (5.12/5.90/6.78 kg/m²) differs from the printed values "
                               "(5.22/6.02/6.92 kg/m²). The text introduces the check as “another "
                               "theoretical study [21]”; ref. [21] (Padhiar et al., 2018) is a RAM Concept study."),
              ("Evidence", "`python3 paper/source_checks.py table35` (the match with Sadek and the RAM ratios); the "
                           "‘models comparison’ figures are computed from that sheet itself."),
              ("Paper now", "No RAM-to-ADAPT ratio is quoted. §5.5 compares the studies from the released "
                            "grid: for the six Table 3.5 bays the present rates are 92% of Sadek’s on average "
                            "(81–99%), lower in all 18 cases; over all 108 overlapping cells they are 10% "
                            "lower (1–26%) (F04).")],
         asks=[choice("Did you build ADAPT Builder models yourself for this comparison?",
                      ["Yes — my own ADAPT models", "No — values taken from Sadek (2022)",
                       "Partly — see notes"], notes=2),
               text("If you built ADAPT models: which ADAPT Builder version, and which settings were matched to "
                    "the RAM models (mesh, supports, tendon profiles, losses, stress limits)? Please send the "
                    "model files if you have them, and the RAM (and any ADAPT) output reports behind the 18 "
                    "printed values of Table 3.5.", 3),
               text("The RAM cells of the ‘models comparison’ sheet are typed values, not formulas, and "
                    "equal the released grid × 1.01992 or × 1.01992² to full precision (e.g. "
                    "4.10 × 1.01992² = 4.26497…). What does this factor represent, and why does the "
                    "sheet’s X = 9 m, Y = 9 m row differ from the printed table?", 3),
               text("Which source did you mean by “another theoretical study [21]” on p. 54?", 2)]),
    dict(id="Q03", part=2, prio="A", title="Minimum average precompression in each direction",
         ctx=[("Records", "ECP 203 requires an average precompression of at least 0.9 N/mm² (thesis "
                               "§2.2.3.8, p. 21). The Sheet1 per-direction masses (fcu = 40 MPa) imply, at an "
                               "assumed effective prestress of about 1200 N/mm², less than 0.9 N/mm² in the "
                               "shorter-span direction of every recorded bay whose spans differ by 2 m or more "
                               "(X × Y = 7 × 9, 7 × 10, 8 × 6, 8 × 10, 9 × 6, 9 × 7, "
                               "10 × 6, 10 × 7 and 10 × 8 m) in 1 to 9 of the 9 load cases (all 9 at "
                               "7 × 10, 9 × 6 and 10 × 7 m; as low as about 0.2 N/mm² in the banded "
                               "direction at 9 × 6 m), and at 7 × 6 m in 2 of 9 cases (0.72 and "
                               "0.87 N/mm²). Values below the minimum remain even at 0.8 fpu with no losses. "
                               "There are no per-direction records for X = 6 m."),
              ("Evidence", "`python3 paper/source_checks.py workbook` (the totals and the lowest value); the "
                           "per-bay counts are computed from the same Sheet1 masses and assumed prestress."),
              ("Paper now", "These rates are provisional and may be understated if the minimum applies in both "
                            "directions (§4, Table 3); the estimator warns for such bays (F05).")],
         asks=[choice("Was P/A ≥ 0.9 N/mm² checked in each direction?",
                      ["Yes — in each direction, in every model", "Yes — but not in every model",
                       "Only overall or in one direction", "Not checked", "Don't remember"], notes=2),
               request("Please export the per-direction P/A, or tendon count × effective force per direction, "
                       "for the bays listed above and for 6 × 7, 6 × 8, 6 × 9 and 6 × 10 m — ideally "
                       "for all 675 models.", notes=2),
               request("If the minimum was not enforced in both directions, can the affected bays be re-run with "
                       "it enforced? Please say which bays and load cases you would re-run.", notes=2)]),
    dict(id="Q04", part=2, prio="A", title="The X = 10 m, Y = 6 m cell",
         ctx=[("Records", "Lengthening Y from 6 to 7 m at a constant 230 mm lowers the rate in all 27 cases "
                               "(−9.5% to −15.4%), the only constant-thickness Y-span step in the grid "
                               "that does so. The cell’s rates lie a median 22% (19–23%) above a load-balancing "
                               "consistency fit made without it (R² = 0.989). In Sheet1 the excess is entirely in the uniform "
                               "X steel: 4.00 kg/m² at Y = 6 m against 3.22 kg/m² at Y = 7 m (fcu = 40 MPa, "
                               "means of the 9 load cases), with the banded Y steel at 0.96 kg/m² in both."),
              ("Evidence", "`python3 software/analysis_extras.py` (section 13); "
                           "`python3 paper/source_checks.py workbook`"),
              ("Paper now", "Flagged for re-analysis; origin (mechanical or procedural) unknown (§5.3); "
                            "provisional in Table 3. The 6 × 10 m orientation regime of F12 involves this "
                            "cell (F06).")],
         asks=[text("Do you recall anything specific to the 10 × 6 m models (a different template, strip "
                    "layout or tendon profile, or a check that became active) that could explain this?", 4),
               request("Please re-run this cell and send the rates with the per-direction strand masses. "
                       "The 9 load cases at fcu = 40 MPa would do: the Sheet1 per-direction masses are recorded "
                       "at 40 MPa only, so the re-run can be compared with them, and it also settles the three "
                       "10 × 6 m cells of Q05. Please add 35 MPa if you can (the largest fcu step, F06, is "
                       "35 → 40 MPa at this bay).", notes=2),
               request("Please export the design-strip and tendon layout (tendon counts and profiles in X and Y) "
                       "of the 10 × 6 m and 10 × 7 m models.", notes=2)]),
    dict(id="Q05", part=2, prio="A", title="Sheet1 values that differ from the printed tables",
         ctx=[("Records", "Sheet1 differs from the printed thesis tables (Tables 5.2–5.6) in the 13 rate "
                               "cells below (kg/m²). For the 40 MPa cells, “From masses” is the "
                               "rate implied by the ‘x’ + ‘y’ masses recorded beside them, "
                               "divided by 3X × 3Y."),
              ("Paper now", "Printed values retained; the six cells marked * are flagged pending your "
                            "confirmation (Data Availability Statement, Appendix B) (F07).")],
         asks=[cells("For each cell, which value is the as-run RAM result?", _Q05_COLUMNS, _Q05_ROWS,
                     ["Sheet1 value is as-run", "Printed value is as-run", "Neither — see notes",
                      "Don't know"], _q05_label, "Which is as-run?", notes=5, num=(3, 4, 5)),
               choice("Are the Sheet1 ‘x’/‘y’ strand masses as-run RAM output? If so, they can "
                      "be released as per-direction data.",
                      ["Yes — as-run RAM output", "No — derived or edited", "Partly — see notes",
                       "Don't know"], notes=2),
               text("Which sheet of the workbook is the master record of the as-run values (Sheet1, Sheet3 or "
                    "the per-load-case sheets)?", 2)]),
    dict(id="Q06", part=2, prio="B", title="Workbook row 74: X = 10 m, Y = 11 m",
         ctx=[("Records", "Sheet1 row 74 (“X=10,Y=11”, model 26) holds 19 rates for a model "
                               "that is not in the thesis: SDL/LL = 2/2, 2/3, 2/4, 3/2, 3/3 and 4/2 kN/m² at "
                               "30, 35 and 40 MPa, and 3/4 kN/m² at 30 MPa only; no per-direction masses. The "
                               "three cases with a 6 kN/m² total (2/4, 3/3, 4/2) carry identical rates "
                               "(9.30/9.14/8.80 kg/m² at 30/35/40 MPa), as do 2/3 and 3/2; in the 675-case grid "
                               "equal-total cases are generally not equal (2/4 and 3/3 coincide in 28 of 75 cells)."),
              ("Evidence", "Sheet1 row 74 and the released grid (the 28 of 75 is counted from the grid); the "
                           "estimator’s research mode under-predicts these 19 values by "
                           "19–22% (`python3 paper/source_checks.py research`)."),
              ("Paper now", "Not used (F08).")],
         asks=[choice("Is row 74 genuine RAM output?",
                      ["Yes — RAM output", "No — estimated or extrapolated", "Partly — see notes",
                       "Don't know"], notes=2),
               text("If it is: what slab thickness was used (the Lmax/45 rule gives 250 mm), which load cases were "
                    "run, and were any of the 19 values filled in from other load cases rather than run?", 3)]),
    dict(id="Q07", part=2, prio="A", title="Definition of the kg/m² rate",
         ctx=[("Records", "The Sheet1 ‘x’ and ‘y’ masses sum to q × 3X × 3Y "
                               "(median ratio 1.001 over 180 cells), i.e. q = total strand mass of the nine-panel "
                               "model ÷ plan area between outer column centrelines. For the hospital example "
                               "the thesis notes that the as-designed 4.9 kg/m² “eliminated the waste and "
                               "protrusions” (p. 98)."),
              ("Paper now", "§4 defines q this way (F03).")],
         asks=[choice("Please confirm the definition: total strand mass (uniform X + banded Y) of the nine-panel "
                      "model ÷ plan area between outer column centrelines (3X × 3Y).",
                      ["Confirmed", "Different — see notes"], notes=2),
               text("Does the strand mass include anchorage tails or stressing lengths, protrusions, overlaps or "
                    "waste? Which RAM report (or take-off) was it taken from?", 3)]),
    dict(id="Q08", part=2, prio="A", title="Thickness rule: rounded up to the next 10 mm",
         ctx=[("Records", "§4.2 (p. 56) says “with 10.0 mm as the nearest value”, but every "
                               "thickness is rounded up: 140 mm at Lmax = 6 m (133.3 mm exact) and 230 mm at "
                               "Lmax = 10 m (222.2 mm exact)."),
              ("Paper now", "“Lmax/45 rounded up to the next 10 mm” (F02).")],
         asks=[choice("Was t = Lmax/45 rounded up to the next 10 mm in every model?",
                      ["Yes — always rounded up", "Other — see notes"], notes=2)]),
    dict(id="Q09", part=2, prio="A", title="How concrete strength was entered in RAM Concept",
         ctx=[("Records", "§4.3.3 (pp. 57–58, PDF pp. 76–77): RAM asks whether a cube or "
                               "cylinder strength is entered, and the study used “compressive cube strength” "
                               "of 30, 35 and 40 MPa. P. 60 (PDF p. 79): “The concrete compressive strength "
                               "(f’c) ranged from 30.0 MPa to 40.0 MPa”. With an ACI 318 basis, entering "
                               "30–40 MPa as f’c without converting from cube strength would overstate f’c "
                               "by roughly 25% (cylinder strength ≈ 0.8 × cube strength)."),
              ("Paper now", "fcu = 30/35/40 MPa (cube); “entry type in RAM not documented” (Table 2).")],
         asks=[choice("How was the concrete strength entered in RAM Concept?",
                      ["As cube strength (RAM's cube option)", "As cylinder f'c equal to 30/35/40 MPa",
                       "As cylinder f'c converted from cube (factor in notes)", "Don't remember"], notes=2)]),
    dict(id="Q10", part=2, prio="A", title="The hospital worked example",
         ctx=[("Records", "Thesis appendix, p. 98 (PDF p. 119): the curve reads 5.7 kg/m² (X = 9 m, "
                               "Y = 7 m average spans, 4/4 kN/m², 40 MPa) against 4.9 kg/m² as designed."),
              ("Paper now", "§5.4: the estimate is about 16% above the as-designed rate in this one example; "
                            "the floor’s slab system and thickness “were not reported in the source” "
                            "(F14). The take-off itself is requested in E03.")],
         asks=[text("Slab system of the hospital floor (drop panels? their size?) and slab thickness:", 2),
               text("Column sizes and tendon layout (which direction banded, which uniform):", 2),
               text("Area basis of the 4.9 kg/m²: which floor area was divided (gross slab area? cores and "
                    "openings included?), and which strand quantities were counted (shop drawings, BOQ)?", 3)]),
    dict(id="Q11", part=2, prio="A", title="The Hemakom benchmark model",
         ctx=[("Records", "Thesis §3.2–3.3 (pp. 43–53, PDF pp. 61–71): service load "
                               "70 psf; whiffletree weights of 11 psf placed on the slab (p. 47); point loads "
                               "computed from 70 psf (Table 3.3, p. 52); a cell size of 0.1 ft recommended for the "
                               "mesh (§3.3.1, p. 51)."),
              ("Paper now", "Over-prediction of 19% on average (up to 40%) at the 21 reported locations, presented "
                            "as a deflection benchmark only (F13).")],
         asks=[text("Was any model parameter (concrete modulus, supports, mesh, loads) tuned to match the measured "
                    "deflections?", 2),
               text("Is the 70 psf the applied increment only, i.e. excluding the slab self-weight and the 11 psf "
                    "whiffletree weights? Were those weights in the model when the deflections were compared?", 3),
               text("Which mesh size was actually used in RAM for the benchmark model?", 2)]),
    dict(id="Q12", part=2, prio="C", title="Wording shared with Sadek (2022)",
         ctx=[("Records", "The mesh sentence of thesis §3.3.1 (p. 51) parallels Sadek’s §3.3.2 "
                               "(p. 62), written for ADAPT-Mesher, and the geometry paragraph of §4.2 (p. 56) "
                               "parallels his §4.2 (p. 71), including “quotient of the critical (…) span in "
                               "any direction to 45.0” (“largest” in the thesis, “biggest” in Sadek)."),
              ("Paper now", "Reuses neither passage, so nothing in the paper needs to change. We mention it only so "
                            "that you are aware of it, for example for later publications from the thesis (F17).")],
         asks=[text("Optional: is there anything we should know about these passages (for example a shared "
                    "template, or an acknowledgement we missed)?", 3)]),
    # ------------------------------------------------------------------ Part 3
    dict(id="E01", part=3, prio="A", title="Design basis of the parametric models",
         ctx=[("Why", "(a) and (b) confirm two statements that §2 of the paper attributes to you. Table 2 lists "
                      "the design basis and marks the items of (c) as not documented or not recorded (F15). "
                      "Please give the values used for the 675 parametric models (not the "
                      "Hemakom benchmark). Where a value is RAM Concept’s default, write “RAM default” "
                      "and the value if you know it. Short answers are fine; a screenshot or report page can be "
                      "attached instead.")],
         asks=[choice("§2 says: “According to the first author’s design records (not part of the thesis or the "
                      "released data), the ACI-based flexural ultimate-strength check was satisfied in every model "
                      "without additional prestressing steel, so no ultimate-strength increment is included in the "
                      "reported rates.” Is this correct as written? Did RAM Concept ever add prestressing steel to "
                      "satisfy the ACI flexural strength check in any model?",
                      ["Confirmed — no model needed extra steel", "Not in every model — see notes",
                       "Strength not checked in every model — see notes", "Don't remember"], notes=3),
               choice("§2 also says that the ECP 203-2020 limits were imposed on every parametric model: the "
                      "allowable concrete stresses at transfer and at service, the permissible tendon stresses and "
                      "the serviceability deflection limit. Is that correct for all four, in all 675 models?",
                      ["Confirmed — all four in every model", "Not all four, or not every model — see notes",
                       "Don't remember"], notes=3),
               basis("Design basis, item by item", [
             ("ram", "RAM Concept release and build (Help › About); the same build for all 675 models and the "
                     "benchmark?", 3),
             ("aci", "ACI 318 edition used as the base code, and any code settings you changed", 2),
             ("transfer", "ECP 203-2020 allowable concrete stresses at transfer (compression, tension), with "
                          "clause numbers", 3),
             ("service", "ECP 203-2020 allowable concrete stresses at service (compression, tension, tension "
                         "class), with clause numbers", 3),
             ("tendon_limits", "Prestressing-steel stress limits (jacking, after transfer, service), with clause "
                               "numbers", 3),
             ("deflection", "Deflection limit: value (e.g. span/250), which deflection (immediate, long-term, "
                            "incremental) and clause", 3),
             ("combinations", "Load combinations: service, sustained and ultimate, with factors, including any "
                              "long-term deflection multiplier", 4),
             ("strand", "Strand: grade (fpu), nominal area per strand, modulus", 2),
             ("jacking", "Jacking stress (fraction of fpu)", 2),
             ("losses_immediate", "Immediate losses: friction coefficient, wobble, anchor set (mm), elastic "
                                  "shortening", 3),
             ("losses_longterm", "Long-term losses (creep, shrinkage, relaxation): lump sum or calculated, and "
                                 "the value", 2),
             ("fpe", "Effective prestress used in design (N/mm²)", 2),
             ("cover_drape", "Cover to the tendons (top and bottom, mm) and the profile/drape rule (high and low "
                             "points, reverse curvature)", 3),
             ("band_width", "Band width of the banded Y tendons (mm, or as a fraction of the span)", 2),
             ("balanced_load", "Balanced-load target (% of dead load) and how it was set in each model", 2),
             ("columns", "Columns: size (500 × 500 mm per §4.2?), storey height above and below, "
                         "far-end fixity", 2),
             ("strips", "Design strips: how they were generated, and their widths in X and Y", 2),
             ("mesh", "Mesh size and element type in the parametric models", 2),
             ("fci", "Concrete strength at transfer (fcui) and modulus of elasticity entered, for each of "
                     "fcu = 30, 35 and 40 MPa", 3),
             ("passive", "Passive (bonded) reinforcement: was the code minimum or other bonded steel modelled? "
                         "Is any of it in the kg/m² rate?", 2),
             ("rounding", "Tendon-count rounding (whole strands per strip? minimum per strip? spacing limits)", 2),
             ("iteration", "Iteration to the lowest passing rate: what was stepped (tendon count, force, balanced "
                           "share), by how much, and the stop criterion", 4),
             (None, "Drop-panel geometry", "Q01"),
             (None, "Definition of the kg/m² rate", "Q07"),
             (None, "Thickness rule", "Q08"),
             (None, "Concrete-strength entry (cube or cylinder)", "Q09"),
         ]),
             request("Supporting files: the RAM design-criteria and report pages that show these settings "
                     "(export or screenshots of one representative model).", notes=2)]),
    dict(id="E02", part=3, prio="B", title="Per-model check evidence for all 675 models",
         ctx=[("Why", "Reviewers asked for the numbers behind every check, not a label of which check governed. "
                      "Staged delivery is fine: the corners first (X = 10 m, Y = 9–10 m, 4/4 kN/m²), then "
                      "all 675. Because the released grid holds rates and thicknesses only, the paper states that "
                      "flexural margins, punching and one-way shear are not documented (§2) and that the "
                      "dead/live residual has no identified mechanism (§5.2, F11).")],
         asks=[request("Service checks: numerical results of every check (transfer and service stresses, "
                       "deflection), with each model’s governing location, design strip and load combination, "
                       "and its demand, capacity and utilization.", notes=2),
               request("Strength checks: ACI flexural ultimate utilization; punching-shear utilization at "
                       "interior, edge and corner columns (at the column and at the drop-panel perimeter); one-way "
                       "shear — each with demand, capacity, utilization and the governing location, strip and "
                       "combination.", notes=2),
               request("Traceability: model and report IDs, the raw RAM exports and their checksums, mapping each "
                       "dataset row to its archived report.", notes=2),
               request("For each model: X- and Y-direction tendon quantities, tendon count, effective force and "
                       "the achieved balanced-load percentage.", notes=2),
               request("The RAM Concept model or template files, any automation scripts, and run instructions "
                       "that would let a third party with a licence regenerate a grid value.", notes=2),
               request("Mesh convergence: one refinement study on a representative bay.", notes=2),
               request("Added reinforcement: did RAM add passive or punching-shear reinforcement that varies "
                       "between models? If so, its amount, type and location and the affected dataset rows "
                       "(i.e. is each rate PT-only?).", notes=2),
               text("Dead/live residual: in 29 of the 225 swapped-load comparisons the rate differs (by "
                    "0.002–0.13 kg/m², at most 3.2%), and 27 of the 29 favour dead-heavy loading. If "
                    "you can tell which check sets the rate in those models, please say.", 3)]),
    dict(id="E03", part=3, prio="B", title="Records behind the example, the correction and the benchmark",
         ctx=[("Why", "Each of these supports a statement the paper already makes (§3, §5.4 and the Data "
                      "Availability Statement), so that it can be archived with the dataset.")],
         asks=[request("Hospital example (§5.4): the take-off behind the 4.9 kg/m² as-designed rate "
                       "(drawing or BOQ extract; may be redacted).", notes=2),
               request("Table 5.5 correction (F09) and Q05: is the copy of “Hatem Kotb Thesis data.xlsx” "
                       "that the source checks read (sha256 " + WORKBOOK_SHA256[:16] + "…) your "
                       "authoritative record? If not, please send the authoritative workbook, or at least its "
                       "Sheet1.", notes=2),
               request("Hemakom benchmark (Table 1 of the paper): the RAM model, the raw computed deflections at "
                       "the 21 locations, and the mapping from potentiometer numbers to model locations.",
                       notes=2)]),
    dict(id="E04", part=3, prio="B", title="The ~75 excluded runs",
         ctx=[("Paper now", "§4: “About 750 models were run; some 75 produced results duplicative of "
                            "the retained grid and were excluded”, as you explained in July 2026.")],
         asks=[request("A per-run manifest: model or report ID, parameters (X, Y, SDL, LL, fcu) and the reason "
                       "for exclusion — duplicative of which retained run, and by what measure.", notes=3)]),
    dict(id="E05", part=3, prio="A", title="Hemakom (1975) dissertation checks",
         ctx=[("Paper now", "§3 describes the specimen as the one-third-scale, distributed-tendon (70/30) "
                            "Slab I of Hemakom (1975), published by Burns & Hemakom (1977): nominal thickness "
                            "2.75 in (2.9 in as-built in the journal account), 2.5 ft overhangs, deflections "
                            "compared at the 70 psf stage. Burns & Hemakom (1985) is the companion one-half-scale "
                            "banded slab, with a 50 psf service level.")],
         asks=[choice("Is Slab I one-third scale?", ["Confirmed", "Different — see notes", "Cannot check"],
                      notes=1),
               text("Thickness: which value did the dissertation report (2.75 in nominal, 2.9 in as-built), and "
                    "which did you model?", 2),
               text("Is the 70 psf stage the dissertation’s service level for Slab I?", 2)]),
    dict(id="E06", part=3, prio="C", title="Farouk et al.: the 2018 and 2020 items",
         ctx=[("Paper now", "Cites Farouk et al. (2020), International Journal of Advances in Structural and "
                            "Geotechnical Engineering 4(2), 32–43 (ICASGE’19 special issue; DOI "
                            "10.21608/asge.2020.270790): an ACI 318M-14 basis with an ECP 203-2017 "
                            "minimum-prestress provision. The thesis cites Farouk et al. (2018) as ref. [20] "
                            "(p. 36).")],
         asks=[choice("Is the 2018 item an earlier version of the same work, or a separate companion paper?",
                      ["Earlier version of the same work", "Separate companion paper", "Not sure"], notes=2)]),
    dict(id="E07", part=3, prio="B", title="ECP 203 edition: a matched-case calculation",
         ctx=[("Paper now", "§5.5: the ECP 203 prestressed service-stress tables appear unchanged between "
                            "the 2017 and 2020 editions, but the net edition effect on the rate was not isolated; "
                            "Sadek (2022) designed to ECP 203-2007/2017.")],
         asks=[text("Were the 2017 and 2020 prestressed service-stress tables you worked from identical, and was "
                    "the ECP deflection limit applied as a manual limit rather than a solver formula?", 3),
               request("At least one matched-case calculation: the same bay sized under the 2017 and the 2020 "
                       "provisions, so that the edition effect on the kg/m² rate is measured.", notes=2)]),
    dict(id="E08", part=3, prio="B", title="Per-direction masses behind thesis Figs 5.17–5.24",
         ctx=[("Records", "The paper’s Fig. 7 re-plots thesis Fig. 5.22 (banded steel, X = 9 m, "
                               "fcu = 40 MPa) from values recovered from the chart’s vector geometry; they agree "
                               "with the Sheet1 ‘y’ masses to within about 4% (median 0.3%).")],
         asks=[choice("Are the Sheet1 ‘x’/‘y’ rows the data plotted in thesis Figs "
                      "5.17–5.24?", ["Yes", "No — another source (see notes)", "Don't know"], notes=1),
               request("If they exist: per-direction masses for X = 6 m and for fcu = 30 and 35 MPa (needed for "
                       "the precompression check of Q03).", notes=2)]),
    # ------------------------------------------------------------------ Part 4
    dict(id="Q13", part=4, prio="A", title="Byline, funding, roles and one reference",
         ctx=[("Records", "The thesis title page gives “Hatem Mohamed Abdu Elsayed” and PDF p. 5 "
                          "“Hatem Mohamed Abdu Elsayed Kotb”; the paper’s byline reads “Hatem "
                          "Mohamed Kotb Abdu Elsayed” and the reference list cites the thesis as "
                          "“Kotb, H. M. (2025)”."),
              ("Paper now", "Author Contributions: “Conceptualization, methodology, software, formal analysis, "
                            "investigation, writing—original draft: H.M.K.; writing—review and editing, "
                            "validation: R.K.; supervision, review and editing: H.A.A.” The paper’s "
                            "software (estimator, web calculator) and the recomputed statistics were produced in "
                            "the paper repository after the thesis. Conflicts of interest: “The authors declare "
                            "no conflict of interest.”")],
         asks=[text("How should the thesis be cited (surname and initials), and is the byline above correct?", 2),
               text("Funding: did any grant or employer fund this work? Please give the funding statement, or "
                    "write “no external funding”.", 2),
               text("Contributor roles: please confirm or correct the statement above.", 3),
               choice("The paper declares no conflict of interest for all authors. Please confirm this for "
                      "yourself.",
                      ["Confirmed — no conflict of interest", "I have something to declare — see notes"],
                      notes=2),
               choice("Abdelaziz & Abdalla (2021) was removed from the references because its proceedings are "
                      "not Scopus-indexed (the trusted, peer-reviewed-sources rule of F16). Do you agree?",
                      ["Agree with the removal", "Please restore it", "Discuss with me"], notes=1)]),
    dict(id="Q14", part=4, prio="A", title="The public repository: what may be published",
         ctx=[("Why", "Rashad will make the paper’s repository public later; it is private now. Everything in "
                      "it then becomes readable by anyone, including its full version history, so we need your "
                      "decision on what about you and your thesis may be public before that happens."),
              ("Records", "Besides the code and the released grid, the repository holds: (1) your thesis PDF, "
                          "redacted on PDF p. 4 (phone number, home address and date of birth removed), while "
                          "the version history still holds the earlier, unredacted PDF; (2) your working "
                          "spreadsheet “Hatem Kotb Thesis data.xlsx”, which the source checks read; "
                          "(3) the project notes (CLAUDE.md), frank working notes on the audit, whose current or "
                          "earlier wording characterizes the thesis §5.3 statistics more strongly than the evidence "
                          "supports (the evidence, F10, shows only that they do not reproduce from the grid); "
                          "(4) in the version history, the earlier request "
                          "document that this form replaces, which calls the two passages of F17 “near-verbatim "
                          "from Sadek (2022)”; (5) this form, as source and PDF, including F17 and Q12; and "
                          "(6) your returned answers, if they are committed. Changes made now do not remove "
                          "earlier wording from the version history unless the history is cleaned (d)."),
              ("Paper now", "The Data Availability Statement says the thesis PDF, the spreadsheet and Sadek’s "
                            "thesis “are not public and are available from the first author on request”.")],
         asks=[choice("May the redacted thesis PDF be public in the repository?",
                      ["Yes — it may be public", "No — remove it before the repository is public",
                       "Discuss with me first"], notes=0),
               choice("May the working spreadsheet (Hatem Kotb Thesis data.xlsx) be public in the repository?",
                      ["Yes — it may be public", "No — remove it before the repository is public",
                       "Discuss with me first"], notes=0),
               choice("May this form (source and PDF) and your returned answers be public in the repository?",
                      ["Yes — the form and my answers", "The form only — keep my answers private",
                       "No — keep both private", "Discuss with me first"], notes=0),
               choice("Should the version history be cleaned before the repository is public (it holds the "
                      "unredacted thesis PDF and the earlier wording of the notes and of the request)?",
                      ["Yes — clean it, or publish without the history", "Only remove the unredacted thesis PDF",
                       "Not necessary", "Discuss with me first"], notes=0),
               choice("Do you agree to be named as the contact for these source records in the Data Availability "
                      "Statement? (Moot for any record you allow to be public.)",
                      ["Yes — I agree to be the contact", "No — see notes", "Discuss with me first"], notes=1),
               text("Anything you want removed or reworded before the repository is public — in the notes, "
                    "the findings, this form or elsewhere:", 4)]),
    dict(id="Q15", part=4, prio="A", title="Conference talk and the submitted abstract",
         ctx=[("Records", "You submitted the abstract on Sciforum on 13 July 2026 and are the presenter and "
                          "corresponding author for the talk at IOCCI 2026, held online on 12–13 November 2026 "
                          "(12 min plus 3 min of questions, PDF slides; session S3, time slot not recorded here). "
                          "Eight phrases of the submitted text no longer match the paper; (b) lists them with the "
                          "wording the paper now uses. With all eight changes the text has 299 words by our count "
                          "(limit 300; submitted 289)."),
              ("Paper now", "The specimen is one-third scale and is a deflection benchmark only, not a check of "
                            "the steel quantities (F13); the parametric system is a flat slab with drop panels, "
                            "not a flat plate (F01); thesis Table 3.5 is a comparison with Sadek’s (2022) published "
                            "ADAPT Builder rates, with no RAM-to-ADAPT ratio quoted (F04); and the steel was sized "
                            "to the ECP 203-2020 serviceability limits with an ACI 318-based flexural strength "
                            "check. The slides should follow the paper on each point and avoid “validated”.")],
         asks=[choice("Can the Sciforum abstract still be edited?",
                      ["Yes — it can still be edited", "No — editing is closed", "Don't know — I will check"],
                      notes=0),
               cells("If it can, which of these changes will you make? Each row quotes the submitted text and "
                     "the wording the paper now uses (if your answer to Q02 (a) affects the “independent analysis "
                     "package” row, say so in the notes).", _Q15_COLUMNS, _Q15_ROWS,
                     ["Will change as shown", "Changed already", "Other wording — see notes",
                      "Keep as is — see notes"], _q15_label, "Your decision", notes=3, box_w=150),
               choice("Will you send us the slides for a consistency check with the paper before the talk "
                      "(ideally by 5 November 2026)?",
                      ["Yes — by 5 November", "Yes — later (date in notes)", "No"], notes=3)]),
]

PARTS = {
    2: ("Part 2 — Questions about the paper",
        "Q01–Q12 concern the content of the paper; the A items among them decide what it says. Each item "
        "ends with a Status box and a Files sent box. The author, repository and talk items (Q13–Q15) are in "
        "Part 4."),
    3: ("Part 3 — Evidence package",
        "The records reviewers asked for, so that every grid value can be traced to an archived model. "
        "For each request, say whether you can provide it and when; staged delivery is welcome. E01 and E05 "
        "(tag A) also decide what the paper says; E01 is the most useful single item."),
    4: ("Part 4 — Author items, repository and talk",
        "The byline, funding, roles, conflicts of interest and one reference (Q13); what may be public when "
        "the repository is opened (Q14); and the conference talk and the submitted abstract (Q15). All three "
        "are tagged A: Q14 is needed before the repository is made public, and Q15 before the conference "
        "(12–13 November 2026)."),
}


# --------------------------------------------------------------------------- field specs
def _letters():
    return "abcdefghijklmnopqrstuvwxyz"


def _tip(item, letter, q, suffix=""):
    t = re.sub(r"`", "", f"{item} ({letter}): {q}")
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 230:
        t = t[:227].rstrip() + "…"
    return t + suffix


def item_status_options(it):
    """The Status list of an item: None when every ask is a file request (each request row has its own
    'Can provide' box), the delivery list when the item asks for files or records, else the question list."""
    kinds = {a["kind"] for a in it["asks"]}
    if kinds == {"request"}:
        return None
    if kinds & {"request", "basis"}:
        return DELIVERY_OPTIONS
    return STATUS_OPTIONS


def item_requests_files(it):
    """True when an item asks for files (a request row, the design-basis exports, or files=True): its
    'Files sent' box is then a multi-line box, one file name per line."""
    return bool(it.get("files")) or any(a["kind"] in ("request", "basis") for a in it["asks"])


def field_specs():
    """Every field of the form, in document order: dicts with name, type, tip, options, multiline,
    item, letter, role and label. The HTML boxes, the widgets, the reader and the tests all use this."""
    out = []

    def add(name, ftype, tip, item, letter="", role="answer", label="", options=None, multiline=False):
        out.append(dict(name=name, type=ftype, tip=tip, item=item, letter=letter, role=role,
                        label=label or tip, options=options, multiline=multiline))

    for f in FINDINGS:
        add(f"F.view.{f['id']}", "combo", f"{f['id']}: your view of this finding ({f['title']})", "F",
            letter=f["id"], role="view", label=f"{f['id']} {f['title']}", options=VIEW_OPTIONS)
        add(f"F.comment.{f['id']}", "text", f"{f['id']}: your comment on this finding ({f['title']})", "F",
            letter=f["id"], role="comment", label=f"{f['id']} {f['title']}", multiline=True)
    add("F.comments", "text", "General comments on the findings of Part 1", "F",
        role="comments", label="General comments on the findings", multiline=True)
    for it in ITEMS:
        iid = it["id"]
        for letter, a in zip(_letters(), it["asks"]):
            k, q = a["kind"], a["q"]
            if k == "text":
                add(f"{iid}.answer.{letter}", "text", a.get("tip") or _tip(iid, letter, q), iid, letter,
                    "answer", q, multiline=True)
            elif k == "choice":
                add(f"{iid}.choice.{letter}", "combo", _tip(iid, letter, q), iid, letter, "choice", q,
                    options=a["options"])
                if a["notes"]:
                    add(f"{iid}.answer.{letter}", "text", _tip(iid, letter, "notes on: " + q), iid, letter,
                        "notes", q, multiline=True)
            elif k == "request":
                add(f"{iid}.can.{letter}", "combo", _tip(iid, letter, "can you provide this? " + q), iid, letter,
                    "can", q, options=CAN_OPTIONS)
                add(f"{iid}.date.{letter}", "text", f"{iid} ({letter}): expected date (e.g. 15 Nov 2026)", iid,
                    letter, "date", q)
                add(f"{iid}.answer.{letter}", "text", _tip(iid, letter, "notes on: " + q), iid, letter, "notes",
                    q, multiline=True)
            elif k == "cells":
                for key, cols, _flag in a["rows"]:
                    lab = a["label"](cols)
                    add(f"{iid}.cell.{key}", "combo", _tip(iid, letter, f"{a['ask']} {lab}"), iid, letter,
                        "cell", lab, options=a["options"])
                if a["notes"]:
                    add(f"{iid}.answer.{letter}", "text", _tip(iid, letter, "notes on the table"), iid, letter,
                        "notes", q, multiline=True)
            elif k == "basis":
                for key, label, lines in a["rows"]:
                    if key is None:
                        continue
                    add(f"{iid}.basis.{key}", "text", _tip(iid, "design basis", label), iid, letter, "basis",
                        label, multiline=lines > 1)
        status = item_status_options(it)
        if status:
            add(f"{iid}.status", "combo", f"{iid}: status of this item", iid, role="status",
                label="Status", options=status)
        many = item_requests_files(it)
        add(f"{iid}.files", "text", f"{iid}: names of the files you send for this item "
            f"(e.g. {iid}-records.zip){', one per line' if many else ''}", iid, role="files", label="Files sent",
            multiline=many)
    add("closing.anything", "text", "Anything else we should know", "closing", role="anything",
        label="Anything else", multiline=True)
    add("closing.name", "text", "Sign-off: your name", "closing", role="name", label="Name")
    add("closing.date", "text", "Sign-off: date of this reply", "closing", role="date", label="Date")
    add("closing.confirm", "check", "I confirm these answers reflect my records and recollection", "closing",
        role="confirm", label="Answers reflect my records and recollection")
    names = [f["name"] for f in out]
    assert len(names) == len(set(names)), "duplicate field names"
    return out


SPECS = field_specs()
_SPEC = {f["name"]: f for f in SPECS}
SCHEMA_FILE = "form-schema.json"


def form_schema():
    """What a reply needs to be read without this builder: every field (name, type, item, letter, role,
    label) and every item's title, tag and question texts. Embedded in the PDF as SCHEMA_FILE."""
    return {
        "form": "hatem-query-form",
        "fields": [{k: f[k] for k in ("name", "type", "item", "letter", "role", "label")} for f in SPECS],
        "items": [{"id": it["id"], "title": it["title"], "part": it["part"], "prio": it["prio"],
                   "asks": [{"letter": l, "kind": a["kind"], "q": a["q"]}
                            for l, a in zip(_letters(), it["asks"])]} for it in ITEMS],
        "findings": [{"id": f["id"], "title": f["title"]} for f in FINDINGS],
    }


def schema_json(schema=None):
    return json.dumps(schema or form_schema(), ensure_ascii=False, sort_keys=True, indent=1)


def schema_fingerprint(schema=None):
    """sha256 of the canonical schema: changes only when a field, a question or a title changes."""
    canon = json.dumps(schema or form_schema(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- HTML
CSS = r"""
@page {
  size: Letter;
  margin: 0.6in 0.7in 0.72in 0.7in;
  @bottom-center { content: "__FOOTER__ \00b7  page " counter(page) " / " counter(pages);
                   font: 8pt "Liberation Sans", "DejaVu Sans", sans-serif; color: #5b6570; }
}
:root { --ink:#1b232c; --muted:#56616d; --rule:#c8d0d9; --shade:#edf1f5; --accent:#1f4e79;
        --pa:#9c3412; --pb:#1d5c96; --pc:#5b6570; }
html { font-family: "Liberation Sans", "DejaVu Sans", sans-serif; font-size: 10pt; color: var(--ink); }
body { margin: 0; line-height: 1.36; }
p { margin: 0 0 5pt; }
a { color: var(--accent); text-decoration: none; }
code { font-family: "Liberation Mono", "DejaVu Sans Mono", monospace; font-size: 8.6pt; color: #24313f; }
h1 { font-size: 15pt; color: var(--accent); margin: 0 0 6pt; break-after: avoid; }
.part { break-before: page; }
.part-intro { color: var(--muted); margin-bottom: 10pt; }
/* answer boxes: block <a> whose link rectangle becomes the widget rectangle */
a.fld { display: block; box-sizing: border-box; border: 1pt solid #9aa3ad; background: #f7f9fc;
        text-decoration: none; color: transparent; font-size: 1pt; line-height: 1; }
a.fld.inl { display: inline-block; vertical-align: middle; height: 16pt; }
a.fld.chk { display: inline-block; vertical-align: middle; width: 12pt; height: 12pt; }
/* cover */
.cover-band { border-bottom: 2pt solid var(--accent); padding-bottom: 8pt; margin-bottom: 10pt; }
.kicker { font-size: 8.5pt; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }
.doc-title { font-size: 20pt; font-weight: bold; color: var(--accent); margin: 2pt 0 4pt; line-height: 1.15; }
.sub { font-size: 10.5pt; }
.cover-cols { display: grid; grid-template-columns: 1fr 1fr; column-gap: 16pt; }
ol.steps { margin: 0 0 6pt 14pt; padding: 0; }
ol.steps li { margin-bottom: 3pt; }
table.legend, table.effort { border-collapse: collapse; width: 100%; margin: 2pt 0 8pt; font-size: 9pt; }
table.legend td, table.effort td, table.effort th { border-bottom: 0.5pt solid var(--rule); padding: 2.5pt 4pt;
        vertical-align: top; text-align: left; }
table.effort th { font-weight: bold; color: var(--muted); font-size: 8.5pt; }
.resp { border: 0.75pt solid var(--rule); background: var(--shade); padding: 8pt 10pt 4pt; margin: 6pt 0 8pt;
        break-inside: avoid; }
.resp-h { font-size: 10.5pt; font-weight: bold; margin: 0 0 6pt; }
.resp-grid { display: grid; grid-template-columns: 1fr 1fr; column-gap: 14pt; row-gap: 6pt; }
.lbl { font-size: 8.5pt; color: var(--muted); margin-bottom: 1.5pt; }
.fp { font-size: 7.5pt; color: var(--muted); margin-top: 6pt; }
.fp code { font-size: 7pt; }
.cover-h { font-size: 10.5pt; font-weight: bold; color: var(--accent); margin: 8pt 0 3pt; break-after: avoid; }
/* findings */
/* a long finding may continue on the next page between paragraphs; its answer row stays in one piece
   and with the paragraph above it */
.finding { border-left: 2.5pt solid #8da2b8; padding: 3pt 0 3pt 8pt; margin: 0 0 7pt; }
.finding .fh { font-weight: bold; margin-bottom: 1.5pt; break-after: avoid; }
.fid { display: inline-block; min-width: 22pt; font-size: 8.5pt; color: #fff; background: #5d7591;
       border-radius: 2pt; padding: 0.5pt 3pt; margin-right: 4pt; text-align: center; }
.finding p { margin: 0 0 1.5pt; font-size: 9.3pt; orphans: 3; widows: 3; }
.lab { font-weight: bold; color: var(--muted); font-size: 8.3pt; text-transform: uppercase;
       letter-spacing: 0.04em; margin-right: 3pt; }
.goto { font-size: 9pt; display: flex; align-items: center; gap: 4pt; margin-top: 2pt !important; }
.goto .grow { flex: 1; }
.goto .view-l { font-size: 8.5pt; color: var(--muted); }
/* items */
.item { margin: 0 0 14pt; }
.item.keep { break-inside: avoid; }
.item-head { display: flex; align-items: center; gap: 7pt; border-bottom: 1pt solid var(--accent);
             padding-bottom: 3pt; margin-bottom: 5pt; break-after: avoid; break-inside: avoid; }
.badge { font-weight: bold; color: #fff; background: var(--accent); border-radius: 2.5pt; padding: 1pt 5pt;
         font-size: 10pt; }
h2.item-title { font-size: 11.5pt; margin: 0; flex: 1; }
.prio { font-size: 8pt; font-weight: bold; border: 0.75pt solid; border-radius: 8pt; padding: 0.5pt 6pt;
        white-space: nowrap; }
.prio-A { color: var(--pa); } .prio-B { color: var(--pb); } .prio-C { color: var(--pc); }
.ctx { background: var(--shade); border-left: 3pt solid #8da2b8; padding: 5pt 8pt 3pt; margin: 0 0 6pt;
       break-inside: avoid; break-after: avoid; }
.ctx p { font-size: 9.3pt; margin: 0 0 3pt; }
.ask { break-inside: avoid; margin: 0 0 7pt; }
.ask .q { margin: 0 0 3pt; }
.ask .q b { color: var(--accent); }
.req-row { display: flex; align-items: center; gap: 6pt; margin: 0 0 3pt; font-size: 8.8pt; color: var(--muted); }
.notes-l { font-size: 8.5pt; color: var(--muted); margin: 0 0 1.5pt; }
.item-foot { display: flex; align-items: center; gap: 6pt; border-top: 0.5pt solid var(--rule);
             padding-top: 5pt; margin-top: 2pt; font-size: 8.8pt; color: var(--muted); break-inside: avoid;
             break-before: avoid; }
.item-foot .grow { flex: 1; }
.item-foot.multi { display: block; }
.item-foot .foot-row { display: flex; align-items: center; gap: 6pt; margin-bottom: 5pt; }
.item-foot .lbl { margin-bottom: 1.5pt; }
.fbottom { display: grid; grid-template-columns: 165pt 1fr; column-gap: 12pt; align-items: end; margin-top: 3pt;
           break-inside: avoid; break-before: avoid; }
.fbottom .lbl { font-size: 8.3pt; }
.fbottom .goto { margin: 0 0 3pt !important; }
table.cells { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 2pt 0 4pt; }
table.cells th { font-size: 8.3pt; color: var(--muted); text-align: left; border-bottom: 0.75pt solid var(--rule);
                 padding: 2pt 3pt; }
table.cells td { border-bottom: 0.5pt solid var(--rule); padding: 2pt 3pt; vertical-align: middle; }
table.cells tr { break-inside: avoid; }
table.cells td.num, table.cells th.num { text-align: right; font-variant-numeric: tabular-nums; }
.ask-table > .q { break-after: avoid; }
.basis-row { display: grid; grid-template-columns: 33% 1fr; column-gap: 8pt; break-inside: avoid;
             margin: 0 0 4pt; align-items: stretch; }
.basis-row .bx { display: flex; flex-direction: column; }
.basis-row .bx a.fld { flex: 1 1 auto; }
.basis-row .bl { font-size: 9pt; padding-top: 1pt; }
.basis-row .see { font-size: 9pt; color: var(--muted); padding-top: 1pt; }
.ask-basis { margin-bottom: 9pt; }
.closing-grid { display: grid; grid-template-columns: 1fr 1fr; column-gap: 14pt; margin-top: 6pt; }
.confirm { display: flex; align-items: center; gap: 6pt; margin-top: 8pt; }
.thanks { margin-top: 14pt; color: var(--muted); }
/* item index */
.index-intro { margin-bottom: 8pt; }
.ix-group { break-inside: avoid; margin: 0 0 10pt; }
.ix-head { display: flex; align-items: baseline; gap: 8pt; border-bottom: 1pt solid var(--accent);
           padding-bottom: 2pt; margin-bottom: 2pt; }
.ix-head .meaning { font-size: 9pt; color: var(--muted); }
table.index { border-collapse: collapse; width: 100%; font-size: 9.3pt; }
table.index td { border-bottom: 0.5pt solid var(--rule); padding: 2.4pt 4pt; vertical-align: top; }
table.index td.id { width: 30pt; font-weight: bold; }
table.index td.ipart { width: 70pt; color: var(--muted); font-size: 8.5pt; }
table.index td.pg { width: 34pt; text-align: right; font-variant-numeric: tabular-nums; }
.start { border: 0.75pt solid var(--rule); background: var(--shade); padding: 6pt 9pt; margin: 4pt 0 6pt;
         break-inside: avoid; font-size: 9.3pt; }
"""

_ID_RE = re.compile(r"\b([QE]\d{2}|F\d{2})\b")


_UNITS = r"(?:mm|m|MPa|kN/m\u00b2|kg/m\u00b2|N/mm\u00b2|in|psf|ft|kg|min|h)"


def _nbsp(e):
    """Keep numbers with their units and with the \u00d7 of a bay (6 \u00d7 10 m) on one line."""
    e = re.sub(r"(\d) \u00d7 (\d)", "\\1\u00a0\u00d7\u00a0\\2", e)
    e = re.sub(r"(\d) \u00d7 (\d)", "\\1\u00a0\u00d7\u00a0\\2", e)   # second pass: 3X \u00d7 3Y chains
    e = re.sub(r"(\d%?) (" + _UNITS + r")(?![\w/])", "\\1\u00a0\\2", e)
    e = re.sub(r"(\d) (kN/m\u00b2|kg/m\u00b2|N/mm\u00b2)", "\\1\u00a0\\2", e)
    e = re.sub(r"\b(p|pp|Fig|Figs|Table|Tables)\. (\d)", "\\1.\u00a0\\2", e)
    return e


def _rich(s, link=True):
    """Escape, render `code`, and link item/finding ids (Q04, E01, F12) to their anchors."""
    parts = re.split(r"(`[^`]+`)", s)
    out = []
    for p in parts:
        if p.startswith("`") and p.endswith("`"):
            out.append("<code>" + html.escape(p[1:-1]) + "</code>")
            continue
        e = _nbsp(html.escape(p, quote=False))
        if link:
            e = _ID_RE.sub(lambda m: f'<a href="#{m.group(1)}">{m.group(1)}</a>', e)
        out.append(e)
    return "".join(out)


def _box(name, height=None, cls="", style=""):
    if name not in _SPEC:
        raise KeyError(name)
    st = f"height:{height:.1f}pt;" if height is not None else ""
    return (f'<a class="fld {cls}" href="{FIELD_URL}{html.escape(name)}" style="{st}{style}" '
            f'aria-label="{html.escape(_SPEC[name]["tip"])}"></a>')


def _lines_h(lines):
    return PAD_PT + LINE_PT * lines


def _ask_html(iid, letter, a):
    k = a["kind"]
    q = f'<p class="q"><b>({letter})</b> {_rich(a["q"])}</p>'
    if k == "text":
        return f'<div class="ask">{q}{_box(f"{iid}.answer.{letter}", _lines_h(a["lines"]))}</div>'
    if k == "choice":
        notes = ""
        if a["notes"]:
            notes = ('<div class="notes-l">Notes</div>'
                     + _box(f"{iid}.answer.{letter}", _lines_h(a["notes"])))
        return (f'<div class="ask">{q}<div class="req-row">Answer '
                f'{_box(f"{iid}.choice.{letter}", None, "inl", "width:250pt")}</div>{notes}</div>')
    if k == "request":
        return (f'<div class="ask">{q}<div class="req-row">Can provide '
                f'{_box(f"{iid}.can.{letter}", None, "inl", "width:150pt")}'
                f'&nbsp;&nbsp;Expected date {_box(f"{iid}.date.{letter}", None, "inl", "width:105pt")}</div>'
                f'<div class="notes-l">Notes</div>{_box(f"{iid}.answer.{letter}", _lines_h(a["notes"]))}</div>')
    if k == "cells":
        num = set(a["num"])

        def cls(i):
            return ' class="num"' if i in num else ""
        width = f'width:{a["box_w"]}pt'
        rows = []
        for key, cols, flag in a["rows"]:
            tds = "".join(f'<td{cls(i)}>{_rich(c)}{" *" if flag and i == 0 else ""}</td>'
                          for i, c in enumerate(cols))
            rows.append(f'<tr>{tds}<td class="bx">{_box(f"{iid}.cell.{key}", 15, "", width)}</td></tr>')
        heads = "".join(f'<th{cls(i)}>{html.escape(c)}</th>' for i, c in enumerate(a["columns"]))
        table = (f'<table class="cells"><thead><tr>{heads}<th>{html.escape(a["ask"])}</th></tr></thead><tbody>'
                 + "".join(rows) + '</tbody></table>')
        notes = ""
        if a["notes"]:
            notes = ('<div class="ask"><div class="notes-l">Notes on the table</div>'
                     + _box(f"{iid}.answer.{letter}", _lines_h(a["notes"])) + '</div>')
        return f'<div class="ask-table">{q}{table}</div>{notes}'
    if k == "basis":
        rows = []
        for key, label, lines in a["rows"]:
            if key is None:
                rows.append(f'<div class="basis-row"><div class="bl">{_rich(label)}</div>'
                            f'<div class="see">answered in <a href="#{lines}">{lines}</a></div></div>')
            else:
                # min-height: the box grows to the label's height when the label wraps further
                h = SINGLE_PT if lines == 1 else _lines_h(lines)
                rows.append(f'<div class="basis-row"><div class="bl">{_rich(label)}</div>'
                            f'<div class="bx">{_box(f"{iid}.basis.{key}", None, "", f"min-height:{h:.1f}pt")}'
                            f'</div></div>')
        return f'<div class="ask-basis">{q}{"".join(rows)}</div>'
    raise ValueError(k)


def _item_html(it):
    iid = it["id"]
    ctx = "".join(f'<p><span class="lab">{html.escape(lab)}</span>{_rich(t)}</p>' for lab, t in it["ctx"])
    asks = "".join(_ask_html(iid, letter, a) for letter, a in zip(_letters(), it["asks"]))
    status = ""
    if f"{iid}.status" in _SPEC:
        status = f'Status {_box(f"{iid}.status", None, "inl", "width:190pt")}&nbsp; '
    if _SPEC[f"{iid}.files"]["multiline"]:
        # items that request files: a full-width box with one file name per line
        row = f'<div class="foot-row">{status}</div>' if status else ""
        foot = (f'<div class="item-foot multi">{row}<div class="lbl">Files sent — one file name per line</div>'
                f'{_box(f"{iid}.files", _lines_h(FILES_LINES))}</div>')
    else:
        foot = (f'<div class="item-foot">{status}Files sent '
                f'<span class="grow">{_box(f"{iid}.files", None, "inl", "width:100%")}</span></div>')
    # a short item (at most two asks, no table) is kept on one page rather than split
    short = len(it["asks"]) <= 2 and not any(a["kind"] in ("cells", "basis") for a in it["asks"])
    return (f'<section class="item{" keep" if short else ""}" id="{iid}"><div class="item-head">'
            f'<h2 class="item-title"><span class="badge">{iid}</span> {html.escape(it["title"])}</h2>'
            f'<span class="prio prio-{it["prio"]}">{html.escape(PRIORITY[it["prio"]])}</span></div>'
            f'<div class="ctx">{ctx}</div>{asks}{foot}</section>')


def _finding_html(f):
    fid = f["id"]
    if f["goto"]:
        ids = [f["goto"]] if isinstance(f["goto"], str) else list(f["goto"])
        where = ", ".join(f'<a href="#{g}">{g}</a>' for g in ids)
    else:
        where = "no question"
    # left: where the answer goes and the view; right, beside them: this finding's own comment box
    goto = (f'<div class="fbottom"><div class="fleft"><p class="goto"><span class="lab">Answer in</span>'
            f'<span>{where}</span></p><div class="lbl">Your view</div>'
            f'{_box(f"F.view.{fid}", None, "inl", "width:100%")}</div>'
            f'<div><div class="lbl">Comment on {fid} (optional; please give your reasons for “Partly” or '
            f'“Disagree”)</div>{_box(f"F.comment.{fid}", _lines_h(MIN_NOTE_LINES))}</div></div>')
    return (f'<div class="finding" id="{fid}"><div class="fh"><span class="fid">{fid}</span>'
            f'{html.escape(f["title"])}</div>'
            f'<p><span class="lab">Records</span>{_rich(f["records"])}</p>'
            f'<p><span class="lab">Evidence</span>{_rich(f["evidence"])}</p>'
            f'<p><span class="lab">Paper now</span>{_rich(f["paper"])}</p>{goto}</div>')


def _cover_html(fp, sfp):
    n = {p: sum(1 for it in ITEMS if it["part"] == p) for p in (2, 3, 4)}
    a_links = ", ".join(f'<a href="#{it["id"]}">{it["id"]}</a>' for it in ITEMS if it["prio"] == "A")
    n_a = sum(1 for it in ITEMS if it["prio"] == "A")
    return f"""
<section class="cover">
 <div class="cover-band">
  <div class="kicker">Author query form · IOCCI 2026 paper · October 2026</div>
  <div class="doc-title">Audit findings and questions for Hatem</div>
  <div class="sub">For Hatem Mohamed Kotb Abdu Elsayed (first author), from Rashad Kamsheh. Paper: <i>{html.escape(PAPER_TITLE)}</i>
  (IOCCI 2026, Engineering Proceedings track).</div>
 </div>
 <h1 id="about">About this form</h1>
 <p>On 2 October 2026 we completed a critical audit of the paper against your thesis (Kotb, 2025), your working
 spreadsheet <i>Hatem Kotb Thesis data.xlsx</i> and Sadek (2022). Every number in the paper was traced to these
 records or recomputed from the released 675-case grid. Where the records disagreed with the earlier draft, the
 paper has already been corrected to what the records show. Your answers will confirm those corrections, or tell
 us where the records are incomplete or wrong — you know the models; we only know what the files show.</p>
 <p>The form has four parts: the findings (Part 1, to read; you can mark each one Agree, Partly or Disagree
 and comment on it),
 {n[2]} questions about the paper (Part 2), {n[3]} evidence requests (Part 3) and {n[4]} author, repository and
 talk items (Part 4), followed by a closing box for anything else and the sign-off. The
 <a href="#index">item index</a> on page 2 lists every item by priority, with its page.</p>
 <div class="cover-cols">
  <div>
   <div class="cover-h">How to fill it in</div>
   <ol class="steps">
    <li>Open this PDF in the free <b>Adobe Acrobat Reader</b> (recommended); Chrome, Edge or macOS Preview also work.</li>
    <li>Type in the shaded boxes. A box scrolls when your text outgrows it, and everything you type is kept;
    for long answers, attach a file or use the <a href="#closing">Anything else</a> box at the end.</li>
    <li>Set the <b>Status</b> at the end of each item you answer. Items that only request files have none:
    each request has its own <b>Can provide</b> box.</li>
    <li><b>Save</b> the PDF (File › Save, or the save button in a browser). Please do not print or scan it:
    the answers are read back from the saved file.</li>
    <li>Send the saved PDF to Rashad (rashad.kamsheh@outlook.com) with any files, each named by item id,
    e.g. <code>Q04-X10Y6-rerun.zip</code>, and list the names in the item’s <b>Files sent</b> box (one per line
    where the box has several lines).</li>
    <li>Partial replies are welcome: answer the A items first and send the rest later in the same file.</li>
   </ol>
  </div>
  <div>
   <div class="cover-h">Where to start</div>
   <div class="start"><span class="prio prio-A">{PRIORITY['A']}</span> {n_a} items whose answers decide
   what the paper, the public repository or the conference talk says: {a_links}. Q14 is needed before the
   repository is made public and Q15 before the conference (12–13 November).</div>
   <div class="cover-h">Rough effort</div>
   <table class="effort">
    <tr><th>Part</th><th>Effort</th></tr>
    <tr><td>1 Findings</td><td>reading, about 15 min</td></tr>
    <tr><td>2 Questions about the paper</td><td>1–2 h, mostly from memory and model settings; plus RAM time for the re-runs in Q03–Q04</td></tr>
    <tr><td>3 Evidence package</td><td>E01 about 1–2 h from one model; E02–E08 staged (full exports may take days)</td></tr>
    <tr><td>4 Author items, repository and talk</td><td>about 20 min</td></tr>
   </table>
  </div>
 </div>
 <p class="fp">Notation: bays are written X × Y (m), with uniform tendons in X and banded tendons in Y; load
 cases are SDL/LL (kN/m²); thesis pages are given as printed page (PDF page). Form source fingerprint
 (sha256 of build_hatem_form.py + pdfprint.py): <code>{fp}</code>; question schema: <code>{sfp[:16]}</code></p>
</section>
"""


def _page_ref(pages, key):
    return str(pages[key]) if pages and key in pages else "–"


def _index_html(pages=None):
    f1, f2 = _page_ref(pages, "part1"), _page_ref(pages, "part1_end")
    groups = []
    for tag in ("A", "B", "C"):
        rows = "".join(
            f'<tr><td class="id"><a href="#{it["id"]}">{it["id"]}</a></td><td>{html.escape(it["title"])}</td>'
            f'<td class="ipart">Part {it["part"]}</td><td class="pg">p. {_page_ref(pages, it["id"])}</td></tr>'
            for it in ITEMS if it["prio"] == tag)
        groups.append(f'<div class="ix-group"><div class="ix-head"><span class="prio prio-{tag}">'
                      f'{html.escape(PRIORITY[tag])}</span><span class="meaning">{PRIORITY_MEANING[tag]}</span>'
                      f'</div><table class="index">{rows}</table></div>')
    return (f'<section class="part" id="index"><h1>Item index</h1>'
            f'<p class="part-intro index-intro">Every item, grouped by priority tag; click an ID to jump to it. '
            f'Part 1 (the findings F01–F17) is on pages {f1}–{f2}; the closing box and the sign-off are on '
            f'page {_page_ref(pages, "closing")}.</p>' + "".join(groups) + '</section>')


def build_html(fp=None, pages=None):
    """The print HTML. pages: {item id / 'part1' / 'part1_end' / 'closing': page number} for the index
    (None on the first pass of build(), which then reads the pages from the typeset PDF)."""
    fp = fp or source_fingerprint()
    findings = "".join(_finding_html(f) for f in FINDINGS)
    body = [_cover_html(fp, schema_fingerprint()), _index_html(pages),
            '<section class="part" id="part1"><h1>Part 1 — Findings</h1>'
            '<p class="part-intro">What the audit found. Each finding gives what the records show, the evidence '
            '(thesis page, figure or table; workbook sheet or cell; or the script that reproduces it), what the '
            'paper now says, and where your answer is collected. <b>Your view</b> and the comment box are '
            'optional; if you choose “Partly” or “Disagree”, please say why in the comment box. The scripts are '
            '<code>python3 paper/source_checks.py</code> (reads the thesis PDF, the workbook and Sadek’s '
            'thesis) and <code>python3 software/analysis_extras.py</code> (grid statistics).</p>'
            + findings +
            '<div class="ask"><p class="q"><b>General comments on the findings</b> (optional; comments on '
            'a single finding go in its own box)</p>'
            + _box("F.comments", _lines_h(COMMENT_LINES)) + '</div></section>']
    for part in (2, 3, 4):
        title, intro = PARTS[part]
        items = "".join(_item_html(it) for it in ITEMS if it["part"] == part)
        body.append(f'<section class="part" id="part{part}"><h1>{html.escape(title)}</h1>'
                    f'<p class="part-intro">{_rich(intro)}</p>{items}</section>')
    body.append(
        '<section class="part" id="closing"><h1>Closing</h1>'
        '<div class="ask"><p class="q"><b>Anything else</b> — corrections we did not ask about, context, or '
        'answers that did not fit their box:</p>' + _box("closing.anything", _lines_h(12)) + '</div>'
        '<div class="ask"><p class="q"><b>Sign-off</b></p><div class="closing-grid">'
        f'<div><div class="lbl">Name</div>{_box("closing.name", SINGLE_PT)}</div>'
        f'<div><div class="lbl">Date of this reply</div>{_box("closing.date", SINGLE_PT)}</div></div>'
        f'<div class="confirm">{_box("closing.confirm", None, "chk")}<span>These answers reflect my records and '
        'recollection to the best of my knowledge.</span></div></div>'
        '<p class="thanks">Thank you, Hatem. Please save this PDF and send it back with any files named by item '
        'id. — Rashad</p></section>')
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>Author query form — {html.escape(PAPER_TITLE)}</title>"
            f"<style>{CSS.replace('__FOOTER__', FOOTER)}</style></head><body>{''.join(body)}</body></html>")


# --------------------------------------------------------------------------- PDF post-processing
_FILL = (0.969, 0.976, 0.988)
_BORDER = (0.604, 0.639, 0.678)


def _add_widget(page, spec, rect):
    import pymupdf
    w = pymupdf.Widget()
    w.field_name = spec["name"].replace(".", "_")      # flat while building; hierarchy added afterwards
    w.field_label = spec["tip"]
    w.rect = rect
    # one fixed size for every box (see TEXT_PT); the border width is a whole number (see BORDER_PT)
    w.text_font = "Helv"
    w.text_fontsize = TEXT_PT
    w.text_color = (0, 0, 0)
    w.border_color, w.border_width, w.fill_color = _BORDER, BORDER_PT, _FILL
    if spec["type"] == "text":
        w.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        w.field_flags = pymupdf.PDF_TX_FIELD_IS_MULTILINE if spec["multiline"] else 0
        w.field_value = ""
    elif spec["type"] == "combo":
        w.field_type = pymupdf.PDF_WIDGET_TYPE_COMBOBOX
        w.choice_values = list(spec["options"])
        w.field_value = spec["options"][0]
    elif spec["type"] == "check":
        w.field_type = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
        w.field_value = False
    else:
        raise ValueError(spec["type"])
    return page.add_widget(w)


def _struct_index(doc):
    """{annotation xref: struct-element xref} from the inline OBJR references Chromium writes."""
    idx = {}
    for x in range(1, doc.xref_length()):
        try:
            src = doc.xref_object(x, compressed=True)
        except Exception:
            continue
        if "/StructElem" not in src or "/OBJR" not in src:
            continue
        for m in re.finditer(r"/Obj (\d+) 0 R", src):
            idx[int(m.group(1))] = x
    return idx


def _retag(doc, link_xref, widget_xref, struct_idx):
    """Point the link's structure element at the widget and retype it /Form."""
    sp = doc.xref_get_key(link_xref, "StructParent")
    if sp[0] == "int":
        doc.xref_set_key(widget_xref, "StructParent", sp[1])
    se = struct_idx.get(link_xref)
    if se:
        src = doc.xref_object(se, compressed=True)
        src = src.replace(f"/Obj {link_xref} 0 R", f"/Obj {widget_xref} 0 R").replace("/S/Link", "/S/Form")
        src = re.sub(r"/S\s*/Link\b", "/S /Form", src)
        doc.update_object(se, src)


def _build_hierarchy(doc):
    """Turn flat names Q04_answer_a into a field tree Q04 > answer > a (full name Q04.answer.a)."""
    import pymupdf
    cat = doc.pdf_catalog()
    parents, roots = {}, []

    def kids_append(px, x):
        k = doc.xref_get_key(px, "Kids")[1]
        doc.xref_set_key(px, "Kids", k[:-1].rstrip() + f" {x} 0 R]")

    def parent(parts):
        key = ".".join(parts)
        if key in parents:
            return parents[key]
        x = doc.get_new_xref()
        pp = parent(parts[:-1]) if len(parts) > 1 else None
        doc.update_object(x, f"<< /T {pymupdf.get_pdf_str(parts[-1])} /Kids [ ] "
                             + (f"/Parent {pp} 0 R " if pp else "") + ">>")
        parents[key] = x
        if pp:
            kids_append(pp, x)
        else:
            roots.append(x)
        return x

    widgets = [(w.xref, w.field_name) for page in doc for w in page.widgets()]
    for xref, flat in widgets:
        parts = _FLAT2FULL[flat].split(".")
        px = parent(parts[:-1])
        doc.xref_set_key(xref, "T", pymupdf.get_pdf_str(parts[-1]))
        doc.xref_set_key(xref, "Parent", f"{px} 0 R")
        kids_append(px, xref)
    doc.xref_set_key(cat, "AcroForm/Fields", "[" + " ".join(f"{r} 0 R" for r in roots) + "]")
    doc.xref_set_key(cat, "AcroForm/DA", f"(/Helv {TEXT_PT} Tf 0 g)")
    doc.xref_set_key(cat, "AcroForm/DR",
                     "<< /Font << /Helv << /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                     "/Encoding /WinAnsiEncoding >> /ZaDb << /Type /Font /Subtype /Type1 "
                     "/BaseFont /ZapfDingbats >> >> >>")


_FLAT2FULL = {f["name"].replace(".", "_"): f["name"] for f in SPECS}
assert len(_FLAT2FULL) == len(SPECS), "flattened field names collide"


_TD_RE = re.compile(rb"(BT\s+(?:[\d.]+ [\d.]+ [\d.]+ rg\s+)?)([\d.]+) (-?[\d.]+) Td")


def _inset_appearances(doc):
    """Move the text of the stored appearance streams TEXT_INSET_PT in from the left border (MuPDF writes
    it at x = 2 pt, against the 1 pt border). Viewers draw their own padding once a field is edited."""
    n = 0
    for page in doc:
        for w in page.widgets():
            ap = doc.xref_get_key(w.xref, "AP/N")
            if ap[0] != "xref":
                continue                                   # check boxes: /N is a dict of states
            x = int(ap[1].split()[0])
            src = doc.xref_stream(x)
            new = _TD_RE.sub(lambda m: m.group(1) + f"{max(TEXT_INSET_PT, float(m.group(2))):g} ".encode()
                             + m.group(3) + b" Td", src, count=1)
            if new != src:
                doc.update_stream(x, new)
                n += 1
    return n


_LATIN1 = str.maketrans({"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "..."})
_HEAD_Y, _HEAD_TOP = 31.0, 62.0     # running-head baseline; a heading above _HEAD_TOP opens the page


def item_pages(doc):
    """{item id: first page (1-based)} plus 'part1', 'part1_end' and 'closing', from the PDF outline."""
    out = {}
    for lvl, title, pno, *_ in doc.get_toc(simple=False):
        m = re.match(r"([QE]\d{2}) ", title)
        if m:
            out.setdefault(m.group(1), pno)
        elif title.startswith("Part 1"):
            out["part1"] = pno
        elif title.startswith("Part 2"):
            out["part1_end"] = pno - 1
        elif title.startswith("Closing"):
            out["closing"] = pno
    return out


def continuation_heads(doc):
    """{page index: item id} for every page that opens in the middle of an item."""
    titles = {it["id"]: it for it in ITEMS}
    marks = []                                            # (page index, y, item id or None)
    for lvl, title, pno, dest in doc.get_toc(simple=False):
        m = re.match(r"([QE]\d{2}) ", title)
        y = dest.get("to").y if dest.get("to") is not None else 0.0
        marks.append((pno - 1, y, m.group(1) if m and m.group(1) in titles else None))
    marks.sort()
    heads = {}
    for p in range(doc.page_count):
        if any(pg == p and y < _HEAD_TOP for pg, y, _ in marks):
            continue                                      # the page opens with a heading
        before = [iid for pg, _, iid in marks if pg < p]
        if before and before[-1]:
            heads[p] = before[-1]
    return heads


def _add_running_heads(doc):
    """Name the item at the top of every page that continues one ("Q02 · title (continued)"), marked as
    a pagination artifact so the tagged structure is unchanged."""
    titles = {it["id"]: it["title"] for it in ITEMS}
    heads = continuation_heads(doc)
    for p, iid in heads.items():
        page = doc[p]
        txt = f"{iid} · {titles[iid]} (continued)".translate(_LATIN1)
        txt.encode("latin-1")                             # base-14 Helvetica: Latin-1 only
        page.insert_text((page.rect.x0 + 50.4, _HEAD_Y), txt, fontname="helv", fontsize=7.5,
                         color=(0.357, 0.396, 0.439))
        x = page.get_contents()[-1]
        doc.update_stream(x, b"/Artifact <</Type /Pagination>> BDC\n" + doc.xref_stream(x) + b"\nEMC\n")
    return heads


def add_fields(raw_pdf, out_pdf, fp):
    """Replace the placeholder links of raw_pdf by AcroForm widgets; write out_pdf."""
    import pymupdf
    doc = pymupdf.open(raw_pdf)
    struct_idx = _struct_index(doc)
    seen = {}
    for page in doc:
        for link in page.get_links():
            uri = link.get("uri") or ""
            if uri.startswith(FIELD_URL):
                name = uri[len(FIELD_URL):]
                seen.setdefault(name, []).append((page.number, link))
    missing = [f["name"] for f in SPECS if f["name"] not in seen]
    split = [n for n, v in seen.items() if len(v) != 1]
    unknown = [n for n in seen if n not in _SPEC]
    if missing or split or unknown:
        raise RuntimeError(f"field boxes: missing {missing}, split across pages {split}, unknown {unknown}")
    for spec in SPECS:
        pno, link = seen[spec["name"]][0]
        page = doc[pno]
        w = _add_widget(page, spec, link["from"])
        _retag(doc, link["xref"], w.xref, struct_idx)
        page.delete_link(link)
    _build_hierarchy(doc)
    _inset_appearances(doc)
    _add_running_heads(doc)
    doc.embfile_add(SCHEMA_FILE, schema_json().encode("utf-8"), filename=SCHEMA_FILE,
                    desc="Field and question schema read by paper/read_hatem_form.py; please leave it attached")
    old = doc.metadata or {}
    meta = {k: old.get(k) or "" for k in ("creator", "producer", "creationDate", "modDate")}
    meta.update(title=f"Author query form — {PAPER_TITLE}", author="Rashad Kamsheh",
                subject="IOCCI 2026 paper: audit findings, questions and evidence requests for the first author",
                keywords="post-tensioned flat slabs; ECP 203; author query; fillable form")
    doc.set_metadata(meta)
    info = doc.xref_get_key(-1, "Info")
    if info[0] != "xref":
        raise RuntimeError("PDF has no Info dictionary")
    doc.xref_set_key(int(info[1].split()[0]), "SourceFingerprint", pymupdf.get_pdf_str(fp))
    doc.xref_set_key(int(info[1].split()[0]), "SchemaFingerprint", pymupdf.get_pdf_str(schema_fingerprint()))
    doc.xref_set_key(doc.pdf_catalog(), "PageMode", "/UseOutlines")
    doc.save(out_pdf, garbage=3, deflate=True)
    doc.close()
    _open_on_outline(out_pdf)
    _verify(out_pdf, fp)
    return out_pdf


_PAGEMODE_RE = re.compile(rb"/PageMode\s*/UseAttachments\b")


def _open_on_outline(path):
    """Make the saved form open on its bookmarks, not on the attachment list.

    PyMuPDF's save() (JM_embedded_clean) sets /PageMode /UseAttachments on every file that has embedded
    files, overriding the /UseOutlines set before saving, so Acrobat would open on the Attachments pane
    and show form-schema.json. The catalog is a plain (not compressed) object in the saved file, so the
    one occurrence is rewritten in place, padded with spaces to the same length: every xref offset stays
    valid. _verify() then re-opens the file and checks the result."""
    with open(path, "rb") as f:
        data = f.read()
    hits = _PAGEMODE_RE.findall(data)
    if len(hits) != 1:
        raise RuntimeError(f"expected one /PageMode /UseAttachments in the saved form, found {len(hits)}")
    new = b"/PageMode/UseOutlines".ljust(len(hits[0]))
    with open(path, "wb") as f:
        f.write(_PAGEMODE_RE.sub(new, data))


def _verify(pdf, fp):
    import pymupdf
    doc = pymupdf.open(pdf)
    names, problems = [], []
    for page in doc:
        if any((l.get("uri") or "").startswith(FIELD_URL) for l in page.get_links()):
            problems.append(f"placeholder link left on page {page.number + 1}")
        if "form.invalid" in page.get_text():
            problems.append(f"placeholder text on page {page.number + 1}")
        for w in page.widgets():
            names.append(w.field_name)
            if not page.rect.contains(w.rect):
                problems.append(f"{w.field_name} outside page")
    if sorted(names) != sorted(f["name"] for f in SPECS):
        problems.append("widget names differ from the field specification")
    info = doc.xref_get_key(-1, "Info")
    if doc.xref_get_key(int(info[1].split()[0]), "SourceFingerprint")[1] != fp:
        problems.append("fingerprint stamp missing")
    if SCHEMA_FILE not in doc.embfile_names() or json.loads(doc.embfile_get(SCHEMA_FILE)) != form_schema():
        problems.append("embedded schema missing or stale")
    if doc.xref_get_key(doc.pdf_catalog(), "PageMode") != ("name", "/UseOutlines"):
        problems.append("the form does not open on its bookmarks (/PageMode)")
    if doc.is_repaired:
        problems.append("the saved form needed repair when re-opened")
    doc.close()
    if problems:
        raise RuntimeError("; ".join(problems))


def build(out_pdf=OUT_PDF, keep_html=None):
    """Typeset, then typeset again with the item index's page numbers (read from the first pass's
    outline); the numbers only fill fixed-width cells, so the second pass must paginate identically."""
    sys.path.insert(0, HERE)
    import pdfprint
    import pymupdf
    fp = source_fingerprint()
    pages = None
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "hatem-query-form.html")
        raw = os.path.join(tmp, "raw.pdf")
        for _ in range(3):
            page = build_html(fp, pages)
            with open(src, "w", encoding="utf-8") as f:
                f.write(page)
            pdfprint.html_to_pdf(src, raw, outline=True)
            with pymupdf.open(raw) as d:
                got = item_pages(d)
            if got == pages:
                break
            pages = got
        else:
            raise RuntimeError("item index page numbers did not settle")
        if keep_html:
            with open(keep_html, "w", encoding="utf-8") as f:
                f.write(page)
        add_fields(raw, out_pdf, fp)
    return out_pdf


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=OUT_PDF, help="output PDF (default: paper/hatem-query-form.pdf)")
    ap.add_argument("--html", help="also write the print HTML here (for inspection)")
    a = ap.parse_args()
    out = build(a.out, a.html)
    import pymupdf
    d = pymupdf.open(out)
    nw = sum(1 for p in d for _ in p.widgets())
    print(f"saved: {os.path.relpath(out)} | pages: {d.page_count} | fields: {nw} | "
          f"items: {len(ITEMS)} | findings: {len(FINDINGS)} | fingerprint: {source_fingerprint()[:16]}")

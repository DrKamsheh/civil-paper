#!/usr/bin/env python3
"""Build the manuscript — IEEE-style double column, APA 7 citations — as a typeset PDF.

Regenerate:  python3 paper/build_paper.py              (PDF + HTML reading edition)
             python3 paper/build_paper.py --docx       (also export the Word draft)
             python3 paper/build_paper.py --docx-only  (Word draft only; no Chromium)
             python3 paper/build_paper.py --force      (re-typeset an up-to-date PDF)

The deliverable is the PDF, docs/paper/PT-flat-slab-design-aids.pdf (render_pdf.py),
deployed with the reading edition docs/paper/index.html (render_html.py). Both are
rendered from the document-order BLOCKS record this script fills. The python-docx
document is still built in memory on every run, because BLOCKS reads its paragraphs
and a Word export will be needed for the MDPI template, but it is written to disk only
with --docx/--docx-only (the .docx is not committed; .gitignore excludes it).
The PDF needs headless Chromium driven by the node 'playwright' package (see
paper/pdfprint.py); if it is missing the build stops before writing either edition.
A PDF whose stamped source fingerprint already matches the sources is kept as is.
References come from paper/references.json (verified entries with DOIs).
"""
import json, os, re, copy, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.opc.constants import RELATIONSHIP_TYPE as RT

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = lambda name: os.path.join(HERE, "figures", name)
DOCX_ONLY = "--docx-only" in sys.argv[1:]
WRITE_DOCX = DOCX_ONLY or "--docx" in sys.argv[1:]
FORCE_PDF = "--force" in sys.argv[1:]
CALCULATOR_URL = "https://drkamsheh.github.io/civil-paper/"

doc = Document()

# ---------- page & base style (IEEE-ish: US Letter, TNR 10) ----------
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
sec.top_margin, sec.bottom_margin = Inches(0.75), Inches(1.0)
sec.left_margin, sec.right_margin = Inches(0.625), Inches(0.625)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(10)
normal.paragraph_format.space_after = Pt(4)

# Document-order record of the manuscript, so the PDF and the HTML reading edition are
# built from THIS script rather than converted from the .docx — one source, no drift.
# Paragraph objects are stored, not their text: the abstract and keywords add their
# runs after para() returns, so the text is read at render time (before hyperlinking
# rewrites the runs into w:hyperlink elements, which paragraph.text would then miss).
# Layout metadata the PDF needs (figure widths, table column widths, the column
# changes of the docx sections, the QR image) rides along on the same records; the
# reading edition ignores it.
BLOCKS = []
def _rec(kind, obj=None, **meta): BLOCKS.append(dict(kind=kind, obj=obj, **meta))

def para(text="", size=10, bold=False, italic=False, align=None, style=None,
         space_after=4, kind="p"):
    p = doc.add_paragraph(style=style)
    r = p.add_run(text)
    r.font.size = Pt(size); r.bold = bold; r.italic = italic
    if align is not None: p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    _rec(kind, p, size=size, italic=italic, bold=bold,
         center=align == WD_ALIGN_PARAGRAPH.CENTER)
    return p

def heading(num, text):
    p = para(f"{num}. {text}" if num else text, size=10, bold=True, space_after=6, kind="h1")
    p.paragraph_format.keep_with_next = True   # never orphan a heading at a column bottom
    return p

def subheading(num, text):
    p = para(f"{num} {text}", size=10, italic=True, space_after=4, kind="h2")
    p.paragraph_format.keep_with_next = True   # keep the subheading with its first paragraph
    return p

def caption(text, kind="cap"):
    p = para(text, size=8, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, kind=kind)
    p.runs[0].italic = True
    return p

def bullets(items):
    """A bulleted list, recorded for the PDF/HTML editions as well as written to the .docx.

    These were previously built with a bare doc.add_paragraph(style="List Bullet")
    loop, which the recorder never saw — the reading edition silently lost both the
    study's contributions and the conclusions.
    """
    _rec("ul", None, items=list(items))
    for c in items:
        p = doc.add_paragraph(c, style="List Bullet")
        for r in p.runs: r.font.size = Pt(10)


def rec_table(headers, rows, widths=None):
    """Record a table's data for the PDF and HTML editions (the .docx table is built
    separately); widths are the .docx column widths in inches, reused by the PDF."""
    _rec("table", None, headers=list(headers), rows=[list(r) for r in rows],
         widths=list(widths) if widths else None)

def figure(path, width_in, cap):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Inches(width_in))
    # keep the image on the same page/column as its caption (reviewer-caught:
    # detached captions on Figs 8 and 10)
    p.paragraph_format.keep_with_next = True
    _rec("fig", None, path=path, cap=cap, width_in=width_in)
    caption(cap)
    BLOCKS.pop()      # the caption belongs to the figure record above, not a block of its own

def set_columns(section, n, space_twips=360):
    cols = section._sectPr.xpath("./w:cols")[0]
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), str(space_twips))
    # the PDF mirrors each continuous section break: the blocks that follow are set
    # in n columns
    _rec("columns", None, n=n, gap_in=space_twips / 1440)

# ---------- hyperlinks ------------------------------------------------------------
# Two styles: internal cross-references/citations are blue (#1155CC), NOT underlined;
# external DOIs/URLs are underlined (the underline signals the link leaves the paper).
# Internal links are keyed to bookmarks by NUMBER (not wording), so trims stay safe.
_bm_id = [1000]
_cite_map = {}        # "YYYY" -> [(first-author-surname-lower, ref_i anchor), ...]
_ref_ids = {}         # id(paragraph._p) -> "ref_i" (reference entries: URL-only linkify)

def _add_bookmark(paragraph, name):
    p = paragraph._p
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(_bm_id[0])); start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd"); end.set(qn("w:id"), str(_bm_id[0]))
    _bm_id[0] += 1
    pPr = p.find(qn("w:pPr"))
    if pPr is not None: pPr.addnext(start)
    else: p.insert(0, start)
    p.append(end)

def _cite_key(apa7):
    m = re.search(r"\((\d{4})[a-z]?\)", apa7)
    if not m: return None, None
    author = apa7[:m.start()].strip().rstrip(".").strip()
    head = author.split("&")[0]
    surname = head.split(",")[0].strip() if "," in head else author.strip()
    return surname.lower(), m.group(1)

def register_reference(paragraph, apa7, i):
    anchor = f"ref_{i}"
    _add_bookmark(paragraph, anchor)
    _ref_ids[id(paragraph._p)] = anchor
    surname, year = _cite_key(apa7)
    if surname and year:
        _cite_map.setdefault(year, []).append((surname, anchor))

def _run_el(rPr, text):
    r = OxmlElement("w:r")
    if rPr is not None: r.append(copy.deepcopy(rPr))
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    r.append(t); return r

def _link_el(part, rPr, text, url=None, anchor=None, underline=False, color="1155CC"):
    hl = OxmlElement("w:hyperlink")
    if url is not None: hl.set(qn("r:id"), part.relate_to(url, RT.HYPERLINK, is_external=True))
    if anchor is not None: hl.set(qn("w:anchor"), anchor)
    r = OxmlElement("w:r")
    rp = copy.deepcopy(rPr) if rPr is not None else OxmlElement("w:rPr")
    for tag in ("w:color", "w:u"):
        for e in rp.findall(qn(tag)): rp.remove(e)
    c = OxmlElement("w:color"); c.set(qn("w:val"), color); rp.append(c)
    if underline:
        u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rp.append(u)
    r.append(rp)
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    r.append(t); hl.append(r); return hl

_URL_RE = re.compile(r"https?://[^\s]+")

def _trim_url(url):
    """Trim trailing prose punctuation from a matched URL without truncating it.

    Naively excluding ')' from the URL breaks DOIs that legitimately contain
    parentheses, e.g. https://doi.org/10.1061/(ASCE)0733-9445(1985)111:9(1899)
    (the Burns & Hemakom 1985 DOI): it would clip to '.../10.1061/(ASCE'. Instead
    grab everything non-space, then strip trailing sentence punctuation, and drop
    a trailing ')' only when the URL's parentheses are UNBALANCED — that ')' is
    prose ("(see https://x.org)"), whereas a balanced DOI keeps its closing ')'.
    """
    while url and url[-1] in ".,;:!?":
        url = url[:-1]
    while url.endswith(")") and url.count(")") > url.count("("):
        url = url[:-1]
        while url and url[-1] in ".,;:!?":
            url = url[:-1]
    return url


def _selftest_urls():
    # runs on every build; guards the DOI-parenthesis regression above
    assert _trim_url("https://doi.org/10.1061/(ASCE)0733-9445(1985)111:9(1899)") \
        == "https://doi.org/10.1061/(ASCE)0733-9445(1985)111:9(1899)"
    assert _trim_url("https://example.org/foo).") == "https://example.org/foo"
    assert _trim_url("https://doi.org/10.1/abc,") == "https://doi.org/10.1/abc"
# The bare [AB] alternative must not swallow the first letter of a following word:
# "Appendix A, Appendix B" otherwise parsed as the list "A, A" and hyperlinked the
# "A" of the second "Appendix". Require a non-letter after a lone A/B.
# Appendix-numbered items (Table B1, Fig. A1) take an A/B prefix; MDPI numbers
# appendix figures A1, A2, ... so they are cited in order after the body figures.
_XREF_RE = re.compile(
    r"(Sections?|Figures?|Figs?\.?|Tables?|Appendix)\s+"
    r"((?:[AB]?\d+(?:\.\d+)?|[AB](?![A-Za-z]))"
    r"(?:\s*(?:,|&|and|–|-|to)\s*(?:[AB]?\d+(?:\.\d+)?|[AB](?![A-Za-z])))*)")
_NUM_RE = re.compile(r"[AB]?\d+(?:\.\d+)?|[AB]")
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}[a-z]?\b")

def _xref_anchor(kw, num):
    k = kw.lower()
    if k.startswith("sec"): return "sec_" + num.replace(".", "_")
    if k.startswith("fig"): return "fig_" + num
    if k.startswith("tab"): return "tbl_" + num
    if k.startswith("app"): return "app_" + num
    return None

def _link_spans(text, bookmarks, own_anchor, urls_only):
    spans = []  # [start, end, is_url, payload]
    for m in _URL_RE.finditer(text):
        url = _trim_url(m.group(0))
        spans.append([m.start(), m.start() + len(url), True, url])
    if not urls_only:
        for m in _XREF_RE.finditer(text):        # cross-references (single or enumerated)
            kw, lst, lstart = m.group(1), m.group(2), m.start(2)
            nums = list(_NUM_RE.finditer(lst))
            if len(nums) == 1:                    # whole "Section 4.1" phrase is the link
                a = _xref_anchor(kw, nums[0].group(0))
                if a in bookmarks and a != own_anchor:
                    spans.append([m.start(), m.end(), False, a])
            else:                                 # enumerated list: link each number
                for nm in nums:
                    a = _xref_anchor(kw, nm.group(0))
                    if a in bookmarks and a != own_anchor:
                        spans.append([lstart + nm.start(), lstart + nm.end(), False, a])
        for m in _YEAR_RE.finditer(text):         # in-text citations: only the year links
            for surname, anchor in _cite_map.get(m.group(0)[:4], ()):
                if surname in text[max(0, m.start() - 60):m.start()].lower() and anchor != own_anchor:
                    spans.append([m.start(), m.end(), False, anchor]); break
    spans.sort(key=lambda s: (s[0], 0 if s[2] else 1, -(s[1] - s[0])))
    out, last = [], -1
    for s in spans:
        if s[0] >= last: out.append(s); last = s[1]
    return out

def _linkify(paragraph, bookmarks, own_anchor=None, urls_only=False):
    part = paragraph.part
    for r_el in list(paragraph._p.findall(qn("w:r"))):
        t_el = r_el.find(qn("w:t"))
        if t_el is None or not t_el.text: continue
        text = t_el.text
        spans = _link_spans(text, bookmarks, own_anchor, urls_only)
        if not spans: continue
        rPr = r_el.find(qn("w:rPr"))
        nodes, pos = [], 0
        for s, e, is_url, payload in spans:
            if s > pos: nodes.append(_run_el(rPr, text[pos:s]))
            if is_url:
                nodes.append(_link_el(part, rPr, text[s:e], url=payload, underline=True, color="0563C1"))
            else:
                nodes.append(_link_el(part, rPr, text[s:e], anchor=payload, underline=False, color="1155CC"))
            pos = e
        if pos < len(text): nodes.append(_run_el(rPr, text[pos:]))
        parent = r_el.getparent(); idx = list(parent).index(r_el); parent.remove(r_el)
        for i, n in enumerate(nodes): parent.insert(idx + i, n)

def _own_bookmark(p_el):
    bm = p_el.find(qn("w:bookmarkStart"))
    return bm.get(qn("w:name")) if bm is not None else None

def add_bookmarks_and_links(doc):
    # existing bookmarks include the ref_* anchors placed while rendering the reference list
    bookmarks = {b.get(qn("w:name")) for b in doc.element.body.findall(".//" + qn("w:bookmarkStart"))}
    for p in doc.paragraphs:                      # place cross-reference target bookmarks
        t = p.text.strip()
        if not t: continue
        name = None
        m = re.match(r"^(\d+)\.\s+\S", t); m2 = re.match(r"^(\d+\.\d+)\s+\S", t)
        mf = re.match(r"^Fig\.\s([AB]?\d+)\.", t); mt = re.match(r"^TABLE\s(B?\d+)\.", t, re.I)
        ma = re.match(r"^APPENDIX\s([AB])\b", t)
        if m and p.runs and p.runs[0].bold: name = f"sec_{m.group(1)}"
        elif m2 and p.runs and p.runs[0].italic: name = "sec_" + m2.group(1).replace(".", "_")
        elif mf: name = f"fig_{mf.group(1)}"
        elif mt: name = f"tbl_{mt.group(1)}"
        elif ma: name = f"app_{ma.group(1)}"
        if name and name not in bookmarks:
            _add_bookmark(p, name); bookmarks.add(name)
    for p in doc.paragraphs:                      # linkify; reference entries get DOIs only
        own = _own_bookmark(p._p)
        _linkify(p, bookmarks, own_anchor=own, urls_only=bool(own and own.startswith("ref_")))
    return bookmarks

# ---------- Title block (single column) ----------
TITLE = "Design Aid Curves for Two-Way Post-Tensioned Flat Slabs (ECP 203)"
para(TITLE, size=20, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12, kind="title")

AUTHORS = [
    ("Hatem Mohamed Kotb Abdu Elsayed", "Dept. of Structural Engineering\nFaculty of Engineering, Cairo University\nGiza, Egypt", "hatem.202110341@eng-st.cu.edu.eg"),
    ("Rashad Kamsheh", "Independent Researcher", "rashad.kamsheh@outlook.com"),
    ("Hany Ahmed Ali Abdallah", "Dept. of Structural Engineering\nFaculty of Engineering, Cairo University\nGiza, Egypt", "habdalla5@eng.cu.edu.eg"),
]
_rec("authors", None, authors=AUTHORS)
authors = doc.add_table(rows=1, cols=len(AUTHORS))
authors.alignment = 1
cells = authors.rows[0].cells
for cell, (nm, aff, mail) in zip(cells, AUTHORS):
    ps = cell.paragraphs[0]; ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = ps.add_run(nm); r.font.size = Pt(11)
    for line in aff.split("\n") + [mail]:
        p2 = cell.add_paragraph(); p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = p2.add_run(line); r2.font.size = Pt(9); r2.italic = True
para("", space_after=2)

# ---------- Two-column body ----------
body = doc.add_section(WD_SECTION.CONTINUOUS)
set_columns(body, 2)

pa = para("", space_after=6)
r = pa.add_run("Abstract— "); r.bold = True; r.italic = True; r.font.size = Pt(9)
r = pa.add_run(
    'Two-way post-tensioned (PT) flat slabs are widely used, yet estimating their prestressing steel at the '
    'feasibility stage usually requires iterative finite-element modelling, and design aids calibrated to the '
    'Egyptian Code of Practice (ECP 203) remain scarce. This paper develops design aid curves, a screening equation'
    ' and an open estimator and web calculator that give the required prestressing steel rate (kg/m²) of two-way PT flat slabs with '
    'drop panels from span, load and concrete strength. A full factorial grid of 675 design cases of a 3 × 3-panel '
    'flat slab with drop panels was analysed in RAM Concept, after benchmarking the modelling procedure against '
    'published deflections of a one-third-scale PT flat-plate test. Both spans ranged from 6.0 to 10.0 m, '
    'superimposed dead and live loads from 2.0 to 4.0 kN/m² each (nine load cases) and concrete cube strength from '
    '30 to 40 MPa, with uniform tendons in the X direction and banded tendons in the Y direction in every model; the steel was sized to '
    'the ECP 203-2020 serviceability limits with an ACI 318-based flexural strength check. Both spans and the total'
    ' superimposed load (dead and live act nearly symmetrically) dominated the steel rate, whereas raising concrete'
    ' strength from 30 to 40 MPa lowered it by only about 8%. A load-balancing consistency check reproduced the '
    'grid closely (R² = 0.96) except at one strongly rectangular bay, flagged for re-analysis, and an earlier ECP '
    'study of the same system in other software reported rates about 12% higher where the two overlap. Unreported '
    'strength, punching and per-direction precompression margins are stated as limitations. The curves allow '
    'candidate spans to be compared by PT-steel rate, an input to cost studies, without full finite-element '
    'modelling.'); r.italic = True; r.font.size = Pt(9)
pk = para("", space_after=10)
r = pk.add_run("Keywords— "); r.bold = True; r.italic = True; r.font.size = Pt(9)
r = pk.add_run("post-tensioned flat slabs; drop panels; design aid curves; Egyptian Code ECP 203; prestressing steel rate; load balancing; RAM Concept")
r.italic = True; r.font.size = Pt(9)

# ---------- 1. Introduction ----------
heading("1", "INTRODUCTION")
para(
    "Post-tensioning is widely used in building floors, parking structures and bridges (Ritz et al., 1985; "
    "Post-Tensioning Institute, 2006; Taranath, 2009). Post-tensioned flat slabs allow thinner slabs and "
    "economical long spans (Clément et al., 2013), with lower embodied energy (Miller et al., 2015) and up to 39% "
    "lower cost than reinforced flat slabs at a 12 m span (Faridmehr et al., 2021). The system studied here is "
    "the two-way post-tensioned flat slab with drop panels (Section 4). 'Flat plate' denotes a slab without drop "
    "panels and is used only for the benchmark specimen of Section 3 and for cited studies. Because drop panels "
    "change the stiffness, carry-over and equivalent prestress loads of the column regions (Zhou, 2018), the "
    "curves developed here should not be applied to flat plates.")
para(
    "At the feasibility stage, engineers must estimate slab thickness, spans and the prestressing steel quantity "
    "before any detailed model exists. Span-to-depth guidance for PT floors is available (The Concrete Society, "
    "2005; International Federation for Structural Concrete, 2005; Post-Tensioning Institute, 2006; Goodchild et "
    "al., 2009; Gilbert, 1989) and in use (Jayasinghe et al., 2021), but for the Egyptian Code of Practice ECP "
    "203 (Egyptian Code of Practice Committee 203, 2020) such aids remain scarce: the closest peer-reviewed ECP "
    "203-2020 quantity guidance we found addresses reinforced rather than post-tensioned flat slabs (Rady, 2024). "
    "Without them, a feasibility-stage estimate of the prestressing steel typically requires a finite-element "
    "model for each candidate geometry.")
para(
    "Load balancing (Lin, 1963; Aalami, 1990) underlies the design of post-tensioned floors, whose tested "
    "response finite-element models now reproduce (Kim et al., 2014), and Hufnagel and Kang (2012) derived "
    "preliminary-design charts for the secondary moments of PT flat plates from 96 parametric three-by-three-bay "
    "models on an ACI 318 basis. For Egyptian practice, two studies tabulate the PT steel rate. Farouk et al. "
    "(2020) tabulated recommended post-tensioning rates against span, loading and span-to-depth ratio on an ACI "
    "318M-14 basis, without an estimation tool. Sadek (2022), the closest prior work, derived ECP-based design "
    "aid curves for the same system (a three-by-three-panel flat slab with drop panels and a span/45 thickness "
    "rule) from 375 ADAPT Builder models spanning 8.0–12.0 m. The present study complements that work: it covers "
    "the shorter 6.0–10.0 m bays, resolves dead and live load on a full 3 × 3 factorial (nine load cases, 2.0–4.0 "
    "kN/m² each), applies the ECP 203-2020 limits in RAM Concept, and releases the 675-case grid with an open "
    "estimator and web calculator. Section 5.5 compares the rates of the two studies where they overlap.")
para(
    "Other work optimises the prestressing steel or cost of a given slab, from mathematical programming (MacRae & "
    "Cohn, 1987; Kuyucular, 1991) to metaheuristic, gradient-based and surrogate-assisted formulations (Yousif & "
    "Saka, 2021; Zelickman & Amir, 2022; Farid et al., 2024; Yepes-Bellver et al., 2025), but each must be re-run "
    "for every new project. Machine-learning and nonlinear studies target member behaviour such as punching "
    "capacity (Ors et al., 2024; Gonçalves et al., 2026), and quantity studies address material quantities, "
    "embodied carbon and cost (Faridmehr et al., 2021; Broyles & Hopper, 2023; Fei et al., 2024). To the authors' "
    "knowledge, no published study provides a factorial for two-way PT flat slabs with drop panels sized to ECP "
    "203-2020 limits, condensed into design aid curves and released with an open dataset and estimation tool.")
para(
    "This paper condenses and extends the first author's M.Sc. thesis (Kotb, 2025), whose RAM Concept models "
    "supply the 675-case grid; every grid statistic was recomputed from the released grid and supersedes the "
    "thesis's statistical interpretations where they differ (Section 5.3). The objective is to condense this "
    "parametric study, sized to the ECP 203-2020 serviceability limits with an ACI 318-based flexural strength "
    "check (Section 2), into feasibility-stage design aid curves that give the required prestressing steel rate "
    "(kg/m²) from the span in each direction, the superimposed dead and live loads and the concrete cube "
    "strength, after benchmarking the modelling procedure against published scale-model measurements (Section 3). "
    "A calculator that estimates the amount of prestressing steel from these inputs accompanies the paper "
    "(Appendix A, Appendix B).")
para("The specific contributions of this study are:")
bullets([
    "a modelling procedure for two-way PT flat slabs to ECP 203-2020 limits, benchmarked for deflection against "
    "a published one-third-scale test (Section 3), with its design basis listed item by item (Table 2);",
    "a full-factorial parametric study of 675 design cases — spans of 6.0–10.0 m in both directions, nine "
    "dead/live load cases and three concrete compressive strengths (Section 4);",
    "feasibility-stage design aid curves, a reproducible regression and screening analysis and a load-balancing "
    "consistency check relating span, load and concrete strength to the required prestressing steel rate for "
    "the thickness rule of Table 2 (Section 5); and",
    "a machine-readable dataset of all 675 cases and of the recorded per-direction strand masses at 40 MPa, "
    "released openly with this paper, with an accompanying open-source estimator and a public, "
    "dependency-free web calculator that estimates the amount of prestressing steel (Appendix A, Appendix B).",
])

# ---------- 2. Design provisions ----------
heading("2", "DESIGN PROVISIONS AND ANALYSIS APPROACH")
para(
    "The provisions of the Egyptian Code of Practice ECP 203-2020 (Egyptian Code of Practice Committee 203, "
    "2020) that apply to prestressed flat slabs are the allowable concrete stresses at transfer and service, the "
    "permissible prestressing-steel stresses, minimum bonded reinforcement, minimum average precompression and "
    "the treatment of prestress losses (Ghoneim & El-Mihilmy, 2023); Section 4 and Table 2 state which of them "
    "are documented as enforced in the models. Immediate losses comprise anchorage slip, elastic "
    "shortening and friction (jack internal, wobble and curvature components); long-term losses comprise "
    "shrinkage, creep and steel relaxation.")
para(
    "Slab systems may be analysed by yield-line theory (Ingerslev, 1923), the equivalent frame method, the "
    "finite strip method (Cheung, 1968, 1976) or the finite element method, which is used here as implemented in "
    "RAM Concept. RAM Concept implements ACI 318 (American Concrete "
    "Institute, 2019) but not ECP 203, so, following standard Egyptian practice, the "
    "models used ACI 318 as the analysis and ultimate-strength basis, while the prestressing steel was sized to "
    "ECP 203-2020 limits imposed on every model: allowable concrete stresses at transfer and service, "
    "permissible tendon stresses and the serviceability deflection limit. This hybrid basis is workable because "
    "both codes size unbonded post-tensioning the same way in principle, by allowable stresses at transfer and "
    "service plus an ultimate-strength check; no clause-by-clause equivalence of the two codes is claimed beyond "
    "these provisions. The steel in every model was sized to the ECP 203-2020 limits above; rates for strongly "
    "rectangular bays remain provisional (Section 4). The ACI-based flexural ultimate-strength check was also "
    "satisfied without additional prestressing steel, so no ultimate-strength increment is included in the rates. "
    "Bonded passive reinforcement, including the code minimum required with unbonded tendons, is not part of the "
    "reported rate.")
para(
    "The first author reports that the models were also designed to satisfy punching shear and deflection, but no "
    "utilizations are documented in the thesis or the released data; as punching often governs the ultimate limit "
    "state of PT flat slabs (Silva et al., 2007; Clément et al., 2013; Elsheshtawy et al., 2023) and, with drop "
    "panels, must be checked at the column and at the drop-panel perimeter, punching and one-way shear remain "
    "necessary in project-specific design.")
para(
    "Tendons were laid out by load balancing (Lin, 1963; Aalami, 1990), in which the upward equivalent load of "
    "the draped tendons counteracts a selected share of the gravity load. Practice guidance balances 60–80% of "
    "the dead load in slabs (Aalami & Jurgens, 2003; Samarakoon & Hodne, 2020), and the source thesis cites "
    "this range (Kotb, 2025).")

# ---------- 3. Model verification ----------
heading("3", "MODEL VERIFICATION")
para(
    "The numerical procedure was benchmarked against the scale-model test reported in Hemakom's (1975) dissertation and "
    "published by Burns and Hemakom (1977): a one-third-scale nine-panel post-tensioned flat plate with unbonded, "
    "distributed tendons — three 10.0 ft spans in each direction with 2.5 ft cantilever overhangs on two edges, a "
    "nominal overall thickness of 2.75 in (reported as 2.9 in as-built in the journal account) and a nominal "
    "span-to-depth ratio of approximately 44. The slab was prestressed with 68 tendons per direction (0.25 in seven-wire stress-relieved "
    "strands, ASTM A-416), distributed 70% in the column strips and 30% in the middle strips to balance 100% of the "
    "dead load, and loaded through a whiffletree system (a lever assembly that spreads a single jack force over "
    "multiple points) producing sixteen load points per main panel; the deflections compared in Table 1 were recorded "
    "at the 70 psf service-level load stage reported in the dissertation. The same experimental programme also tested "
    "a companion one-half-scale plate with banded tendons (Burns & Hemakom, 1985); the specimen modelled here is the "
    "distributed-tendon slab, whose tendon layout the finite-element model reproduces.")
para(
    "The geometry, materials, tendon layout and bonded reinforcement were reproduced in RAM Concept (Fig. 1) "
    "with a quadrilateral finite-element mesh (Fig. 2; the source thesis recommends 0.1 ft cells), and the "
    "whiffletree loading was converted to equivalent point loads. Table 1 compares measured and computed "
    "vertical deflections at the 21 of the 48 potentiometer locations for which readings were reported. The "
    "measured-to-computed ratio ranged from 71.5% to 98.6% (average 84.7%): the model over-predicted the "
    "service deflection at every location, by 19% of the measured value on average and by up to 40% at the "
    "worst location (mean absolute error 0.015 in, root-mean-square error 0.018 in), a consistent "
    "over-prediction on this benchmark specimen. The same software and modelling procedure were then applied to "
    "the parametric models.")
para(
    "This benchmark tests the finite-element prediction of physical response (deflection), which is a matter of "
    "mechanics and is independent of the code that sized the test slab; ECP 203-2020 enters instead through the "
    "acceptance limits imposed on every parametric model. An over-predicted deflection therefore does not show "
    "that the tabulated tendon quantities are conservative: the steel rates rest on the code-check workflow, "
    "whose external comparisons are the inter-study comparison of Section 5.5 and the designed-project example "
    "of Section 5.4. The specimen also differs from the parametric models in slab system and tendon "
    "arrangement — a uniform-thickness flat plate with distributed tendons balancing 100% of the dead load, "
    "versus flat slabs with drop panels and tendons uniform in X and banded in Y designed to 60–80% balancing guidance — so it "
    "benchmarks the deflection prediction for a uniform post-tensioned plate, not the modelling of drop panels, "
    "and it cannot establish the steel quantities. Tests with the uniform/banded layout exist (e.g. Kosut et "
    "al., 1985; Ojo & Roberts-Wollmann, 2022), also on flat plates; re-benchmarking against one of them is "
    "future work. Full-scale long-term field measurements of an unbonded PT flat slab have been reported on an "
    "ACI basis (Yi et al., 2026), but no public full-scale dataset for an ECP-designed PT flat slab is available "
    "for a direct physical check of the code-limited design.")
# fig_3_7_model_plan.png is trimmed to the drawn plan (585 x 585 px of the original
# 1266 x 663 px thesis crop, which was 56% white margin and printed the plan only
# 1.5 in wide in a 3.3 in box); 2.0 in shows the plan larger in about the same height.
figure(FIG("fig_3_7_model_plan.png"), 2.0, "Fig. 1. Plan geometry of the verification model (benchmark slab after Hemakom, 1975).")
figure(FIG("fig_3_11_meshing.png"), 3.3, "Fig. 2. Finite-element floor meshing of the verification model in RAM Concept.")

# Table 1 — verification deflections (native table)
_cap1 = caption("TABLE 1. Measured (Hemakom, 1975) vs. computed vertical deflections (in) at the 70 psf service-level load stage.")
_cap1.paragraph_format.keep_with_next = True   # keep the caption with the table start
t14 = [
    (5,0.057,0.064,0.007,89.06),(6,0.076,0.078,0.002,97.44),(7,0.115,0.121,0.006,95.04),
    (8,0.090,0.120,0.030,75.00),(9,0.102,0.123,0.021,82.93),(10,0.093,0.130,0.037,71.54),
    (11,0.126,0.143,0.017,88.11),(12,0.069,0.070,0.001,98.57),(15,0.057,0.073,0.016,78.08),
    (19,0.077,0.089,0.012,86.52),(20,0.045,0.060,0.015,75.00),(21,0.071,0.078,0.007,91.03),
    (23,0.065,0.080,0.015,81.25),(29,0.036,0.043,0.007,83.72),(30,0.059,0.0655,0.007,90.08),
    (31,0.105,0.133,0.028,78.95),(32,0.089,0.102,0.013,87.25),(33,0.076,0.093,0.017,81.72),
    (34,0.079,0.095,0.016,83.16),(35,0.114,0.151,0.037,75.50),(36,0.056,0.063,0.007,88.89),
]
def _t1_fmt(row):   # one formatting for the .docx table and the PDF/HTML editions
    return (str(row[0]), f"{row[1]:.3f}", f"{row[2]:.4f}" if row[2] == 0.0655 else f"{row[2]:.3f}",
            f"{row[3]:.3f}", f"{row[4]:.2f}")
COL_W = [0.45, 0.75, 0.75, 0.70, 0.65]
rec_table(["Loc.", "Meas. (in)", "Model (in)", "Diff. (in)", "Ratio (%)"], [_t1_fmt(r) for r in t14], COL_W)
tab = doc.add_table(rows=1, cols=5)
tab.style = "Light Grid Accent 1"
hdr = tab.rows[0].cells
for c, txt in zip(hdr, ["Loc.", "Meas. (in)", "Model (in)", "Diff. (in)", "Ratio (%)"]):
    c.paragraphs[0].add_run(txt).bold = True
# repeat the header row when the table breaks across a column/page (reviewer-caught)
_th = OxmlElement("w:tblHeader"); _th.set(qn("w:val"), "true")
tab.rows[0]._tr.get_or_add_trPr().append(_th)
for row in t14:
    cells_ = tab.add_row().cells
    for c, v in zip(cells_, _t1_fmt(row)):
        c.paragraphs[0].add_run(v)

# keep the table inside the 3.5 in column: fixed layout, explicit widths, slim margins
tab.autofit = False
tblPr = tab._tbl.tblPr
layout = OxmlElement("w:tblLayout"); layout.set(qn("w:type"), "fixed"); tblPr.append(layout)
mar = OxmlElement("w:tblCellMar")
for side in ("left", "right"):
    el = OxmlElement(f"w:{side}"); el.set(qn("w:w"), "40"); el.set(qn("w:type"), "dxa"); mar.append(el)
tblPr.append(mar)
tblW = OxmlElement("w:tblW"); tblW.set(qn("w:w"), str(int(sum(COL_W) * 1440))); tblW.set(qn("w:type"), "dxa")
tblPr.append(tblW)
for rw in tab.rows:
    for c, w in zip(rw.cells, COL_W):
        c.width = Inches(w)
    for c in rw.cells:
        for p in c.paragraphs:
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs: r.font.size = Pt(7.5)
para("Average ratio: 84.7%. Average difference: 0.015 in (max 0.037 in, min 0.001 in).", size=8, italic=True, space_after=10)

# ---------- 4. Parametric study ----------
heading("4", "PARAMETRIC STUDY")
para(
    "In every model the tendons are uniformly distributed in the X direction and banded in the Y direction. "
    "The parametric study covers a full factorial grid of 675 design cases (5 × 5 span combinations × 9 load "
    "cases × 3 concrete strengths; Fig. 3), analysed by the first author with the procedure of Section 3 "
    "(Kotb, 2025). About 750 models were run; some 75 produced results duplicative of the retained grid and were "
    "excluded. Each model is a three-by-three-panel two-way flat slab on 500 mm × 500 mm columns, its edges "
    "flush with the outer column faces (no cantilevers; Kotb, 2025, Fig. 4.2). As reported by the first author, drop panels sit at all 16 columns, "
    "project t/3 below the slab soffit (total depth 4t/3 at the drop), measure Lmax/3 × Lmax/3 in plan (the "
    "longer span divided by three, in both directions) and are trimmed where they meet the slab edges. Table 2 "
    "lists the full design basis and the source of each item. The variables were: (1) the span in each direction, 6.0–10.0 m in 1.0 m steps; (2) the tendon "
    "layout, fixed in every model as uniform (spread evenly across the slab width) in the X-direction and banded "
    "(grouped in narrow strips along the column lines) in the Y-direction; (3) nine load cases combining a "
    "superimposed dead load (SDL, i.e. load additional to the self-weight, which the model computes from its "
    "geometry including the drop panels) and a live load (LL) of 2.0, 3.0 or 4.0 kN/m² each, written SDL/LL "
    "(e.g. 3/2 kN/m²); and (4) the concrete cube strength fcu of 30, 35 or 40 MPa, which the first author "
    "entered in RAM Concept as the equivalent cylinder strength (conversion factor not recorded).")
para(
    "Slab thickness t (outside the drop panels) followed the rule t = Lmax/45 rounded up to the next 10 mm, "
    "where Lmax is the longer span (Kotb, 2025; the same rule as Sadek, 2022); the first author confirms that "
    "the thickness was always rounded up. This gives 140, 160, 180, 200 and "
    "230 mm for Lmax = 6.0–10.0 m (span/depth 42.9–45.0), independent of load and concrete strength. The ratio "
    "lies within the Post-Tensioning Institute (2006) guidance for two-way slabs with drop panels but is more "
    "slender than the drop-panel recommendations of The Concrete Society (2005) at the studied loads, as "
    "tabulated in the source thesis (Kotb, 2025); every rate reported here is therefore conditional on this "
    "thickness rule.")
para(
    "The recorded output is the required prestressing steel rate q (kg/m²): the total mass of prestressing "
    "strand in both directions of the nine-panel model divided by its plan area between outer column "
    "centrelines (3X × 3Y), taken as the lowest rate at which the model passed the checks of Section 2 under "
    "its tendon-profile and load-balancing rules. It is a design-iteration minimum under fixed layout rules, not "
    "a formal optimum such as minimum-prestressing-steel optimisation (Kuyucular, 1991). The first author "
    "confirms this definition, and the area basis is consistent with the uniform and banded strand masses "
    "recorded separately in his working spreadsheet, whose sum matches q × 3X × 3Y to within 1% at the median "
    "of 180 recorded cells. q is "
    "therefore an average over four corner, four edge and one interior panel; interior bays of larger floors "
    "would be expected to need less steel than this average and end bays more, which has not been quantified. "
    "For scale, one full-length 12.7 mm strand in one direction of the model corresponds to 0.026–0.043 kg/m².")
para(
    "The first author reports that the minimum average precompression of Section 2 (P/A ≥ 0.9 N/mm²) was "
    "checked in each direction in every model; the per-direction values were not recorded. The per-direction "
    "strand masses recorded at fcu = 40 MPa for X = 7.0–10.0 m, which he confirms as as-run output and which "
    "are released with the dataset, imply, for an "
    "assumed effective prestress of about 1200 MPa, an average precompression below 0.9 N/mm² in the "
    "shorter-span direction of every recorded bay whose spans differ by 2.0 m or more, in one to nine of its "
    "nine load cases (all nine at 7.0 m × 10.0 m, 9.0 m × 6.0 m and 10.0 m × 7.0 m; as low as about 0.2 N/mm² "
    "in the banded direction of the 9.0 m × 6.0 m bay), and in two of nine load cases at 7.0 m × 6.0 m (down to "
    "about 0.7 N/mm²); values below the minimum remain even at the zero-loss bound of 0.8 fpu, and no "
    "per-direction records exist for X = 6.0 m. This discrepancy between the reported check and the recorded "
    "masses is unresolved pending per-direction exports, so the rates of strongly rectangular bays remain "
    "provisional and may be understated if the minimum is to be met in both directions.")

# Table 2 — design basis of the parametric models (replaces the former thickness-only table;
# the thickness rule is its "Slab thickness" row). Sources: Kotb (2025) unless noted.
_cap2 = caption("TABLE 2. Design basis of the parametric models (source: Kotb, 2025, unless noted).")
_cap2.paragraph_format.keep_with_next = True   # keep the caption with the table start
t2 = [
    ("System", "two-way flat slab with drop panels; 3 × 3 equal panels; no cantilevers; edges flush with the outer column faces (§4.2, Figs 4.1–4.2; first author)"),
    ("Columns", "500 mm × 500 mm (§4.2)"),
    ("Drop panels", "at all 16 columns, trimmed at the slab edges; projecting t/3 below the soffit (4t/3 total); Lmax/3 × Lmax/3 in plan (first author; §4.2 text: t/3, span/3, interior columns)"),
    ("Slab thickness t", "Lmax/45 rounded up to 10 mm: 140/160/180/200/230 mm for Lmax = 6/7/8/9/10 m (rounding up confirmed by the first author; §4.2 says nearest 10 mm)"),
    ("Tendons", "12.7 mm unbonded strand; uniform in X, banded in Y (§4.3.1, §4.5)"),
    ("Passive steel", "fy = 500 MPa; not included in q (§4.3.2)"),
    ("Concrete", "cube strength fcu = 30/35/40 MPa (§4.3.3); entered in RAM as the converted cylinder strength (first author; conversion factor not recorded)"),
    ("Loads", "SDL and LL 2/3/4 kN/m²; self-weight from model geometry; gravity only (§4.4, §4.6)"),
    ("Analysis", "RAM Concept (thesis cites V8 and 2015; exact build not documented); ACI 318 analysis and strength basis (authors' record)"),
    ("Acceptance limits", "ECP 203-2020 allowable concrete and tendon stresses and deflection limit (§2.2.3.5); tension class and deflection-limit value not documented"),
    ("Load balancing", "60–80% of dead load as guidance (§4.5); achieved share not recorded"),
    ("Min. precompression", "0.9 N/mm² (ECP 203, §2.2.3.8); checked in each direction per the first author, values not recorded; recorded masses imply less in strongly rectangular bays (Section 4)"),
    ("Output q", "strand mass of the model / (3X × 3Y) (confirmed by the first author; consistent with the recorded masses)"),
    ("Not recorded", "jacking stress, losses and effective prestress; drape and cover; band width; column height and fixity; parametric mesh; fcui; per-direction P/A; ULS and punching utilizations"),
]
COL_W2 = [0.95, 2.50]
rec_table(["Item", "Basis (thesis section)"], t2, COL_W2)
tab2 = doc.add_table(rows=1, cols=2)
tab2.style = "Light Grid Accent 1"
for c, txt in zip(tab2.rows[0].cells, ["Item", "Basis (thesis section)"]):
    c.paragraphs[0].add_run(txt).bold = True
_th2 = OxmlElement("w:tblHeader"); _th2.set(qn("w:val"), "true")
tab2.rows[0]._tr.get_or_add_trPr().append(_th2)
for k, v in t2:
    cells_ = tab2.add_row().cells
    cells_[0].paragraphs[0].add_run(k)
    cells_[1].paragraphs[0].add_run(v)
tab2.autofit = False
tblPr2 = tab2._tbl.tblPr
layout2 = OxmlElement("w:tblLayout"); layout2.set(qn("w:type"), "fixed"); tblPr2.append(layout2)
mar2 = OxmlElement("w:tblCellMar")
for side in ("left", "right"):
    el = OxmlElement(f"w:{side}"); el.set(qn("w:w"), "40"); el.set(qn("w:type"), "dxa"); mar2.append(el)
tblPr2.append(mar2)
tblW2 = OxmlElement("w:tblW"); tblW2.set(qn("w:w"), str(int(sum(COL_W2) * 1440))); tblW2.set(qn("w:type"), "dxa")
tblPr2.append(tblW2)
for rw in tab2.rows:
    for c, w in zip(rw.cells, COL_W2):
        c.width = Inches(w)
    for c in rw.cells:
        for p in c.paragraphs:
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs: r.font.size = Pt(7.5)
para("", space_after=8)

figure(FIG("fig_4_3_study_plan.png"), 3.4, "Fig. 3. Parametric study plan: nine load cases × three concrete strengths × span grid.")

# ---------- 5. Results ----------
heading("5", "RESULTS AND DISCUSSION")
subheading("5.1", "Design aid curves")
para(
    "The results are condensed into families of design aid curves that plot the steel rate against one span, "
    "with the other span fixed in each family. Figures 4–6 show the families for X = 6.0, 8.0 and 10.0 m at "
    "fcu = 30 MPa, with Y varied from 6.0 to 10.0 m under all nine load cases. For a candidate bay and loading a "
    "designer reads off the expected rate without building a finite-element model. The curves supply only the "
    "PT-steel input to cost studies; concrete, passive reinforcement and other cost items are outside their "
    "scope. Table 3 summarises their applicability domain.")
para(
    "Intermediate cases are read by linear interpolation between adjacent curves. Two holdout checks quantify "
    "the interpolation error; both interpolate across twice the actual grid step and so are coarser than real "
    "use. In a one-axis leave-one-out check, each interior grid value was removed and re-predicted from its two "
    "neighbours along one axis. Pooled over all axes the median error is 1.5%. Along the load axes the median is "
    "0.9% (maximum 8.8%, at X = 8.0 m, Y = 9.0 m, SDL/LL = 2/3 and 3/2 kN/m², whose 2/4 and 4/2 neighbours are "
    "among the corrected as-run values of the Data Availability Statement); along the concrete-strength axis, "
    "0.7% (maximum 3.5%); along the span axes, 3.0%, with "
    "95% of cases within 14.8% (maximum 21.0%). The span-axis errors are direction-balanced, not conservative: "
    "47% of the re-predictions fall below the held-out value (worst under-prediction 15%), so interpolation "
    "should not be assumed to err on the safe side. The largest span-axis errors concentrate at one grid cell: "
    "38 of the 41 largest (the top 5%) involve the X = 10.0 m, Y = 6.0 m cell discussed in Section 5.3, and "
    "without it the span-axis maximum is 15.1%; queries near that cell should be treated as feasibility-grade. "
    "In a blocked two-axis check, each interior node was re-predicted bilinearly from its four diagonal span "
    "neighbours, a simultaneous double step on both span axes: the median error is 5.8%, 95% of cases fall "
    "within 11.6% and the maximum is 12.8%, with 77% under-predicted because the double-step midpoints sit below "
    "the curve humps. Actual single-step interpolation spans half the distance and is expected, though not "
    "guaranteed, to be finer than both tests.")
figure(FIG("fig_curves_X6_fcu30.png"), 3.1, "Fig. 4. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 6.0 m; panels by superimposed dead load (SDL), curves by live load (LL). Panels share one value axis, so the shift with SDL is read directly.")

# Table 3 — applicability domain of the design aids
caption("TABLE 3. Applicability domain of the design aids (outside it, a project-specific analysis is required).")
t3 = [
    ("Spans X and Y", "6.0–10.0 m each; regular 3 \u00d7 3-panel column grid"),
    ("Superimposed dead load", "2.0–4.0 kN/m²"),
    ("Live load", "2.0–4.0 kN/m²"),
    ("Concrete strength fcu", "30–40 MPa (cube)"),
    ("Loading", "gravity only (no seismic or wind effects)"),
    ("Slab system", "flat slab with drop panels (Lmax/3 × Lmax/3, projecting t/3) at every column, 500 mm columns (Table 2); not flat plates"),
    ("Slab thickness", "Lmax/45 rounded up to 10 mm (Table 2); other thicknesses outside"),
    ("Tendon arrangement", "12.7 mm unbonded strand; uniform in X, banded in Y"),
    ("Design basis", "ECP 203-2020 serviceability limits; ACI 318 flexural check (Section 2; margins and shear not documented)"),
    ("Provisional", "bays whose spans differ by 2 m or more (Section 4: per-direction precompression unresolved); X near 10 m with Y near 6 m (Section 5.3)"),
]
COL_W3 = [1.35, 2.05]
rec_table(["Parameter", "Applicability domain"], t3, COL_W3)
tab3 = doc.add_table(rows=1, cols=2)
tab3.style = "Light Grid Accent 1"
for c, txt in zip(tab3.rows[0].cells, ["Parameter", "Applicability domain"]):
    c.paragraphs[0].add_run(txt).bold = True
for k, v in t3:
    cells_ = tab3.add_row().cells
    cells_[0].paragraphs[0].add_run(k)
    cells_[1].paragraphs[0].add_run(v)
tab3.autofit = False
tblPr3 = tab3._tbl.tblPr
layout3 = OxmlElement("w:tblLayout"); layout3.set(qn("w:type"), "fixed"); tblPr3.append(layout3)
mar3 = OxmlElement("w:tblCellMar")
for side in ("left", "right"):
    el = OxmlElement(f"w:{side}"); el.set(qn("w:w"), "40"); el.set(qn("w:type"), "dxa"); mar3.append(el)
tblPr3.append(mar3)
tblW3 = OxmlElement("w:tblW"); tblW3.set(qn("w:w"), str(int(sum(COL_W3) * 1440))); tblW3.set(qn("w:type"), "dxa")
tblPr3.append(tblW3)
for rw in tab3.rows:
    for c, w in zip(rw.cells, COL_W3):
        c.width = Inches(w)
    for c in rw.cells:
        for p in c.paragraphs:
            for r in p.runs:
                r.font.size = Pt(8)

figure(FIG("fig_curves_X8_fcu30.png"), 3.1, "Fig. 5. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 8.0 m; panels by SDL, curves by LL, sharing one value axis (also shared with Fig. A1).")
subheading("5.2", "Parameter effects")
para(
    "The total superimposed load is the strongest single influence on the steel rate. In per-family regressions "
    "(Section 5.3) each additional 1 kN/m² raises the rate by 0.52–0.73 kg/m² (13–16% of the family-mean rate), "
    "the sensitivity rising from X = 6.0 to 8.0 m and then levelling off at about 0.72 kg/m² per kN/m². Dead and "
    "live load act nearly symmetrically: interchanging them (e.g. SDL/LL = 2/3 versus 3/2 kN/m²) leaves the rate "
    "unchanged in 196 of the 225 swapped-load comparisons (median difference 0%, maximum 3.2%). The 29 nonzero "
    "differences are small (0.002–0.13 kg/m², comparable to a few 12.7 mm strands across the nine-panel model) "
    "but one-directional: 27 of them favour dead-heavy loading, and the two exceptions are among five "
    "X = 10.0 m differences below the printed two-decimal precision (at printed precision 24 differences of "
    "0.01–0.13 kg/m² remain, all favouring dead-heavy loading). The grid establishes this observation only; the "
    "governing mechanism, for the near-symmetry as much as for the small residual, is unknown pending per-model "
    "check exports. Figure 7 shows the same near-symmetry in absolute quantities: for X = 9.0 m the banded (Y) "
    "strand mass grows with the banded span, and the nine load cases resolve into six distinct curves because "
    "the interchanged pairs coincide.")
figure(FIG("fig_curves_X10_fcu30.png"), 3.1, "Fig. 6. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 10.0 m; panels by SDL, curves by LL, one shared value axis. The drop from Y = 6.0 to 7.0 m occurs at the flagged X = 10.0 m, Y = 6.0 m cell (Section 5.3).")
para(
    "Figure 8 ranks the parameters by their whole-grid main-effect range: the change in the mean rate as each "
    "parameter sweeps its studied range, averaged over all other cases (a deterministic measure, robust to the "
    "non-monotonic span curves). The total superimposed load leads (2.66 kg/m² over 4.0–8.0 kN/m²), followed by "
    "the X- and Y-direction spans (1.88 and 1.55 kg/m² over 6.0–10.0 m), so neither span direction is singly "
    "dominant; the dead and live components are nearly interchangeable (1.33 and 1.34 kg/m²), and concrete strength "
    "trails far behind (0.39 kg/m² over 30–40 MPa).")
figure(FIG("fig_banded_absolute_X9.png"), 3.1, "Fig. 7. Banded (Y-direction) prestressing strand as absolute "
    "mass (kg) in the three-by-three-panel model, X = 9.0 m, fcu = 40 MPa, Y varied. Unlike the kg/m² rates of "
    "Figs 4–6, this isolates the banded tendons. Interchanged dead/live pairs coincide (each pair is named in the "
    "legend), so nine load cases give six curves. Values are the recorded banded strand masses released with "
    "the dataset (the same data as Kotb, 2025, Fig. 5.22; see the Data Availability Statement).")
para(
    "Concrete strength lowers the rate only modestly: by 7.8% from 30 to 40 MPa as a ratio of mean rates (median "
    "7.8% by case, range 3.7–15.6%). "
    "The effect does not diminish per step: the 35→40 MPa step is larger than the 30→35 MPa step in 158 of the "
    "225 cells (13 equal), by about 25% on average (0.21 versus 0.17 kg/m²); its mechanism is not identified from "
    "the grid. At X = 8.0 m the 40 MPa family (Fig. A1, Appendix A) sits about 8% below its 30 MPa counterpart "
    "(Fig. 5).")
para(
    "Both spans matter, and the rate rises broadly with span, but it is not a monotonic function of the longer "
    "span: in 91 of the 324 comparisons in which one direction stays strictly the longer, lengthening it lowers "
    "the rate (e.g. X = 7.0 m, SDL/LL = 2/3 kN/m², 30 MPa, Y = 9 → 10 m: 4.10 → 3.97 kg/m²). The grid holds "
    "the total rate only, but the first author's working spreadsheet records the uniform (X) and banded (Y) "
    "strand masses separately at fcu = 40 MPa for X = 7.0–10.0 m (charted in Kotb, 2025, Figs 5.17–5.24); he "
    "confirms them as as-run output, and they are released with the dataset. In "
    "those records the uniform direction carries most of the steel in short-Y bays (63–88% of the mass at "
    "Y = 6.0 m, over the individual cells), and its share falls to 21–55% at Y = 10.0 m, so the banded direction "
    "carries most of the steel "
    "in long-Y bays except at X = 10.0 m. In 9 of the 180 recorded cells the masses and the rate of the same "
    "model disagree by more than 5% (Data Availability Statement), so the split is uncertain there; the "
    "records underlie the precompression caveat of Section 4.")
para(
    "Because tendons were banded in Y throughout, transposing X and Y compares a rectangular bay banded along its "
    "longer versus its shorter span. All orientation percentages are (higher − lower)/higher, so they do not "
    "depend on which orientation is entered. For aspect ratios up to 1.5 the two orientations differ by 2.4% on "
    "average (median 1.5%) and, across bay shapes, neither is consistently lower, so no single rule applies there. The tail is wide, "
    "however: at 6.0 m × 9.0 m banding the shorter span is lower in 25 of the 27 cases, by 7.4% on average in "
    "those cases and up to 21.1% (2.98 kg/m² banding the longer span versus 2.35 banding the shorter at "
    "SDL/LL = 2/2 kN/m² and 40 MPa), so a small average difference does not mean the difference is always "
    "negligible, and its sign varies between bay shapes. At 6.0 m × 10.0 m the effect is large and one-directional: banding the longer "
    "span gave the lower rate in all 27 cases, by 19% on average and up to 25% (4.58 versus 6.08 kg/m² at "
    "SDL/LL = 3/4 or 4/3 kN/m² and 30 MPa; 23% at 4/4 kN/m², 5.16 versus 6.74); banding the shorter span places this bay in the X = 10.0 m, Y = 6.0 m cell of "
    "Section 5.3. Both comparisons involve strongly rectangular bays whose rates are provisional (Section 4), so "
    "rectangular bays should be checked in both orientations (the accompanying software reports both "
    "automatically) and confirmed by project-specific analysis rather than decided on constructability grounds "
    "alone.")
figure(FIG("fig_tornado.png"), 3.1, "Fig. 8. Whole-grid main effects: change in mean prestressing steel rate as each "
    "parameter sweeps its studied range, averaged over all other cases (675 design cases).")
subheading("5.3", "Statistical and mechanics-consistency analysis")
para(
    "The trends were quantified directly from the 675-case grid. Because the grid is a deterministic full "
    "factorial rather than a random sample, no inferential statistics are quoted; coefficients, effect sizes, "
    "residuals and signed error tails are reported instead, all reproduced by the released analysis script. A "
    "multiple linear regression of the rate on the Y-direction span, SDL, LL and fcu, fitted separately for each "
    "X-direction family (135 cases each), explains 85–94% of the variance in every family (R² = 0.848–0.944). "
    "The span coefficient rises from 0.16 kg/m² per metre at X = 6.0 m to 0.69 at X = 9.0 m (0.59 at "
    "X = 10.0 m); the SDL and LL coefficients are almost identical in every family (e.g. 0.51 versus 0.53 kg/m² "
    "per kN/m² at X = 6.0 m), the regression counterpart of the near-symmetric interchange of Section 5.2; and "
    "fcu lowers the rate by 0.15–0.22 kg/m² per 5 MPa in family-averaged terms (individual grid steps "
    "0.04–0.37 kg/m²). On span alone the correlation is only moderate (r = 0.33–0.73), partly because the load "
    "level is omitted and partly because the curves are non-linear: 130 of the 135 rate–Y-span curves (five "
    "X-direction families × nine load cases × three strengths) are non-monotonic, and 116 remain so when "
    "reversals smaller than two full-length strands are ignored.")
para(
    "Two shape regimes appear. In the X = 6.0 m and X = 10.0 m families the curves reach their minimum at "
    "Y = 7.0 m; in the intermediate families (X = 7.0–9.0 m) the rate rises from the shortest span and rolls over "
    "near Y = 8.0–9.0 m. A load-balancing consistency check shows which of these features are expected. Load "
    "balancing gives a tendon force per unit width of about wL²/(8a) in each direction of a column-supported "
    "slab (Lin, 1963), so for a given thickness the rate should scale with w(X² + Y²)/a, where w is the service "
    "load (self-weight including the drop panels, SDL and LL) and a the tendon drape. Fitting "
    "q = k·w(X² + Y²)/[8(t − 0.065)] + c_f·√fcu + c_0 (spans and t in m, w in kN/m²; the 65 mm drape offset is "
    "assumed; the drop panels, with the geometry reported by the first author (Section 4), add about one full "
    "drop per panel, a smeared t·Lmax²/(27XY) of slab thickness (counted, like q, within the 3X × 3Y plan between "
    "outer column centrelines; the edge drops' further 250 mm strips out to the column faces add 10–17% of drop "
    "and leave the fit statistics below practically unchanged); the full service load is used "
    "because the grid responds almost equally to SDL and LL, Section 5.2, and k absorbs the balanced fraction) "
    "to the grid gives R² = 0.961 (median error 2.4%, 95% within 9.4%, "
    "worst 21.5%), and R² = 0.989 (median 2.0%, 95% within 6.1%) when the 27 values of the X = 10.0 m, "
    "Y = 6.0 m cell are excluded. The only feature that can make the fit non-monotonic in span is the stepped "
    "thickness rule, yet it reproduces the direction of 88% (451 of 511) of the adjacent Y-span steps with a "
    "nonzero change outside that cell, including the "
    "X = 6.0 m minimum at Y = 7.0 m, where the slab thickens from 140 to 160 mm and the Y = 6.0 m bay is square. "
    "Much of the curve shape is therefore consistent with the thickness rule; most remaining disagreements are "
    "near-flat steps of about 0.1 kg/m², comparable to two or three strands across the nine-panel model.")
para(
    "The X = 10.0 m, Y = 6.0 m cell is the one large departure from load-balancing expectation. Lengthening Y "
    "from 6.0 to 7.0 m at a constant 230 mm lowers the rate in all 27 cases (by 10.6–15.4%), whereas the fit "
    "predicts a rise of 14–19% (the load-balancing term alone rises by about 9%); the cell's rates lie a median 21% above the fit, and no comparable elevation "
    "appears at X = 9.0 m, Y = 6.0 m. In the per-direction records (Section 5.2) the drop from Y = 6.0 to "
    "7.0 m sits entirely in the uniform X-direction tendons (4.00 → 3.22 kg/m² averaged over the load cases, "
    "with the banded steel unchanged at 0.96 kg/m²), although the X span, thickness and loads are unchanged. "
    "The origin of this behaviour, mechanical or procedural, is unknown, and the cell is flagged for "
    "re-analysis. The X = 10.0 m dip, the 6.0 m × 10.0 m orientation difference, the second-largest "
    "fcu step (0.36 kg/m², SDL/LL = 4/4 kN/m², 35 → 40 MPa; the largest, 0.37 kg/m², is at X = 9.0 m, "
    "Y = 6.0 m) and 38 of the 41 largest span-axis interpolation errors all occur at it.")
para(
    "Re-expressing the spans as the longer (Lmax) and shorter (Lmin) span reduces the aggregate non-monotonicity "
    "enough for a smooth screening fit, without making the rate monotonic in the longer span (Section 5.2) or "
    "identifying a controlling tendon direction. In these variables a single screening equation captures the "
    "whole grid:")
para(
    "q = −6.9631 + 0.5576·Lmax + 0.0878·Lmax² + 1.0915·Lmin + 0.1668·Lmin² − 0.3050·Lmax·Lmin "
    "+ (0.4921 + 0.0200·Lmax)·w − 0.0385·fcu  (1)",
    italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
para(
    "where q is in kg/m², Lmax and Lmin in metres, w = SDL + LL in kN/m² and fcu in MPa; each coefficient carries "
    "the units that make its term a rate (e.g. 0.5576 kg/m² per m, 0.4921 kg/m² per kN/m², 0.0385 kg/m² per "
    "MPa). Fitted to all 675 cases, Eq. (1) gives R² = 0.968, a median absolute error of 2.5% and 95% of cases "
    "within 12%, worst 19.5%. Its errors are direction-balanced (51% of cases are under-predicted, and the worst "
    "error is itself an under-prediction), so it must not be assumed conservative. Because Eq. (1) collapses "
    "orientation and the dead/live split, the 675 cases contain only 225 distinct predictor combinations; a "
    "grouped five-fold cross-validation therefore held out whole predictor groups, since a random row split "
    "would leak shared predictor vectors into training and underestimate predictive error (Roberts et al., "
    "2017). The out-of-group errors (median 2.6%, 95% within 12.9%, worst 20.2%) are close to the in-sample "
    "ones; accuracy beyond the grid can only be established by new analyses. Being orientation-symmetric, "
    "Eq. (1) errs most at the most rectangular bays, where the two orientations genuinely differ (Section 5.2) "
    "and a symmetric equation can only split the difference: 22 of its 27 largest errors are at the "
    "6.0 m × 10.0 m pair (up to 16.8%), and the single worst at 6.0 m × 9.0 m (SDL/LL = 2/2 kN/m², 40 MPa: "
    "2.40 kg/m² predicted for both orientations, against 2.98 and 2.35).")
para(
    "Figure 9 provides the same screening graphically: exact rate contours over the span plane at the reference "
    "case (SDL/LL = 3/3 kN/m², fcu = 35 MPa), with the load and strength terms of Eq. (1) printed beneath as "
    "corrections. Chart plus its printed corrections reproduce the grid with a median error of 1.5% (95% within "
    "7.8%), likewise direction-balanced (43% under-predicted, worst 19%). Following the multi-metric reporting advocated by "
    "Naser and Alavi (2023), the fits are reported with complementary measures (R², median, 95th-percentile and "
    "maximum absolute error, and signed bias); because the grid is deterministic these are descriptive. "
    "Eq. (1) and Fig. 9 are screening aids: the curves, tables and software (Appendix A) remain the "
    "authoritative values. These recomputed results revise three statements of the source thesis "
    "(Kotb, 2025, §6.2): the dominant parameters (both spans and the total load, not the Y-span and live load), "
    "the concrete-strength effect (no diminishing return) and the banding preference (no universal rule).")
figure(FIG("fig_design_chart.png"), 3.1, "Fig. 9. Design chart: rate contours over the span plane at "
    "SDL/LL = 3/3 kN/m², fcu = 35 MPa (dots: computed grid), with linear load and strength corrections "
    "(Section 5.3).")
subheading("5.4", "Worked application")
para(
    "To illustrate intended use, the curves were applied to a hospital floor whose post-tensioning design had "
    "already been completed (described in the appendix of Kotb, 2025). Its column grid is irregular (intermediate grid lines and "
    "service cores), and the first author reports that its slab system, slab thickness, column sizes and "
    "tendon layout differ from the modelled system and vary across the floor; the average spans, 9.0 m (X) and "
    "7.0 m (Y), were used with fcu = 40 MPa and SDL/LL = 4/4 kN/m². The curve gives 5.7 kg/m² (5.70 for the "
    "transposed bay) against an as-designed rate of 4.9 kg/m², the floor's strand mass (excluding waste and "
    "protrusions) divided by its total plan area; the estimate is therefore about 16% higher in this single "
    "illustrative example, which is not a validation. It is one designed project, outside the regular-grid "
    "domain and the slab system of Table 3 and read at a grid node, so it tests neither interpolation nor "
    "orientation, and the nine-panel average of Section 4 may also overstate the steel of a larger floor whose "
    "bays are mostly interior. The 9.0 m × 7.0 m bay is also in the provisional class of "
    "Section 4, although at 4/4 kN/m² its recorded banded mass implies about 1.4 N/mm², above the minimum.")
subheading("5.5", "Comparison with Sadek (2022)")
para(
    "Sadek (2022) analysed the same structural system (a three-by-three-panel flat slab with drop panels and a "
    "span/45 thickness rule) in ADAPT Builder to ECP 203-2007/2017, so the two studies overlap at X and "
    "Y = 8.0–10.0 m for SDL/LL = 2/2, 2/3, 3/2 and 3/3 kN/m² and fcu = 30–40 MPa: 108 cells, with identical "
    "slab thicknesses in every cell. Over these cells the present rates are lower in every case, by 10% on "
    "average (1–26%); equivalently, Sadek's are 12% higher (1–36%). The source thesis presents six of these bays "
    "at fcu = 30 MPa (X = 9.0 and 10.0 m with Y = 8.0, 9.0 and 10.0 m; SDL/LL = 2/2, 2/3 and 3/3 kN/m²) as a "
    "cross-software check (Kotb, 2025, Table 3.5). The first author confirms that its ADAPT values are those "
    "published by Sadek (2022), not new ADAPT models, and that he multiplied the grid values by an adjustment "
    "factor to obtain its RAM Concept values, placing the two studies on a common basis. In his working "
    "spreadsheet the factor is 1.01992, applied once or twice. Against the unadjusted grid used here, the 18 cases give 92% on average "
    "(81–99%), lower in all 18.")
para(
    "The difference therefore combines analysis software, modeller assumptions (balanced-load share, tendon "
    "drape, application of the manual stress limits, passive-steel grade, and drop-panel and column dimensions) "
    "and code edition, and these contributions cannot be apportioned without matched-case calculations. The "
    "ECP 203 prestressed service-stress tables appear unchanged between the 2017 and 2020 editions, but the net "
    "edition effect on the rate was not isolated. The comparison is one-sided and indicates the size of the inter-study uncertainty of the rates "
    "rather than validating either set; the estimator reports it with every result (Appendix A).")

# ---------- 6. Conclusions ----------
heading("6", "CONCLUSIONS")
para(
    "A benchmarked parametric study of 675 design cases of two-way post-tensioned flat slabs with drop panels, "
    "sized as described in Section 2, was condensed into feasibility-stage design aid curves for the "
    "prestressing steel rate. The main conclusions are:")
bullets([
    "The spans in both directions and the total superimposed load dominate the steel rate (whole-grid main "
    "effects of 2.66 kg/m² for the load and 1.88/1.55 kg/m² for the X/Y spans). Dead and live load act nearly "
    "symmetrically: interchanging them leaves the rate unchanged in 196 of 225 comparisons and changes it by at "
    "most 3.2%, with a small systematic residual favouring dead-heavy loading (mechanism unknown), so it is "
    "essentially their sum that must be estimated accurately.",
    "Raising concrete strength from 30 to 40 MPa lowers the rate by only about 8%, with no diminishing return "
    "per 5 MPa step: a weak lever compared with span and load.",
    "The rate rises with load and broadly with span but is not a monotonic function of the longer span (91 of "
    "324 comparisons). A load-balancing consistency check that includes the stepped thickness rule reproduces "
    "the grid closely (R² = 0.96; 0.99 without one cell) and most of its curve shapes; the X = 10.0 m, "
    "Y = 6.0 m cell departs from it markedly and is flagged for re-analysis.",
    "No universal banding preference exists. For aspect ratios up to 1.5 the orientation effect averages a few "
    "percent and its sign varies between bay shapes; banding the shorter span is lower in 25 of 27 cases at "
    "6.0 m × 9.0 m (up to 21.1%) and banding the longer span in all 27 at 6.0 m × 10.0 m (mean 19%, up to "
    "25%; percentages are (higher − lower)/higher). Rectangular bays should be checked in both orientations, and "
    "their rates are provisional (Section 4).",
    "Expressed in the longer and shorter span, the grid is summarised by a screening equation (R² = 0.97, median "
    "error 2.5%, grouped cross-validation median 2.6%) and a one-page design chart (median error 1.5%), both "
    "screening aids with direction-balanced errors. Interpolation error was checked by a one-axis leave-one-out "
    "test (all-axis pooled median 1.5%, direction-balanced; span axes median 3.0%, 95% within 14.8%, worst "
    "21.0%) and a blocked two-axis holdout (median 5.8%, 95% within 11.6%, worst 12.8%, mostly "
    "under-predicting). The curves, tables and software remain the authoritative values.",
    "For the same structural system, an earlier ADAPT Builder study to ECP 203-2007/2017 (Sadek, 2022) reported "
    "rates about 12% higher in the overlapping 8–10 m spans (the present rates are lower in all 108 overlapping "
    "cells), a combined software, modeller and code-edition offset that indicates the inter-study uncertainty "
    "of the aids.",
])
para(
    "The aids cover gravity loading only; two-way flat slabs on 500 mm columns in a regular "
    "three-by-three-panel layout with the drop-panel geometry and thickness rule of Table 2; one tendon arrangement (uniform X, "
    "banded Y); spans of 6.0–10.0 m; superimposed dead and live loads of 2.0–4.0 kN/m² each; and fcu of "
    "30–40 MPa, all from a single modeller and analysis package (Table 3). Outside this domain a "
    "project-specific analysis is required, and the released estimator returns no value there unless its "
    "explicitly labelled, off-by-default research mode is selected (Appendix A). Several evidence items remain "
    "unpublished: per-model ultimate-strength and punching-shear utilizations (the first author reports that "
    "the models were designed to satisfy punching shear; no values are documented in the thesis or the released "
    "data) and one-way shear checks (Section 2); the per-direction "
    "precompression values behind the reported check that the minimum was met in each direction, which the "
    "recorded strand masses do not bear out for strongly rectangular bays and on which their rates depend "
    "(Section 4); the per-model balanced load and the other "
    "design-basis items not recorded in Table 2; and the per-model check exports needed to explain the "
    "dead/live residual. No public full-scale ECP-designed PT flat-slab test is available for a direct physical "
    "check (Section 3), and the estimator has not been checked against independent off-grid analyses or further "
    "designed projects.")
para(
    "Future work should re-analyse the flagged X = 10.0 m, Y = 6.0 m cell; resolve the per-direction "
    "precompression of the strongly rectangular bays from per-direction exports and, if the minimum is not met, "
    "re-analyse them; extend the curves to flat plates without "
    "drop panels, other drop-panel proportions and column sizes, other tendon arrangements (e.g. "
    "uniform–uniform or banded–banded; in one-third-scale flat-plate tests a banded–banded layout performed very "
    "similarly to a uniform–banded one at service and factored load, Ojo & Roberts-Wollmann, 2022), lateral (seismic and wind) loading and PT slabs with beams; and "
    "cross-verify in other analysis packages under matched settings. New finite-element runs beyond 10.0 m "
    "would let the released estimator (Appendix A) extrapolate on anchored rather than indicative values, and "
    "further designed projects would allow correction factors to be calibrated. The openly released grid also "
    "offers a training dataset for surrogate models, in line with calls for openly shared structural-design "
    "datasets (Málaga-Chuquitaype, 2022), although it is simulation-generated rather than drawn from real "
    "designs.")

# ---------- Back matter ----------
heading(None, "AUTHOR CONTRIBUTIONS")
para("Conceptualization, methodology, software, formal analysis, investigation, writing—original draft: "
     "H.M.K.; writing—review and editing, validation: R.K.; supervision, review and editing: H.A.A. All authors "
     "have read and agreed to the published version of the manuscript.")
heading(None, "DATA AVAILABILITY STATEMENT")
para("The web calculator is publicly available at https://drkamsheh.github.io/civil-paper/. The complete 675-case "
     "dataset (prestressing steel rates and slab thicknesses), the per-direction strand-mass record, the ptaid "
     "estimator (version 1.1.0) source code and test suite and the analysis scripts are openly available in the "
     "repository https://github.com/DrKamsheh/civil-paper. The grid is also tabulated in Appendix B (Tables B1–B5), and the "
     "web calculator is generated from the same dataset. Four provenance notes apply. (1) Apart from the 13 corrections in (2), the dataset reproduces "
     "the printed tables of the source thesis (Kotb, 2025) to two decimals; 20 of the 675 stored values carry "
     "more precision, all within 0.005 kg/m² of the printed figure. (2) Thirteen printed values are replaced by "
     "as-run values, each logged in the extraction script and marked † in Tables B1–B5. Table 5.5 of the thesis "
     "prints 4.58 kg/m² at X = 9.0 m, SDL/LL = 3/3 kN/m², Y = 6.0 m, fcu = 40 MPa, which exceeds its 35 MPa "
     "neighbour; the as-run value of 3.40 kg/m², confirmed by the first author against the source workbook "
     "(Sheet1) and consistent with the per-direction masses recorded there, is used. The first author identifies "
     "Sheet1 of this working spreadsheet as the master record of the study (its other sheets were pasted from "
     "it). Sheet1 differs from the printed tables in 13 further cells; he identified the Sheet1 value as the "
     "as-run result in 12 of them, which are used (X = 6.0 m, Y = 6.0 m at SDL/LL = 2/3 and 2/4 kN/m², 30 MPa; "
     "X = 7.0 m, Y = 9.0 m at 3/3, 40 MPa; X = 8.0 m, Y = 9.0 m at 2/4 and 4/2, all three strengths; X = 10.0 m, "
     "Y = 6.0 m at 3/4 and 4/3, 40 MPa; X = 10.0 m, Y = 7.0 m at 4/4, 40 MPa; changes of −0.9% to +7.5%), and "
     "the printed value in the thirteenth (X = 10.0 m, Y = 6.0 m, 2/4, 40 MPa: 4.83 kg/m², Sheet1 4.92 kg/m²), "
     "which is retained. (3) The uniform and banded strand masses recorded beside each Sheet1 model at "
     "fcu = 40 MPa for X = 7.0–10.0 m (180 cells), which the first author confirms as as-run output, are "
     "released as software/data/per_direction_masses_fcu40.json. They underlie the per-direction observations "
     "of Sections 4, 5.2 and 5.3, and Figure 7 plots them directly (the thesis chart, Kotb, 2025, Fig. 5.22, "
     "shows the same data). They sum to the tabulated totals (q × 3X × 3Y) to within 1% at the median, but "
     "differ from the rate of the same model by more than 5% in 9 cells, listed in the file, among them the "
     "corrected X = 10.0 m, Y = 7.0 m cell at 4/4 kN/m² (the masses imply 4.55 kg/m², against 5.26); the cause "
     "is not established. (4) Table 3.5 of the thesis prints RAM Concept values 2–4% above the released grid "
     "for the six bays it compares with Sadek's (2022) published ADAPT Builder rates, because of the adjustment "
     "factor described in Section 5.5, so Section 5.5 recomputes that comparison from the unadjusted grid. All "
     "cross-checks against these source records are reproduced by paper/source_checks.py, which reads the "
     "thesis PDF, the working spreadsheet and Sadek's thesis; these inputs are not public and are available "
     "from the first author on request.")
heading(None, "CONFLICTS OF INTEREST")
para("The authors declare no conflict of interest.")

# ---------- References (APA 7, alphabetical, hanging indent) — before the appendices ----------
heading(None, "REFERENCES")
with open(os.path.join(HERE, "references.json")) as f:
    refs = json.load(f)
import unicodedata
def _sort_key(e):   # accent-insensitive, so Málaga sorts with M-a, not after Miller
    return unicodedata.normalize("NFKD", e["apa7"]).encode("ascii", "ignore").decode().lower()
for i, entry in enumerate(sorted(refs, key=_sort_key)):
    p = doc.add_paragraph()
    r = p.add_run(entry["apa7"]); r.font.size = Pt(9)
    pf = p.paragraph_format
    pf.left_indent = Inches(0.25); pf.first_line_indent = Inches(-0.25); pf.space_after = Pt(4)
    register_reference(p, entry["apa7"], i)
    _rec("ref", p, idx=i)

heading(None, "APPENDIX A: SOFTWARE IMPLEMENTATION")
para(
    "The open-source estimator ptaid implements the 675-case grid. For any spans, loads and concrete strength "
    "inside the applicability domain of Table 3 it returns the prestressing steel rate (kg/m²) by "
    "five-dimensional multilinear interpolation (X, Y, SDL, LL and fcu), the slab thickness given by the Table 2 "
    "rule, and the steel for one X × Y bay at the nine-panel-average rate (rate × X × Y, not an interior-panel "
    "take-off), together with the design basis of Table 2. It matches all 675 entries of Tables B1–B5 to their "
    "two-decimal precision and returns 5.71 kg/m² for the worked example of Section 5.4. An automated test suite "
    "covers grid fidelity, the thickness rule, interpolation, range handling, the near-symmetric dead/live "
    "interchange, the command-line interface and numeric agreement between the Python and web implementations.")
para(
    "Each query also returns three derived quantities, and a fourth when extrapolating: (i) an interpolation-sensitivity band computed from the "
    "curvature of the surrounding grid values, zero at a grid node and largest where the grid curves most "
    "sharply (near the curve minima and peaks), an "
    "indicator whose magnitudes are consistent with the leave-one-out errors of Section 5.1, with no coverage "
    "guarantee fitted or claimed; (ii) local sensitivities per metre of each span, per kN/m² of load and per "
    "5 MPa of strength, a local, per-unit counterpart of Fig. 8; (iii) the rate with the bay transposed (the "
    "other banding direction), graded as an immaterial, minor or significant difference so that the lower-rate "
    "orientation is recommended only where it matters, since the favourable direction reverses between bay "
    "shapes (Section 5.2); and (iv) in research mode, a second estimate from the Lmax/Lmin screening equation of "
    "Section 5.3, structurally distinct from the load-balancing proxy though fitted to the same grid. Queries "
    "that draw on the flagged X = 10.0 m, Y = 6.0 m cell, directly or through the orientation comparison, and "
    "bays whose spans differ by 1.5 m or more or that are as rectangular as 7 m × 6 m (a margin around the "
    "provisional bays of Section 4, so interpolated bays near them are also warned) carry explicit warnings. Every result also states the inter-study "
    "context of Section 5.5 (Sadek's ADAPT Builder rates for the same system are about 12% higher, one-sided), "
    "so that even an exact grid-node value is not presented as free of modelling uncertainty.")
para(
    "Outside the domain the tool returns no value by default and calls for a project-specific analysis. An "
    "opt-in research mode (--extended in the package, an off-by-default checkbox in the web calculator) gives an "
    "unvalidated screening extrapolation up to 13 m spans and 7 kN/m² loads by scaling the nearest grid value "
    "with a load-balancing proxy (a simpler form than the Section 5.3 fit). Its output is labelled research-use-only and is never a design value; it "
    "carries a model-disagreement band (the spread between the proxy and the screening equation, 12–35%, an "
    "indicator rather than a confidence interval), and when the two estimators disagree by more than 35%, or "
    "the equation is non-positive, no indication is returned. Because both are orientation-symmetric, strongly "
    "rectangular extrapolated bays are flagged for checking both ways. Beyond the studied 10 m span the research "
    "mode also states that deflection and punching shear are not assessed and may govern, and that against "
    "Sadek's (2022) 11–12 m results for the same system, scaled by the 8–10 m overlap ratio, it under-predicts "
    "by about 9% on average (up to about 30%); beyond its hard limits it declines to estimate. These safeguards "
    "mirror the range-validity caution for simulation-trained surrogates (Ors et al., 2024) and the "
    "code-constraint guarding recommended for data-driven quantity estimators (Fei et al., 2024); anchoring "
    "finite-element runs beyond 10 m are planned.")
para(
    "The tool is available as a Python package with a command-line interface "
    "(python3 -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40, with a --json option for machine-readable output "
    "carrying the package version and a hash of the bundled grid) and as a dependency-free web calculator at "
    "https://drkamsheh.github.io/civil-paper/ (public), which plots the interpolated curve family for the selected "
    "parameters and animates the span, load and concrete-strength effects. Either span can be placed on the "
    "swept axis, so curves against the X-direction span, which are not plotted in this paper, can be read "
    "alongside the Y-direction families of Figs 4–6. Source code and grid data: "
    "https://github.com/DrKamsheh/civil-paper (software/; see the Data Availability Statement).")
_qr = doc.add_paragraph(); _qr.alignment = WD_ALIGN_PARAGRAPH.CENTER
_qr.add_run().add_picture(FIG("qr_calculator.png"), width=Inches(0.95))
_qr.paragraph_format.keep_with_next = True
# The QR code is a print affordance: the PDF shows it (the image itself links to the
# calculator), while the HTML edition swaps it for a plain link, since a reader
# already in a browser cannot scan their own screen.
_rec("qr", None, path=FIG("qr_calculator.png"), width_in=0.95, url=CALCULATOR_URL)
para("Scan to open the web calculator.", size=8, italic=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, kind="qrcap")
figure(FIG("fig_curves_X8_fcu40.png"), 3.1, "Fig. A1. Prestressing steel rate vs. Y-direction span at fcu = 40 MPa, X = 8.0 m; panels by SDL, curves by LL. Same value axis as Fig. 5 (30 MPa): the curves sit slightly lower throughout, so the higher grade lowers the steel rate only modestly.")

# ---------- Appendix B: complete parametric dataset (full page width) ----------
# Generated directly from ptaid/data.json so the tabulated grid stays byte-identical
# to the software's single source of truth. One table per X-span; each cell lists the
# steel rate at fcu = 30 / 35 / 40 MPa, so all 675 values appear across the five tables.
grid = json.load(open(os.path.join(HERE, "..", "software", "ptaid", "data.json")))

appx = doc.add_section(WD_SECTION.CONTINUOUS)
set_columns(appx, 1)
heading(None, "APPENDIX B: COMPLETE PARAMETRIC DATASET")
para(
    "Tables B1–B5 tabulate the complete 675-case grid, one table per X-direction span, for the three-by-three-panel "
    "flat slab with drop panels of Section 4 and Table 2. Rows are the nine load cases (SDL/LL, kN/m²), columns are "
    "the five Y-direction spans, and each cell gives the rate at fcu = 30/35/40 MPa, so the effect of concrete grade "
    "is visible directly. Where interchanged load cases (e.g. 2/3 and 3/2) show identical entries — throughout the "
    "X = 8.0 and 9.0 m tables and, to the printed precision, the X = 10.0 m table (five underlying values there "
    "differ by at most 0.1%) — this reflects the near-symmetric load response of Section 5.2, not a repeated row. "
    "The software and web calculator reproduce every printed entry to two decimals. Values marked † are the 13 "
    "as-run values, confirmed by the first author, that replace the printed thesis values (Data Availability "
    "Statement). Rates in the X = 10.0 m, Y = 6.0 m cells (Section 5.3) and in bays whose spans differ by 2 m or "
    "more (Section 4) are provisional.")

YS = ["6", "7", "8", "9", "10"]
CASES = ["D2L2", "D2L3", "D2L4", "D3L2", "D3L3", "D3L4", "D4L2", "D4L3", "D4L4"]
BCOL_W = [1.05] + [1.24] * 5  # ~7.25 in usable width
# The documented source corrections (printed thesis value -> confirmed as-run value) are
# marked with a dagger, read from the extraction script so the marks cannot drift from it.
sys.path.insert(0, os.path.join(HERE, "..", "software"))
from extract_data import KNOWN_CORRECTIONS
for (_x, _c, _y, _f), (_printed, _as_run) in KNOWN_CORRECTIONS.items():
    assert grid[_x][_c][_y][_f] == _as_run, f"data.json lacks the correction {(_x, _c, _y, _f)}"

def _bcell(xs, case, ys):
    """One Appendix B cell: the fcu = 30/35/40 MPa triplet, corrected values marked †."""
    leaf = grid[xs][case][ys]
    return " / ".join(f"{leaf[f]:.2f}" + ("†" if (xs, case, ys, f) in KNOWN_CORRECTIONS else "")
                      for f in ("30", "35", "40"))

for i, xs in enumerate(["6", "7", "8", "9", "10"], start=1):
    _nb = sum(1 for k in KNOWN_CORRECTIONS if k[0] == xs)
    caption(f"TABLE B{i}. Prestressing steel rate (kg/m²), X = {xs}.0 m. Cell values are fcu = 30 / 35 / 40 MPa"
            + (f"; † as-run value replacing the printed thesis value ({_nb} in this table)." if _nb else "."))
    _brows = []
    for case in CASES:
        _brows.append([f"{case[1]} / {case[3]}"] + [_bcell(xs, case, ys) for ys in YS])
    rec_table(["SDL / LL", "Y = 6.0", "Y = 7.0", "Y = 8.0", "Y = 9.0", "Y = 10.0"], _brows, BCOL_W)
    tb = doc.add_table(rows=1, cols=6)
    tb.style = "Light Grid Accent 1"
    for c, txt in zip(tb.rows[0].cells, ["SDL / LL", "Y = 6.0", "Y = 7.0", "Y = 8.0", "Y = 9.0", "Y = 10.0"]):
        c.paragraphs[0].add_run(txt).bold = True
    # repeat the header row when a B-table breaks across a page (reviewer-caught on B1)
    _thb = OxmlElement("w:tblHeader"); _thb.set(qn("w:val"), "true")
    tb.rows[0]._tr.get_or_add_trPr().append(_thb)
    for case in CASES:
        cells_ = tb.add_row().cells
        label = f"{case[1]} / {case[3]}"
        cells_[0].paragraphs[0].add_run(label)
        for j, ys in enumerate(YS, start=1):
            cells_[j].paragraphs[0].add_run(_bcell(xs, case, ys))
    tb.autofit = False
    tblPrB = tb._tbl.tblPr
    layoutB = OxmlElement("w:tblLayout"); layoutB.set(qn("w:type"), "fixed"); tblPrB.append(layoutB)
    marB = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        el = OxmlElement(f"w:{side}"); el.set(qn("w:w"), "30"); el.set(qn("w:type"), "dxa"); marB.append(el)
    tblPrB.append(marB)
    tblWB = OxmlElement("w:tblW"); tblWB.set(qn("w:w"), str(int(sum(BCOL_W) * 1440))); tblWB.set(qn("w:type"), "dxa")
    tblPrB.append(tblWB)
    for rw in tb.rows:
        for c, w in zip(rw.cells, BCOL_W):
            c.width = Inches(w)
        for c in rw.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs: r.font.size = Pt(8)
    # (no trailing empty paragraph — it pushed a near-empty final page)

_selftest_urls()

# Freeze the record: every recorded paragraph's text is read now, while the manuscript
# is complete (the abstract and keywords add their runs after para() returns) and
# BEFORE add_bookmarks_and_links() moves runs into w:hyperlink elements, where
# python-docx's paragraph.text no longer sees them. From here on the editions read
# block["text"], so the Word export can be finished (and saved) first.
for _b in BLOCKS:
    if _b.get("obj") is not None:
        _b["text"] = _b["obj"].text
        _b["obj"] = None


def _check_blocks_cover_doc():
    """Fail the build if any manuscript text bypassed the BLOCKS recorder.

    Only text routed through para()/heading()/caption()/bullets()/figure()/
    rec_table() reaches the PDF and the reading edition; anything written straight
    to the python-docx document would vanish from both without error (that is how
    the contributions and the conclusions were once lost). Every non-empty document
    paragraph must appear in the recorded text, and every cell of every table but
    the author block must be a recorded table cell.
    """
    squash = lambda t: re.sub(r"\s+", "", t)
    recorded, cells = [], set()
    for b in BLOCKS:
        recorded.append(b.get("text") or b.get("cap") or "")
        recorded.extend(b.get("items") or [])
        if b["kind"] == "table":
            for row in [b["headers"]] + b["rows"]:
                cells.update(squash(str(c)) for c in row)
        if b["kind"] == "authors":
            recorded.extend(x for a in b["authors"] for x in (a[0], *a[1].split("\n"), a[2]))
    text = squash("\n".join(recorded))
    lost = [p.text.strip()[:60] for p in doc.paragraphs
            if p.text.strip() and squash(p.text) not in text]
    for ti, tbl in enumerate(doc.tables):
        if ti == 0:
            continue                  # the author block, recorded as an "authors" block
        lost += [f"table {ti}: {c.text[:40]}" for row in tbl.rows for c in row.cells
                 if c.text.strip() and squash(c.text) not in cells]
    if lost:
        raise SystemExit(f"{len(lost)} manuscript item(s) bypass the BLOCKS recorder and would "
                         f"be missing from the PDF/HTML, first: {lost[:3]}")


_check_blocks_cover_doc()

bookmarks = add_bookmarks_and_links(doc)


def _docx_subscripts(document):
    """Set c_f-style symbols (render_html.SUBSCRIPT_RE) as a letter plus a subscript
    run, as the PDF and the reading edition set them with <sub>."""
    from render_html import SUBSCRIPT_RE
    for r_el in list(document.element.body.iter(qn("w:r"))):
        t_el = r_el.find(qn("w:t"))
        if t_el is None or not t_el.text or not SUBSCRIPT_RE.search(t_el.text):
            continue
        rPr = r_el.find(qn("w:rPr"))
        parts, pos = [], 0
        for m in SUBSCRIPT_RE.finditer(t_el.text):
            parts.append((t_el.text[pos:m.start(2) - 1], False))
            parts.append((m.group(2), True))
            pos = m.end()
        parts.append((t_el.text[pos:], False))
        parent, idx = r_el.getparent(), list(r_el.getparent()).index(r_el)
        parent.remove(r_el)
        for k, (txt, sub) in enumerate(p for p in parts if p[0]):
            new = _run_el(rPr, txt)
            if sub:
                rp = new.find(qn("w:rPr"))
                if rp is None:
                    rp = OxmlElement("w:rPr"); new.insert(0, rp)
                va = OxmlElement("w:vertAlign"); va.set(qn("w:val"), "subscript"); rp.append(va)
            parent.insert(idx + k, new)


if WRITE_DOCX:
    # Word export (e.g. as the starting point for the MDPI template); not committed.
    # Saved before the PDF is typeset, so it does not depend on Chromium.
    _docx_subscripts(doc)
    out = os.path.join(HERE, "CivilEng-PT-slab-design-aids-draft-v2-IEEE.docx")
    doc.save(out)
    words = sum(len(p.text.split()) for p in doc.paragraphs)
    print("saved:", out, "| total words:", words, "| bookmarks:", len(bookmarks))
else:
    print("docx: not written (pass --docx to export the Word draft)")

if DOCX_ONLY:
    print("pdf/html: not built (--docx-only)")
    sys.exit(0)

# The typeset PDF first, then the reading edition beside it — both from the same
# frozen BLOCKS record. The PDF goes first because it is the step that can fail
# (no Chromium/Playwright): it is written atomically, and index.html is rewritten
# only after it succeeds, so the two never come from different builds.
import render_html, render_pdf
_paper_dir = os.path.join(HERE, "..", "docs", "paper")
_pdf_out, _npages, _fp = render_pdf.render(
    BLOCKS, _link_spans,
    out_pdf=os.path.join(_paper_dir, render_pdf.PDF_NAME),
    title=TITLE, force=FORCE_PDF)
_layout = render_pdf.render.last_layout
print("kept (up to date):" if _layout.get("up_to_date") else "saved:",
      os.path.normpath(_pdf_out), f"| pages: {_npages} | source fingerprint: {_fp}")
if not _layout.get("up_to_date"):
    print("  layout pass:", _layout)
if _layout.get("residual"):
    print("  " + "!" * 72)
    print(f"  WARNING: blank column feet of {render_pdf.GAP_MIN_IN} in or more remain before "
          f"figures {_layout['residual']} (figure, inches). test_paper_pdf fails at "
          f"{render_pdf.GAP_FAIL_IN} in; adjust the text or the figure placement.")
    print("  " + "!" * 72)
_lk = _layout.get("links") or {}
if _lk.get("unmatched") or _lk.get("mismatched"):
    print("  WARNING: PDF links not reconciled with the source:", _lk.get("unmatched"),
          _lk.get("mismatched"))
_html_out, _nrefs = render_html.render(
    BLOCKS, _link_spans,
    out_dir=_paper_dir,
    title=TITLE,
    calculator_url="../",
    pdf_href=render_pdf.PDF_NAME)
print("saved:", os.path.normpath(_html_out), f"| references: {_nrefs}")

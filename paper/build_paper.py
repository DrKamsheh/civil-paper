#!/usr/bin/env python3
"""Build the full-paper draft as .docx — IEEE-style double column, APA 7 citations.

Regenerate:  python3 paper/build_paper.py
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

# Document-order record of the manuscript, so the HTML reading edition is built from
# THIS script rather than converted from the .docx — one source, no drift. Paragraph
# objects are stored, not their text: the abstract and keywords add their runs after
# para() returns, so the text is read at render time (before hyperlinking rewrites
# the runs into w:hyperlink elements, which paragraph.text would then miss).
BLOCKS = []
def _rec(kind, obj=None, **meta): BLOCKS.append(dict(kind=kind, obj=obj, **meta))

def para(text="", size=10, bold=False, italic=False, align=None, style=None,
         space_after=4, kind="p"):
    p = doc.add_paragraph(style=style)
    r = p.add_run(text)
    r.font.size = Pt(size); r.bold = bold; r.italic = italic
    if align is not None: p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    _rec(kind, p, size=size, italic=italic)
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
    """A bulleted list, recorded for the HTML edition as well as written to the .docx.

    These were previously built with a bare doc.add_paragraph(style="List Bullet")
    loop, which the recorder never saw — the reading edition silently lost both the
    study's contributions and the conclusions.
    """
    _rec("ul", None, items=list(items))
    for c in items:
        p = doc.add_paragraph(c, style="List Bullet")
        for r in p.runs: r.font.size = Pt(10)


def rec_table(headers, rows):
    """Record a table's data for the HTML edition (the .docx table is built separately)."""
    _rec("table", None, headers=list(headers), rows=[list(r) for r in rows])

def figure(path, width_in, cap):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Inches(width_in))
    # keep the image on the same page/column as its caption (reviewer-caught:
    # detached captions on Figs 8 and 10)
    p.paragraph_format.keep_with_next = True
    _rec("fig", None, path=path, cap=cap)
    caption(cap)
    BLOCKS.pop()      # the caption belongs to the figure record above, not a block of its own

def set_columns(section, n, space_twips=360):
    cols = section._sectPr.xpath("./w:cols")[0]
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), str(space_twips))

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
_XREF_RE = re.compile(
    r"(Sections?|Figures?|Figs?\.?|Tables?|Appendix)\s+"
    r"((?:B?\d+(?:\.\d+)?|[AB](?![A-Za-z]))"
    r"(?:\s*(?:,|&|and|–|-|to)\s*(?:B?\d+(?:\.\d+)?|[AB](?![A-Za-z])))*)")
_NUM_RE = re.compile(r"B?\d+(?:\.\d+)?|[AB]")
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
        mf = re.match(r"^Fig\.\s(\d+)\.", t); mt = re.match(r"^TABLE\s(B?\d+)\.", t, re.I)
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
    ("Hatem Mohamed Kotb Abdu Elsayed", "Dept. of Structural Engineering\nFaculty of Engineering, Cairo University\nGiza, Egypt", "Hat3m96@gmail.com"),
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
    "Two-way post-tensioned (PT) flat slabs are among the most widely used floor systems in modern construction, "
    "yet preliminary sizing and estimation of prestressing steel typically require iterative finite-element modelling, "
    "and design aids calibrated to the Egyptian Code of Practice (ECP 203) remain scarce — to the authors' knowledge none covers the common "
    "6.0–10.0 m span range with full load-grid resolution or is paired with an open estimation tool. "
    "This paper develops design aid curves that let designers compare candidate span lengths by their estimated "
    "prestressing-steel rate and read off the required rate directly. A parametric study covering a full factorial grid of 675 design cases "
    "was performed using "
    "RAM Concept, first benchmarked against published measurements from a one-third-scale test of a post-tensioned flat "
    "plate with unbonded tendons. Spans in both directions were varied from 6.0 m to 10.0 m in 1.0 m increments; nine dead/live load "
    "combinations (2.0–4.0 kN/m² each) and three concrete compressive strengths (30, 35 and 40 MPa) were analysed, with "
    "tendons distributed uniformly in one direction and banded in the other; all models were sized to the "
    "ECP 203-2020 serviceability limits with the ACI 318-based flexural strength check (per-model margins pending "
    "publication). The resulting curves relate span, loading "
    "and concrete strength to the required prestressing steel rate (kg/m²). The span lengths in the two directions and the "
    "total superimposed load (dead plus live, which enter nearly symmetrically) were the dominant parameters, whereas "
    "increasing concrete strength reduced steel demand only marginally. "
    "Deterministic effect-size (main-effect range), multiple-regression and correlation analyses supported the "
    "parametric results. The proposed "
    "curves enable rapid comparison of candidate spans and estimation of the prestressing steel quantity — an input "
    "to cost studies — without full finite-element "
    "modelling."); r.italic = True; r.font.size = Pt(9)
pk = para("", space_after=10)
r = pk.add_run("Keywords— "); r.bold = True; r.italic = True; r.font.size = Pt(9)
r = pk.add_run("post-tensioned flat slabs; design aid curves; Egyptian Code ECP 203; prestressing steel rate; RAM Concept")
r.italic = True; r.font.size = Pt(9)

# ---------- 1. Introduction ----------
heading("1", "INTRODUCTION")
para(
    "Post-tensioning is a prestressed concrete technology widely used in construction, maintenance and restoration "
    "applications. It employs prestressing steel with roughly four times the tensile strength of conventional "
    "reinforcing steel and balances the compressive and tensile stresses induced by external loads by mobilising the "
    "full concrete cross-section (Post-Tensioning Institute, 2006; International Federation for Structural Concrete, "
    "2005). Post-tensioning is applied in multipurpose facilities, parking garages, commercial and residential "
    "buildings, and especially bridges and storage tanks (Ritz et al., 1985; Post-Tensioning Institute, 2006; "
    "Taranath, 2009); the two-way post-tensioned flat slab is among the most "
    "common configurations owing to its economy, reduced structural depth and construction speed (Ritz et al., 1985; "
    "The Concrete Centre, 2020). Throughout this paper the system studied is the flat plate — a slab of uniform "
    "thickness without drop panels or column capitals — for which the terms 'flat slab' and 'flat plate' are used "
    "interchangeably, following common practice.")
para(
    "At the feasibility stage, however, engineers must estimate slab thickness, candidate span lengths and the quantity "
    "of prestressing steel before any detailed model exists. International guidance offers span-to-depth "
    "recommendations for PT floors (The Concrete Society, 2005; Goodchild et al., 2009; Fédération Internationale de la "
    "Précontrainte, 1980; Post-Tensioning Institute, 2006), but design aids calibrated to the Egyptian Code of "
    "Practice ECP 203 (Egyptian Code of Practice Committee 203, 2020) remain scarce: to the authors' knowledge none covers the 6.0–10.0 m "
    "span range common in Egyptian buildings with a full dead/live load grid, and none is paired with an accessible "
    "estimation tool. In Egyptian practice this gap "
    "forces designers into iterative finite-element cycles for every candidate geometry, which is time-consuming for "
    "feasibility and cost studies. This paper closes that gap for the span range most common in Egyptian buildings: it "
    "develops design aids for two-way PT flat slabs to the current ECP 203-2020 — covering the 6.0–10.0 m bays and the "
    "full dead/live load factorial that, to the authors' knowledge, no existing ECP-based aid resolves, as the literature review below details — "
    "and pairs them with an openly released dataset and estimation "
    "tool, so that candidate span lengths can be compared by estimated PT-steel rate and the required prestressing steel read off at the feasibility stage "
    "without project-specific modelling.")
para(
    "Several studies have examined PT flat slabs numerically. Hufnagel and Kang (2012) assessed secondary (hyperstatic) "
    "effects in post-tensioned flat plates; Sancheti et al. (2014) predicted deflections of PT slabs at the conceptual "
    "design stage; Kakadiya et al. (2016) compared RC and PT flat slabs with and without drops; Padhiar et al. (2017) "
    "parametrically compared PT flat slabs with and without drop panels for different concrete grades using ADAPT-PT; "
    "Padhiar et al. (2018) examined the effect of load balancing on punching shear and deflection for different "
    "concrete grades; Farouk et al. (2020) compared PT design software and tendon schemes and tabulated recommended "
    "post-tensioning rates against span, loading and span-to-depth ratio, with an economic comparison — the closest "
    "previously published rate tables, produced on an ACI 318M-14 basis with an ECP 203-2017 minimum-prestress "
    "provision, and without an accompanying estimation tool; Shende and Patil "
    "(2019) compared RC and PT slab systems under IS and ACI provisions; Abdelaziz and Abdalla (2021) evaluated the "
    "cost of PT slabs in multi-storey buildings considering seismic effects; and Sadek (2022) — the closest prior "
    "work — proposed ECP-based design aid curves for the same slab type from 375 ADAPT Builder models spanning "
    "8.0–12.0 m, with five selected dead/live load combinations (2.0–5.0 kN/m²) and three concrete strengths to "
    "ECP 203-2007/2017. Collectively, this literature demonstrates the maturity of finite-element design workflows for "
    "PT floors — particularly with the RAM Concept and ADAPT packages over the past fifteen years — but the only "
    "directly comparable ECP design aids (Sadek, 2022) cover a different, longer span band with coarse load sampling "
    "under the superseded code, and none is paired with an open estimation tool. The present study is therefore "
    "complementary rather than a repeat: it targets the shorter and mid-range 6.0–10.0 m bays common in Egyptian "
    "residential and commercial floors, resolves dead and live load on a full 3 × 3 factorial (nine load cases, "
    "2.0–4.0 kN/m² each), recalibrates to the current ECP 203-2020 in RAM Concept, and releases the resulting "
    "675-case grid through an open estimator. The ECP 203 prestressed service-stress tables that size the steel "
    "quantity appear unchanged between the 2017 and 2020 editions, and neither analysis package applies the code's "
    "deflection formula directly; the net edition effect on the final steel rate was not isolated and remains "
    "unknown pending matched-case calculations, and the differences we could attribute point to analysis software "
    "and modelling assumptions. In the overlapping 8.0–10.0 m span band the two studies' rates differ by roughly 12%, "
    "the present RAM-based rates being the lower; part of this is consistent with the RAM-versus-ADAPT software "
    "offset reported in Section 3, though the two comparisons are on different bay subsets so the split cannot be "
    "apportioned precisely; the remaining gap may reflect modeller-level assumptions (balanced-load "
    "share, tendon drape and the application of the manual stress limits) and/or the unisolated code-edition "
    "effect (Section 1), though this decomposition is uncontrolled and cannot be confirmed "
    "without the earlier study's design settings.")
para(
    "More recent work approaches the quantity question from two directions, neither of which yields a precomputed "
    "design aid. Per-project optimisation tools minimise tendon quantity or cost — Yousif and Saka (2021) embedded "
    "ACI 318 provisions in metaheuristic optimisation that returns slab thickness and tendon numbers per direction; "
    "Zelickman and Amir (2022) optimised arbitrary cable layouts by gradient-based finite-element optimisation; "
    "Farid et al. (2024) automated practical PT slab design in an influence-matrix framework; and Yepes-Bellver "
    "et al. (2025) coupled surrogate models with cost optimisation for post-tensioned slab bridge decks — but each "
    "must be re-run with a full analysis model (or a deck-specific surrogate) for every candidate slab. Simulation-trained surrogates exist for related "
    "responses — Ors et al. (2024) trained machine-learning models on an 81-case validated finite-element grid to "
    "predict the punching-shear capacity of post-tensioned UHPC flat slabs, Samarakoon and Hodne (2020) drew "
    "qualitative layout recommendations from three EC2-designed flat plates, and recent nonlinear finite-element "
    "work continues to refine the member-level picture of PT flat plates (Gonçalves et al., 2025, on slab–edge-"
    "column connections) — yet these target member behaviour "
    "rather than the steel quantity itself. In the wider quantity-estimation literature, Faridmehr et al. (2021) trained hybrid neural networks to predict "
    "the embodied carbon and cost-effectiveness of PT slabs — a whole-floor economic surrogate rather than a "
    "code-calibrated steel-quantity aid — and Fei et al. (2024) report "
    "that data-driven estimators for reinforced concrete structures typically rely on datasets of 6–400 samples and "
    "require explicit code-constraint enforcement to avoid infeasible outputs. Design-aid tables for the PT rate "
    "exist on other code bases (Farouk et al., 2020, primarily ACI 318M-14) and for earlier ECP editions over longer spans "
    "(Sadek, 2022); to the authors' knowledge, no "
    "published study pairs ECP-calibrated design-aid curves covering the common 6.0–10.0 m band and the full "
    "dead/live factorial with an openly released dataset and estimation tool that "
    "return the prestressing steel quantity and preliminary thickness of two-way PT flat slabs directly from span, "
    "load and concrete strength.")
para(
    "The objective of this study is therefore to conduct a comprehensive parametric investigation of two-way PT flat "
    "slabs under gravity loads according to ECP 203-2020 (its serviceability limits applied throughout, with the "
    "ACI 318-based flexural strength check — Section 2) and to condense its results into primary design aid curves — "
    "'primary' here denoting aids for the earliest, pre-modelling design stage, not the primary (direct) prestressing "
    "moments of PT terminology. "
    "The curves give the required prestressing steel rate (kg/m²) as a function of span in each direction, dead and "
    "live load, and concrete compressive strength, enabling rapid span comparison and the steel-quantity input to "
    "feasibility-stage cost studies. The numerical procedure is first benchmarked against published scale-model test "
    "measurements before the "
    "parametric study is executed.")
para("The specific contributions of this study are:")
bullets([
    "a numerical modelling procedure for two-way PT flat slabs to ECP 203-2020, benchmarked against published "
    "one-third-scale test measurements of a post-tensioned flat plate (Section 3);",
    "a full-factorial parametric study of 675 design cases — spans of 6.0–10.0 m in both directions, nine dead/live "
    "load combinations and three concrete compressive strengths (Section 4);",
    "primary design aid curves, supported by a reproducible regression analysis, relating span, load and concrete "
    "strength to the required prestressing steel rate and a preliminary slab thickness (Section 5); and",
    "an openly released, machine-readable dataset of all 675 cases with an accompanying open-source estimator and a "
    "dependency-free web calculator (Appendix A, Appendix B).",
])

# ---------- 2. Design provisions ----------
heading("2", "DESIGN PROVISIONS AND ANALYSIS APPROACH")
para(
    "The analysis and design follow the Egyptian Code of Practice ECP 203-2020 (Egyptian Code of Practice Committee "
    "203, 2020) for prestressed flat slabs, covering allowable concrete stresses at transfer and service, permissible "
    "prestressing steel stresses, minimum bonded reinforcement, and the treatment of prestress losses (Ghoneim & "
    "El-Mihilmy, 2023). Immediate losses comprise anchorage slip, elastic shortening and friction (jack internal, "
    "wobble and curvature components); long-term losses comprise shrinkage, creep and steel relaxation.")
para(
    "Slab systems may be analysed by yield-line theory (Ingerslev, 1923), the equivalent frame method, the finite "
    "strip method (Cheung, 1976; Christov & Petrova, 2000) or the finite element method. The finite element method is "
    "adopted here, as implemented in the RAM Concept package, which couples a plate finite-element solver with "
    "code-based PT design checks and supports the full workflow from geometry definition to shop drawings. Consistent "
    "with standard Egyptian practice — RAM Concept implements ACI 318 among other international codes but not ECP 203 — "
    "the models were run with ACI 318 as the analysis and ultimate-strength basis, while the prestressing-steel "
    "quantity was sized to the ECP 203-2020 allowable-stress limits (concrete stresses at transfer and service, "
    "and permissible tendon stresses) imposed on every model, with deflection checked against the code serviceability "
    "limit. This hybrid basis is workable because both codes size unbonded post-tensioning the same way in principle — "
    "allowable stresses at transfer and service plus an ultimate-strength check — so the code-specific inputs that "
    "size the steel quantity are the permissible-stress and deflection-limit values, which were taken from "
    "ECP 203-2020 throughout; no clause-by-clause equivalence of the two codes beyond these governing provisions is "
    "claimed. In every model the ACI-based flexural ultimate-strength check was reported "
    "satisfied by the service-sized prestressing without adding steel, so the reported steel rates correspond to "
    "the ECP 203-2020 service checks; the per-model ultimate-strength utilization margins "
    "were not exported for the released dataset, and publishing them — particularly at the long-span, high-load "
    "corners — is the principal outstanding evidence item for the strength-adequacy statement above. "
    "The study reports only this flexural check; the released grid contains steel rates and thicknesses, not "
    "utilization results, so it does not document the flexural margins nor establish punching-shear or one-way-shear "
    "adequacy for any bay — those checks remain necessary in project-specific design. "
    "Tendon "
    "design parameters follow the load-balancing method (Lin, 1963), in which the tendon profile is chosen so that "
    "the upward equivalent load of the draped prestress counteracts a selected share of the gravity load, leaving "
    "the slab nearly stress-free under that balanced portion: the balanced share of dead load is kept within the customary 60–80% "
    "range (Aalami & Jurgens, 2003), and average precompression and tendon profiles (parabolic, with drape set by cover requirements) are "
    "selected accordingly.")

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
    "The same geometry, materials, tendon layout and bonded reinforcement were reproduced in RAM Concept (Fig. 1) "
    "with a quadrilateral finite-element mesh (Fig. 2; mesh density among the design-basis items pending from the "
    "authors), and the whiffletree loading was converted to equivalent point loads. "
    "Table 1 compares the measured and computed vertical deflections at the 21 instrumented locations: the ratio of "
    "measured to computed values ranged from 71.5% to 98.6% with an average of 84.7%. The model therefore "
    "overestimates the measured service deflections at every location — by 19% of the measured value on average "
    "(mean absolute error 0.015 in, root-mean-square error 0.018 in), and by up to 40% at the worst location — a "
    "consistent over-prediction on this benchmark specimen, erring on the safe side for deflection where it "
    "governs, at the cost of some economy there. As a further "
    "cross-software check, separate from the scale-model test, six bays at the long-span corners (X = 9.0 and 10.0 m at "
    "Y = 8.0, 9.0 and 10.0 m) were re-modelled in ADAPT Builder under three load cases (dead/live of 2/2, 2/3 and "
    "3/3 kN/m²) at fcu = 30 MPa: RAM Concept returned on average about 95% of the ADAPT-Builder prestressing-steel "
    "quantity (individual bays ranging from 84% to 102%) — a cross-software concordance for the tested subset "
    "(six long-span bays at one concrete strength), not a general package-independence proof. The benchmarked modelling procedure was then carried unchanged into the parametric "
    "study.")
para(
    "The two checks benchmark different things, and the split is deliberate. The Hemakom comparison tests the "
    "numerical analysis — the finite-element prediction of the physical response (deflection) of a post-tensioned "
    "flat plate — which is a matter of mechanics and is independent of the code that sized the test slab; a PT plate "
    "deflects the same way whether its allowable stresses were set by ACI 318 or ECP 203. What the ECP 203-2020 "
    "provisions govern is not the computed response but the acceptance limits (allowable concrete and tendon stresses "
    "and the deflection limit) applied to it, and these were imposed identically on every parametric model and "
    "cross-checked, via the same-modeller RAM-versus-ADAPT comparison, against an independent implementation of that "
    "manual-limits workflow. A conservative deflection prediction consequently does not, by itself, establish that "
    "the tabulated tendon quantities are conservative: the steel-rate outputs rest on the code-check workflow, and "
    "their supporting evidence is the cross-software comparison above and the designed-project check of Section 5.4. "
    "The specimen also differs from the parametric workflow in tendon arrangement — distributed tendons balancing "
    "100% of the dead load, versus the uniform/banded layout balancing 60–80% here — which is acceptable for "
    "benchmarking the response prediction but a further reason the physical test cannot validate the steel "
    "quantities themselves. "
    "No public full-scale ECP-designed PT flat-plate test dataset is available for a direct "
    "physical check of the code-limited design, and validation of the estimator against a broader set of independent "
    "off-grid analyses and real designs remains future work; both are noted as limitations.")
figure(FIG("fig_3_7_model_plan.png"), 3.3, "Fig. 1. Plan geometry of the verification model (benchmark slab after Hemakom, 1975).")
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
rec_table(["Loc.", "Meas. (in)", "Model (in)", "Diff. (in)", "Ratio (%)"], t14)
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
    for c, v in zip(cells_, row):
        c.paragraphs[0].add_run(str(v))

# keep the table inside the 3.5 in column: fixed layout, explicit widths, slim margins
COL_W = [0.45, 0.75, 0.75, 0.70, 0.65]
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
    "A parametric study covering a full factorial grid of 675 design cases (5 \u00d7 5 span combinations \u00d7 9 load cases \u00d7 3 "
    "concrete strengths) was conducted with the benchmarked procedure of Section 3 (Fig. 3). Approximately 750 models were run in "
    "total; about 75 additional runs produced results duplicative of the retained grid and were excluded from the "
    "reported set. The "
    "investigated variables were: (1) span length in both directions, from 6.0 m to 10.0 m in 1.0 m increments; "
    "(2) tendon configuration, with tendons spread evenly across the slab width (uniform) in the X-direction and "
    "grouped into narrow strips along the column lines (banded) in the Y-direction throughout; (3) nine load "
    "combinations, with the superimposed dead load (SDL, i.e., loading additional to the slab self-weight, which the "
    "model computes separately) and the live load each taking values of 2.0, 3.0 and 4.0 kN/m²; and (4) concrete cube "
    "compressive strength (fcu) of 30, 35 and 40 MPa. Slab "
    "thicknesses were set from the span-to-depth guidance reviewed in Section 2 and are governed by the longer of the "
    "two spans, as listed in Table 2 (span/depth ≈ 43–45); every model was designed to satisfy the "
    "ECP 203-2020 serviceability limits (concrete and tendon stresses, and deflection) together with the "
    "ACI 318-based flexural ultimate-strength check (Section 2; per-model margins pending publication). The output recorded from each model is the required "
    "prestressing steel rate (kg/m²), defined throughout as the lowest rate for which the model passes all of these "
    "checks with the tendon profile and load-balancing practice of Section 2 — a design-iteration minimum under fixed "
    "layout rules, not a formal mathematical optimum.")

# Table 2 — slab thickness vs. governing (longer) span
_cap2 = caption("TABLE 2. Slab thickness assigned to each governing (longer) span.")
_cap2.paragraph_format.keep_with_next = True   # keep the caption with the table start
t2 = [(6.0, 140, 42.9), (7.0, 160, 43.8), (8.0, 180, 44.4), (9.0, 200, 45.0), (10.0, 230, 43.5)]
rec_table(["Longer span (m)", "Thickness (mm)", "Span/depth"], t2)
tab2 = doc.add_table(rows=1, cols=3)
tab2.style = "Light Grid Accent 1"
for c, txt in zip(tab2.rows[0].cells, ["Longer span (m)", "Thickness (mm)", "Span/depth"]):
    c.paragraphs[0].add_run(txt).bold = True
for span, thk, sd in t2:
    cells_ = tab2.add_row().cells
    for c, v in zip(cells_, (f"{span:.1f}", str(thk), f"{sd:.1f}")):
        c.paragraphs[0].add_run(v)
# this small table must not split across columns (caption/header were stranding)
for _r in tab2.rows:
    _trPr = _r._tr.get_or_add_trPr()
    _cs = OxmlElement("w:cantSplit"); _cs.set(qn("w:val"), "true"); _trPr.append(_cs)
COL_W2 = [1.20, 1.15, 1.05]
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
            for r in p.runs: r.font.size = Pt(8)
para("", space_after=8)

figure(FIG("fig_4_3_study_plan.png"), 3.4, "Fig. 3. Parametric study plan: nine load cases × three concrete strengths × span grid.")

# ---------- 5. Results ----------
heading("5", "RESULTS AND DISCUSSION")
subheading("5.1", "Design aid curves")
para(
    "The results are condensed into families of design aid curves giving the prestressing steel rate as a function of "
    "the varied span for each load case and concrete strength, with one span direction held constant per family. "
    "Figures 4–6 show representative families for X = 6.0, 8.0 and 10.0 m (fcu = 30 MPa) with the Y-direction span "
    "varied from 6.0 to 10.0 m under all nine load combinations. The curves allow a designer to read off, for a "
    "candidate bay size and loading, the expected prestressing steel quantity and thus to compare floor-system options "
    "and feed cost studies (the curves supply the PT-steel input only; concrete, passive reinforcement and other "
    "cost items are outside their scope) without building a finite-element model.")
para(
    "Intermediate cases are read by linear interpolation between adjacent curves; two holdout checks characterise "
    "the interpolation error: in a leave-one-out check, every interior grid value was removed and re-predicted from "
    "its two axis neighbours — a coarser (double-step) stress test, since it interpolates across twice the actual grid "
    "step. Re-predicting across the load axes recovered the held-out values with a median error of 0.9% (maximum "
    "5.8%), and across the concrete-strength axis with a median of 0.7% (maximum 3.5%). Across the span axes the "
    "median error is 3.0% with 95% of cases within 15% (worst 21%); the larger span-axis errors concentrate where a "
    "curve changes direction near its minimum (Section 5.3), so interpolated values close to a visible kink should "
    "be treated as feasibility-grade, while mid-segment interpolation is accurate to a few percent. The "
    "interpolation error is direction-balanced, not conservative: 47% of the span-axis re-predictions fall below "
    "the held-out value (worst under-prediction 15%), so interpolation should not be assumed to err on the safe "
    "side. Because the one-axis test holds four variables fixed, a blocked two-axis check was added: re-predicting "
    "each interior node bilinearly from its four diagonal span neighbours — simultaneous double-step interpolation "
    "on both span axes at once — gives a median error of 5.9% with 95% of cases within 12% (worst 12.8%, and 76% "
    "of cases under-predicted, since the double-step midpoints sit below the curve humps), stress-testing the "
    "simultaneous-interpolation behaviour the one-axis test cannot see; actual single-step interpolation is finer "
    "than both tests. Table 3 "
    "summarises the applicability domain of the curves and every derived product of this study.")
figure(FIG("fig_curves_X6_fcu30.png"), 3.1, "Fig. 4. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 6.0 m; panels by superimposed dead load (SDL), curves by live load (LL). Panels share one value axis, so the shift with SDL is read directly.")
figure(FIG("fig_curves_X8_fcu30.png"), 3.1, "Fig. 5. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 8.0 m; panels by SDL, curves by LL, sharing one value axis (also shared with Fig. 10).")
figure(FIG("fig_curves_X10_fcu30.png"), 3.1, "Fig. 6. Prestressing steel rate vs. Y-direction span, fcu = 30 MPa, X = 10.0 m; panels by SDL, curves by LL, one shared value axis. The interior dip at Y = 7.0 m is the two-regime shape of Section 5.3.")

# Table 3 — applicability domain of the design aids
caption("TABLE 3. Applicability domain of the design aids (outside it, a project-specific analysis is required).")
t3 = [
    ("Spans X and Y", "6.0–10.0 m each (regular column grid)"),
    ("Superimposed dead load", "2.0–4.0 kN/m²"),
    ("Live load", "2.0–4.0 kN/m²"),
    ("Concrete strength fcu", "30–40 MPa"),
    ("Loading", "gravity only (no seismic or wind effects)"),
    ("Tendon arrangement", "uniform in X, banded in Y"),
    ("Slab system", "flat plate, no drop panels or capitals; thickness per Table 2"),
    ("Design basis", "ECP 203-2020 serviceability limits; ACI 318 flexural check (§2, margins pending)"),
]
rec_table(["Parameter", "Applicability domain"], t3)
tab3 = doc.add_table(rows=1, cols=2)
tab3.style = "Light Grid Accent 1"
for c, txt in zip(tab3.rows[0].cells, ["Parameter", "Applicability domain"]):
    c.paragraphs[0].add_run(txt).bold = True
for k, v in t3:
    cells_ = tab3.add_row().cells
    cells_[0].paragraphs[0].add_run(k)
    cells_[1].paragraphs[0].add_run(v)
COL_W3 = [1.35, 2.05]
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

subheading("5.2", "Parameter effects")
para(
    "The span lengths — in both directions — and the total superimposed load emerged as the primary determinants of the "
    "prestressing steel requirement; in the whole-grid main effects of Fig. 8 the X-direction (uniform) span range in "
    "fact shifts the mean rate slightly more than the Y-direction (banded) span range (1.87 versus 1.56 kg/m²), so "
    "neither direction should be described as singly dominant. Dead and live load act with nearly equal effect: interchanging them "
    "(e.g., DL = 2 with LL = 3 kN/m² versus DL = 3 with LL = 2 kN/m²) left the steel rate unchanged in most cases "
    "(median difference 0%, maximum 3.2% across the grid), with dead-heavy combinations requiring marginally less "
    "steel. In precise terms: the rate is unchanged in 196 of the 225 swapped-load comparisons, and 27 of the "
    "29 nonzero differences favour dead-heavy loading. The grid establishes this observation only; the governing "
    "mechanism — for the near-symmetry as much as for the small residual — is "
    "unknown pending the per-model check exports identified as future work. "
    "Increasing concrete compressive strength reduced the steel demand, but only modestly relative to span and load "
    "adjustments and at a roughly constant rate per 5 MPa (no diminishing per-step return); the 40 MPa family "
    "(Fig. 10, Appendix) is only modestly displaced from its 30 MPa "
    "counterpart in Fig. 5 (about 8% lower on average). For span aspect ratios Z = x/y below unity (Z < 1, i.e., Y is the longer span), "
    "the higher-rate corner shifts with the aspect ratio; the rate is not, however, a monotonic function of the "
    "longer span (in 85 of the 324 comparisons where one direction stays strictly the longer, lengthening it "
    "actually lowers the rate — e.g. X = 7.0 m, SDL = 2 / LL = 3 kN/m², 30 MPa, Y = 9→10 m: 4.10→3.97 kg/m²). "
    "Identifying a controlling tendon direction would require the per-direction tendon "
    "quantities, which the released grid (total kg/m² only) does not contain, so the directional mechanism is "
    "deferred (Section 6). Because tendons were banded in the "
    "Y-direction throughout, a rectangular bay can be compared in its two orientations — banding the longer versus "
    "the shorter span — by transposing X and Y. Across most of the grid this choice is minor and non-systematic: for "
    "span aspect ratios up to 1.5 the two orientations differ by 2.5% on average (median 1.5%; all orientation "
    "percentages here are (higher − lower) / higher, so they are independent of which orientation is entered), and neither "
    "orientation is consistently lower, so no single rule is universally optimal there. That average conceals a "
    "wide tail, however: individual pairs reach 21% even within this aspect-ratio range (6.0 m × 9.0 m at "
    "2.0/2.0 kN/m² and 40 MPa: 2.98 kg/m² banding the longer span versus 2.35 banding the shorter — the opposite "
    "direction to the 6.0 m × 10.0 m behaviour below; indeed banding the shorter span is lower in 25 of the 27 "
    "6.0 m × 9.0 m cases, by 7.4% on average), so 'non-systematic' means the sign is unpredictable, not that "
    "the difference is always negligible. At the most rectangular "
    "geometry studied, however, the effect is large and one-directional: in every 6.0 m × 10.0 m case (all nine load "
    "combinations and three strengths) banding the longer span gave the lower rate, by 19% on average and up to 25% "
    "(5.16 versus 6.74 kg/m² at 4.0/4.0 kN/m² and 30 MPa). This is the orientation counterpart of the X = 10.0 m "
    "curve anomaly of Section 5.3 — the short-banded orientation places the bay at the elevated Y = 6.0 m end of the "
    "X = 10.0 m family — so strongly rectangular bays should be checked in both orientations (the accompanying "
    "software reports both automatically) rather than decided on constructability grounds alone. Figure 7 shows the absolute banded-steel "
    "quantity increasing with the banded (Y) span for X = 9.0 m; its nine load cases resolve into six distinct curves, "
    "the dead/live interchange pairs coinciding, which is the same near-symmetry reported above seen in absolute "
    "quantities rather than rates. Averaged over the studied cases, each additional "
    "1 kN/m² of superimposed load raised the post-tensioning steel rate by roughly 0.5–0.7 kg/m² (about 10–15% of the "
    "rate), the sensitivity growing with the fixed span (Section 5.3). Figure 8 condenses these sensitivities into a "
    "single whole-grid comparison: for each parameter, the change in the mean steel rate as that parameter sweeps its "
    "full studied range while averaging over all other cases (a deterministic whole-grid main-effect range, robust to the "
    "non-monotonic span curves). The total superimposed load leads (2.67 kg/m² over its 4.0–8.0 kN/m² range), the two "
    "spans follow (1.87 and 1.56 kg/m² over 6.0–10.0 m), the dead and live components are individually "
    "interchangeable (1.33 and 1.34 kg/m²), and concrete strength trails far behind (0.39 kg/m² over 30–40 MPa).")
figure(FIG("fig_banded_absolute_X9.png"), 3.1, "Fig. 7. Total banded prestressing steel (absolute mass, kg) in the "
    "Y-direction for the three-by-three-panel model, fcu = 40 MPa, X = 9.0 m, Y varied. This shows one banded-Y "
    "quantity family (not a transposed-orientation comparison), as total mass rather than "
    "the kg/m² rate of Figs 4–6 because it isolates the absolute steel used by the banded tendons alone. Nine load "
    "cases produce six distinct curves because the dead/live interchange pairs coincide in this family; each such pair "
    "is named in the legend. Re-plotted from the values recovered from the source chart of Kotb (2025), Fig. 5.22 "
    "(see Data Availability).")
figure(FIG("fig_tornado.png"), 3.1, "Fig. 8. Whole-grid main effects: change in mean prestressing steel rate as each "
    "parameter sweeps its studied range, averaged over all other cases (675 design cases).")
subheading("5.3", "Statistical analysis")
para(
    "To quantify the parametric trends, a set of statistics was computed directly from the 675-case grid: a multiple "
    "linear regression of the steel rate on the Y-direction span, the superimposed dead and live loads and the "
    "concrete cube strength, fitted separately for each X-direction family (X = 6.0 to 10.0 m, 135 cases each), with "
    "supporting correlation and main-effect-range checks. Because the grid is a deterministic full factorial "
    "rather than a random sample, no inferential statistics are quoted; the analysis reports coefficients, "
    "effect sizes, residuals and signed prediction-error tails. Together the predictors describe the grid well, "
    "explaining 85 to 94% of the variance in every family (R² = 0.848–0.944). Span and superimposed load are the "
    "dominant predictors in every family: the span coefficient rises from about 0.16 kg/m² per metre "
    "at X = 6.0 m to about 0.69 kg/m² per metre at X = 9.0 m, and each additional 1 kN/m² of superimposed load adds "
    "roughly 0.5–0.7 kg/m² (about 10–15% of the rate), the sensitivity growing with the fixed span. The dead- and "
    "live-load coefficients are almost identical in every family (for example 0.51 versus 0.53 kg/m² per kN/m² at "
    "X = 6.0 m) — the regression counterpart of the near-symmetric load interchange of Section 5.2, the marginally "
    "larger live-load coefficient matching the dead-heavy-favouring empirical residual of Section 5.2 (governing "
    "mechanism unknown, as noted there). Concrete compressive "
    "strength has a small but highly consistent effect across every family, "
    "lowering the rate by about 0.15–0.23 kg/m² per 5 MPa in family-averaged regression terms (individual grid "
    "steps span 0.04–0.51 kg/m², the largest again in the X = 10.0 m family) — a 7.9% reduction on average from 30 to 40 MPa; in "
    "effect-size terms this is far below the span and load effects, so concrete grade remains a weak lever for "
    "prestressing quantity even though its direction never reverses. On span alone the rate–span correlation is "
    "only moderate (r = 0.33–0.73), partly because the co-dominant load level is omitted from a span-only reading, but "
    "also because the individual rate–span curves are markedly non-linear: 130 of the 135 rate–Y-span curves (five "
    "X-direction families × nine load cases × three concrete strengths) are non-monotonic, "
    "turning direction within the studied span range rather than following a straight line. Two shape regimes appear. "
    "At the extreme aspect ratios — the X = 6.0 m and X = 10.0 m families — the curve dips to a minimum near Y = 7.0 m "
    "and then rises steeply, the Y = 6.0 m value being elevated by the aspect-ratio anomaly of Section 5.2 (for "
    "example, at X = 10.0 m and 30 MPa the 4.0/4.0 kN/m² rate is 6.74 kg/m² at Y = 6.0 m, falls to 5.70 at Y = 7.0 m, "
    "then climbs to 9.22 at Y = 10.0 m). In the intermediate families (X = 7.0–9.0 m) the rate instead rises from the "
    "shorter span and rolls over near Y = 8.0–9.0 m. Both regimes coincide with the changing span "
    "aspect ratio and the associated shift in which span is the longer (Section 5.2), and with the slab-thickness "
    "step-ups at intermediate spans (a deeper slab balances more load for the same prestress); the aspect-ratio and "
    "thickness contributions cannot be isolated from the released total-rate grid, even where the X = 10.0 m "
    "thickness is constant at 230 mm. A single linear "
    "span term cannot represent this behaviour, so although the multiple regression captures the aggregate variance "
    "(mainly through the load level and the broad upward span trend), the shape of each curve is reproduced only by "
    "interpolation over the grid.")
para(
    "Re-expressing the spans as the longer (Lmax) and shorter (Lmin) span rather than the fixed X and Y directions "
    "reduces the aggregate non-monotonicity enough for a smooth screening fit; it does not make the rate monotonic "
    "in the longer span (see Section 5.2) nor identify a controlling tendon direction. In these variables a single screening equation captures the whole grid:")
para(
    "q = −6.75 + 0.538·Lmax + 0.0882·Lmax² + 1.056·Lmin + 0.168·Lmin² − 0.303·Lmax·Lmin "
    "+ (0.496 + 0.0195·Lmax)·w − 0.0388·fcu  (1)",
    italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
para(
    "where q is the steel rate (kg/m²), Lmax and Lmin are the longer and shorter spans (m), w is the total "
    "superimposed load, dead plus live (kN/m²), and fcu is the cube strength (MPa); each coefficient carries the "
    "units that make its term a rate, e.g. 0.538 kg/m² per m and 0.0882 kg/m² per m² for the span terms, "
    "0.496 kg/m² per kN/m² for the load term and 0.0388 kg/m² per MPa for the strength term. Fitted to all 675 cases the "
    "equation gives R² = 0.968 with every term contributing consistently; it reproduces the grid with a median absolute "
    "error of 2.6% and 95% of cases within 12% (worst 19.7%, at the strongly rectangular X = 6.0 m corners). Its "
    "errors are direction-balanced — 52% of the 675 cases are under-predicted, by up to 19.8% — so the equation "
    "must not be assumed conservative; the same holds for the design chart below (43% under-predicted, worst 19%). "
    "Because the equation is fitted to the grid it summarises — and because it collapses orientation and the "
    "dead/live split, so the 675 cases contain only 225 distinct predictor combinations — a grouped five-fold "
    "cross-validation was run in which entire predictor groups are held out (a random row split would leak: most "
    "test rows would share a predictor vector with training). The out-of-group errors (median 2.7%, 95% within "
    "12.4%, worst 20.3%) remain close to the in-sample distribution — the equation produces closely similar errors "
    "under grouped within-grid cross-validation; accuracy beyond the grid is a separate question that only new "
    "analyses can establish. Because "
    "it depends only on the longer and shorter span, the equation is orientation-symmetric; this is harmless across "
    "most of the grid, where the orientation effect is small (Section 5.2), but it is exactly why the worst errors "
    "sit at the 6.0 m × 10.0 m corners — there the two orientations genuinely differ (5.16 versus 6.74 kg/m² at the "
    "heaviest load), and a symmetric equation can only split the difference. It is offered strictly as a screening "
    "aid: the curves, tables and software remain the authoritative values. Figure 9 provides the same service graphically: exact "
    "contours of the steel rate over the span plane at the reference case (SDL = LL = 3.0 kN/m², fcu = 35 MPa) with "
    "the regression-derived load and strength corrections printed beneath; chart plus corrections reproduce the full "
    "grid with a median error of 1.6% (95% of cases within 8.1%). Following recommended practice for reporting "
    "data-driven models in structural engineering (Naser & Alavi, 2021), these statistics are presented as "
    "descriptive support for the parametric trends; the delivered predictive artifact is the interpolated curve "
    "family exposed through the software tool (Appendix), which reproduces the non-linear curves directly, whose "
    "within-grid interpolation accuracy is quantified by the leave-one-out check of Section 5.1, and whose "
    "multi-metric validation against independent project data remains future work.")
figure(FIG("fig_design_chart.png"), 3.1, "Fig. 9. One-page graphical estimator: contours of the prestressing steel "
    "rate over the span plane at the reference case (SDL = LL = 3.0 kN/m², fcu = 35 MPa; dots mark the computed grid), "
    "with linear corrections for load and concrete strength. Chart plus corrections reproduce the full 675-case grid "
    "with a median error of 1.6%.")
subheading("5.4", "Worked application")
para(
    "To illustrate the intended use of the curves, an existing hospital project that had already been fully designed "
    "was reviewed using the generated graphs. With average spans of 9.0 m (X) and 7.0 m (Y), fcu = 40 MPa and "
    "DL = LL = 4.0 kN/m², the corresponding curve predicts a prestressing steel rate of 5.7 kg/m², against an actual "
    "designed rate of 4.9 kg/m² (the as-designed quantity excludes waste and protrusions). The curve estimate is "
    "therefore about 16% higher than the as-designed rate in this single, illustrative example — one designed project, "
    "not a statistically representative check. The full curve grid has additionally been implemented as an open-source "
    "software estimator with a command-line, Python and web interface (see the Appendix).")

# ---------- 6. Conclusions ----------
heading("6", "CONCLUSIONS")
para(
    "A benchmarked parametric study of 675 two-way post-tensioned flat slab design cases — sized by the "
    "ECP 203-2020 serviceability limits with the ACI 318-based flexural strength check (Section 2) — was condensed "
    "into primary design aid curves for the prestressing steel rate. The main conclusions "
    "are:")
bullets([
    "The span lengths in both directions and the total superimposed load (dead plus live) are the primary determinants of "
    "the prestressing steel requirement (whole-grid main effects of 2.67 kg/m² for the load and 1.87/1.56 kg/m² for "
    "the X- and Y-direction spans); dead and live load enter with nearly equal effect (a small systematic "
    "residual, at most 3.2%, slightly favours dead-heavy loading; its governing mechanism is unknown pending the "
    "per-model check exports), so it is "
    "essentially their sum that must be estimated accurately.",
    "Increasing concrete compressive strength reduces steel demand only marginally (about 8% across 30–40 MPa, at a "
    "roughly constant rate per 5 MPa); it is a weak lever and not an effective substitute for span and load optimisation.",
    "The rate rises with load and, broadly, with span, but it is not a monotonic function of the longer span "
    "(lengthening the strictly-longer direction lowers the rate in 85 of 324 comparisons) and the released "
    "total-rate grid does not identify a controlling tendon direction (future work).",
    "Load cases with interchanged dead and live loads yield nearly identical prestressing steel rates (within "
    "about 3%), the response being dominated by the total superimposed load; the small residual's governing "
    "mechanism is unknown (first conclusion).",
    "Tendon orientation — banding the longer versus the shorter span — is a secondary, non-systematic effect across "
    "most of the grid (a few percent, with neither orientation consistently lower), and there it can be decided on "
    "deflection and constructability grounds. At the most rectangular 6.0 m × 10.0 m bays, however, banding the "
    "longer span consistently gave a substantially lower PT steel rate (19% lower on average, up to 25%; percentages "
    "are (higher − lower) / higher) — yet at "
    "6.0 m × 9.0 m the direction reverses (banding the shorter span is lower in 25 of 27 cases, mean 7.4%, up to "
    "21.1%). No universal banding preference exists; rectangular bays should be checked in both orientations.",
    "Re-expressed in the longer (Lmax) and shorter (Lmin) span, the whole grid is captured by a single screening "
    "equation (R² = 0.97, median error 2.6%) and an equivalent one-page design chart with load and strength "
    "corrections (median error 1.6%); the within-grid interpolation error is characterised by a one-axis "
    "leave-one-out check (all-axis pooled median 1.5%, direction-balanced; span-only median 3.0%, 95% within "
    "14.7%, worst 21.0%) and a stricter blocked two-axis holdout "
    "(median 5.9%, 95% within 11.6%, worst 12.8%, mostly under-predicting). The curves, tables and "
    "software remain the authoritative values.",
    "The proposed curves enable rapid comparison of candidate spans and estimation of the prestressing steel "
    "quantity — the PT-steel input to feasibility-stage cost studies, not a whole-floor cost optimisation — without "
    "recourse to full finite-element modelling.",
])
para(
    "The scope of the curves should be respected when applying them: they cover gravity loading only, a single "
    "tendon arrangement (uniform X / banded Y), regular column grids with spans of 6.0–10.0 m, superimposed dead and "
    "live loads of 2.0–4.0 kN/m² each and fcu of 30–40 MPa, all sized to the ECP 203-2020 serviceability limits "
    "with the ACI 318-based flexural strength check (Section 2), in a single analysis "
    "package; values outside "
    "these ranges require project-specific analysis, and the released estimator enforces this — outside the domain "
    "it returns no value unless its explicitly labelled, off-by-default research mode is selected (Appendix A). "
    "Future work should extend the curves to additional tendon arrangements (distributed–distributed, banded–banded "
    "and mixed), lateral (seismic and wind) load effects, other analysis packages for cross-verification, and PT slabs "
    "with beams; new finite-element runs beyond 10.0 m would let the released estimator (Appendix A) extrapolate on "
    "anchored rather than indicative values, and application to further designed "
    "projects would allow correction factors to be calibrated. The openly released 675-case grid also offers a "
    "training dataset for multi-metric-validated surrogate models, responding to the documented shortage of shared "
    "datasets for machine-learning applications in structural design (Málaga-Chuquitaype, 2022).")

# ---------- Back matter ----------
heading(None, "AUTHOR CONTRIBUTIONS")
para("Conceptualization, methodology, software, formal analysis, investigation, writing—original draft: "
     "H.M.K.; writing—review and editing, validation: R.K.; supervision, review and editing: H.A.A. All authors "
     "have read and agreed to the published version of the manuscript.")
heading(None, "DATA AVAILABILITY STATEMENT")
para("The complete 675-case parametric dataset (prestressing-steel-rate and slab-thickness values), the ptaid "
     "estimator source code, its automated test suite, and the dependency-free web calculator are openly available "
     "at https://github.com/Kamsheh96/civil-paper, with the calculator hosted at "
     "https://kamsheh96.github.io/civil-paper/. The complete 675-case grid is tabulated in Appendix B (Tables B1–B5) "
     "and released in machine-readable form in the repository; the web calculator is "
     "generated from that same single dataset, guaranteeing consistency between the paper, the software and the "
     "online tool. Three provenance notes for auditability: (1) the printed tables round to two decimals — 20 of the "
     "675 stored values carry more precision, all within 0.005 kg/m² of the printed figure; (2) one documented "
     "correction is applied and logged in the extraction script: the thesis's Table 5.5 prints 4.58 kg/m² at "
     "X = 9.0 m, SDL = LL = 3.0 kN/m², Y = 6.0 m, fcu = 40 MPa — physically inconsistent for this workflow, exceeding its 35 MPa "
     "neighbour — for which the as-run value of 3.40 kg/m², confirmed by the first author against the source "
     "workbook (Sheet1), is used; and (3) that same working spreadsheet contains a small number of internally inconsistent "
     "thickness cells, so the published thesis tables were taken as the authoritative source throughout and the "
     "released dataset reproduces them (with the single correction above). Figure 7 is the one quantity in this paper "
     "that the released grid does not contain: the grid holds the total steel rate in kg/m² and not the split between "
     "the uniform and banded tendons, and the spreadsheet behind the thesis's absolute-mass charts was not preserved. "
     "Its values were therefore recovered from the vector geometry of the published chart itself, calibrated on that "
     "chart's own printed axis labels, by the released script digitize_thesis_fig.py; the recovered numbers are "
     "released alongside it, and they satisfy the expected consistency check against the grid (the banded tendons "
     "account for 12% to 60% of the total steel mass, the share rising with the banded span).")
heading(None, "CONFLICTS OF INTEREST")
para("The authors declare no conflict of interest.")

# ---------- References (APA 7, alphabetical, hanging indent) — before the appendices ----------
heading(None, "REFERENCES")
with open(os.path.join(HERE, "references.json")) as f:
    refs = json.load(f)
for i, entry in enumerate(sorted(refs, key=lambda e: e["apa7"].lower())):
    p = doc.add_paragraph()
    r = p.add_run(entry["apa7"]); r.font.size = Pt(9)
    pf = p.paragraph_format
    pf.left_indent = Inches(0.25); pf.first_line_indent = Inches(-0.25); pf.space_after = Pt(4)
    register_reference(p, entry["apa7"], i)
    _rec("ref", p, idx=i)

heading(None, "APPENDIX A: SOFTWARE IMPLEMENTATION")
para(
    "The 675-case parametric grid underlying the design aid curves has been implemented as ptaid, an open-source "
    "estimator that returns the prestressing steel rate (kg/m²), a preliminary slab thickness (mm) and the steel "
    "quantity per interior panel for any combination of spans, loads and concrete strength inside the studied ranges, "
    "using five-dimensional multilinear interpolation over the grid (spans X and Y, dead load, live load and fcu). "
    "Outside the applicability domain of Table 3 the tool returns no value by default: out-of-domain queries are "
    "refused with a message that a project-specific analysis is required. An explicitly opted-into research mode "
    "(a --extended flag in the package, an off-by-default checkbox in the web calculator) exposes an unvalidated "
    "screening extrapolation for inputs moderately beyond the grid (spans to 13 m, loads to 7 kN/m²), obtained by "
    "scaling the nearest grid value with a load-balancing physics proxy; its output is labelled research-use-only "
    "and carries a model-disagreement band (the spread between the proxy and the screening equation, typically "
    "12–35% — an indicator, not a confidence interval), and it is presented as an indication for future validation — "
    "anchoring finite-element runs beyond 10 m are planned — never as a design value. "
    "Beyond the studied 10 m span range the research mode additionally warns that deflection and punching shear are not "
    "assessed and may govern the design, so the load-balancing estimate may understate the demand; far outside the "
    "hard limits the tool declines to estimate entirely — mirroring the range-validity caution attached to "
    "simulation-trained surrogates (Ors et al., 2024) and the code-constraint guarding recommended for data-driven "
    "quantity estimators (Fei et al., 2024). The implementation matches all 675 printed table entries to their "
    "displayed two-decimal precision "
    "and returns 5.71 kg/m² for the worked example of Section 5.4, matching the manual curve reading. "
    "Alongside the rate, each query returns four derived quantities that make the estimate self-explaining: a local "
    "interpolation-sensitivity band computed from the curvature of the surrounding grid values (zero at a grid node, "
    "widening near the curve minima; a curvature-based indicator whose magnitudes are consistent with the "
    "leave-one-out errors of Section 5.1 — no coverage guarantee is fitted or claimed); a local sensitivity "
    "readout (the kg/m² change per metre of span, per kN/m² of load and per 5 MPa of strength — the tornado of "
    "Fig. 8 evaluated at the query point); an orientation comparison giving the rate with the bay transposed — "
    "swapping the spans is exactly the choice of which direction to band — graded by the actual difference into an "
    "immaterial, minor or significant recommendation to band the lower-rate orientation only where it "
    "matters — the favourable direction is not fixed and reverses between bay shapes (Section 5.2); and, when extrapolating, a second, structurally distinct "
    "estimate from the Lmax/Lmin screening equation of Section 5.3 (distinct in functional form, though fitted to the "
    "same grid), whose agreement with the load-balancing "
    "proxy sets the reported band and whose divergence is flagged. Because both that equation and the load-balancing "
    "proxy are orientation-symmetric, the tool additionally warns that a strongly rectangular extrapolated bay cannot "
    "be resolved by orientation and should be checked both ways. Every result also carries the cross-software "
    "context of Section 3 — RAM Concept returned on average about 5% less steel than ADAPT Builder, with "
    "individual bays from 16% less to 2% more — so "
    "that even an exactly tabulated grid-node value is not presented as free of modelling uncertainty, and the "
    "quoted offset is reported as the mostly one-sided range it is rather than a symmetric band. An automated "
    "test suite covers grid fidelity, interpolation behaviour, range handling, the dead/live-load interchange "
    "symmetry (median difference 0%, maximum 3.2%) and the derived-insight outputs.")
para(
    "The tool is available as a Python package with a command-line interface "
    "(python3 -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40) and as a dependency-free web calculator that plots "
    "the interpolated curve family for the selected parameters and offers an animated demonstration of the span, "
    "load and concrete-strength effects, at https://kamsheh96.github.io/civil-paper/. Either span may be placed on "
    "the swept axis with the other held, so the X-direction family of Fig. 8 can be read directly rather than only "
    "the Y-direction families of Figs 4–6. "
    "Source code and the extracted grid data: https://github.com/Kamsheh96/civil-paper (software/).")
_qr = doc.add_paragraph(); _qr.alignment = WD_ALIGN_PARAGRAPH.CENTER
_qr.add_run().add_picture(FIG("qr_calculator.png"), width=Inches(0.95))
# The QR code is a print affordance; the HTML edition swaps it for a plain link,
# since a reader already in a browser cannot scan their own screen.
para("Scan to open the web calculator.", size=8, italic=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, kind="qrcap")
figure(FIG("fig_curves_X8_fcu40.png"), 3.1, "Fig. 10. Prestressing steel rate vs. Y-direction span at fcu = 40 MPa, X = 8.0 m; panels by SDL, curves by LL. Same value axis as Fig. 5 (30 MPa): the curves sit slightly lower throughout, so the higher grade lowers the steel rate only marginally.")

# ---------- Appendix B: complete parametric dataset (full page width) ----------
# Generated directly from ptaid/data.json so the tabulated grid stays byte-identical
# to the software's single source of truth. One table per X-span; each cell lists the
# steel rate at fcu = 30 / 35 / 40 MPa, so all 675 values appear across the five tables.
grid = json.load(open(os.path.join(HERE, "..", "software", "ptaid", "data.json")))

appx = doc.add_section(WD_SECTION.CONTINUOUS)
set_columns(appx, 1)
heading(None, "APPENDIX B: COMPLETE PARAMETRIC DATASET")
para(
    "For a fully self-contained record, the entire 675-case grid underlying the design aid curves is tabulated below. "
    "Tables B1–B5 give the required prestressing steel rate (kg/m²) for the five X-direction spans; within each table "
    "the rows are the nine load cases (superimposed dead load SDL / live load LL, in kN/m²) and the columns are the "
    "five Y-direction spans. Each cell lists three values — the rate at fcu = 30 / 35 / 40 MPa — so the marginal "
    "effect of concrete grade is visible directly. Where two load cases with interchanged dead and live loads (for "
    "example 2/3 and 3/2) show identical entries — as they do throughout the X = 8.0 and 9.0 m tables and, to the "
    "tabulated precision, the X = 10.0 m table (five underlying values there differ by at most 0.1%) — this is the "
    "near-symmetric load response of Section 5.2 (the rate responds to the total superimposed load), not a "
    "repeated row. The accompanying software and web calculator reproduce every printed entry to the displayed "
    "two-decimal precision.")

YS = ["6", "7", "8", "9", "10"]
CASES = ["D2L2", "D2L3", "D2L4", "D3L2", "D3L3", "D3L4", "D4L2", "D4L3", "D4L4"]
BCOL_W = [1.05] + [1.24] * 5  # ~7.25 in usable width
for i, xs in enumerate(["6", "7", "8", "9", "10"], start=1):
    caption(f"TABLE B{i}. Prestressing steel rate (kg/m²), X = {xs}.0 m. Cell values are fcu = 30 / 35 / 40 MPa.")
    _brows = []
    for case in CASES:
        _brows.append([f"{case[1]} / {case[3]}"] + [
            " / ".join(f"{grid[xs][case][ys][f]:.2f}" for f in ("30", "35", "40")) for ys in YS])
    rec_table(["SDL / LL", "Y = 6.0", "Y = 7.0", "Y = 8.0", "Y = 9.0", "Y = 10.0"], _brows)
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
            leaf = grid[xs][case][ys]
            trip = " / ".join(f"{leaf[f]:.2f}" for f in ("30", "35", "40"))
            cells_[j].paragraphs[0].add_run(trip)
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

# Reading edition (docs/paper/index.html) — built from the same BLOCKS record, and
# BEFORE add_bookmarks_and_links(): once runs are moved into w:hyperlink elements,
# python-docx's paragraph.text no longer sees them and the HTML would lose the
# linked words.
import render_html
_html_out, _nrefs = render_html.render(
    BLOCKS, _link_spans,
    out_dir=os.path.join(HERE, "..", "docs", "paper"),
    title=TITLE,
    calculator_url="../")
print("saved:", os.path.normpath(_html_out), f"| references: {_nrefs}")

bookmarks = add_bookmarks_and_links(doc)

out = os.path.join(HERE, "CivilEng-PT-slab-design-aids-draft-v2-IEEE.docx")
doc.save(out)
words = sum(len(p.text.split()) for p in doc.paragraphs)
print("saved:", out, "| total words:", words, "| bookmarks:", len(bookmarks))

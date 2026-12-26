#!/usr/bin/env python3
"""Typeset the manuscript as a PDF: docs/paper/PT-flat-slab-design-aids.pdf.

Fed by the same document-order BLOCKS record as the HTML reading edition
(render_html.py), so the two editions cannot drift. The record is rendered into a
print-styled HTML file in a temporary directory, typeset by headless Chromium (node
Playwright, one browser for every typesetting run of a build), then finished with
PyMuPDF: document metadata, the outline shown on opening, corrected link
destinations and annotations (see _finish), and a custom /SourceFingerprint entry in
the Info dictionary. A build whose stamped fingerprint already matches the sources
keeps the existing PDF (render(force=False)), so a no-op rebuild leaves its bytes,
and git, untouched.

Layout reproduces the IEEE-style Word draft the PDF replaces: US Letter; margins
0.75 in top, 1.0 in bottom, 0.625 in left and right; Times-metric serif (Liberation
Serif) at 10 pt on 12 pt leading (every leading a whole number of CSS pixels, so
Chromium spaces lines evenly); single-column title and author block; two columns with a 0.25 in
gap from the abstract through Appendix A; Appendix B in one full-width column (the
.docx used a continuous section break there, recorded in BLOCKS as a "columns"
marker). No CSS hyphenation and no ligatures, so text extracted from the PDF matches
the source exactly. Headings keep with the next block, a figure keeps with its
caption, a table's caption, header row and first two body rows stay together (the
header repeats across breaks), a table that breaks carries at least its last two body
rows over, and its note stays with it; a displayed equation breaks only between its top-level terms, with its number set
flush right, and a lead-in ending in a colon keeps with the equation (or list) it
introduces.

Because a figure cannot split, one that does not fit the rest of a column would
leave a blank column foot; a layout pass (see _search) floats figures a few
paragraphs later or earlier, as a typesetter would, re-typesetting until no such
gap of GAP_MIN_IN or more remains (or the trial budget runs out, which the build
reports). The first page's footer stamps the first 12 hex digits of the source
fingerprint; every other page carries its page number.

Links follow the project convention: cross-references and citation years are
internal (#1155CC, not underlined) and resolve to named destinations whose names are
the shared anchors (sec_5_2, fig_7, tbl_B1, app_A, ref_3); DOIs and URLs are
external (#0563C1, underlined). Headings, captions, paragraphs, list items and table
cells are all linked by the same linker as the reading edition.

Importing this module is cheap and side-effect free (no Chromium, Playwright,
python-docx or PyMuPDF needed), so tests can call source_fingerprint() and
column_gaps().
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PDF_NAME = "PT-flat-slab-design-aids.pdf"
DEFAULT_OUT = os.path.join(ROOT, "docs", "paper", PDF_NAME)

# Page geometry (inches) — the .docx draft's section settings
PAGE_W, PAGE_H = 8.5, 11.0
MARGIN_TOP, MARGIN_BOTTOM, MARGIN_SIDE = 0.75, 1.0, 0.625
TEXT_W = PAGE_W - 2 * MARGIN_SIDE                      # 7.25 in
COL_GAP = 0.25
COL_W = (TEXT_W - COL_GAP) / 2                         # 3.5 in
# body leading (pt): a whole number of CSS px (0.75 pt), see _css
LEADING_PT = 12

# link colours (render_html/_css): internal cross-references/citations, external URLs
LINK_INTERNAL, LINK_EXTERNAL = 0x1155CC, 0x0563C1
# the invisible rule that marks a change from two columns to one (see _css and
# column_gaps): a near-white no other drawing in the paper uses
COLUMN_PROBE_CSS, COLUMN_PROBE_RGB = "#fffffe", (1.0, 1.0, 254 / 255)

# Inputs whose bytes determine the PDF, in a fixed order (repo-relative). The
# figures the manuscript embeds are appended by figure_files().
_TEXT_SOURCES = [
    "paper/build_paper.py",
    "paper/render_html.py",
    "paper/render_pdf.py",
    "paper/pdfprint.py",
    "paper/references.json",
    "software/ptaid/data.json",
    "software/extract_data.py",   # KNOWN_CORRECTIONS: the † marks in Tables B1-B5
]
_FIG_RE = re.compile(r'FIG\(\s*"([^"]+)"\s*\)')


def figure_files():
    """Figure files the manuscript embeds, sorted by name, found WITHOUT running the
    build: every FIG("name") in build_paper.py (figures and the QR code)."""
    with open(os.path.join(HERE, "build_paper.py"), encoding="utf-8") as f:
        names = sorted(set(_FIG_RE.findall(f.read())))
    return [f"paper/figures/{n}" for n in names]


def source_files():
    """Repo-relative paths hashed by source_fingerprint(), in hashing order."""
    return _TEXT_SOURCES + figure_files()


def source_fingerprint():
    """SHA-256 (hex) over the inputs that determine the PDF.

    Text sources are hashed with CRLF/CR normalised to LF, so a Windows checkout
    fingerprints identically; figures are hashed as raw bytes (git never rewrites
    line endings in binary files). Each file contributes its path and its length, so
    a byte cannot migrate between files unnoticed. A missing file hashes as absent
    rather than raising, so a stale or partial checkout fails the currency test
    instead of crashing it.
    """
    h = hashlib.sha256()
    for rel in source_files():
        path = os.path.join(ROOT, rel)
        h.update(rel.encode("utf-8") + b"\0")
        if not os.path.exists(path):
            h.update(b"<missing>\0")
            continue
        with open(path, "rb") as f:
            data = f.read()
        if not rel.endswith(".png"):
            data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        h.update(str(len(data)).encode() + b"\0" + data + b"\0")
    return h.hexdigest()


# ---------------------------------------------------------------------------------
# print stylesheet

def _css(fingerprint):
    stamp = f"Extended edition · source {fingerprint[:12]}"
    return f"""
@page {{
  size: {PAGE_W}in {PAGE_H}in;
  margin: {MARGIN_TOP}in {MARGIN_SIDE}in {MARGIN_BOTTOM}in {MARGIN_SIDE}in;
  @bottom-center {{
    content: counter(page);
    font: 9pt "Liberation Serif", "Times New Roman", serif;
    color: #000;
  }}
}}
@page :first {{
  @bottom-center {{
    content: "{stamp}";
    font: 7pt "Liberation Serif", "Times New Roman", serif;
    color: #777;
  }}
}}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
/* Leading is set in whole CSS pixels (0.75 pt steps): Chromium puts each line box
   on a whole pixel, so a fractional leading (10 pt x 1.15 = 15.33 px) spaced the
   lines unevenly (15, 15, 16 px...). 10 pt type on 12 pt (16 px) as in IEEE
   templates; 9 pt on 10.5 pt (14 px); 8 pt on 9.75 pt (13 px). */
body {{
  margin: 0; background: #fff; color: #000;
  font-family: "Liberation Serif", "Times New Roman", serif;
  font-size: 10pt; line-height: {LEADING_PT}pt;
  text-align: left; hyphens: manual; -webkit-hyphens: manual;
  font-variant-ligatures: none; font-kerning: normal;
  orphans: 2; widows: 2;
}}
* {{ box-sizing: border-box; }}
p {{ margin: 0 0 4pt; }}
a {{ color: #1155CC; text-decoration: none; }}
/* a cross-reference ("Section 5.2", "Fig. 6") never splits across lines */
a[href^="#"] {{ white-space: nowrap; }}
a.ext {{ color: #0563C1; text-decoration: underline; text-decoration-thickness: 0.5pt;
         text-underline-offset: 1pt; overflow-wrap: anywhere; }}
/* a subscript (c_f in the source) must not open up the line spacing */
sub {{ font-size: 70%; line-height: 0; vertical-align: -0.25em; }}

/* masthead: single column */
h1.title {{ font-size: 20pt; font-weight: normal; line-height: 24pt; text-align: center;
           margin: 0 0 12pt; }}
.authors {{ display: grid; grid-template-columns: repeat(3, 1fr); column-gap: 0.15in;
           margin: 0 0 12pt; text-align: center; break-inside: avoid; }}
.authors p {{ margin: 0; font-size: 9pt; font-style: italic; line-height: 10.5pt; }}
.authors p.name {{ font-size: 11pt; font-style: normal; line-height: 13.5pt; margin-bottom: 1pt; }}

/* body: two columns from the abstract through Appendix A, then one */
.cols2 {{ column-count: 2; column-gap: {COL_GAP}in; column-fill: balance; }}
.cols1 {{ column-count: 1; }}
.cols1 + .cols2 {{ margin-top: 6pt; }}
/* where the two-column flow gives way to one column, an invisible full-width 1 px
   rule (colour {COLUMN_PROBE_CSS}) marks the change for column_gaps(): a short
   heading in the one-column part would otherwise read as left-column text. The
   rule stops the section's margin collapsing with its heading's, so both are
   reset: rule + 7.25 pt = the 8 pt the collapsed margins gave before. */
div.colprobe {{ height: 0; margin: 0; padding: 0; border: 0;
                border-top: 0.75pt solid {COLUMN_PROBE_CSS}; }}
.cols2 + .cols1 {{ margin-top: 0; }}
.cols1 > div.colprobe + * {{ margin-top: 7.25pt; }}

p.abstract, p.keywords {{ font-size: 9pt; line-height: 10.5pt; font-style: italic; }}
p.abstract {{ margin-bottom: 6pt; }}
p.keywords {{ margin-bottom: 10pt; }}
.lead {{ font-weight: bold; font-style: italic; }}

h2.h1 {{ font-size: 10pt; font-weight: bold; margin: 8pt 0 6pt; line-height: {LEADING_PT}pt;
         break-after: avoid; page-break-after: avoid; break-inside: avoid; }}
h3.h2 {{ font-size: 10pt; font-weight: normal; font-style: italic; margin: 6pt 0 4pt;
         line-height: {LEADING_PT}pt; break-after: avoid; page-break-after: avoid;
         break-inside: avoid; }}
/* a heading's first paragraph starts with it: no lone heading line at a column foot */
h2.h1 + p, h3.h2 + p, h2.h1 + h3.h2 {{ break-before: avoid; }}

p.center {{ text-align: center; }}
p.italic {{ font-style: italic; }}
p.bold {{ font-weight: bold; }}
p.s8 {{ font-size: 8pt; line-height: 9.75pt; }}
p.s9 {{ font-size: 9pt; line-height: 10.5pt; }}
p.tnote {{ margin: -6pt 0 10pt; break-before: avoid; }}

/* displayed equation: centred, broken only between top-level terms (each term is
   nowrap, so a break never falls inside a parenthesis), lines balanced, and the
   equation number set upright and flush right on the last line */
div.eq {{ display: flex; align-items: flex-end; margin: 4pt 0 6pt; break-inside: avoid;
          break-before: avoid; page-break-before: avoid; }}
/* a lead-in ending in a colon keeps (at least its last lines) with the equation, list
   or table it introduces: a colon never points across a column or page break */
p.leadin {{ break-after: avoid; page-break-after: avoid; }}
div.eq .eqx {{ flex: 1 1 auto; min-width: 0; text-align: center; font-style: italic;
              text-wrap: balance; }}
div.eq .eqn {{ flex: 0 0 auto; padding-left: 8pt; font-style: normal; }}

ul {{ margin: 0 0 4pt; padding-left: 0.25in; list-style: disc; }}
li {{ margin: 0 0 2pt; }}

figure {{ margin: 6pt auto 8pt; text-align: center; break-inside: avoid;
          page-break-inside: avoid; }}
figure img {{ display: block; margin: 0 auto; height: auto; }}
figcaption, .cap {{ font-size: 8pt; font-style: italic; text-align: center;
                   line-height: 9.75pt; }}
figcaption {{ margin-top: 4pt; }}
.qr {{ margin: 4pt auto 8pt; text-align: center; break-inside: avoid; }}
.qr a {{ display: block; width: fit-content; margin: 0 auto 3pt; }}
.qr img {{ display: block; }}
.qr p {{ margin: 0; }}

/* tables: Light Grid style of the .docx, 8 pt, header row repeated across breaks */
table.t {{ border-collapse: collapse; table-layout: fixed; margin: 2pt auto 10pt;
          font-size: 8pt; line-height: 9.75pt; }}
table.t caption {{ caption-side: top; margin: 0 0 3pt; font-size: 8pt;
                  font-style: italic; text-align: center; line-height: 9.75pt; }}
table.t th, table.t td {{ border: 0.5pt solid #4F81BD; padding: 1pt 2pt;
                         vertical-align: top; text-align: left;
                         overflow-wrap: anywhere; }}
table.t thead {{ display: table-header-group; }}
table.t thead th {{ font-weight: bold; border-bottom: 1.5pt solid #4F81BD; }}
table.t tbody tr:nth-child(odd) td {{ background: #DCE6F2; }}
table.t tr {{ break-inside: avoid; page-break-inside: avoid; }}
/* never a caption, or a caption and header row, alone at a column foot: the caption
   keeps with the table and the header with the first two body rows (the header
   repeats where the table continues) */
table.t caption {{ break-after: avoid; page-break-after: avoid; }}
table.t tbody tr:nth-child(-n+2) {{ break-before: avoid; page-break-before: avoid; }}
/* ... and the last body row never continues alone under a repeated header: a table
   that breaks carries at least its last two body rows over */
table.t tbody tr:last-child {{ break-before: avoid; page-break-before: avoid; }}
table.num td, table.num th {{ text-align: center; }}
/* Appendix B (one column): each short table stays on one page */
.cols1 table.t {{ break-inside: avoid; page-break-inside: avoid; }}
.nw {{ white-space: nowrap; }}

/* references: APA 7, flush left with a 0.25 in hanging indent; an entry may split
   across columns like body text (at least two lines on each side), and _finish
   points its link destination at its first line */
ol.refs {{ list-style: none; margin: 0; padding: 0; }}
ol.refs li {{ font-size: 9pt; line-height: 10.5pt; margin: 0 0 4pt; padding-left: 0.25in;
             text-indent: -0.25in; overflow-wrap: anywhere; }}
"""


# ---------------------------------------------------------------------------------
# blocks -> print HTML

def _p_classes(b):
    cls = []
    size = b.get("size", 10)
    if size == 8:
        cls.append("s8")
    elif size == 9:
        cls.append("s9")
    if b.get("italic"):
        cls.append("italic")
    if b.get("bold"):
        cls.append("bold")
    if b.get("center"):
        cls.append("center")
    return cls


def _uri(path):
    return Path(os.path.abspath(path)).as_uri()


def _table(b, caption_html="", caption_id=None, col_cap=COL_W, link=None):
    """A recorded table as HTML. link(text) -> HTML runs the paragraph linker over
    each cell, so cross-references inside cells are links too."""
    link = link or (lambda t: html.escape(t))
    widths = b.get("widths")
    total = sum(widths) if widths else None
    if total and total > col_cap:                  # never wider than the column
        widths = [w * col_cap / total for w in widths]
        total = col_cap
    colgroup = ""
    style = ""
    if widths:
        colgroup = "<colgroup>" + "".join(
            f'<col style="width:{w:.3f}in">' for w in widths) + "</colgroup>"
        style = f' style="width:{total:.3f}in"'
    cap = ""
    if caption_html:
        cid = f' id="{caption_id}"' if caption_id else ""
        cap = f"<caption{cid}>{caption_html}</caption>"
    head = "".join(f"<th>{link(str(h))}</th>" for h in b["headers"])
    rows = "".join("<tr>" + "".join(f"<td>{link(str(c))}</td>" for c in r) + "</tr>"
                   for r in b["rows"])
    # numeric tables (every body cell but the first column holds digits) centre
    numeric = all(re.fullmatch(r"[\d.\s/]+", str(c)) for r in b["rows"] for c in r[1:])
    cls = "t num" if numeric else "t"
    return (f'<table class="{cls}"{style}>{cap}{colgroup}<thead><tr>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table>")


_FLAG_RE = re.compile(r"(?<![\w-])(--[A-Za-z][\w-]*)")


def _nobreak_flags(fragment):
    """Keep command-line options such as --extended on one line.

    Chromium may break after a hyphen, which split "--extended" into "-" / "-extended"
    and printed "--x 9 ... --" / "fcu 40". Only text between tags is touched.
    """
    parts = re.split(r"(<[^>]+>)", fragment)
    return "".join(x if x.startswith("<") else _FLAG_RE.sub(r'<span class="nw">\1</span>', x)
                   for x in parts)


_EQ_NUMBER = re.compile(r"^(.*?)\s*\((\d+)\)\s*$", re.S)


def _eq_terms(expr):
    """Split a displayed equation at its top-level binary + and − (each written with
    a space on both sides), never inside parentheses or brackets; each operator
    starts the term it introduces."""
    terms, depth, start = [], 0, 0
    for i, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif (depth == 0 and ch in "+−" and 0 < i < len(expr) - 1
              and expr[i - 1] == " " and expr[i + 1] == " "):
            terms.append(expr[start:i].strip())
            start = i
    terms.append(expr[start:].strip())
    return [t for t in terms if t]


def _eq_html(text, link):
    m = _EQ_NUMBER.match(text)
    expr, num = (m.group(1), m.group(2)) if m else (text, None)
    body = " ".join(f'<span class="nw">{link(t)}</span>' for t in _eq_terms(expr))
    number = f'<span class="eqn">({num})</span>' if num else ""
    return f'<div class="eq"><span class="eqx">{body}</span>{number}</div>'


_FIG_HREF = re.compile(r'href="#(fig_[^"]+)"')


def _items(blocks, link_spans):
    """BLOCKS -> a flat list of layout items.

    Each item is a dict: html; float (a figure, which the layout pass may move a few
    items later or earlier, as a typesetter floats it); barrier (a column change or
    unnumbered back-matter heading, which no figure is moved past); heading; glue (a
    lead-in ending in a colon, or a displayed equation: no figure may separate it
    from what follows); cites (figure anchors it links to); imgs (ids of the images
    it draws, in order, used to map PDF images back to figures).
    """
    import render_html as rh

    anchors, _ = rh.collect_anchors(blocks)

    def L(text, own=None, urls_only=False):
        return _nobreak_flags(rh._linkify(text, link_spans, anchors, own, urls_only))

    items, ncols = [], 1

    def add(h, float_=False, barrier=False, imgs=(), heading=False, glue=False):
        items.append({"html": h, "float": float_, "barrier": barrier, "imgs": list(imgs),
                      "heading": heading, "glue": glue})

    add('<div class="cols1">', barrier=True)
    i = 0
    while i < len(blocks):
        b = blocks[i]
        kind, text = b["kind"], rh._text_of(b)
        a = rh.anchor_for(kind, text)
        cap_w = COL_W if ncols == 2 else TEXT_W

        if kind == "columns":
            probe = '<div class="colprobe" aria-hidden="true"></div>' if ncols == 2 and b["n"] == 1 else ""
            ncols = b["n"]
            add(f'</div><div class="cols{2 if ncols == 2 else 1}">{probe}', barrier=True)
        elif kind == "title":
            add(f'<h1 class="title">{html.escape(text)}</h1>')
        elif kind == "authors":
            cells = []
            for nm, aff, mail in b["authors"]:
                lines = "".join(f"<p>{html.escape(x)}</p>" for x in aff.split("\n") + [mail])
                cells.append(f'<div><p class="name">{html.escape(nm)}</p>{lines}</div>')
            add(f'<div class="authors">{"".join(cells)}</div>')
        elif kind == "h1":
            aid = f' id="{a}"' if a else ""
            numbered = bool(a) and a.startswith("sec_")
            add(f'<h2 class="h1"{aid}>{L(text, own=a)}</h2>', barrier=not numbered,
                heading=True)
        elif kind == "h2":
            aid = f' id="{a}"' if a else ""
            add(f'<h3 class="h2"{aid}>{L(text, own=a)}</h3>', heading=True)
        elif kind == "p":
            if text.strip():
                m = re.match(r"^(Abstract|Keywords)—\s*", text)
                if m:
                    cls = m.group(1).lower()
                    add(f'<p class="{cls}"><span class="lead">{m.group(1)}—</span> '
                        f"{L(text[m.end():])}</p>")
                elif b.get("center") and b.get("italic") and b.get("size", 10) == 10:
                    add(_eq_html(text, L), glue=True)           # the displayed equation
                else:
                    cls = _p_classes(b)
                    leadin = text.rstrip().endswith(":")
                    note = b.get("size", 10) < 10 and items and items[-1]["html"].startswith("<table")
                    if note:
                        cls.append("tnote")           # a table's note stays with the table
                    elif leadin:
                        cls.append("leadin")          # kept with what it introduces (CSS)
                    c = f' class="{" ".join(cls)}"' if cls else ""
                    if note:
                        items[-1]["html"] += f"<p{c}>{L(text)}</p>"
                    else:
                        add(f"<p{c}>{L(text)}</p>", glue=leadin)
        elif kind == "fig":
            cap = b["cap"]
            fid = rh.anchor_for("cap", cap)
            w = min(float(b.get("width_in") or cap_w), cap_w)
            lead = cap.split(". ", 1)[0]
            add(f'<figure{f" id={chr(34)}{fid}{chr(34)}" if fid else ""} style="width:{w:.3f}in">'
                f'<img src="{_uri(b["path"])}" style="width:{w:.3f}in" '
                f'alt="{html.escape(lead, quote=True)}">'
                f"<figcaption>{L(cap, own=fid)}</figcaption></figure>",
                float_=True, imgs=[fid or b["path"]])
        elif kind == "qr":
            w = float(b.get("width_in") or 0.95)
            capt = ""
            if i + 1 < len(blocks) and blocks[i + 1]["kind"] == "qrcap":
                capt = f'<p class="cap">{html.escape(rh._text_of(blocks[i + 1]))}</p>'
                i += 1
            url = html.escape(b["url"], quote=True)
            add(f'<div class="qr"><a href="{url}"><img src="{_uri(b["path"])}" '
                f'style="width:{w:.3f}in" alt="QR code: {url}"></a>{capt}</div>', imgs=["qr"])
        elif kind == "qrcap":                        # a caption without its image
            add(f'<p class="cap">{html.escape(text)}</p>')
        elif kind == "cap":
            if i + 1 < len(blocks) and blocks[i + 1]["kind"] == "table":
                # a caption joins its table (<caption>), so the two cannot separate
                add(_table(blocks[i + 1], L(text, own=a), a, cap_w, link=L))
                i += 1
            else:
                aid = f' id="{a}"' if a else ""
                add(f'<p class="cap"{aid}>{L(text, own=a)}</p>')
        elif kind == "ul":
            add("<ul>" + "".join(f"<li>{L(x)}</li>" for x in b["items"]) + "</ul>")
        elif kind == "table":
            add(_table(b, col_cap=cap_w, link=L))
        elif kind == "ref":
            rid = f"ref_{b['idx']}"
            li = f'<li id="{rid}">{L(text, own=rid, urls_only=True)}</li>'
            if items and items[-1]["html"].startswith('<ol class="refs">'):
                items[-1]["html"] += li
            else:
                add('<ol class="refs">' + li)
        i += 1
    for it in items:
        if it["html"].startswith('<ol class="refs">'):
            it["html"] += "</ol>"
        it["cites"] = set() if it["float"] else set(_FIG_HREF.findall(it["html"]))
    add("</div>", barrier=True)
    items[-1]["cites"] = set()
    return items


def _slots(items, moves):
    """Where each figure goes: the number of non-figure items placed before it.

    A figure's source slot is moved by moves[k] (figure index -> signed item count)
    and then constrained, so every arrangement the layout pass tries is acceptable
    typesetting: it never crosses a barrier (column change, back-matter heading);
    figures keep their relative order; a figure never lands before the paragraph
    that first cites it (it may sit directly above it; one first cited in an earlier
    section may rise to the start of its own, and one not cited before its source
    slot never rises above it); and it never lands right after a heading, a colon
    lead-in or a displayed equation (it is pushed past the item that must follow
    those).
    """
    rest = [it for it in items if not it["float"]]
    floats, n = [], 0
    for it in items:
        if it["float"]:
            floats.append((n, it))
        else:
            n += 1
    barriers = [j for j, it in enumerate(rest) if it["barrier"]]
    slots, prev = [], 0
    for k, (s0, it) in enumerate(floats):
        lo = max([j + 1 for j in barriers if j < s0] or [0])
        hi = min([j for j in barriers if j >= s0] or [len(rest)])
        fid = it["imgs"][0] if it["imgs"] else None
        cite = next((j for j in range(len(rest)) if fid in rest[j]["cites"]), None)
        if cite is not None and cite < lo:
            earliest = lo            # first cited in an earlier section (Fig. A1)
        elif cite is not None and cite < hi:
            earliest = max(lo, min(s0, cite))
        else:
            earliest = s0            # uncited, or first cited further on
        s = min(max(s0 + moves.get(k, 0), earliest), hi)
        s = max(s, prev)
        while 0 < s < hi and (rest[s - 1]["heading"] or rest[s - 1]["glue"]):
            s += 1
        slots.append(s)
        prev = s
    return slots


def _assemble(items, moves=None):
    """Join the items with figure k at the slot _slots() gives it.

    Returns (body_html, image_ids in document order, slots).
    """
    slots = _slots(items, moves or {})
    rest = [it for it in items if not it["float"]]
    floats = [it for it in items if it["float"]]
    out, order, f = [], [], 0
    for j in range(len(rest) + 1):
        while f < len(floats) and slots[f] == j:
            out.append(floats[f]["html"])
            order.extend(floats[f]["imgs"])
            f += 1
        if j < len(rest):
            out.append(rest[j]["html"])
            order.extend(rest[j]["imgs"])
    return "".join(out), order, slots


def _page_html(body, title, fingerprint):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>{_css(fingerprint)}</style>
</head>
<body>
{body}
</body>
</html>
"""


def build_html(blocks, link_spans, title, fingerprint, moves=None):
    """The print HTML for BLOCKS (anchor rules and linkifier shared with render_html)."""
    body, _, _ = _assemble(_items(blocks, link_spans), moves)
    return _page_html(body, title, fingerprint)


# ---------------------------------------------------------------------------------
# typesetting: one Playwright browser prints every trial of a build, several at once

_BATCH_DRIVER = r"""
const [, jobsPath, exe, conc] = process.argv;
const fs = require('fs');
let pw;
try { pw = require('playwright'); } catch (e) { console.error('NO_PLAYWRIGHT'); process.exit(3); }
(async () => {
  const jobs = JSON.parse(fs.readFileSync(jobsPath, 'utf8'));
  const browser = await pw.chromium.launch(exe ? { executablePath: exe } : {});
  let next = 0;
  async function worker() {
    const page = await browser.newPage();
    await page.emulateMedia({ media: 'print' });
    while (next < jobs.length) {
      const j = jobs[next++];
      await page.goto('file://' + j.src, { waitUntil: 'load' });
      await page.evaluate(() => document.fonts.ready);
      await page.pdf({ path: j.dst, preferCSSPageSize: true, printBackground: true,
                       outline: true, tagged: true, displayHeaderFooter: false });
    }
    await page.close();
  }
  await Promise.all(Array.from({ length: Math.max(1, +conc || 1) }, worker));
  await browser.close();
})().catch(e => { console.error(String(e)); process.exit(1); });
"""

_NEEDS_PLAYWRIGHT = (
    "The paper PDF needs headless Chromium driven by the node 'playwright' package "
    "(it writes the PDF outline, which the plain Chromium command line cannot). "
    "Install it with `npm i -g playwright` (and a browser: `npx playwright install "
    "chromium`, or point PTAID_CHROME at an installed Chrome/Chromium); see "
    "paper/pdfprint.py.")


def _print_many(pairs, workers=min(4, os.cpu_count() or 1)):
    """Typeset each (html_path, pdf_path) pair with one Playwright browser."""
    import pdfprint

    node = shutil.which("node")
    if not node:
        raise RuntimeError("node not found. " + _NEEDS_PLAYWRIGHT)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump([{"src": os.path.abspath(s), "dst": os.path.abspath(d)} for s, d in pairs], f)
        jobs = f.name
    try:
        r = subprocess.run([node, "-e", _BATCH_DRIVER, jobs, pdfprint.chrome_path() or "",
                            str(min(workers, len(pairs)))],
                           capture_output=True, text=True, env=pdfprint._node_env(),
                           timeout=120 + 30 * len(pairs))
    finally:
        os.unlink(jobs)
    if r.returncode == 3:
        raise RuntimeError("Playwright is not installed. " + _NEEDS_PLAYWRIGHT)
    if r.returncode != 0:
        raise RuntimeError("Chromium (Playwright) print failed: " + r.stderr[-800:])


# ---------------------------------------------------------------------------------
# layout pass: float figures out of the way of column gaps
#
# A figure (with its caption) cannot split, so when it does not fit in the rest of a
# column it moves to the next one and leaves a gap; in the Word draft the same rule
# (keep with next) left pages half empty. A typesetter floats such a figure instead:
# the text around it fills the gap. Chromium has no page floats, so this pass does it
# by measurement: it typesets, measures every blank column foot of GAP_MIN_IN or
# more, moves figures up to MAX_DEFER items later or MAX_UP items earlier (within the
# constraints of _slots) and re-typesets. It is a coordinate descent in two phases.
# Phase 1 removes "offenders", gaps whose next column opens with a figure: it visits
# the figure that opens such a column and the one before it, in document order,
# typesets every allowed position of that figure in one batch and keeps the best if
# it lowers (pages, sum of squared offender gaps). Phase 2 polishes against every
# gap, whatever caused it (a heading kept with its first lines, too): it visits the
# figures near each remaining gap and keeps a position only if it lowers (pages, sum
# of squared gaps over all columns), so a move that merely pushes a gap elsewhere is
# not progress; where single moves stall, two neighbouring figures near a remaining
# gap are moved together. Squaring makes one large gap count for more than two small
# ones. Phases end when a sweep changes nothing; the whole pass stops after MAX_TRIALS
# typesettings. If the best layout still has a gap of GAP_FAIL_IN or more before a
# figure, a rescue step (its own budget of RESCUE_TRIALS) tries the figures beside
# that gap up to RESCUE_STEPS items beyond MAX_DEFER/MAX_UP, one at a time, and polishes
# again (single and pair moves; pair moves nearest the current placement are typeset
# first) from any improvement: a wide limit for every figure throws the descent off
# course, but the one figure that needs it (a 4.1 in curve figure one paragraph short
# of filling a column) must be allowed it. If a rejected gap still remains, a ripple
# step (its own budget of RIPPLE_TRIALS) defers the figure behind it by one to
# RIPPLE_STARTS items and chases the gap downstream: deferring a figure lets the text
# fill the column but usually opens a gap before the next figure, so the descent, which
# takes only moves that improve the score at once, never follows; the ripple moves the
# figure behind each new rejected gap in turn (up to RIPPLE_DEPTH figures, each then
# held), taking the best position at every step even if the layout is worse for now;
# a layout it reaches without a rejected gap is then polished (RIPPLE_POLISH_TRIALS).
# Of everything typeset, a layout without
# such a gap is preferred, then the fewest pages, the smallest all-gap score and the
# fewest moved items. Remaining offenders are reported
# (render.last_layout["residual"]) and printed as a warning by the build;
# test_paper_pdf fails on any gap of GAP_FAIL_IN or more before a figure.

GAP_MIN_IN = 0.5
GAP_FAIL_IN = 1.0
MAX_DEFER = 4
MAX_UP = 3
MAX_TRIALS = 240
RESCUE_STEPS = 3
RESCUE_TRIALS = 24
RIPPLE_STARTS = 3
RIPPLE_DEPTH = 4
RIPPLE_TRIALS = 160
RIPPLE_POLISH_TRIALS = 60


def _column_probes(page):
    """Top edges (pt) of the invisible rules that mark a change from two columns to
    one (div.colprobe): drawings in COLUMN_PROBE_RGB, nearly as wide as the text
    block and at most 2 pt high."""
    ys = []
    for d in page.get_drawings():
        rgb = d.get("fill") or d.get("color")
        r = d["rect"]
        if (rgb and all(abs(a - b) < 0.002 for a, b in zip(rgb, COLUMN_PROBE_RGB))
                and r.width > 0.9 * TEXT_W * 72 and r.height <= 2):
            ys.append(r.y0)
    return ys


def column_gaps(pdf_path):
    """Per-column layout of a typeset PDF, in reading order.

    Returns (columns, image_count). Each column is a dict {page, col, bottom_gap (pt
    of blank column foot), first_image (index, in reading order, of the image that
    opens the column, or None), images (indices of the images in it), empty (no
    column entry at all)}. Columns are
    the halves of the text block. Full width are: an entry spanning both halves
    (masthead, Appendix B paragraphs and tables), and everything at or below the
    rule that marks the change to one column (_column_probes), such as a heading
    short enough to sit in the left half. A column's foot is measured down to the
    next full-width entry below it (that rule, where there is one), else to the
    bottom margin. An empty half beside a filled one (an unsplittable figure that
    ended the two-column part alone, with nothing to balance it) is blank from the
    top of the column area (below any full-width entry above the filled half) down
    to that limit, and counts as one gap of that height; a page with neither half
    filled (all full width) has no column gaps.
    """
    import pymupdf

    bot_lim = (PAGE_H - MARGIN_BOTTOM) * 72
    mid = PAGE_W * 72 / 2
    cols, img_k = [], 0
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            entries = []                     # (y0, y1, x0, x1, image_index or None)
            for b in page.get_text("blocks"):
                x0, y0, x1, y1 = b[:4]
                if y0 < bot_lim - 1 and b[4].strip():
                    entries.append((y0, y1, x0, x1, None))
            imgs = sorted(page.get_image_info(),
                          key=lambda d: (0 if (d["bbox"][0] + d["bbox"][2]) / 2 < mid else 1,
                                         d["bbox"][1]))
            for d in imgs:
                x0, y0, x1, y1 = d["bbox"]
                entries.append((y0, y1, x0, x1, img_k))
                img_k += 1
            probes = _column_probes(page)
            one_col = min(probes) if probes else None
            full = [e for e in entries if (e[2] < mid - 9 and e[3] > mid + 9)
                    or (one_col is not None and e[0] >= one_col - 1)]
            if one_col is not None:
                full.append((one_col, one_col, MARGIN_SIDE * 72,
                             (PAGE_W - MARGIN_SIDE) * 72, None))
            for c in (0, 1):
                mine = [e for e in entries if e not in full and
                        ((e[2] + e[3]) / 2 < mid) == (c == 0)]
                if not mine:
                    other = [e for e in entries if e not in full and
                             ((e[2] + e[3]) / 2 < mid) != (c == 0)]
                    gap = 0.0
                    if other:                # blank beside a filled half: all of it is a gap
                        start = min(e[0] for e in other)
                        top = max([e[1] for e in full if e[1] <= start + 1] or [MARGIN_TOP * 72])
                        below = [e[0] for e in full if e[0] >= top - 1 and e[1] > top]
                        gap = max(0.0, (min(below) if below else bot_lim) - top)
                    cols.append({"page": page.number, "col": c, "bottom_gap": gap,
                                 "first_image": None, "images": [], "empty": True})
                    continue
                last = max(e[1] for e in mine)
                below = [e[0] for e in full if e[0] >= last - 1]
                limit = min(below) if below else bot_lim
                first = min(mine, key=lambda e: e[0])
                cols.append({"page": page.number, "col": c,
                             "bottom_gap": max(0.0, limit - last), "first_image": first[4],
                             "images": sorted(e[4] for e in mine if e[4] is not None),
                             "empty": False})
    return cols, img_k


def _layout_report(pdf_path, image_ids):
    """Measure column gaps: {pages, offenders, gaps}.

    gaps: every blank column foot of GAP_MIN_IN or more, as (gap_pt, figures near
    it), whatever caused it; offenders: those whose next column opens with a figure,
    as (figure_no, gap_pt). "Near" means in the gapped column, the two after it or
    the one before it, plus the last figure placed before it. PDF images are matched
    to image_ids (the assembled document's images, in order) by reading order: page,
    then column, then height. If the counts disagree the mapping cannot be trusted:
    no figures are named (the pass then leaves the layout as Chromium set it).
    """
    import pymupdf

    figure_no, n = {}, 0                     # image index -> figure number (floats only)
    for k, iid in enumerate(image_ids):
        if iid != "qr":
            figure_no[k] = n
            n += 1
    cols, nimg = column_gaps(pdf_path)
    with pymupdf.open(pdf_path) as doc:
        pages = doc.page_count
    trusted = nimg == len(image_ids)
    figs_in = [[figure_no[i] for i in c["images"] if i in figure_no] if trusted else []
               for c in cols]
    offenders, gaps = [], []
    for j in range(len(cols) - 1):
        gap, nxt = cols[j]["bottom_gap"], cols[j + 1]["first_image"]
        if gap < GAP_MIN_IN * 72:
            continue
        near = {f for c in range(max(0, j - 1), min(len(cols), j + 3)) for f in figs_in[c]}
        before = [f for c in range(j + 1) for f in figs_in[c]]
        if before:
            near.add(before[-1])
        gaps.append((gap, sorted(near)))
        if trusted and nxt is not None and nxt in figure_no:
            offenders.append((figure_no[nxt], gap))
    return {"pages": pages, "offenders": offenders, "gaps": gaps}


def _sumsq(gaps_pt):
    return round(sum((g / 72) ** 2 for g in gaps_pt), 3)


def _score_offenders(t):
    return (t["pages"], _sumsq(g for _, g in t["offenders"]))


def _score_all(t):
    return (t["pages"], _sumsq(g for g, _ in t["gaps"]))


def _fails(t):
    """1 if a blank column foot of GAP_FAIL_IN or more precedes a figure, else 0."""
    return int(any(g >= GAP_FAIL_IN * 72 for _, g in t["offenders"]))


def _search(items, typeset_batch):
    """The figure-float pass (see the block comment above). Returns the best trial."""
    nfig = sum(it["float"] for it in items)
    seen = {}                                # slot vector -> trial (typeset once)

    def trials_for(moves_list, limit=MAX_TRIALS):
        todo, keys = [], []
        for m in moves_list:
            key = tuple(_slots(items, m))
            keys.append(key)
            if key not in seen and key not in [tuple(_slots(items, t)) for t in todo]:
                todo.append(m)
        budget = limit - len(seen)
        todo = todo[:max(0, budget)]
        for t in (typeset_batch(todo) if todo else []):
            seen[tuple(_slots(items, t["moves"]))] = t
        return [seen[k] for k in dict.fromkeys(keys) if k in seen]

    def displacement(t):
        return sum(abs(v) for v in t["moves"].values())

    def hot_offenders(t):
        return {g for f, _ in t["offenders"] for g in (f - 1, f) if 0 <= g < nfig}

    def hot_gaps(t):
        return {f for _, near in t["gaps"] for f in near} | hot_offenders(t)

    def descend(best, score, hot, cap=MAX_TRIALS):
        changed = True
        while changed and hot(best) and len(seen) < cap:
            changed = False
            for f in range(nfig):
                if f not in hot(best) or len(seen) >= cap:
                    continue
                cands = [{a: v for a, v in {**best["moves"], f: k}.items() if v}
                         for k in range(-MAX_UP, MAX_DEFER + 1)]
                # ties go to the position nearest the source order
                champion = min(trials_for(cands, limit=cap), key=lambda t: (score(t), displacement(t)))
                if score(champion) < score(best):
                    best, changed = champion, True
        return best

    def pairs(best, cap=MAX_TRIALS):
        """Move two neighbouring figures near a remaining gap together (two figures
        set at one source position, such as Figs 1-2, often have to part ways)."""
        for _, near in list(best["gaps"]):
            for f in near:
                if f + 1 not in near or len(seen) >= cap:
                    continue
                c1, c2 = best["moves"].get(f, 0), best["moves"].get(f + 1, 0)
                # nearest the current placement first, so a short budget still covers the
                # small joint moves that usually close the gap
                ks = sorted(((k1, k2) for k1 in range(-MAX_UP, MAX_DEFER + 1)
                             for k2 in range(-MAX_UP, MAX_DEFER + 1)),
                            key=lambda k: (abs(k[0] - c1) + abs(k[1] - c2), k))
                cands = [{a: v for a, v in {**best["moves"], f: k1, f + 1: k2}.items() if v}
                         for k1, k2 in ks]
                champion = min(trials_for(cands, limit=cap), key=lambda t: (_score_all(t), displacement(t)))
                if _score_all(champion) < _score_all(best):
                    return champion
        return None

    def final_key(t):
        # a gap the test rejects (GAP_FAIL_IN before a figure) rules a layout out
        # first; then the fewest pages, the smallest all-gap score, the fewest moves
        return (_fails(t), _score_all(t), displacement(t))

    def rescue(best):
        """Figures beside a rejected gap, moved up to RESCUE_STEPS items beyond the
        usual limits, one at a time. Returns an improved trial or None."""
        failing = {f for f, g in best["offenders"] if g >= GAP_FAIL_IN * 72}
        hot = sorted({g for f in failing for g in (f - 1, f) if 0 <= g < nfig})
        steps = (list(range(MAX_DEFER + 1, MAX_DEFER + 1 + RESCUE_STEPS))
                 + list(range(-MAX_UP - RESCUE_STEPS, -MAX_UP)))
        cands = [{a: v for a, v in {**best["moves"], f: k}.items() if v}
                 for f in hot for k in steps]
        tried = trials_for(cands, limit=len(seen) + RESCUE_TRIALS)
        champion = min(tried, key=final_key, default=None)
        return champion if champion and final_key(champion)[:2] < final_key(best)[:2] else None

    def polish(best, cap=MAX_TRIALS):
        """Phase 2 and the pair moves, until neither improves the all-gap score."""
        best = descend(best, _score_all, hot_gaps, cap)
        while best["gaps"] and len(seen) < cap:
            better = pairs(best, cap)
            if better is None:
                break
            best = descend(better, _score_all, hot_gaps, cap)
        return best

    best = trials_for([{}])[0]
    best = descend(best, _score_offenders, hot_offenders)
    best = polish(best)
    def ripple(best):
        """Chase a rejected gap downstream (see the block comment above). Returns the
        best trial reached without a rejected gap, or None."""
        cap = len(seen) + RIPPLE_TRIALS
        span = range(-MAX_UP - RESCUE_STEPS, MAX_DEFER + RESCUE_STEPS + 1)

        def failing(t):
            return sorted(f for f, g in t["offenders"] if g >= GAP_FAIL_IN * 72)

        f0 = failing(best)[0]
        starts = [{a: v for a, v in {**best["moves"], f0: best["moves"].get(f0, 0) + d}.items() if v}
                  for d in range(1, RIPPLE_STARTS + 1)]
        found = []
        for start in trials_for(starts, limit=cap):
            if start is best:        # the deferral was clamped back to the same slots
                continue
            cur, held = start, {f0}
            for _ in range(RIPPLE_DEPTH):
                bad = [f for f in failing(cur) if f not in held]
                if not failing(cur):
                    found.append(cur)
                    break
                if not bad or len(seen) >= cap:
                    break
                f = bad[0]
                cands = [{a: v for a, v in {**cur["moves"], f: k}.items() if v} for k in span]
                tried = [t for t in trials_for(cands, limit=cap) if t is not cur]
                if not tried:
                    break
                cur, held = min(tried, key=final_key), held | {f}
            else:
                if not failing(cur):
                    found.append(cur)
        return min(found, key=final_key, default=None)

    best = min(seen.values(), key=final_key)
    if _fails(best):
        rescued = rescue(best)
        if rescued is not None:
            polish(rescued)          # a rescued layout gets the pair moves too
    best = min(seen.values(), key=final_key)
    if _fails(best):
        rippled = ripple(best)
        if rippled is not None:      # its own polishing budget: the main one is spent by now
            polish(rippled, cap=len(seen) + RIPPLE_POLISH_TRIALS)
    best = min(seen.values(), key=final_key)
    best["runs"] = len(seen)
    return best


# ---------------------------------------------------------------------------------
# render

def render(blocks, link_spans, out_pdf=DEFAULT_OUT, title="", keep_html=None,
           optimize=True, force=False):
    """Typeset BLOCKS to out_pdf. Returns (pdf_path, page_count, fingerprint).

    force: typeset even if out_pdf already carries the current source fingerprint
    (by default such a PDF is kept as it is, so a no-op rebuild does not churn its
    bytes; use force after a Chromium or font upgrade).
    optimize: run the figure-float layout pass (several typesetting runs).
    keep_html: optional path (or the PAPER_PDF_KEEP_HTML environment variable) to
    keep a copy of the final print HTML for debugging; never written by default.
    Raises RuntimeError if Chromium/Playwright is missing; out_pdf is then untouched.
    """
    keep_html = keep_html or os.environ.get("PAPER_PDF_KEEP_HTML")
    fingerprint = source_fingerprint()
    if not force and os.path.exists(out_pdf) and read_fingerprint(out_pdf) == fingerprint:
        import pymupdf
        with pymupdf.open(out_pdf) as doc:
            n = doc.page_count
        render.last_layout = {"up_to_date": True,
                              "note": "PDF already built from these sources; kept as is "
                                      "(force=True / --force to re-typeset)"}
        return out_pdf, n, fingerprint

    items = _items(blocks, link_spans)
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf)), exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="paper-pdf-")
    count = [0]

    def typeset_batch(moves_list):
        trials, pairs = [], []
        for moves in moves_list:
            count[0] += 1
            body, order, slots = _assemble(items, moves)
            src = os.path.join(tmpdir, f"paper{count[0]}.html")
            raw = os.path.join(tmpdir, f"raw{count[0]}.pdf")
            with open(src, "w", encoding="utf-8") as f:
                f.write(_page_html(body, title, fingerprint))
            pairs.append((src, raw))
            trials.append({"moves": dict(moves), "src": src, "raw": raw, "order": order})
        _print_many(pairs)
        for t in trials:
            t.update(_layout_report(t["raw"], t["order"]))
        return trials

    try:
        best = _search(items, typeset_batch) if optimize else typeset_batch([{}])[0]
        if keep_html:
            shutil.copyfile(best["src"], keep_html)
        with open(best["src"], encoding="utf-8") as f:
            page_html = f.read()
        n, links = _finish(best["raw"], out_pdf, _metadata(blocks, title), fingerprint,
                           title, _expected_links(page_html), _dest_probes(page_html))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    floats = [it["imgs"][0] for it in items if it["float"]]
    render.last_layout = {
        "typesetting_runs": best.get("runs", 1),
        "figures_moved": {floats[k]: v for k, v in sorted(best["moves"].items())},
        "residual": [(floats[f], round(g / 72, 2)) for f, g in best["offenders"]],
        "links": links}
    return out_pdf, n, fingerprint


# ---------------------------------------------------------------------------------
# finishing (PyMuPDF)

def _metadata(blocks, title):
    import render_html as rh
    authors, keywords = [], ""
    for b in blocks:
        if b["kind"] == "authors":
            authors = [nm for nm, _, _ in b["authors"]]
        elif b["kind"] == "p":
            t = rh._text_of(b)
            if t.startswith("Keywords—"):
                keywords = t.split("—", 1)[1].strip()
    return {"title": title, "author": ", ".join(authors), "subject": rh.DESCRIPTION,
            "keywords": keywords, "creator": "paper/build_paper.py (render_pdf.py, Chromium)"}


_A_RE = re.compile(r'<a\b([^>]*)>(.*?)</a>', re.S)


def _expected_links(page_html):
    """Every link of the print HTML in document order: [(text, target, internal)]."""
    out = []
    for attrs, inner in _A_RE.findall(page_html[page_html.index("<body"):]):
        m = re.search(r'href="([^"]*)"', attrs)
        if not m:
            continue
        href = html.unescape(m.group(1))
        text = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        if href.startswith("#"):
            out.append((text, href[1:], True))
        elif text:
            out.append((text, href, False))
    return out


_ID_RE = re.compile(r'<(h[1-6]|caption|li|figure|p)\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</\1>', re.S)


def _dest_probes(page_html):
    """For each element id of the print HTML, the text a link to it should land on:
    {id: first words of the heading, table caption or reference entry}, or None for
    a figure (its destination is the image's top edge)."""
    probes = {}
    for tag, eid, inner in _ID_RE.findall(page_html[page_html.index("<body"):]):
        if tag == "figure":
            probes[eid] = None
            continue
        inner = re.sub(r"<figcaption.*", "", inner, flags=re.S)
        probes[eid] = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
    return probes


def _probe_words(text, nchar=34):
    """The first words of text (at most about nchar characters): enough to be unique
    on a page, short enough to sit on the element's first line."""
    words, out = text.split(), []
    for w in words:
        if out and len(" ".join(out + [w])) > nchar:
            break
        out.append(w)
    return " ".join(out)


def _fix_destinations(doc, probes):
    """Put every named destination on its target.

    Chromium writes each /XYZ left top in content-box coordinates: measured from the
    top-left of the area inside the @page margins, but stored as if that corner were
    the page's, so every link landed 0.75 in above and 0.625 in left of its target.
    They are shifted by the margins. Then each destination with a text target
    (probes) is checked against the page: if the first words of its heading, table
    caption or reference entry do not start at that point (an element fragmented
    across columns, such as a reference entry continuing in the next column, is
    placed at the top of the page by Chromium), it is moved to where they do.
    Returns (rewritten, relocated, unresolved names).
    """
    import pymupdf

    cat = doc.pdf_catalog()
    kind, ref = doc.xref_get_key(cat, "Dests")
    if kind != "xref":
        return 0, 0, []
    dx = int(ref.split()[0])
    page_no = {doc[i].xref: i for i in range(doc.page_count)}
    xyz = re.compile(r"\[\s*(\d+)\s+0\s+R\s*/XYZ\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+|null)\s*\]")
    h = PAGE_H * 72
    n, moved, unresolved = 0, 0, []
    for name in doc.xref_get_keys(dx):
        kind, val = doc.xref_get_key(dx, name)
        m = xyz.fullmatch(val.strip()) if kind == "array" else None
        if not m or int(m.group(1)) not in page_no:
            continue
        pno = page_no[int(m.group(1))]
        left = min(max(float(m.group(2)) + MARGIN_SIDE * 72, 0.0), PAGE_W * 72)
        top = min(max(float(m.group(3)) - MARGIN_TOP * 72, 0.0), h)
        probe = probes.get(name)
        if probe:
            want = _probe_words(probe)
            if not _text_starts_at(doc[pno], left, h - top, want):
                hit = None
                for q in (pno, pno + 1):
                    if q >= doc.page_count:
                        break
                    rects = doc[q].search_for(want)
                    if rects:
                        # the occurrence nearest the point Chromium gave
                        r = min(rects, key=lambda r: (q != pno, abs(r.y0 - (h - top))))
                        hit = (q, r)
                        break
                if hit:
                    pno, left, top = hit[0], hit[1].x0, h - hit[1].y0
                    moved += 1
                else:
                    unresolved.append(name)
        doc.xref_set_key(dx, name, f"[{doc[pno].xref} 0 R /XYZ {left:g} {top:g} {m.group(4)}]")
        n += 1
    return n, moved, unresolved


def _text_starts_at(page, x, y, want, tol=4.0):
    """True if the text at top-left point (x, y) of page begins with want (whitespace
    ignored): read from a one-line box that starts at the point and runs to the end
    of its column (a point in the left half reads the left column only)."""
    import pymupdf
    mid = PAGE_W * 72 / 2
    right = mid - 2 if x < mid - 9 else PAGE_W * 72 - MARGIN_SIDE * 72 + 2
    box = pymupdf.Rect(x - tol, y - tol, right, y + 12)
    got = re.sub(r"\s+", "", page.get_textbox(box))
    return got.startswith(re.sub(r"\s+", "", want)[:28])


def _link_spans_of(doc):
    """Link-coloured text spans in content-stream (= document) order:
    [(page_no, Rect, text, colour)]."""
    import pymupdf
    spans = []
    for page in doc:
        for b in page.get_text("dict", sort=False)["blocks"]:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    if s["color"] in (LINK_INTERNAL, LINK_EXTERNAL) and s["text"].strip():
                        spans.append((page.number, pymupdf.Rect(s["bbox"]), s["text"].strip(),
                                      s["color"]))
    return spans


def _covers(link_rect, rect):
    inter = link_rect & rect
    return not inter.is_empty and inter.get_area() > 0.5 * rect.get_area()


def _add_link(doc, page, rect, dest=None, uri=None):
    """A link annotation over rect (page coordinates) to the named destination dest
    or to uri, written as Chromium writes its own (no border, printable; /Dest /name
    or a /URI action). Returns its xref."""
    import pymupdf
    r = pymupdf.Rect(rect) * ~page.transformation_matrix
    r.normalize()
    target = (f"/Dest/{dest}" if dest else
              f"/A<</Type/Action/S/URI/URI{pymupdf.get_pdf_str(uri)}>>")
    xref = doc.get_new_xref()
    doc.update_object(xref, f"<</Type/Annot/Subtype/Link/F 4/Border[0 0 0]"
                            f"/Rect[{r.x0:.3f} {r.y0:.3f} {r.x1:.3f} {r.y1:.3f}]"
                            f"{target}/P {page.xref} 0 R>>")
    kind, val = doc.xref_get_key(page.xref, "Annots")
    if kind == "array":
        doc.xref_set_key(page.xref, "Annots", val.strip()[:-1] + f" {xref} 0 R]")
    elif kind == "xref":
        ax = int(val.split()[0])
        doc.update_object(ax, doc.xref_object(ax).strip()[:-1] + f" {xref} 0 R]")
    else:
        doc.xref_set_key(page.xref, "Annots", f"[{xref} 0 R]")
    return xref


def _repair_links(doc, expected):
    """Make the link annotations match the link-coloured text.

    Chromium mis-handles links in a paragraph that is fragmented across a page
    break inside the two-column flow: the carried-over part gets no annotation
    (the text is blue but not clickable), and some links of the first page's column
    are duplicated, displaced onto the masthead. The internal links of the print
    HTML (expected, in document order) are aligned with the #1155CC spans of the PDF
    (in content-stream order, which follows the document); a span with no annotation
    over it gets one to its expected destination, and an annotation over no link
    text of its kind (an internal one over no #1155CC text; an external one over
    neither #0563C1 text nor an image) is removed. The #0563C1 spans are walked the
    same way against the expected URLs (a wrapped URL owns several spans), so a
    carried-over URL fragment gets its link too. Every annotation added is then
    entered in the tagged structure (_tag_links). Returns a summary dict; anything
    that could not be aligned is listed under "unmatched" (the build prints it).
    """
    import difflib
    import pymupdf

    spans = _link_spans_of(doc)
    internal = [s for s in spans if s[3] == LINK_INTERNAL]
    exp_int = [(t, tgt) for t, tgt, is_int in expected if is_int]
    sm = difflib.SequenceMatcher(None, [s[2] for s in internal], [t for t, _ in exp_int],
                                 autojunk=False)
    target_of, unmatched = {}, []
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":
            for a, b in zip(range(a0, a1), range(b0, b1)):
                target_of[a] = exp_int[b][1]
        else:
            unmatched.extend(s[2] for s in internal[a0:a1])
            unmatched.extend(f"(expected) {t}" for t, _ in exp_int[b0:b1])

    added, removed, mismatched = [], 0, []      # added: (page_no, xref, rect, target)
    by_page = {}
    for k, s in enumerate(internal):
        by_page.setdefault(s[0], []).append((k, s))
    ext_by_page = {}
    for s in spans:
        if s[3] == LINK_EXTERNAL:
            ext_by_page.setdefault(s[0], []).append(s)
    ext_seq = [s for s in spans if s[3] == LINK_EXTERNAL]

    for pno in range(doc.page_count):
        page = doc[pno]
        links = page.get_links()
        imgs = [pymupdf.Rect(d["bbox"]) for d in page.get_image_info()]
        # phantoms
        for ln in links:
            r = pymupdf.Rect(ln["from"])
            if ln["kind"] == pymupdf.LINK_URI:
                ok = (any(r.intersects(s[1]) for s in ext_by_page.get(pno, ()))
                      or any(_covers(r, im) or _covers(im, r) for im in imgs))
            else:
                ok = any(r.intersects(s[1]) for _, s in by_page.get(pno, ()))
            if not ok:
                page.delete_link(ln)
                removed += 1
        page = doc.reload_page(page)
        links = [ln for ln in page.get_links() if ln["kind"] != pymupdf.LINK_URI]
        for k, s in by_page.get(pno, ()):
            over = [ln for ln in links if _covers(pymupdf.Rect(ln["from"]), s[1])]
            want = target_of.get(k)
            if not over:
                if want:
                    added.append((pno, _add_link(doc, page, s[1], dest=want), s[1], want))
            elif want and all((ln.get("nameddest") or ln.get("name")) != want for ln in over):
                mismatched.append((pno + 1, s[2], want))
    # External links: a URL may wrap, so one link can own several spans. Walk the
    # #0563C1 spans in order against the expected URLs, giving each span the URL
    # whose text its run of spans spells out; a span with no URI annotation over it
    # gets one.
    squash = lambda t: re.sub(r"\s+", "", t)
    exp_ext = [(squash(t), url) for t, url, is_int in expected if not is_int]
    url_of, i = {}, 0
    for text, url in exp_ext:
        acc, start = "", i
        while i < len(ext_seq) and len(acc) < len(text):
            acc += squash(ext_seq[i][2])
            i += 1
        if acc == text:
            url_of.update({k: url for k in range(start, i)})
        else:
            unmatched.append(f"(url) {text}")
            i = start
    for k, s in enumerate(ext_seq):
        page = doc[s[0]]
        uris = [ln for ln in page.get_links() if ln["kind"] == pymupdf.LINK_URI]
        if any(_covers(pymupdf.Rect(ln["from"]), s[1]) for ln in uris):
            continue
        if k in url_of:
            added.append((s[0], _add_link(doc, page, s[1], uri=url_of[k]), s[1], url_of[k]))
        else:
            unmatched.append(f"(url span) {s[2]}")
    tagged = _tag_links(doc, added)
    return {"added": len(added), "tagged": tagged, "removed": removed,
            "unmatched": unmatched, "mismatched": mismatched}


# --- tagged structure: the annotations _repair_links adds ------------------------

_K_ITEM = re.compile(r"(\d+)\s+0\s+R|<<.*?>>|\[[^\]]*\]|-?\d+", re.S)


def _array_items(val):
    """The items of a PDF array string: an int xref for each indirect reference,
    None for anything else (integers, inline dictionaries and arrays)."""
    body = val.strip()
    if body.startswith("["):
        body = body[1:-1]
    return [int(m.group(1)) if m.group(1) else None for m in _K_ITEM.finditer(body)]


def _struct_kids(doc, xref):
    """A structure element's /K as a list: each child element's xref, None for a
    marked-content id or an inline MCR/OBJR dictionary."""
    kind, val = doc.xref_get_key(xref, "K")
    if kind == "xref":
        return [int(val.split()[0])]
    return _array_items(val) if kind == "array" else [None]


def _struct_boxes(doc, root):
    """Every structure element drawn on each page: [(page_no, Rect, xref, role,
    depth)], from MuPDF's structure-aware text extraction. A block's 'index' is its
    position in its parent's /K, which resolves it to an xref; a block whose xref
    does not carry the block's role is skipped rather than guessed."""
    import pymupdf
    out = []

    def walk(block, parent, pno, depth):
        kids = _struct_kids(doc, parent)
        i = block.get("index", -1)
        x = kids[i] if 0 <= i < len(kids) else None
        if x is None or doc.xref_get_key(x, "S") != ("name", "/" + str(block.get("raw"))):
            return
        out.append((pno, pymupdf.Rect(block["bbox"]), x, block.get("raw"), depth))
        for c in block.get("blocks", []):
            if c.get("type") == 2:
                walk(c, x, pno, depth + 1)

    for page in doc:
        for b in page.get_text("dict", flags=pymupdf.TEXT_COLLECT_STRUCTURE)["blocks"]:
            if b.get("type") == 2:
                walk(b, root, page.number, 0)
    return out


def _append_to_array(doc, xref, key, item):
    kind, val = doc.xref_get_key(xref, key)
    if kind == "array":
        doc.xref_set_key(xref, key, val.strip()[:-1] + f" {item}]")
    elif kind in ("xref", "int", "dict"):
        doc.xref_set_key(xref, key, f"[{val} {item}]")
    else:
        doc.xref_set_key(xref, key, f"[{item}]")


def _parent_tree_keys(doc, node):
    """Every key of the number tree rooted at node (a /ParentTree)."""
    keys = []
    kind, val = doc.xref_get_key(node, "Nums")
    if kind == "array":
        toks = [m.group(0) for m in _K_ITEM.finditer(val.strip()[1:-1])]
        keys += [int(t) for t in toks[0::2]]
    kind, val = doc.xref_get_key(node, "Kids")
    if kind == "array":
        for kid in _array_items(val):
            if kid:
                keys += _parent_tree_keys(doc, kid)
    return keys


def _parent_tree_add(doc, node, key, elem):
    """Map key -> elem in the number tree at node: appended to the last leaf, as key
    exceeds every key present (so /Nums stays sorted); /Limits are widened."""
    kind, val = doc.xref_get_key(node, "Nums")
    if kind == "array":
        doc.xref_set_key(node, "Nums", val.strip()[:-1] + f" {key} {elem} 0 R]")
        ok = True
    else:
        kind, val = doc.xref_get_key(node, "Kids")
        kids = [k for k in _array_items(val) if k] if kind == "array" else []
        ok = bool(kids) and _parent_tree_add(doc, kids[-1], key, elem)
    kind, lim = doc.xref_get_key(node, "Limits")
    if ok and kind == "array":
        lo = lim.strip()[1:-1].split()[0]
        doc.xref_set_key(node, "Limits", f"[{lo} {key}]")
    return ok


def _tag_links(doc, added):
    """Enter the link annotations _repair_links added in the tagged structure.

    Chromium links every annotation it writes to a Link structure element (an OBJR
    in the element, the annotation's /StructParent in the /ParentTree), so assistive
    technology exposes it as a link. An added annotation is given the same: an OBJR
    in the Link element Chromium made for that text but left without its annotation
    (the carried-over part of a fragmented paragraph), else in a new Link element
    under the innermost element around the link text (the annotations of one wrapped
    link share it), else under the document element; then a /StructParent and its
    /ParentTree entry. Returns the number of annotations tagged.
    """
    if not added:
        return 0
    kind, ref = doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")
    if kind != "xref":
        return 0                                  # an untagged PDF: nothing to join
    root = int(ref.split()[0])
    kind, ref = doc.xref_get_key(root, "ParentTree")
    if kind != "xref":
        return 0
    ptree = int(ref.split()[0])
    nxt = max(_parent_tree_keys(doc, ptree), default=-1) + 1
    boxes = _struct_boxes(doc, root)
    orphans = {b[2] for b in boxes
               if b[3] == "Link" and "/OBJR" not in doc.xref_object(b[2], compressed=True)}
    document = next((k for k in _struct_kids(doc, root) if k), None)
    made, tagged = {}, 0
    for pno, axref, rect, target in added:
        pg = doc[pno].xref
        own = [b for b in boxes if b[0] == pno and b[2] in orphans and _covers(b[1], rect)]
        if own:
            elem = max(own, key=lambda b: (b[1] & rect).get_area())[2]
        else:
            centre = (rect.tl + rect.br) / 2
            around = [b for b in boxes if b[0] == pno and b[3] not in ("Link", "NonStruct")
                      and b[1].contains(centre)]
            parent = max(around, key=lambda b: b[4])[2] if around else document
            if parent is None:
                continue
            elem = made.get((pno, parent, target))
            if elem is None:
                elem = doc.get_new_xref()
                doc.update_object(elem, f"<</Type/StructElem/S/Link/P {parent} 0 R"
                                        f"/Pg {pg} 0 R/K[]>>")
                _append_to_array(doc, parent, "K", f"{elem} 0 R")
                made[(pno, parent, target)] = elem
        _append_to_array(doc, elem, "K", f"<</Type/OBJR/Obj {axref} 0 R/Pg {pg} 0 R>>")
        doc.xref_set_key(axref, "StructParent", str(nxt))
        if not _parent_tree_add(doc, ptree, nxt, elem):
            raise RuntimeError("could not extend the PDF structure /ParentTree")
        nxt += 1
        tagged += 1
    doc.xref_set_key(root, "ParentTreeNextKey", str(nxt))
    return tagged


def _finish(raw_pdf, out_pdf, meta, fingerprint, title, expected_links, probes):
    import pymupdf

    doc = pymupdf.open(raw_pdf)
    # outline: Chromium nests every section under the title (the only <h1>); drop the
    # title entry and promote the rest, so the sections are the top level
    toc = doc.get_toc(simple=False)
    if not toc:
        doc.close()
        raise RuntimeError("Chromium wrote no PDF outline. " + _NEEDS_PLAYWRIGHT)
    if re.sub(r"\s+", "", toc[0][1]) == re.sub(r"\s+", "", title):
        toc = [[lvl - 1] + rest for lvl, *rest in toc[1:]]
        toc = [e for e in toc if e[0] >= 1]
        if toc and toc[0][0] == 1:
            doc.set_toc(toc)
    links = _repair_links(doc, expected_links)
    fixed, moved, unresolved = _fix_destinations(doc, probes)
    links.update(destinations=fixed, destinations_relocated=moved,
                 destinations_unresolved=unresolved)
    m = dict(doc.metadata or {})
    m.update(meta)
    doc.set_metadata({k: v for k, v in m.items()
                      if k in ("title", "author", "subject", "keywords", "creator",
                               "producer", "creationDate", "modDate")})
    doc.set_pagemode("UseOutlines")
    kind, ref = doc.xref_get_key(-1, "Info")
    if kind != "xref":
        raise RuntimeError("PDF has no Info dictionary after set_metadata")
    info = int(ref.split()[0])
    doc.xref_set_key(info, "SourceFingerprint", pymupdf.get_pdf_str(fingerprint))
    tmp = out_pdf + ".tmp"
    doc.save(tmp, garbage=3, deflate=True)
    n = doc.page_count
    doc.close()
    os.replace(tmp, out_pdf)
    return n, links


def read_fingerprint(pdf_path):
    """The /SourceFingerprint stamped in a PDF's Info dictionary (None if absent)."""
    import pymupdf
    with pymupdf.open(pdf_path) as doc:
        kind, ref = doc.xref_get_key(-1, "Info")
        if kind != "xref":
            return None
        kind, val = doc.xref_get_key(int(ref.split()[0]), "SourceFingerprint")
        return val if kind == "string" else None


if __name__ == "__main__":
    print(source_fingerprint())

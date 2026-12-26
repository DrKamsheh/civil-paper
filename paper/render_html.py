#!/usr/bin/env python3
"""Render the manuscript as a reading-optimized HTML edition.

Fed by the document-order BLOCKS record that build_paper.py fills while it builds
the manuscript, the same record the typeset PDF (render_pdf.py) is rendered from, so
the editions come from one source and cannot drift. This module owns only
presentation; every word, number and figure arrives already decided. The anchor
rules below (anchor_for, collect_anchors, _linkify) are shared with render_pdf.py.

Design notes
------------
Palette and dark/light behaviour are inherited from the sibling web calculator
(docs/index.template.html) so the two pages read as one product: the same warm
off-white ground, the same near-black, the same blue. Body text is set in a serif
for sustained reading, while the running heads, captions and every number stay in
the calculator's system sans and a tabular mono -- the paper is full of measured
quantities, and they should look measured.

Anchors use the same names as the PDF's named destinations and the .docx bookmarks
(sec_5_2, fig_7, tbl_B1, ref_3), so a cross-reference resolves identically in every
edition.
"""
import html
import os
import re
import shutil

# anchor derivation — mirrors add_bookmarks_and_links() in build_paper.py
_SEC = re.compile(r"^(\d+)\.\s+\S")
_SUB = re.compile(r"^(\d+\.\d+)\s+\S")
_FIG = re.compile(r"^Fig\.\s([AB]?\d+)\.")
_TBL = re.compile(r"^TABLE\s(B?\d+)\.", re.I)
_APP = re.compile(r"^APPENDIX\s([AB])\b")


def _slug(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return s[:40] or None


def anchor_for(kind, text):
    t = (text or "").strip()
    if kind == "h1":
        m = _SEC.match(t)
        if m:
            return "sec_" + m.group(1)
        m = _APP.match(t)
        if m:
            return "app_" + m.group(1)
    if kind == "h2":
        m = _SUB.match(t)
        if m:
            return "sec_" + m.group(1).replace(".", "_")
    if kind in ("cap", "figcap"):
        m = _FIG.match(t)
        if m:
            return "fig_" + m.group(1)
        m = _TBL.match(t)
        if m:
            return "tbl_" + m.group(1)
    # Back matter (References, Data Availability, ...) carries no number, so it gets
    # no bookmark in the .docx. On a single scrolling page it still needs to be
    # linkable and to appear in the contents, so fall back to a slug.
    if kind in ("h1", "h2") and t:
        return _slug(t)
    return None


DESCRIPTION = ("Design aid curves for two-way post-tensioned flat slabs to ECP 203-2020: "
               "a 675-case parametric study, with an open dataset and estimator.")


def collect_anchors(blocks):
    """Every anchor the manuscript defines, so cross-references can be resolved.

    Returns (anchors, number_of_reference_entries).
    """
    anchors, refs_seen = set(), 0
    for b in blocks:
        # a figure block carries its caption, and it is the caption that defines the
        # fig_N anchor — without this, "Fig. 8" in the body resolved to nothing and
        # was silently left as plain text
        a = anchor_for("cap" if b["kind"] == "fig" else b["kind"], _text_of(b))
        if a:
            anchors.add(a)
        if b["kind"] == "ref":
            anchors.add(f"ref_{b['idx']}")
            refs_seen += 1
    return anchors, refs_seen


def _png_size(path):
    """(width, height) from the PNG header — no image library needed."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    except OSError:
        return None


def _text_of(block):
    """Read a recorded paragraph's text at render time.

    build_paper.py snapshots every paragraph's text into block["text"] once the
    manuscript is complete (late runs included: the abstract and keywords add theirs
    after para() returns) and BEFORE hyperlinking moves runs into w:hyperlink
    elements, where python-docx's paragraph.text would no longer see them. A record
    that still carries its live paragraph object is read from it.
    """
    if "text" in block:
        return block["text"]
    obj = block.get("obj")
    return obj.text if obj is not None else (block.get("cap") or "")


# A one-letter symbol with a short subscript, written c_f or c_0 in the manuscript
# source (the load-balancing fit of Section 5.3). Both editions set it as c<sub>f</sub>;
# the .docx export applies the same rule as a subscript run. The lookarounds keep
# file names such as paper/source_checks.py and digitize_thesis_fig.py untouched.
SUBSCRIPT_RE = re.compile(r"(?<![\w./-])([A-Za-z])_([A-Za-z0-9]{1,2})(?![\w.])")


def _subscripts(escaped):
    return SUBSCRIPT_RE.sub(r"\1<sub>\2</sub>", escaped)


def _linkify(text, link_spans, anchors, own_anchor=None, urls_only=False):
    """Escape text and wrap cross-references, citation years and URLs in anchors."""
    spans = link_spans(text, anchors, own_anchor, urls_only)
    out, pos = [], 0
    for s, e, is_url, payload in spans:
        out.append(_subscripts(html.escape(text[pos:s])))
        frag = html.escape(text[s:e])
        if is_url:
            out.append(f'<a class="ext" href="{html.escape(payload, quote=True)}"'
                       f' target="_blank" rel="noopener noreferrer">{frag}</a>')
        else:
            out.append(f'<a href="#{payload}">{frag}</a>')
        pos = e
    out.append(_subscripts(html.escape(text[pos:])))
    return "".join(out)


CSS = """
:root{
  --page:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink-2:#43423f;
  --muted:#7c7a75; --rule:#e1e0d9; --rule-2:#c9c8bf; --accent:#1f6fd0;
  --mark:#fdf3e0;
  --serif:Charter,"Bitstream Charter","Sitka Text",Cambria,"Iowan Old Style",Georgia,serif;
  --sans:system-ui,-apple-system,"Segoe UI",sans-serif;
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace;
}
@media (prefers-color-scheme:dark){
  :root{ --page:#0d0d0d; --surface:#151514; --ink:#f2f1ee; --ink-2:#c3c2b7;
         --muted:#8d8b85; --rule:#2c2c2a; --rule-2:#3c3b38; --accent:#6aa9f0;
         --mark:#2a2207; }
}
:root[data-theme=dark]{ --page:#0d0d0d; --surface:#151514; --ink:#f2f1ee; --ink-2:#c3c2b7;
  --muted:#8d8b85; --rule:#2c2c2a; --rule-2:#3c3b38; --accent:#6aa9f0; --mark:#2a2207; }
:root[data-theme=light]{ --page:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink-2:#43423f;
  --muted:#7c7a75; --rule:#e1e0d9; --rule-2:#c9c8bf; --accent:#1f6fd0; --mark:#fdf3e0; }

*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--page);color:var(--ink);
     font:19px/1.68 var(--serif);font-kerning:normal;
     font-variant-numeric:oldstyle-nums proportional-nums;
     text-rendering:optimizeLegibility}

/* shell: a fixed contents rail on wide screens, stacked below it otherwise */
/* minmax(0,1fr), not 1fr: a plain 1fr keeps an automatic minimum equal to the
   widest child's max-content, so the full-size figures blew the column out past the
   viewport on phones. */
.shell{display:grid;grid-template-columns:minmax(0,1fr);gap:0;max-width:1440px;
       margin:0 auto;padding:0 22px}
@media (min-width:1080px){
  .shell{grid-template-columns:240px minmax(0,1fr);gap:52px;padding:0 34px}
}

/* ---- contents rail ---- */
.toc{font:13px/1.5 var(--sans);color:var(--ink-2)}
@media (min-width:1080px){
  .toc{position:sticky;top:0;align-self:start;max-height:100dvh;overflow:auto;
       padding:40px 0 40px;border-right:1px solid var(--rule);margin-right:-24px}
}
.toc h2{font:600 11px/1 var(--sans);letter-spacing:.09em;text-transform:uppercase;
        color:var(--muted);margin:0 0 12px}
.toc ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:2px}
.toc a{display:block;padding:3px 10px 3px 0;color:var(--ink-2);text-decoration:none;
       border-left:2px solid transparent;padding-left:10px}
.toc a:hover{color:var(--accent)}
.toc a.sub{padding-left:24px;font-size:12.5px;color:var(--muted)}
.toc a.on{color:var(--accent);border-left-color:var(--accent)}
.toc details{margin:0}
.toc summary{font:600 12px/1 var(--sans);letter-spacing:.08em;text-transform:uppercase;
             color:var(--muted);cursor:pointer;padding:16px 0;list-style:none}
.toc summary::-webkit-details-marker{display:none}
.toc summary::after{content:" ▸"}
.toc details[open] summary::after{content:" ▾"}
@media (min-width:1080px){ .toc summary{display:none} .toc details>ol{display:flex}
  .toc h2{display:block} }
.toc h2{display:none}

/* ---- article ---- */
/* Measure: 53rem runs ~85 characters. Wider than the classic 65 on purpose — this
   is a 9,000-word paper and the narrow column made it a 38,000 px scroll, with body
   text alone accounting for half of that. */
/* width:100% matters: auto inline margins switch a grid item out of `stretch`, so
   without it the article sized to its own content and overflowed the column on any
   viewport narrower than its natural width. */
article{width:100%;max-width:53rem;margin-inline:auto;padding:40px 0 88px;min-width:0}
@media (min-width:1080px){ article{padding-top:64px} }

.eyebrow{font:600 11px/1 var(--sans);letter-spacing:.11em;text-transform:uppercase;
         color:var(--muted);margin:0 0 18px}
h1.title{font:600 clamp(30px,4.4vw,42px)/1.16 var(--serif);letter-spacing:-.012em;
         text-wrap:balance;margin:0 0 26px}
.authors{display:flex;flex-wrap:wrap;gap:10px 30px;margin:0 0 30px;
         font:13.5px/1.5 var(--sans);color:var(--ink-2)}
.authors .who{font-weight:600;color:var(--ink)}
.authors .aff,.authors a{display:block;color:var(--muted);font-size:12.5px;font-weight:400}
.authors a{color:var(--accent);text-decoration:none}

.abstract{border-top:2px solid var(--ink);border-bottom:1px solid var(--rule);
          padding:20px 0 18px;margin:0 0 14px}
.abstract .lede{font:600 11px/1 var(--sans);letter-spacing:.1em;text-transform:uppercase;
                color:var(--muted);margin:0 0 10px}
.abstract p{margin:0;font-size:17.5px;line-height:1.62;color:var(--ink-2)}
.keywords{font:13px/1.6 var(--sans);color:var(--muted);margin:0 0 42px;
          padding-bottom:22px;border-bottom:1px solid var(--rule)}
.keywords b{color:var(--ink-2);font-weight:600}

h2.sec{font:600 13px/1.3 var(--sans);letter-spacing:.06em;text-transform:uppercase;
       color:var(--ink);margin:52px 0 14px;padding-top:14px;border-top:1px solid var(--rule-2);
       text-wrap:balance;scroll-margin-top:12px}
h3.sub{font:600 18px/1.35 var(--serif);color:var(--ink);margin:32px 0 8px;
       text-wrap:balance;scroll-margin-top:12px}
p{margin:0 0 15px}
.cta{margin:0 0 24px;font:600 14px/1.4 var(--sans)}
.cta a{text-decoration:none;border-bottom:2px solid var(--accent);padding-bottom:1px}
ul{margin:0 0 20px;padding:0;list-style:none;display:flex;flex-direction:column;gap:11px}
ul li{padding-left:1.15em;position:relative}
ul li::before{content:"";position:absolute;left:0;top:.62em;width:5px;height:5px;
              border-radius:50%;background:var(--rule-2)}
article > p + p{text-indent:0}

a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:2px}
a.ext{word-break:break-word}
sub{font-size:.75em;line-height:0;vertical-align:-.25em}

/* figures break the measure slightly — these are dense engineering charts */
figure{margin:34px 0;scroll-margin-top:12px}
@media (min-width:1080px){ figure{margin-left:-28px;margin-right:-28px} }
/* the stacked curve figures are nearly twice as tall as they are wide; unbounded
   they each ran past a full screen, so cap the height and let width follow */
figure img{display:block;width:auto;max-width:100%;height:auto;max-height:82vh;
           margin:0 auto;background:#fff;border:1px solid var(--rule);border-radius:2px}
figcaption,.tcap{font:13px/1.55 var(--sans);color:var(--muted);margin-top:10px}
figcaption b,.tcap b{color:var(--ink-2);font-weight:600;font-variant-numeric:tabular-nums}
.tcap{margin:34px 0 8px;scroll-margin-top:12px}

.tw{overflow-x:auto;border:1px solid var(--rule);border-radius:2px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font:13.5px/1.45 var(--sans);
      font-variant-numeric:tabular-nums lining-nums}
th,td{text-align:right;padding:7px 12px;border-bottom:1px solid var(--rule);white-space:nowrap}
th{font-weight:600;color:var(--ink);background:var(--page);position:sticky;top:0;
   border-bottom:1px solid var(--rule-2)}
td{color:var(--ink-2)}
th:first-child,td:first-child{text-align:left}
tbody tr:last-child td{border-bottom:none}

.refs{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:11px}
.refs li{padding-left:1.6em;text-indent:-1.6em;font-size:15.5px;line-height:1.55;
         color:var(--ink-2);scroll-margin-top:14px}
.refs li:target{background:var(--mark);border-radius:2px}

.pagefoot{margin-top:56px;padding-top:20px;border-top:1px solid var(--rule);
          font:13px/1.6 var(--sans);color:var(--muted)}
.pagefoot a{color:var(--accent);text-decoration:none}
.pagefoot a:hover{text-decoration:underline}

a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}

@media print{
  .toc,.pagefoot{display:none}
  body{background:#fff;color:#000;font-size:10.5pt}
  .shell{display:block;max-width:none;padding:0}
  article{max-width:none;padding:0}
  figure{margin:14pt 0;break-inside:avoid}
  .tw{overflow:visible;border:none}
  h2.sec{break-after:avoid}
}
"""

JS = """
// Contents rail: mark the section the reader is currently in.
//
// This was an IntersectionObserver that assigned `current` from whichever entry
// happened to come last in a callback batch. Batch order is not document order, and
// sections taller than the viewport stop producing entries at all, so the highlight
// jumped straight to section 3 and then stuck there for the rest of the page.
// Position beats observation here: read the headings' offsets and pick the last one
// above the reading line.
(function(){
  const links = new Map([...document.querySelectorAll('.toc a')]
    .map(a => [a.getAttribute('href').slice(1), a]));
  const heads = [...document.querySelectorAll('h2.sec[id], h3.sub[id]')]
    .filter(h => links.has(h.id));
  if (!heads.length) return;

  let ticking = false, active = null;
  function update(){
    ticking = false;
    const line = window.scrollY + Math.min(160, innerHeight * 0.25);
    let id = heads[0].id;
    for (const h of heads){
      if (h.getBoundingClientRect().top + window.scrollY <= line) id = h.id; else break;
    }
    // at the very bottom the last section is current even if its heading is above the line
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4)
      id = heads[heads.length - 1].id;
    if (id === active) return;
    if (active) links.get(active).classList.remove('on');
    active = id;
    const a = links.get(active);
    a.classList.add('on');
    // keep the marker visible when the rail itself is scrollable
    const rail = a.closest('.toc');
    if (rail && rail.scrollHeight > rail.clientHeight){
      const t = a.offsetTop - rail.clientHeight / 2;
      rail.scrollTo({ top: Math.max(0, t), behavior: 'smooth' });
    }
  }
  addEventListener('scroll', () => {
    if (!ticking){ ticking = true; requestAnimationFrame(update); }
  }, { passive: true });
  addEventListener('resize', update, { passive: true });
  update();
})();
"""


def render(blocks, link_spans, out_dir, title, calculator_url,
           pdf_href="PT-flat-slab-design-aids.pdf"):
    """Write the reading edition to <out_dir>/index.html (+ figures/).

    pdf_href is the typeset PDF's path relative to the page (rendered beside it by
    render_pdf.py); it is linked from the masthead and the footer.
    """
    figdir = os.path.join(out_dir, "figures")
    os.makedirs(figdir, exist_ok=True)

    # pass 1: every anchor that exists, so cross-references can be resolved
    anchors, refs_seen = collect_anchors(blocks)

    def L(text, own=None, urls_only=False):
        return _linkify(text, link_spans, anchors, own, urls_only)

    toc, body = [], []
    for b in blocks:
        kind, text = b["kind"], _text_of(b)
        a = anchor_for(kind, text)

        if kind == "title":
            continue                              # rendered in the masthead below
        elif kind == "authors":
            cells = "".join(
                '<div class="who">{}<span class="aff">{}</span>'
                '<a href="mailto:{}">{}</a></div>'.format(
                    html.escape(nm), html.escape(aff.replace("\n", " · ")),
                    html.escape(mail, quote=True), html.escape(mail))
                for nm, aff, mail in b["authors"])
            body.append(f'<div class="authors">{cells}</div>')
        elif kind == "h1":
            aid = f' id="{a}"' if a else ""
            body.append(f'<h2 class="sec"{aid}>{L(text)}</h2>')
            if a:
                toc.append((a, text, False))
        elif kind == "h2":
            aid = f' id="{a}"' if a else ""
            body.append(f'<h3 class="sub"{aid}>{L(text)}</h3>')
            if a:
                toc.append((a, text, True))
        elif kind == "p":
            if not text.strip():
                continue
            if text.startswith("Abstract—"):
                body.append('<div class="abstract"><p class="lede">Abstract</p><p>'
                            + L(text.split("—", 1)[1].strip()) + "</p></div>")
            elif text.startswith("Keywords—"):
                body.append('<p class="keywords"><b>Keywords</b> · '
                            + L(text.split("—", 1)[1].strip()) + "</p>")
            else:
                body.append("<p>" + L(text) + "</p>")
        elif kind == "fig":
            name = os.path.basename(b["path"])
            shutil.copy2(b["path"], os.path.join(figdir, name))
            cap = b["cap"]
            aid = anchor_for("cap", cap)
            lead, rest = (cap.split(". ", 1) + [""])[:2]
            # intrinsic size on every figure: these load lazily, and without it the
            # text below each one jumps as the reader scrolls into it
            dim = _png_size(b["path"])
            dims = f' width="{dim[0]}" height="{dim[1]}"' if dim else ""
            body.append(
                f'<figure{f" id={chr(34)}{aid}{chr(34)}" if aid else ""}>'
                f'<img src="figures/{html.escape(name, quote=True)}" alt="{html.escape(lead)}"'
                f'{dims} loading="lazy" decoding="async">'
                f'<figcaption><b>{html.escape(lead)}.</b> {L(rest, own=aid)}</figcaption></figure>')
        elif kind == "cap":
            aid = f' id="{a}"' if a else ""
            lead, rest = (text.split(". ", 1) + [""])[:2]
            body.append(f'<p class="tcap"{aid}><b>{html.escape(lead)}.</b> {L(rest, own=a)}</p>')
        elif kind == "qrcap":
            body.append(f'<p class="cta"><a href="{html.escape(calculator_url, quote=True)}">'
                        f"Open the web calculator &rarr;</a></p>")
        elif kind == "ul":
            lis = "".join("<li>" + L(i) + "</li>" for i in b["items"])
            body.append(f"<ul>{lis}</ul>")
        elif kind == "table":
            # cells go through the same linker as paragraphs, so "(Section 4)" or
            # "(Table 2)" inside a table is a cross-reference here too
            head = "".join(f"<th>{L(str(h))}</th>" for h in b["headers"])
            rows = "".join(
                "<tr>" + "".join(f"<td>{L(str(c))}</td>" for c in r) + "</tr>"
                for r in b["rows"])
            body.append(f'<div class="tw"><table><thead><tr>{head}</tr></thead>'
                        f"<tbody>{rows}</tbody></table></div>")
        elif kind == "ref":
            rid = f"ref_{b['idx']}"
            if not body or not body[-1].startswith('<ol class="refs"'):
                body.append('<ol class="refs">')
            body[-1] += f'<li id="{rid}">{L(text, own=rid, urls_only=True)}</li>'
    body = [x + "</ol>" if x.startswith('<ol class="refs"') else x for x in body]

    toc_items = "".join(
        f'<li><a class="{"sub" if sub else ""}" href="#{a}">{html.escape(t)}</a></li>'
        for a, t, sub in toc)
    desc = DESCRIPTION
    pdf = html.escape(pdf_href, quote=True)

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<meta name="color-scheme" content="light dark">
<style>{CSS}</style>
</head>
<body>
<div class="shell">
  <nav class="toc" aria-label="Contents">
    <details open>
      <summary>Contents</summary>
      <h2>Contents</h2>
      <ol>{toc_items}</ol>
    </details>
  </nav>
  <article>
    <nav class="eyebrow" aria-label="Editions">Extended edition · <a href="{pdf}" download>Download PDF</a> ·
      <a href="PT-flat-slab-design-aids-proceedings.pdf">8-page proceedings paper (PDF)</a></nav>
    <h1 class="title">{html.escape(title)}</h1>
    {''.join(body)}
    <footer class="pagefoot">
      Extended edition: the supplementary material of the
      <a href="PT-flat-slab-design-aids-proceedings.pdf">8-page proceedings paper</a>, generated from the manuscript source. The
      <a href="{pdf}">typeset PDF</a> is generated from the same source; the
      complete dataset is in the
      <a href="https://github.com/DrKamsheh/civil-paper">project repository</a> ·
      <a href="{html.escape(calculator_url, quote=True)}">Open the design-aid calculator</a>
    </footer>
  </article>
</div>
<script>{JS}</script>
</body>
</html>
"""
    out = os.path.join(out_dir, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    return out, refs_seen

#!/usr/bin/env python3
"""Export the ptaid tool's source code to a single, review-ready PDF.

Bundles the Python package, tests, provenance scripts and the web calculator into
one paginated PDF (one file per section, page-broken), rendered with the headless
Chromium already present in this environment. The large embedded data grid in the
web page is elided for readability (the algorithm, not the 675 numbers, is what a
reviewer scrutinises).

Run from the repo root:  python3 software/export_source_pdf.py
Output: software/ptaid-source.pdf
"""
import html
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# (display path, absolute path, language note)
FILES = [
    ("software/ptaid/__init__.py", os.path.join(HERE, "ptaid", "__init__.py")),
    ("software/ptaid/__main__.py", os.path.join(HERE, "ptaid", "__main__.py")),
    ("software/extract_data.py", os.path.join(HERE, "extract_data.py")),
    ("software/digitize_thesis_fig.py", os.path.join(HERE, "digitize_thesis_fig.py")),
    ("software/analysis_extras.py", os.path.join(HERE, "analysis_extras.py")),
    ("software/plot_curves.py", os.path.join(HERE, "plot_curves.py")),
    ("software/build_web.py", os.path.join(HERE, "build_web.py")),
    # the generator itself is bundled AND fingerprinted, so editing its cover URL
    # (or anything else) changes the fingerprint and trips the staleness guard
    ("software/export_source_pdf.py", os.path.join(HERE, "export_source_pdf.py")),
    ("software/tests/test_ptaid.py", os.path.join(HERE, "tests", "test_ptaid.py")),
    ("docs/index.template.html  (web calculator source; docs/index.html is generated from this + data.json)",
     os.path.join(ROOT, "docs", "index.template.html")),
]

# Chromium path: env override first, then common locations (headless PDF render).
CHROME = next((c for c in [
    os.environ.get("PTAID_CHROME"),
    "/opt/pw-browsers/chromium",
    shutil.which("chromium"), shutil.which("chromium-browser"),
    shutil.which("google-chrome"), shutil.which("chrome"),
] if c and os.path.exists(c)), None)


def load(path, display):
    with open(path, encoding="utf-8") as f:
        code = f.read()
    # elide the embedded 675-case data blob in the web page (keep the algorithm)
    if display.startswith("docs/index.html"):
        code = re.sub(r"const DATA=\{.*?\};",
                      "const DATA = { /* 675-case grid elided — see software/ptaid/data.json */ };",
                      code, flags=re.S)
    return code


def numbered(code):
    out = []
    for i, line in enumerate(code.rstrip("\n").split("\n"), 1):
        out.append(f'<span class="ln">{i:>4}</span>{html.escape(line)}')
    return "\n".join(out)


def build_html():
    head = source_fingerprint()
    manifest = file_manifest()
    sections = []
    for display, path in FILES:
        if not os.path.exists(path):
            continue
        sections.append(
            f'<section><h2>{html.escape(display)}</h2>'
            f'<pre>{numbered(load(path, display))}</pre></section>')
    manifest_rows = "\n".join(
        f'<tr><td>{html.escape(name)}</td><td class="h">{digest}</td></tr>'
        for name, digest in manifest)
    return f"""<!doctype html><html><head><meta charset="utf-8">
  <title>ptaid — Source-Code Listing</title><style>
  @page {{ size: A4; margin: 16mm 12mm; }}
  body {{ font-family: -apple-system,"Segoe UI",sans-serif; color:#111; }}
  .cover {{ page-break-after: always; padding-top: 40mm; }}
  .cover h1 {{ font-size: 26px; margin: 0 0 6px; }}
  .cover p {{ color:#444; font-size: 13px; line-height:1.5; max-width: 150mm; }}
  .cover .meta {{ margin-top: 18px; font-size: 12px; color:#666; }}
  section {{ page-break-before: always; }}
  h2 {{ font-size: 13px; background:#0b3d63; color:#fff; padding:6px 10px;
        border-radius:4px; font-family:monospace; }}
  pre {{ font: 9.5px/1.42 "SFMono-Regular",Consolas,"Liberation Mono",monospace;
         white-space: pre-wrap; word-break: break-word; margin:8px 0 0; }}
  .ln {{ display:inline-block; width:34px; color:#aab; text-align:right;
         margin-right:10px; user-select:none; }}
  table.man {{ border-collapse:collapse; font-size:9px; margin-top:8px; }}
  table.man td {{ border-bottom:1px solid #ddd; padding:3px 8px; vertical-align:top; }}
  table.man td.h {{ font-family:monospace; word-break:break-all; }}
</style></head><body>
  <div class="cover">
    <h1>PT Slab Design Aid (ptaid) — Source-Code Listing</h1>
    <p>Open-source estimator of prestressing-steel rate and preliminary thickness for
    two-way post-tensioned flat slabs with drop panels (500&nbsp;&times;&nbsp;500&nbsp;mm
    columns, 3&nbsp;&times;&nbsp;3 equal panels, t&nbsp;=&nbsp;Lmax/45 rounded up to 10&nbsp;mm,
    12.7&nbsp;mm unbonded strand) per the Egyptian Code of Practice (ECP&nbsp;203-2020),
    by multilinear interpolation over the 675-case parametric grid of Kotb, Kamsheh
    &amp; Abdallah, &ldquo;Design Aid Curves for Two-Way Post-Tensioned Flat Slabs
    (ECP&nbsp;203)&rdquo; (IOCCI 2026, MDPI Engineering Proceedings; in press). Outside
    that applicability domain it returns nothing by default; an opt-in, UNVALIDATED
    research mode (research use only) offers a screening extrapolation and refuses
    where its two estimators disagree by more than 35%. Please cite that paper.</p>
    <p>This document is a <b>source-code listing</b> for independent review: the Python package
    (<code>estimate</code> / <code>estimate_extended</code>), its command-line interface,
    the data-extraction, figure-plotting and statistics provenance scripts, the automated test suite,
    and the self-contained web calculator. It is <b>not</b> the full distributable: the 675-value
    data grid (<code>software/ptaid/data.json</code>) is elided from the listing and the appendix
    tables are two-decimal-rounded, so the grid cannot be reconstructed from this PDF — obtain it
    from the release archive. The grid reproduces the tables published in the paper's Appendix B
    (with one documented correction and two-decimal rounding — see its Data Availability
    Statement).</p>
    <p class="meta">Repository: github.com/DrKamsheh/civil-paper &nbsp;·&nbsp; listing fingerprint {head}
    (source files, LF-normalized; excludes data.json) &nbsp;·&nbsp; feasibility estimates only — verify by detailed design.</p>
    <p class="meta">Full SHA-256 manifest (including <code>data.json</code>):</p>
    <table class="man">{manifest_rows}</table>
  </div>
  {''.join(sections)}
</body></html>"""


def source_fingerprint():
    """A short SHA256 over the bundled source files themselves.

    Deliberately NOT the git HEAD hash: a HEAD stamp is always one commit behind
    once the regenerated PDF is committed (a self-reference paradox). A content
    fingerprint identifies the exact source rendered and stays self-consistent
    regardless of commit ordering.
    """
    import hashlib
    h = hashlib.sha256()
    for _, path in FILES:
        if os.path.exists(path):
            with open(path, "rb") as f:
                # normalize CRLF/CR -> LF so a Windows checkout fingerprints
                # identically to a Unix one (hash content, not line-ending bytes)
                data = f.read().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            h.update(data)
    return "sha256:" + h.hexdigest()[:12]


def file_manifest():
    """Full SHA-256 per bundled file PLUS data.json (LF-normalized).

    data.json is elided from the rendered listing but included here so the
    manifest covers the actual grid the estimator depends on.
    """
    import hashlib
    entries = list(FILES) + [
        ("software/ptaid/data.json", os.path.join(HERE, "ptaid", "data.json"))]
    out = []
    for display, path in entries:
        name = display.split("  ")[0]   # drop any trailing annotation
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            data = f.read().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        out.append((name, hashlib.sha256(data).hexdigest()))
    return out


def main():
    html_path = os.path.join(HERE, "_source_bundle.html")
    pdf_path = os.path.join(HERE, "ptaid-source.pdf")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build_html())
    if not CHROME:
        print("No Chromium/Chrome found (set PTAID_CHROME to its path); "
              f"wrote {html_path} only, no PDF produced.", file=sys.stderr)
        sys.exit(1)   # fail loudly rather than silently succeeding without a PDF
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                    "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
                    f"file://{html_path}"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(html_path)
    print(f"wrote {pdf_path} ({os.path.getsize(pdf_path)//1024} KB)")


if __name__ == "__main__":
    main()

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
    ("software/analysis_extras.py", os.path.join(HERE, "analysis_extras.py")),
    ("software/plot_curves.py", os.path.join(HERE, "plot_curves.py")),
    ("software/build_web.py", os.path.join(HERE, "build_web.py")),
    ("software/tests/test_ptaid.py", os.path.join(HERE, "tests", "test_ptaid.py")),
    ("docs/index.template.html  (web calculator source; docs/index.html is generated from this + data.json)",
     os.path.join(ROOT, "docs", "index.template.html")),
]

CHROME = "/opt/pw-browsers/chromium"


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
    sections = []
    for display, path in FILES:
        if not os.path.exists(path):
            continue
        sections.append(
            f'<section><h2>{html.escape(display)}</h2>'
            f'<pre>{numbered(load(path, display))}</pre></section>')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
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
</style></head><body>
  <div class="cover">
    <h1>PT Slab Design Aid (ptaid) — Source Code</h1>
    <p>Open-source estimator of prestressing-steel rate and preliminary thickness for
    two-way post-tensioned flat slabs per the Egyptian Code of Practice (ECP&nbsp;203-2020),
    by multilinear interpolation over the 675-case parametric grid of Kotb (2025),
    Cairo University, with physics-scaled extrapolation beyond the studied ranges.</p>
    <p>This document bundles the full source for independent review: the Python package
    (<code>estimate</code> / <code>estimate_extended</code>), its command-line interface,
    the data-extraction and figure-plotting provenance scripts, the automated test suite,
    and the self-contained web calculator. The 675-value data grid is elided where embedded;
    it lives in <code>software/ptaid/data.json</code> and reproduces the published thesis tables
    (with one documented correction and two-decimal rounding — see the paper's Data Availability
    Statement).</p>
    <p class="meta">Repository: github.com/Kamsheh96/civil-paper &nbsp;·&nbsp; source fingerprint {head}
    &nbsp;·&nbsp; feasibility estimates only — verify by detailed design.</p>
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


def main():
    html_path = os.path.join(HERE, "_source_bundle.html")
    pdf_path = os.path.join(HERE, "ptaid-source.pdf")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build_html())
    if not os.path.exists(CHROME):
        print(f"Chromium not found at {CHROME}; wrote {html_path} only", file=sys.stderr)
        return
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox",
                    "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
                    f"file://{html_path}"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(html_path)
    print(f"wrote {pdf_path} ({os.path.getsize(pdf_path)//1024} KB)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Print an HTML file to PDF with headless Chromium — shared by the paper and form builds.

Both PDFs this project ships (the manuscript and the author query form) are laid out as
print-styled HTML and typeset by Chromium, so page geometry, fonts, page numbers and
running heads all live in CSS (@page), and in-document links (href="#id") become PDF
link annotations to named destinations.

Playwright (node) is preferred because it exposes the PDF outline (bookmarks from the
h1-h6 headings), tagged-PDF output and the CSS page size. If it is not available the
Chromium command line is used instead, which still honours @page but writes no outline.
"""
import json
import os
import shutil
import subprocess
import sys

_CHROME_CANDIDATES = [
    os.environ.get("PTAID_CHROME"),
    "/opt/pw-browsers/chromium",
    shutil.which("chromium"), shutil.which("chromium-browser"),
    shutil.which("google-chrome"), shutil.which("google-chrome-stable"),
]

_DRIVER = r"""
const [, src, dst, exe, outline] = process.argv;
let pw;
try { pw = require('playwright'); } catch (e) { console.error('NO_PLAYWRIGHT'); process.exit(3); }
(async () => {
  const opts = exe ? { executablePath: exe } : {};
  const browser = await pw.chromium.launch(opts);
  const page = await browser.newPage();
  await page.goto('file://' + src, { waitUntil: 'load' });
  await page.emulateMedia({ media: 'print' });
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: dst, preferCSSPageSize: true, printBackground: true,
                   outline: outline === '1', tagged: true, displayHeaderFooter: false });
  await browser.close();
})().catch(e => { console.error(String(e)); process.exit(1); });
"""


def chrome_path():
    for c in _CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


def _node_env():
    env = dict(os.environ)
    try:
        groot = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True,
                               timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        groot = ""
    env["NODE_PATH"] = os.pathsep.join(p for p in (env.get("NODE_PATH", ""), groot) if p)
    return env


def html_to_pdf(html_path, pdf_path, outline=True):
    """Typeset html_path to pdf_path. Raises RuntimeError if no Chromium is available."""
    html_path, pdf_path = os.path.abspath(html_path), os.path.abspath(pdf_path)
    exe = chrome_path()
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "-e", _DRIVER, html_path, pdf_path, exe or "",
                            "1" if outline else "0"],
                           capture_output=True, text=True, env=_node_env(), timeout=300)
        if r.returncode == 0:
            return pdf_path
        if r.returncode != 3:                      # 3 = playwright missing: fall back
            raise RuntimeError("Chromium (Playwright) print failed: " + r.stderr[-800:])
    if not exe:
        raise RuntimeError("No Chromium/Chrome found (set PTAID_CHROME to its path)")
    subprocess.run([exe, "--headless", "--disable-gpu", "--no-sandbox",
                    "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
                    "file://" + html_path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    return pdf_path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: pdfprint.py in.html out.pdf")
    print(json.dumps({"pdf": html_to_pdf(sys.argv[1], sys.argv[2])}))

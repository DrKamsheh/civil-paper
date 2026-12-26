#!/usr/bin/env python3
"""Generate docs/index.html from docs/index.template.html + ptaid/data.json.

The web calculator embeds the 675-case grid so it stays a single self-contained,
dependency-free file. To avoid a dual source of truth, that grid is NOT edited in
the HTML directly: `ptaid/data.json` is the single source, and this script injects
it into the template. Edit data.json (or the template markup), then re-run this;
the sync test in tests/ fails if docs/index.html ever drifts from data.json.

Run from the repo root:  python3 software/build_web.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "ptaid", "data.json")
TEMPLATE = os.path.join(ROOT, "docs", "index.template.html")
OUT = os.path.join(ROOT, "docs", "index.html")
PLACEHOLDER = "__PTAID_DATA__"


def render():
    with open(DATA, encoding="utf-8") as f:
        data_blob = json.dumps(json.load(f), separators=(",", ":"))
    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    if PLACEHOLDER not in tpl:
        raise SystemExit(f"placeholder {PLACEHOLDER} not found in template")
    return tpl.replace(PLACEHOLDER, data_blob, 1)


def main():
    html = render()
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"wrote {OUT} ({len(html)//1024} KB)")


if __name__ == "__main__":
    main()

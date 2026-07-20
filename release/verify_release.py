#!/usr/bin/env python3
"""Pre-publication release gate — run from the release/ root BEFORE publishing.

This is the local counterpart to the CI "publication gate": a manual Zenodo zip
deposit (PUBLISH.md Route B) triggers no GitHub workflow, so the owner must run
this by hand before uploading. It exits non-zero until PUBLISH.md step 2 is done.

Checks:
  1. the private-development repo URL has been removed from the shipped files,
  2. CITATION.cff carries no leftover "placeholder" metadata,
  3. CITATION.cff identifies the release in a CFF-valid way — either
       Route A: a `repository-code:` line (a source-code repository URL), or
       Route B: a `doi:` line PLUS a `url:` (or `repository:`) landing page.
     (`repository-code` MUST be a VCS repo URL per the CFF 1.2 schema, so for a
      Zenodo-only deposit use `doi:` + `url:`, NOT `repository-code:` = a DOI.)
  4. SHA256SUMS matches the shipped artifacts.

Usage:  cd release && python3 verify_release.py
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRIVATE_URL = "github.com/Kamsheh96/civil-paper"
SEARCH_FILES = ["docs/index.html", "docs/index.template.html",
                "software/export_source_pdf.py", "README.md", "CITATION.cff",
                "software/README.md"]


def _read(rel):
    p = os.path.join(HERE, rel)
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8") as f:
        return f.read()


def check_private_url():
    hits = [rel for rel in SEARCH_FILES if PRIVATE_URL in _read(rel)]
    if hits:
        return [f"private repo URL '{PRIVATE_URL}' still present in: {', '.join(hits)} "
                f"(PUBLISH.md step 2)"]
    return []


def check_citation():
    cff = _read("CITATION.cff")
    errs = []
    if not cff:
        return ["CITATION.cff missing"]
    if "placeholder" in cff.lower():
        errs.append("CITATION.cff still carries placeholder metadata "
                    "(set the real date-released; PUBLISH.md step 2)")
    has_repo_code = re.search(r"^repository-code:", cff, re.M)
    has_doi = re.search(r"^doi:", cff, re.M)
    has_url = re.search(r"^(url|repository):", cff, re.M)
    if not (has_repo_code or (has_doi and has_url)):
        errs.append("CITATION.cff must identify the release: Route A needs a "
                    "'repository-code:' line, or Route B needs 'doi:' + 'url:' "
                    "(do NOT set repository-code to a DOI — it must be a repo URL)")
    return errs


def check_checksums():
    sums = _read("SHA256SUMS")
    if not sums:
        return ["SHA256SUMS missing"]
    errs = []
    for line in sums.splitlines():
        line = line.strip()
        if not line:
            continue
        digest, _, name = line.partition("  ")
        p = os.path.join(HERE, name)
        if not os.path.exists(p):
            errs.append(f"SHA256SUMS lists missing file: {name}")
            continue
        h = hashlib.sha256()
        with open(p, "rb") as f:
            h.update(f.read())
        if h.hexdigest() != digest:
            errs.append(f"checksum mismatch: {name}")
    return errs


def main():
    errs = check_private_url() + check_citation() + check_checksums()
    if errs:
        print("RELEASE GATE FAILED — not ready to publish:")
        for e in errs:
            print("  - " + e)
        sys.exit(1)
    print("RELEASE GATE PASSED — private URL removed, CITATION metadata set, checksums OK.")


if __name__ == "__main__":
    main()

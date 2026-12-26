"""The 8-page Engineering Proceedings paper: journal limits, freshness, agreement with the extended edition."""
import json
import os
import re
import sys

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
if not os.path.exists(os.path.join(ROOT, "paper", "build_proceedings.py")):
    pytest.skip("paper sources not present in this package", allow_module_level=True)
pymupdf = pytest.importorskip("pymupdf")
sys.path[:0] = [os.path.join(ROOT, "paper"), os.path.join(ROOT, "software")]
import build_proceedings as B  # noqa: E402

NUM = r"\d+(?:\.\d+)?"


@pytest.fixture(scope="module")
def pdf():
    with pymupdf.open(B.PUBLIC_PDF) as d:
        yield d


def test_pdf_is_current(pdf):
    ref = int(pdf.xref_get_key(-1, "Info")[1].split()[0])
    assert pdf.xref_get_key(ref, "SourceFingerprint")[1] == B.source_fingerprint(), \
        "stale: run python3 paper/build_proceedings.py"


def test_journal_limits(pdf):
    assert 4 <= len(pdf) <= B.MAX_PAGES
    assert len(B.plain(B.ABSTRACT).split()) <= B.MAX_ABSTRACT_WORDS
    assert 3 <= len(B.KEYWORDS.split(";")) <= 10


def test_fonts_embedded_and_no_unresolved_markup(pdf):
    for page in pdf:
        assert all(f[1] != "n/a" for f in page.get_fonts())
        assert not re.search(r"\[\[|\{\{|</?(?:i|b|su[bp])>", page.get_text())


def test_references_cited_once_listed_and_verified():
    assert set(B.citation_order()) == set(B.REFS)
    verified = open(os.path.join(ROOT, "paper", "references.json"), encoding="utf-8").read().lower()
    for key, ref in B.REFS.items():
        for doi in re.findall(r"doi\.org/([^}]+)", ref):
            assert doi.lower() in verified, f"{key}: DOI not in references.json"


def test_numbers_agree_with_extended_edition():
    """Every number in the text also stands in the extended edition, except those listed here."""
    own = {"0.38",                      # 0.015 in converted to mm
           "0.49", "0.02", "0.19",      # chart corrections, printed inside the extended edition's figure
           "12.1", "18.8"}              # analysis_extras.py sections 3 and 4 (chart as printed)
    with pymupdf.open(os.path.join(ROOT, "docs", "paper", "PT-flat-slab-design-aids.pdf")) as d:
        full = set(re.findall(NUM, " ".join(p.get_text() for p in d)))
    headings = {b[1].split()[0].rstrip(".") for b in B.BODY if b[0] in ("h1", "h2")}
    for s in B.strings():
        s = re.sub(r"\[\[.*?\]\]|\{\{.*?\}\}|<[^>]+>", "", s)
        missing = set(re.findall(NUM, s)) - full - own - headings
        assert not missing, (missing, s[:80])


def test_equation_matches_estimator():
    from analysis_extras import EQ_PRINTED
    eq = next(b for b in B.BODY if b[0] == "eq")[1]
    coeffs = EQ_PRINTED.values() if isinstance(EQ_PRINTED, dict) else EQ_PRINTED
    for c in coeffs:
        assert f"{abs(c):.4f}" in eq


def test_section_and_exhibit_cross_references():
    text = " ".join(B.strings())
    headings = {b[1].split()[0].rstrip(".") for b in B.BODY if b[0] in ("h1", "h2")}
    assert set(re.findall(r"Section (\d(?:\.\d)?)", text)) <= headings
    for kind, n in (("Figure", 3), ("Table", 2)):
        assert set(re.findall(kind + r" (\d)", text)) == {str(i + 1) for i in range(n)}

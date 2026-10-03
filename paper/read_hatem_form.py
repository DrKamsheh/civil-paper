#!/usr/bin/env python3
"""Read a filled author-query form and report the answers, grouped by item.

    python3 paper/read_hatem_form.py reply.pdf             # Markdown report on stdout
    python3 paper/read_hatem_form.py reply.pdf --json      # machine-readable
    python3 paper/read_hatem_form.py reply.pdf -o reply.md # write to a file

Blank fields (empty text, "— select —", unticked boxes) are skipped, so the report
shows only what was answered. Line breaks are normalised to "\\n" (Acrobat stores the
line breaks of multi-line fields as carriage returns). In the Markdown report every
typed value is escaped (so *, _, <, [ and the like show as typed) and the lines of a
multi-line answer end in hard breaks, so a list typed one item per line keeps its lines
when the report is rendered.

Item titles and question texts come from the reply itself: every form carries its own
schema (form-schema.json, embedded at build time), so an answer is always labelled with
the question it answered, even if build_hatem_form.py has changed since that version of
the form was sent. Only if a viewer dropped the attachment does the reader fall back to
the current builder; it then compares the reply's /SchemaFingerprint with the builder's
and warns when the questions may have moved. A field that neither schema knows is still
reported, under "Other fields".
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_hatem_form as B  # noqa: E402


def _norm(v):
    """Text values with \\r\\n or \\r line breaks (as Acrobat saves them) normalised to \\n."""
    return v.replace("\r\n", "\n").replace("\r", "\n") if isinstance(v, str) else v


def field_values(pdf_path):
    """{fully qualified field name: value} for every widget; check boxes give True/False."""
    import pymupdf
    out = {}
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            for w in page.widgets():
                v = w.field_value
                if w.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    v = v not in (False, None, "", "Off")
                elif v is None:
                    v = ""
                out[w.field_name] = _norm(v)
    return out


def _info_string(doc, key):
    info = doc.xref_get_key(-1, "Info")
    if info[0] != "xref":
        return None
    kind, val = doc.xref_get_key(int(info[1].split()[0]), key)
    return val if kind == "string" else None


def form_fingerprint(pdf_path):
    """The reply's /SourceFingerprint (sha256 of the builder that made it), or None."""
    import pymupdf
    with pymupdf.open(pdf_path) as doc:
        return _info_string(doc, "SourceFingerprint")


def form_schema(pdf_path):
    """(schema, where): the reply's embedded schema ('reply'), else the current builder's ('builder')."""
    import pymupdf
    with pymupdf.open(pdf_path) as doc:
        if B.SCHEMA_FILE in doc.embfile_names():
            try:
                schema = json.loads(doc.embfile_get(B.SCHEMA_FILE).decode("utf-8"))
                if isinstance(schema, dict) and "fields" in schema and "items" in schema:
                    return schema, "reply"
            except (ValueError, UnicodeDecodeError):
                pass
    return B.form_schema(), "builder"


def _blank(v):
    if isinstance(v, bool):
        return not v
    v = str(v).strip()
    return v == "" or v == B.SELECT


def read_form(pdf_path):
    """Structured report of the answered fields of a filled form."""
    import pymupdf
    values = field_values(pdf_path)
    schema, where = form_schema(pdf_path)
    with pymupdf.open(pdf_path) as doc:
        fp, sfp = _info_string(doc, "SourceFingerprint"), _info_string(doc, "SchemaFingerprint")
    current_sfp = B.schema_fingerprint()
    rep = {"file": os.path.abspath(pdf_path), "form_fingerprint": fp,
           "current_fingerprint": B.source_fingerprint(), "schema_source": where,
           "schema_fingerprint": B.schema_fingerprint(schema) if where == "reply" else sfp,
           "current_schema_fingerprint": current_sfp, "respondent": {}, "findings_views": {},
           "findings_comments": None, "items": [], "closing": {}, "other_fields": {}}
    rep["fingerprint_matches"] = fp == rep["current_fingerprint"]
    rep["schema_matches"] = rep["schema_fingerprint"] == current_sfp
    items = {it["id"]: it for it in schema["items"]}
    asks = {(it["id"], a["letter"]): a for it in schema["items"] for a in it["asks"]}
    titles = {f["id"]: f["title"] for f in schema.get("findings", [])}
    known = set()
    by_item = {}
    for spec in schema["fields"]:
        name = spec["name"]
        known.add(name)
        v = values.get(name)
        if v is None or _blank(v):
            continue
        v = v.strip() if isinstance(v, str) else v
        item, role = spec["item"], spec["role"]
        if item == "F":
            if role in ("view", "comment"):
                fv = rep["findings_views"].setdefault(spec["letter"], {"title": titles.get(spec["letter"], ""),
                                                                       "view": None})
                fv[role] = v
            else:
                rep["findings_comments"] = v
        elif item == "closing" and role in ("name", "date"):
            rep["respondent"][spec["label"]] = v
        elif item in ("closing", "cover"):
            rep["closing" if item == "closing" else "respondent"][spec["label"]] = v
        else:
            it = by_item.setdefault(item, {"answers": {}, "status": None, "files": None})
            if role in ("status", "files"):
                it[role] = v
                continue
            letter = spec["letter"]
            a = asks.get((item, letter), {"q": spec["label"], "kind": "?"})
            e = it["answers"].setdefault(letter, {"letter": letter, "question": a["q"], "kind": a["kind"]})
            if role == "cell":
                e.setdefault("cells", []).append({"cell": name.split(".")[-1], "label": spec["label"], "value": v})
            elif role == "basis":
                e.setdefault("basis", []).append({"key": name.split(".")[-1], "label": spec["label"], "value": v})
            else:
                e[{"answer": "answer", "notes": "notes", "choice": "choice", "can": "can_provide",
                   "date": "expected_date"}.get(role, role)] = v
    for iid, got in by_item.items():
        it = items.get(iid, {"id": iid, "title": "", "part": None, "prio": None})
        rep["items"].append({"id": iid, "title": it["title"], "part": it["part"], "priority": it["prio"],
                             "status": got["status"], "files": got["files"],
                             "answers": [got["answers"][k] for k in sorted(got["answers"])]})
    order = {it["id"]: i for i, it in enumerate(schema["items"])}
    rep["items"].sort(key=lambda it: order.get(it["id"], len(order)))
    for name, v in values.items():
        if name not in known and not _blank(v):
            rep["other_fields"][name] = v.strip() if isinstance(v, str) else v
    return rep


_MD_INLINE = re.compile(r"([\\`*_\[\]<>~|])")
_MD_LEAD = re.compile(r"^(\s*)(?:([#+=-])(?=[\s#+=-]|$)|(\d+)([.)])(?=\s|$))")


def _md(text):
    """A typed value made safe for Markdown: inline metacharacters (including >) are backslash-escaped, and
    so is a line-leading heading, list, thematic-break or setext marker, so a renderer shows the value as
    typed."""
    out = []
    for line in str(text).split("\n"):
        line = _MD_INLINE.sub(r"\\\1", line)
        line = _MD_LEAD.sub(lambda m: m.group(1) + ("\\" + m.group(2) if m.group(2)
                                                    else m.group(3) + "\\" + m.group(4)), line)
        out.append(line)
    return "\n".join(out)


def _quote(text, indent=""):
    """A multi-line value as a Markdown block quote: escaped, one quoted line per typed line, each line
    that continues a paragraph ending in a hard break (two spaces) so renderers keep the line structure."""
    lines = str(text).splitlines()
    out = []
    for i, line in enumerate(lines):
        if not line.strip():
            out.append(indent + ">")
            continue
        more = i + 1 < len(lines) and lines[i + 1].strip()
        out.append(indent + "> " + _md(line) + ("  " if more else ""))
    return "\n".join(out)


def _inline(text):
    """A value on one Markdown line: escaped, its typed lines joined with ' / '."""
    return _md(" / ".join(x.strip() for x in str(text).splitlines() if x.strip()))


def _version_line(rep):
    s, cur = rep["schema_fingerprint"], rep["current_schema_fingerprint"]
    if rep["schema_source"] == "reply":
        if rep["schema_matches"]:
            line = f"*Form version:* same questions as the current form (schema `{cur[:16]}`)"
        else:
            line = (f"*Form version:* **earlier questions** (schema `{s[:16]}`; current `{cur[:16]}`) — "
                    "answers are labelled with the reply’s own questions")
    elif s is None:
        line = ("*Form version:* no schema or fingerprint in the reply — labels are the current form’s and "
                "may not match the questions that were answered")
    elif rep["schema_matches"]:
        line = (f"*Form version:* same questions as the current form (schema `{cur[:16]}`; the embedded copy "
                "was not found, labels are the current form’s)")
    else:
        line = (f"*Form version:* **questions differ** from the current form (schema `{s[:16]}`; current "
                f"`{cur[:16]}`) and the reply’s own copy was not found — check each answer against that "
                "version before using it")
    if rep["form_fingerprint"] and not rep["fingerprint_matches"]:
        line += " · built by an earlier revision of build_hatem_form.py"
    return line


def to_markdown(rep):
    L = ["# Author query form — reply", ""]
    L.append(f"*File:* `{os.path.basename(rep['file'])}`  ")
    L += [_version_line(rep), ""]
    if rep["respondent"]:
        L += ["## Respondent", ""] + [f"- **{_md(k)}:** {_inline(v)}" for k, v in rep["respondent"].items()] + [""]
    if rep["findings_views"] or rep["findings_comments"]:
        L += ["## Findings (Part 1)", ""]
        for fid, fv in rep["findings_views"].items():
            view = f": **{_inline(fv['view'])}**" if fv.get("view") else ""
            L.append(f"- **{_md(fid)}** {_md(fv['title'])}{view}")
            if fv.get("comment"):
                L += ["", _quote(fv["comment"], indent="  "), ""]
        if rep["findings_views"]:
            L.append("")
        if rep["findings_comments"]:
            L += ["General comments:", "", _quote(rep["findings_comments"]), ""]
    for it in rep["items"]:
        L += [f"## {_md(it['id'])} — {_md(it['title'])}", ""]
        meta = []
        if it["status"]:
            meta.append(f"**Status:** {_inline(it['status'])}")
        if it["files"]:
            files = [x.strip() for x in str(it["files"]).splitlines() if x.strip()]
            meta.append(f"**Files sent:** {_md('; '.join(files))}")
        if meta:
            L += [" · ".join(meta), ""]
        for a in it["answers"]:
            L.append(f"**({_md(a['letter'])})** {_md(a['question'])}")
            L.append("")
            if "choice" in a:
                L.append(f"- Answer: **{_inline(a['choice'])}**")
            if "can_provide" in a or "expected_date" in a:
                bits = []
                if "can_provide" in a:
                    bits.append(f"Can provide: **{_inline(a['can_provide'])}**")
                if "expected_date" in a:
                    bits.append(f"Expected date: {_inline(a['expected_date'])}")
                L.append("- " + " · ".join(bits))
            for c in a.get("cells", []):
                L.append(f"- {_md(c['label'])}: **{_inline(c['value'])}**")
            for b in a.get("basis", []):
                L.append(f"- *{_md(b['label'])}:* {_inline(b['value'])}")
            if any(k in a for k in ("choice", "can_provide", "expected_date", "cells", "basis")):
                L.append("")
            for k in ("answer", "notes"):
                if k in a:
                    L += [_quote(a[k]), ""]
    if rep["closing"]:
        L += ["## Closing", ""]
        for k, v in rep["closing"].items():
            if isinstance(v, bool):
                L.append(f"- **{_md(k)}:** {'yes' if v else 'no'}")
            elif "\n" in str(v):
                L += [f"- **{_md(k)}:**", "", _quote(v, indent="  "), ""]
            else:
                L.append(f"- **{_md(k)}:** {_md(v)}")
        L.append("")
    if rep["other_fields"]:
        L += ["## Other fields (not in the form’s schema)", ""]
        L += [f"- `{k.replace('`', '')}`: {_inline(v)}" for k, v in rep["other_fields"].items()] + [""]
    if not (rep["respondent"] or rep["items"] or rep["closing"] or rep["findings_comments"]
            or rep["findings_views"]):
        L += ["*No answered fields found.*", ""]
    return "\n".join(L).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report the answers of a filled author-query form.")
    ap.add_argument("pdf", help="the filled, saved form")
    ap.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    ap.add_argument("-o", "--out", help="write the report to this file")
    a = ap.parse_args(argv)
    if not os.path.exists(a.pdf):
        ap.error(f"no such file: {a.pdf}")
    rep = read_form(a.pdf)
    text = json.dumps(rep, indent=2, ensure_ascii=False) + "\n" if a.json else to_markdown(rep)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

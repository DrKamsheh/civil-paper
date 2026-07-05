#!/usr/bin/env python3
"""Generate an interactive (fillable) PDF questionnaire for Dr. Sadek.

Purpose: collect the ADAPT-Builder modelling settings behind Sadek (2022) so the
~12% prestressing-steel difference against the RAM-Concept study (Kotb, 2025) in
the 8-10 m overlap can be itemised rather than left as an unattributable residual,
and so the two studies' reported rates are confirmed to be defined the same way.

Produces sadek/Sadek-design-settings-questionnaire.pdf with AcroForm fields
(text, radio, dropdown) that open and fill in any standard PDF reader.

Run:  python3 sadek/sadek_questionnaire.py
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

OUT = os.path.join(os.path.dirname(__file__), "Sadek-design-settings-questionnaire.pdf")

PAGE_W, PAGE_H = A4
LM, RM = 42, 42                      # left / right margins
TM, BM = 48, 46                      # top / bottom margins
CONTENT_W = PAGE_W - LM - RM

INK = HexColor("#1a1a1a")
MUTE = HexColor("#555555")
ACCENT = HexColor("#14532d")         # deep green section bars
BAR_TXT = white
FIELD_BORDER = HexColor("#9aa0a6")
FIELD_BG = HexColor("#f4f6f8")

FONT = "Helvetica"
FONT_B = "Helvetica-Bold"
FONT_I = "Helvetica-Oblique"


class Form:
    def __init__(self, path):
        self.c = canvas.Canvas(path, pagesize=A4)
        self.c.setTitle("Sadek (2022) — ADAPT-Builder design-settings questionnaire")
        self.af = self.c.acroForm
        self.y = PAGE_H - TM
        self.page = 1
        self._footer()

    # ---- page management -------------------------------------------------
    def _footer(self):
        self.c.setFont(FONT, 7.5)
        self.c.setFillColor(MUTE)
        self.c.drawString(LM, 26, "PT flat-slab design-aid study — comparison with Sadek (2022). "
                                  "Fillable form; save after completing.")
        self.c.drawRightString(PAGE_W - RM, 26, f"Page {self.page}")
        self.c.setFillColor(INK)

    def _need(self, h):
        if self.y - h < BM:
            self.c.showPage()
            self.page += 1
            self.y = PAGE_H - TM
            self._footer()

    # ---- content blocks --------------------------------------------------
    def title(self, text, sub_lines):
        self.c.setFont(FONT_B, 15)
        self.c.setFillColor(INK)
        self.c.drawString(LM, self.y, text)
        self.y -= 20
        self.c.setFont(FONT, 9.2)
        self.c.setFillColor(MUTE)
        for para in sub_lines:
            for ln in simpleSplit(para, FONT, 9.2, CONTENT_W):
                self.c.drawString(LM, self.y, ln)
                self.y -= 12
            self.y -= 3
        self.c.setFillColor(INK)
        self.y -= 4

    def section(self, letter, title, note=None):
        self._need(52 + (14 if note else 0))
        self.y -= 6
        h = 20
        self.c.setFillColor(ACCENT)
        self.c.rect(LM, self.y - h + 4, CONTENT_W, h, fill=1, stroke=0)
        self.c.setFillColor(BAR_TXT)
        self.c.setFont(FONT_B, 11)
        self.c.drawString(LM + 8, self.y - h + 10, f"Section {letter}   {title}")
        self.c.setFillColor(INK)
        self.y -= h + 6
        if note:
            self.c.setFont(FONT_I, 8.6)
            self.c.setFillColor(MUTE)
            for ln in simpleSplit(note, FONT_I, 8.6, CONTENT_W):
                self.c.drawString(LM, self.y, ln)
                self.y -= 11
            self.c.setFillColor(INK)
            self.y -= 3

    def _label(self, tag, text, w=CONTENT_W, hint=None):
        self.c.setFont(FONT_B, 9.3)
        self.c.setFillColor(INK)
        self.c.drawString(LM, self.y, tag)
        self.c.setFont(FONT, 9.3)
        lines = simpleSplit(text, FONT, 9.3, w - 26)
        self.c.drawString(LM + 26, self.y, lines[0])
        last = lines[-1]
        self.y -= 12
        for ln in lines[1:]:
            self.c.drawString(LM + 26, self.y, ln)
            self.y -= 12
        if hint:
            # draw the hint in muted italic just after the last prompt line
            lx = LM + 26 + self.c.stringWidth(last, FONT, 9.3) + 8
            hy = self.y + 12
            if lx + self.c.stringWidth(hint, FONT_I, 8.4) > PAGE_W - RM:
                lx = LM + 26
                self.y -= 11
                hy = self.y + 12
            self.c.setFont(FONT_I, 8.4)
            self.c.setFillColor(MUTE)
            self.c.drawString(lx, hy, hint)
            self.c.setFillColor(INK)

    def text_field(self, tag, prompt, name, lines=1, unit=None):
        fh = 15 * lines
        self._need(22 + fh)
        self._label(tag, prompt + (f"   [{unit}]" if unit else ""))
        self.y -= 2
        self.af.textfield(
            name=name, tooltip=prompt, x=LM + 26, y=self.y - fh + 2,
            width=CONTENT_W - 26, height=fh, borderWidth=0.6,
            borderColor=FIELD_BORDER, fillColor=FIELD_BG, fontSize=9.5,
            fieldFlags=("multiline" if lines > 1 else ""), forceBorder=True)
        self.y -= fh + 8

    def text_row(self, tag, prompt, fields):
        """Several short fields on one line: fields = [(label, name), ...]."""
        self._need(40)
        self._label(tag, prompt)
        self.y -= 2
        n = len(fields)
        gap = 12
        fw = (CONTENT_W - 26 - gap * (n - 1)) / n
        x = LM + 26
        for lbl, nm in fields:
            self.c.setFont(FONT, 8.2)
            self.c.setFillColor(MUTE)
            self.c.drawString(x, self.y - 10, lbl)
            self.c.setFillColor(INK)
            self.af.textfield(name=nm, tooltip=lbl, x=x, y=self.y - 27,
                              width=fw, height=15, borderWidth=0.6,
                              borderColor=FIELD_BORDER, fillColor=FIELD_BG,
                              fontSize=9.5, forceBorder=True)
            x += fw + gap
        self.y -= 34

    def dropdown(self, tag, prompt, name, options):
        """Single-select as a dropdown — inherently one value, so it works
        identically in every PDF reader (no radio mutual-exclusion quirks)."""
        self._need(34)
        self._label(tag, prompt)
        self.y -= 2
        fh = 16
        ph = "-- select --"   # placeholder default (reportlab needs a truthy value; ASCII only)
        self.af.choice(name=name, value=ph, options=[ph] + list(options),
                       x=LM + 26, y=self.y - fh + 2, width=CONTENT_W - 26, height=fh,
                       borderWidth=0.6, borderColor=FIELD_BORDER, fillColor=FIELD_BG,
                       fontSize=9.5, fieldFlags="combo", forceBorder=True, tooltip=prompt)
        self.y -= fh + 8

    def radio(self, tag, prompt, name, options):
        # measure wrapping
        self._need(30)
        self._label(tag, prompt, hint="(select one)")
        self.y -= 4
        size = 11
        x = LM + 26
        row_h = 18
        self.c.setFont(FONT, 9)
        for i, opt in enumerate(options):
            tw = self.c.stringWidth(opt, FONT, 9)
            need = size + 5 + tw + 16
            if x + need > PAGE_W - RM:
                x = LM + 26
                self.y -= row_h
                self._need(row_h + 4)
            self.af.radio(name=name, value=opt.replace(" ", "_")[:24],
                          selected=False, x=x, y=self.y - size + 1, size=size,
                          buttonStyle="circle", shape="circle", fieldFlags="radio",
                          borderWidth=0.7, borderColor=FIELD_BORDER, fillColor=FIELD_BG,
                          tooltip=f"{prompt} — {opt}", forceBorder=True)
            self.c.setFillColor(INK)
            self.c.drawString(x + size + 5, self.y - size + 3, opt)
            x += need
        self.y -= row_h + 6

    def checkbox_group(self, tag, prompt, name, options):
        """Multi-select: each option is an independent checkbox field."""
        self._need(30)
        self._label(tag, prompt, hint="(select all that apply)")
        self.y -= 4
        size = 11
        x = LM + 26
        row_h = 18
        self.c.setFont(FONT, 9)
        for i, opt in enumerate(options):
            tw = self.c.stringWidth(opt, FONT, 9)
            need = size + 5 + tw + 16
            if x + need > PAGE_W - RM:
                x = LM + 26
                self.y -= row_h
                self._need(row_h + 4)
            self.af.checkbox(name=f"{name}_{i}", checked=False, x=x, y=self.y - size + 1,
                             size=size, buttonStyle="check", shape="square",
                             borderWidth=0.7, borderColor=FIELD_BORDER, fillColor=FIELD_BG,
                             tooltip=f"{prompt} — {opt}", forceBorder=True)
            self.c.setFillColor(INK)
            self.c.drawString(x + size + 5, self.y - size + 3, opt)
            x += need
        self.y -= row_h + 6

    def spacer(self, h=6):
        self.y -= h

    def save(self):
        self.c.save()


def build():
    f = Form(OUT)
    f.title(
        "ADAPT-Builder design-settings questionnaire",
        ["For Dr. M. Sadek — post-tensioned flat-slab design-aid study (2022).",
         "We are preparing a parallel study of two-way PT flat slabs to the Egyptian Code, run in "
         "RAM Concept (Kotb, 2025). In the 8.0–10.0 m spans that overlap your ADAPT-Builder study, the "
         "two sets of prestressing-steel rates differ by about 12%. We have attributed part of this to "
         "the analysis software and have confirmed the ECP edition does not drive it; the remainder "
         "depends on modelling choices we cannot infer from the thesis. Your answers let us explain the "
         "difference rigorously and cite your work accurately.",
         "Please answer for the overlap spans; where a value varied with span, give it at 9.0 m or note "
         "the range. Leave blank anything you would rather discuss directly. Thank you."])

    f.section("A", "Software and code basis")
    f.text_field("A1", "ADAPT-Builder version used (e.g. Builder 2015 / 2017)", "a1_version")
    f.dropdown("A2", "Base design code selected inside ADAPT's design settings",
               "a2_basecode", ["ACI 318", "Eurocode 2", "BS 8110", "AS 3600", "Other"])
    f.text_field("A2b", "If ACI 318 or Other above, state the exact edition/year", "a2_edition")
    f.dropdown("A3", "ECP 203 edition whose allowable stresses you applied",
               "a3_ecp", ["2007", "2017", "Both", "Other"])
    f.text_field("A3b", "If Other above, please specify", "a3_other")
    f.dropdown("A4", "Did ultimate strength (ULS) ever require steel beyond the serviceability need?",
               "a4_uls", ["No, service governed", "Yes, occasionally", "Yes, often"])

    f.section("B", "Materials and tendon properties")
    f.text_row("B1", "Concrete unit weight and strand strength",
               [("Unit weight (kN/m³)", "b1_unitwt"), ("Strand f_pu (MPa)", "b1_fpu")])
    f.text_row("B2", "Strand geometry and mild-steel grade",
               [("Strand area (mm²)", "b2_area"), ("Rebar f_y (MPa)", "b2_fy")])
    f.dropdown("B3", "Tendon system", "b3_system", ["Bonded", "Unbonded"])
    f.text_field("B4", "Jacking stress applied, as a fraction of f_pu (e.g. 0.80) or in MPa",
                 "b4_jacking")

    f.section("C", "Prestress design parameters",
              "These are the primary candidate mechanisms for the residual difference.")
    f.text_row("C1", "Load balancing and precompression",
               [("Dead load balanced (%)", "c1_balance"), ("Avg precompression min P/A (MPa)", "c1_precomp")])
    f.text_field("C2", "Tendon cover to centroid (CGS) from the soffit at the low point",
                 "c2_cgs", unit="mm")
    f.text_row("C3", "Prestress losses assumed",
               [("Total long-term loss (%)", "c3_loss")])
    f.dropdown("C4", "How were losses determined?", "c4_lossbasis",
               ["Lump-sum %", "Detailed (friction, wobble, anchorage, creep, shrinkage, relaxation)"])

    f.section("D", "Allowable stresses you entered",
              "ADAPT does not run ECP natively, so these limits are computed by the designer and typed in. "
              "Give the value (MPa) or the ECP formula you used for each.")
    f.text_field("D1", "Transfer stage — allowable compressive stress", "d1_tc")
    f.text_field("D2", "Transfer stage — allowable tensile stress", "d2_tt")
    f.text_field("D3", "Service stage — allowable compressive stress", "d3_sc")
    f.text_field("D4", "Service stage — allowable tensile stress (and the k factor used for flat slabs)",
                 "d4_st")
    f.text_field("D5", "Deflection limit applied (e.g. span/250) and whether deflection ever governed",
                 "d5_defl")

    f.section("E", "Geometry and modelling")
    f.text_row("E1", "Supports and tendon layout",
               [("Column size (mm × mm)", "e1_col"), ("Banded-tendon band width (m)", "e1_band")])
    f.text_row("E2", "Slab thickness adopted at each overlap span",
               [("8 m (mm)", "e2_t8"), ("9 m (mm)", "e2_t9"), ("10 m (mm)", "e2_t10")])
    f.text_field("E3", "Span-to-depth ratio rule used to set thickness", "e3_spandepth")
    f.dropdown("E4", "Drop panels or column capitals used?", "e4_drops",
               ["None (flat plate)", "Drop panels", "Column capitals"])

    f.section("F", "Definition of the reported steel rate",
              "So a 'difference' is real physics, not a definitions mismatch with our kg/m².")
    f.dropdown("F1", "Your reported rate (kg/m²) counts", "f1_counts",
               ["Prestressing steel only", "PT + minimum mild steel", "Total reinforcement"])
    f.dropdown("F2", "Area basis for the kg/m²", "f2_area",
               ["Gross panel area (span x span)", "Other"])
    f.text_field("F2b", "If Other above, please specify", "f2_other")
    f.dropdown("F3", "Does it include anchorage / dead-end / wastage allowance?", "f3_anchor",
               ["Yes", "No", "Not sure"])

    f.section("G", "Overlap data and collaboration")
    f.dropdown("G1", "Can you share your per-case results at 8, 9 and 10 m (the overlap band)?",
               "g1_share", ["Yes, will send", "Yes, on request", "Prefer to discuss first", "No"])
    f.checkbox_group("G2", "Preferred attribution in our paper", "g2_attrib",
                     ["Citation only", "Acknowledgement", "Discuss co-authorship"])
    f.text_field("G3", "In your view, the most likely reason ADAPT rates might differ from a "
                       "RAM-Concept ACI-base model:", "g3_reason", lines=5)
    f.text_field("G4", "Any correction or erratum to your published tables you are aware of:",
                 "g4_errata", lines=4)
    f.text_field("G6", "Anything else that would help us interpret or reproduce your results:",
                 "g6_notes", lines=6)
    f.text_row("G7", "Contact",
               [("Best email", "g7_email"), ("Date", "g7_date")])

    f.save()
    return OUT


if __name__ == "__main__":
    path = build()
    print("wrote", path)

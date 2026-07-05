#!/usr/bin/env python3
"""Generate an interactive (fillable) PDF questionnaire for Dr. Sadek.

Purpose: collect the ADAPT-Builder modelling settings behind Sadek (2022) so the
~12% prestressing-steel difference against the RAM-Concept study (Kotb, 2025) in
the 8-10 m overlap can be itemised rather than left as an unattributable residual,
and so the two studies' reported rates are confirmed to be defined the same way.

Design note: every answer is a TEXT field (no radio buttons, dropdowns or
checkboxes). Selection widgets render inconsistently across PDF readers -- some
mobile viewers let radios multi-select or leave a stale highlight, and dropdowns
are unreliable too. A text box behaves identically everywhere, cannot hold two
values, and gives room to elaborate (including "Other"). Options are printed
under each question so the respondent just types their choice.

Run:  python3 sadek/sadek_questionnaire.py
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

OUT = os.path.join(os.path.dirname(__file__), "Sadek-design-settings-questionnaire.pdf")

PAGE_W, PAGE_H = A4
LM, RM = 46, 46                      # left / right margins
TM, BM = 50, 48                      # top / bottom margins
CONTENT_W = PAGE_W - LM - RM
IND = 28                             # indent for fields / option text under a label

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
        self.c.drawString(LM, 28, "PT flat-slab design-aid study — comparison with Sadek (2022). "
                                  "Fillable form; type your answers and save.")
        self.c.drawRightString(PAGE_W - RM, 28, f"Page {self.page}")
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
        self.y -= 22
        self.c.setFont(FONT, 9.2)
        self.c.setFillColor(MUTE)
        for para in sub_lines:
            for ln in simpleSplit(para, FONT, 9.2, CONTENT_W):
                self.c.drawString(LM, self.y, ln)
                self.y -= 12.5
            self.y -= 4
        self.c.setFillColor(INK)
        self.y -= 6

    def section(self, letter, title, note=None):
        self._need(60 + (16 if note else 0))
        self.y -= 10
        h = 21
        self.c.setFillColor(ACCENT)
        self.c.rect(LM, self.y - h + 4, CONTENT_W, h, fill=1, stroke=0)
        self.c.setFillColor(BAR_TXT)
        self.c.setFont(FONT_B, 11)
        self.c.drawString(LM + 9, self.y - h + 10, f"Section {letter}   {title}")
        self.c.setFillColor(INK)
        self.y -= h + 9
        if note:
            self.c.setFont(FONT_I, 8.6)
            self.c.setFillColor(MUTE)
            for ln in simpleSplit(note, FONT_I, 8.6, CONTENT_W):
                self.c.drawString(LM, self.y, ln)
                self.y -= 11.5
            self.c.setFillColor(INK)
            self.y -= 5

    def _label(self, tag, text):
        self.c.setFont(FONT_B, 9.4)
        self.c.setFillColor(INK)
        self.c.drawString(LM, self.y, tag)
        self.c.setFont(FONT, 9.4)
        for i, ln in enumerate(simpleSplit(text, FONT, 9.4, CONTENT_W - IND)):
            self.c.drawString(LM + IND, self.y, ln)
            self.y -= 13
        self.y += 0

    def _box(self, name, tooltip, lines=1):
        fh = 16 * lines
        self.af.textfield(
            name=name, tooltip=tooltip, x=LM + IND, y=self.y - fh + 2,
            width=CONTENT_W - IND, height=fh, borderWidth=0.6,
            borderColor=FIELD_BORDER, fillColor=FIELD_BG, fontSize=9.5,
            fieldFlags=("multiline" if lines > 1 else ""), forceBorder=True)
        self.y -= fh + 14

    def field(self, tag, prompt, name, lines=1, unit=None):
        self._need(24 + 16 * lines + 14)
        self._label(tag, prompt + (f"   [{unit}]" if unit else ""))
        self.y -= 3
        self._box(name, prompt, lines)

    def choice(self, tag, prompt, options, name, multi=False):
        """Print the options as guidance, then a text box to type the choice."""
        self._need(46)
        self._label(tag, prompt)
        # options line(s)
        self.c.setFont(FONT_I, 8.5)
        self.c.setFillColor(MUTE)
        opt = "Choose one:  " + "    /    ".join(options)
        if multi:
            opt = "Choose any that apply:  " + "    /    ".join(options)
        for ln in simpleSplit(opt, FONT_I, 8.5, CONTENT_W - IND):
            self.c.drawString(LM + IND, self.y, ln)
            self.y -= 11.5
        self.c.setFillColor(INK)
        self.y -= 3
        self._box(name, prompt, 1)

    def row(self, tag, prompt, fields):
        """Several short boxes on one line: fields = [(sublabel, name), ...]."""
        self._need(48)
        self._label(tag, prompt)
        self.y -= 4
        n = len(fields)
        gap = 14
        fw = (CONTENT_W - IND - gap * (n - 1)) / n
        x = LM + IND
        for lbl, nm in fields:
            self.c.setFont(FONT, 8.3)
            self.c.setFillColor(MUTE)
            self.c.drawString(x, self.y - 10, lbl)
            self.c.setFillColor(INK)
            self.af.textfield(name=nm, tooltip=lbl, x=x, y=self.y - 28,
                              width=fw, height=16, borderWidth=0.6,
                              borderColor=FIELD_BORDER, fillColor=FIELD_BG,
                              fontSize=9.5, forceBorder=True)
            x += fw + gap
        self.y -= 40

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
         "Just type into each box (for the multiple-choice items, type the option that applies). Answer "
         "for the overlap spans; where a value varied with span, give it at 9.0 m or note the range. "
         "Leave blank anything you would rather discuss directly. Thank you."])

    f.section("A", "Software and code basis")
    f.field("A1", "ADAPT-Builder version used (e.g. Builder 2015 / 2017)", "a1_version")
    f.choice("A2", "Base design code selected inside ADAPT's design settings",
             ["ACI 318", "Eurocode 2", "BS 8110", "AS 3600", "Other (name it)"], "a2_basecode")
    f.field("A2b", "If ACI 318 or Other above, state the exact edition/year", "a2_edition")
    f.choice("A3", "ECP 203 edition whose allowable stresses you applied",
             ["2007", "2017", "Both", "Other"], "a3_ecp")
    f.choice("A4", "Did ultimate strength (ULS) ever require steel beyond the serviceability need?",
             ["No — service governed", "Yes, occasionally", "Yes, often"], "a4_uls")

    f.section("B", "Materials and tendon properties")
    f.row("B1", "Concrete unit weight and strand strength",
          [("Unit weight (kN/m³)", "b1_unitwt"), ("Strand f_pu (MPa)", "b1_fpu")])
    f.row("B2", "Strand geometry and mild-steel grade",
          [("Strand area (mm²)", "b2_area"), ("Rebar f_y (MPa)", "b2_fy")])
    f.choice("B3", "Tendon system", ["Bonded", "Unbonded"], "b3_system")
    f.field("B4", "Jacking stress applied, as a fraction of f_pu (e.g. 0.80) or in MPa", "b4_jacking")

    f.section("C", "Prestress design parameters",
              "These are the primary candidate mechanisms for the residual difference.")
    f.row("C1", "Load balancing and precompression",
          [("Dead load balanced (%)", "c1_balance"), ("Avg precompression min P/A (MPa)", "c1_precomp")])
    f.field("C2", "Tendon cover to centroid (CGS) from the soffit at the low point", "c2_cgs", unit="mm")
    f.row("C3", "Prestress losses assumed", [("Total long-term loss (%)", "c3_loss")])
    f.choice("C4", "How were losses determined?",
             ["Lump-sum %", "Detailed (friction, wobble, anchorage, creep, shrinkage, relaxation)"],
             "c4_lossbasis")

    f.section("D", "Allowable stresses you entered",
              "ADAPT does not run ECP natively, so these limits are computed by the designer and typed in. "
              "Give the value (MPa) or the ECP formula you used for each.")
    f.field("D1", "Transfer stage — allowable compressive stress", "d1_tc")
    f.field("D2", "Transfer stage — allowable tensile stress", "d2_tt")
    f.field("D3", "Service stage — allowable compressive stress", "d3_sc")
    f.field("D4", "Service stage — allowable tensile stress (and the k factor used for flat slabs)", "d4_st")
    f.field("D5", "Deflection limit applied (e.g. span/250) and whether deflection ever governed",
            "d5_defl", lines=2)

    f.section("E", "Geometry and modelling")
    f.row("E1", "Supports and tendon layout",
          [("Column size (mm × mm)", "e1_col"), ("Banded-tendon band width (m)", "e1_band")])
    f.row("E2", "Slab thickness adopted at each overlap span",
          [("8 m (mm)", "e2_t8"), ("9 m (mm)", "e2_t9"), ("10 m (mm)", "e2_t10")])
    f.field("E3", "Span-to-depth ratio rule used to set thickness", "e3_spandepth")
    f.choice("E4", "Drop panels or column capitals used?",
             ["None (flat plate)", "Drop panels", "Column capitals"], "e4_drops")

    f.section("F", "Definition of the reported steel rate",
              "So a 'difference' is real physics, not a definitions mismatch with our kg/m².")
    f.choice("F1", "Your reported rate (kg/m²) counts",
             ["Prestressing steel only", "PT + minimum mild steel", "Total reinforcement"], "f1_counts")
    f.choice("F2", "Area basis for the kg/m²",
             ["Gross panel area (span × span)", "Other (name it)"], "f2_area")
    f.choice("F3", "Does it include anchorage / dead-end / wastage allowance?",
             ["Yes", "No", "Not sure"], "f3_anchor")

    f.section("G", "Overlap data and collaboration")
    f.choice("G1", "Can you share your per-case results at 8, 9 and 10 m (the overlap band)?",
             ["Yes — will send", "Yes — on request", "Prefer to discuss first", "No"], "g1_share")
    f.choice("G2", "Preferred attribution in our paper",
             ["Citation only", "Acknowledgement", "Discuss co-authorship"], "g2_attrib", multi=True)
    f.field("G3", "In your view, the most likely reason ADAPT rates might differ from a "
                  "RAM-Concept ACI-base model:", "g3_reason", lines=5)
    f.field("G4", "Any correction or erratum to your published tables you are aware of:",
            "g4_errata", lines=4)
    f.field("G5", "Anything else that would help us interpret or reproduce your results:",
            "g5_notes", lines=6)
    f.row("G6", "Contact", [("Best email", "g6_email"), ("Date", "g6_date")])

    f.save()
    return OUT


if __name__ == "__main__":
    path = build()
    print("wrote", path)

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ptaid import estimate, _grid_rate  # noqa: E402

DATA = json.load(open(os.path.join(os.path.dirname(__file__), "..", "ptaid", "data.json")))


def test_dataset_complete():
    # 5 X-spans x 9 load cases x 5 Y-spans x 3 strengths = 675 values
    n = sum(1 for x in DATA.values() for case in x.values() for yv in case.values()
            for k in yv if k in ("30", "35", "40"))
    assert n == 675


def test_grid_points_exact():
    # interpolation at grid points must reproduce the table values exactly
    for xs, cases in DATA.items():
        for case, ys in cases.items():
            dl, ll = float(case[1]), float(case[3])
            for ystr, vals in ys.items():
                for f in ("30", "35", "40"):
                    r = estimate(float(xs), float(ystr), dl, ll, float(f))
                    assert r["rate_kg_m2"] == pytest.approx(vals[f], abs=5e-4)
                    assert r["inside_grid"]


def test_worked_example_appendix_a():
    # Thesis Appendix A: hospital, X=9, Y=7, fcu=40, D=4, L=4 -> curve read 5.7 kg/m2
    r = estimate(9, 7, 4, 4, 40)
    assert r["rate_kg_m2"] == pytest.approx(5.71, abs=0.01)


def test_interpolation_between_grid_points():
    lo = estimate(6, 6, 2, 2, 30)["rate_kg_m2"]
    hi = estimate(6, 7, 2, 2, 30)["rate_kg_m2"]
    mid = estimate(6, 6.5, 2, 2, 30)["rate_kg_m2"]
    assert min(lo, hi) <= mid <= max(lo, hi)
    assert mid == pytest.approx((lo + hi) / 2, abs=1e-9)


def test_out_of_domain_refuses():
    # The default estimator must never return a number outside the validated
    # domain (paper Table 3); extrapolation is opt-in via estimate_extended.
    from ptaid import OutOfDomainError
    with pytest.raises(OutOfDomainError, match="x=12"):
        estimate(12, 7, 4, 4, 40)
    with pytest.raises(OutOfDomainError, match="dead=5"):
        estimate(8, 8, 5, 3, 35)
    with pytest.raises(OutOfDomainError, match="fcu=25"):
        estimate(8, 8, 3, 3, 25)


def test_out_of_domain_message_points_to_extended():
    from ptaid import OutOfDomainError
    with pytest.raises(OutOfDomainError, match="estimate_extended"):
        estimate(12, 7, 4, 4, 40)


def test_extended_is_labelled_research_only():
    r = estimate_extended(12, 7, 4, 4, 40)
    assert r["mode"] == "extrapolated"
    assert r["research_use_only"] is True
    assert "UNVALIDATED" in r["uncertainty"]


def test_modelling_note_present_everywhere():
    assert "modelling uncertainty" in estimate(8, 8, 3, 3, 35)["modelling_note"]
    assert "modelling uncertainty" in estimate_extended(12, 7, 4, 4, 40)["modelling_note"]


def test_dl_ll_interchange_nearly_symmetric():
    # Thesis conclusion: interchanged DL/LL give the same rate; tables show
    # small differences — assert within 5%.
    for x in (6, 8, 10):
        for y in (6, 8, 10):
            for f in (30, 40):
                a = estimate(x, y, 2, 3, f)["rate_kg_m2"]
                b = estimate(x, y, 3, 2, f)["rate_kg_m2"]
                assert abs(a - b) / max(a, b) < 0.05


def test_thickness_monotonic_with_y():
    for x in (6, 8, 10):
        ts = [estimate(x, y, 3, 3, 35)["thickness_mm"] for y in (6, 7, 8, 9, 10)]
        assert ts == sorted(ts)


def test_orientation_preference_reverses_between_bay_shapes():
    # Regression guard for the round-8 finding: there is NO universal banding
    # preference. At 6x10 m banding the longer span is cheaper; at 6x9 m the
    # favourable direction reverses (banding the shorter span is cheaper).
    # 6x10, D4L4, 30 MPa: band-long (Y=10) 5.16 vs band-short (Y=6) 6.74.
    long_10 = estimate(6, 10, 4, 4, 30)["rate_kg_m2"]
    short_10 = estimate(10, 6, 4, 4, 30)["rate_kg_m2"]
    assert long_10 < short_10
    # 6x9, D2L2, 40 MPa: band-short (Y=6) 2.35 vs band-long (Y=9) 2.98 — reversed.
    long_9 = estimate(6, 9, 2, 2, 40)["rate_kg_m2"]
    short_9 = estimate(9, 6, 2, 2, 40)["rate_kg_m2"]
    assert short_9 < long_9
    # the orientation insight must not hardcode a direction: the two regimes must
    # recommend OPPOSITE bands (one "longer", one "shorter"), not merely both be
    # significant — otherwise a prose regression to a universal rule stays green.
    # Enter each bay in its higher-rate orientation so a recommendation is emitted.
    o_6x10 = estimate(6, 10, 4, 4, 30)["orientation"]   # band-long (lower); advice: stay = band longer
    o_6x9 = estimate(6, 9, 2, 2, 40)["orientation"]     # band-long (higher); advice: switch = band shorter
    assert o_6x10["significant"] and o_6x9["significant"]
    assert "longer" in o_6x10["recommendation"]
    assert "shorter" in o_6x9["recommendation"]
    assert o_6x10["recommendation"] != o_6x9["recommendation"]


def _orient_class(note):
    # the immaterial / minor / significant token, independent of the direction word
    return note.split()[0] if note else ""


def test_orientation_magnitude_and_class_are_transpose_invariant():
    # The reported percentage AND the immaterial/minor/significant class must not
    # depend on which orientation of the same bay was entered (
    # magnitude is (high-low)/high). Checked over ALL 270 non-square physical bay
    # pairs (every geometry x load x fcu), asserting the class TOKEN (not just the
    # significant boolean) is invariant — so the immaterial/minor boundary is covered.
    n = 0
    worst = 0.0
    for x in (6, 7, 8, 9, 10):
        for y in (6, 7, 8, 9, 10):
            if x >= y:
                continue
            for dl in (2, 3, 4):
                for ll in (2, 3, 4):
                    for f in (30, 35, 40):
                        ra = estimate(x, y, dl, ll, f)["rate_kg_m2"]
                        a = estimate(x, y, dl, ll, f)["orientation"]
                        b = estimate(y, x, dl, ll, f)["orientation"]
                        # PIN the formula: magnitude MUST equal (higher-lower)/higher
                        # (guards against a coordinated regression to /lower that would
                        # still be transpose-invariant and pass the class checks).
                        rt = a["transpose_kg_m2"]           # rate of the transposed bay
                        hi, lo = max(ra, rt), min(ra, rt)
                        expected = (hi - lo) / hi * 100.0
                        assert abs(abs(a["diff_pct"]) - round(expected, 1)) < 0.051
                        # the two signed differences must be OPPOSITES (one bay's
                        # transpose is higher, the other's is lower)
                        assert abs(a["diff_pct"] + b["diff_pct"]) < 0.051
                        assert a["significant"] == b["significant"]
                        assert _orient_class(a["recommendation"]) == _orient_class(b["recommendation"])
                        assert 0.0 <= abs(a["diff_pct"]) <= 100.0
                        worst = max(worst, abs(a["diff_pct"]))
                        n += 1
    assert n == 270
    # pin the published maximum orientation difference (6x10 corner, 24.7%)
    assert worst == pytest.approx(24.7, abs=0.1)


# ---------------- extended (extrapolation) mode ----------------
from ptaid import estimate_extended  # noqa: E402


def test_extended_matches_estimate_inside_grid():
    a = estimate(8, 8, 3, 3, 35)
    b = estimate_extended(8, 8, 3, 3, 35)
    assert b["mode"] == "interpolated"
    assert b["rate_kg_m2"] == a["rate_kg_m2"]


def test_extended_span_extrapolation_is_monotonic():
    r10 = estimate_extended(8, 10, 3, 3, 35)["rate_kg_m2"]
    r11 = estimate_extended(8, 11, 3, 3, 35)["rate_kg_m2"]
    r12 = estimate_extended(8, 12, 3, 3, 35)["rate_kg_m2"]
    assert r10 < r11 < r12


def test_extended_load_extrapolation_is_monotonic():
    r4 = estimate_extended(8, 8, 3, 4, 35)["rate_kg_m2"]
    r5 = estimate_extended(8, 8, 3, 5, 35)["rate_kg_m2"]
    r6 = estimate_extended(8, 8, 3, 6, 35)["rate_kg_m2"]
    assert r4 < r5 < r6
    assert estimate_extended(8, 8, 3, 5, 35)["mode"] == "extrapolated"


def test_extended_thickness_grows_with_span():
    t = estimate_extended(8, 12, 3, 3, 35)["thickness_mm"]
    assert t >= 12 / 45 * 1000  # the source rule Lmax/45, rounded UP to 10 mm
    assert t == 270


# ---------------- thickness rule (thesis §4.2: Lmax/45, round up to 10 mm, min 140) ----

def test_thickness_rule_reproduces_every_grid_entry():
    from ptaid import _thickness_rule
    n = 0
    for xs, cases in DATA.items():
        for case, ys in cases.items():
            for ystr, vals in ys.items():
                assert _thickness_rule(max(float(xs), float(ystr))) == vals["t_mm"], \
                    (xs, case, ystr)
                n += 1
    assert n == 225


def test_thickness_is_int_and_follows_the_rule_everywhere():
    r = estimate(8.5, 7, 3, 3, 35)
    assert isinstance(r["thickness_mm"], int) and r["thickness_mm"] == 190
    assert isinstance(estimate(8, 8, 3, 3, 35)["thickness_mm"], int)
    e = estimate_extended(12, 12, 3, 3, 35)
    assert isinstance(e["thickness_mm"], int) and e["thickness_mm"] == 270
    # only a non-span input is out of grid: thickness must stay the in-grid 180 mm
    # (an earlier continuation Lmax/43 jumped it to 186 mm)
    assert estimate_extended(8, 8, 3, 3, 41)["thickness_mm"] == 180
    assert estimate_extended(8, 8, 3, 5, 35)["thickness_mm"] == 180
    # extrapolation below the grid keeps the 140 mm minimum
    assert estimate_extended(4.5, 5, 3, 3, 35)["thickness_mm"] == 140


def test_extended_refuses_far_outside():
    with pytest.raises(ValueError):
        estimate_extended(15, 8, 3, 3, 35)
    with pytest.raises(ValueError):
        estimate_extended(8, 8, 3, 9, 35)
    with pytest.raises(ValueError):
        estimate_extended(8, 8, 3, 3, 70)


def test_extended_continuity_at_grid_edge():
    # no jump when crossing the boundary
    inside = estimate_extended(8, 10.0, 3, 3, 35)["rate_kg_m2"]
    just_out = estimate_extended(8, 10.05, 3, 3, 35)["rate_kg_m2"]
    assert abs(just_out - inside) / inside < 0.02


# ---------------- web/python single-source-of-truth guard ----------------
import re as _re


def _embedded_web_grid():
    idx = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "index.html")
    html = open(idx, encoding="utf-8").read()
    m = _re.search(r"const DATA = (\{.*?\});", html, _re.S)
    assert m, "could not find embedded DATA grid in docs/index.html"
    return json.loads(m.group(1))


def test_web_grid_matches_data_json():
    # docs/index.html must be regenerated from data.json via software/build_web.py;
    # this fails if the embedded copy drifts from the single source of truth.
    assert _embedded_web_grid() == DATA, \
        "docs/index.html is out of sync with ptaid/data.json — run software/build_web.py"


def test_js_python_numeric_parity():
    """The web tool reimplements the algorithm in JS (kept dependency-free). Run its
    DOM-free numeric core in node and assert it matches the Python package to the
    decimal — so a future change to the proxy, equation or constants that is applied
    to only one language is caught here instead of drifting silently."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available to check JS/Python parity")
    idx = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "index.html")
    html = open(idx, encoding="utf-8").read()
    m_data = _re.search(r"const DATA = (\{.*?\});", html, _re.S)
    m_core = _re.search(r"//\s*===PARITY-CORE-START.*?\n(.*?)//\s*===PARITY-CORE-END",
                        html, _re.S)
    assert m_data and m_core, "could not extract DATA/core from index.html"

    # (4, 4, 0, 0, 60): the core still returns numbers there (it never throws); the
    # research-mode refusal is decided by researchCheck() and enforced in the UI layer
    pts = [[8, 8, 3, 3, 35], [8, 8.5, 3, 3, 35], [10, 6.5, 4, 4, 30], [9, 7, 4, 4, 40],
           [6.5, 9.3, 2.5, 3.5, 32], [8, 12, 3, 3, 35], [13, 4, 2, 2, 40], [7, 11, 3, 4, 38],
           [4, 4, 0, 0, 60], [12, 6, 4, 4, 40], [9.5, 6.5, 3, 3, 35], [11.3, 7.7, 5, 1, 25],
           [4.5, 10, 1, 5, 30], [4.5, 8, 6, 2, 30],
           # precompression trigger at 7 x 6 / 6 x 7 (and just past 6.5 m), the
           # transpose of the flagged cell, and a thickness-rounding tie
           [7, 6, 3, 3, 35], [6, 7, 4, 4, 40], [6.5, 7.5, 3, 3, 35], [6.4, 7.4, 3, 3, 35],
           [6, 10, 4, 4, 30], [9.0000000225, 8, 3, 3, 35]]
    # span values a hair above a 10 mm thickness step (Lmax*1000/45 = k*10 + 5e-7 mm):
    # the former 6-dp rounding tie-broke differently in Python and JS here
    ties = [9.0000000225, 6.3000000225, 7.2000000225, 9.9000000225, 10.3500000225,
            9.0, 10.35, 6.3, 7.2, 9.9, 8.1, 8.55, 12.6]
    snaps = [[10 + 1e-10, 6 - 1e-10, 4 + 1e-10, 2 - 1e-10, 40 + 1e-10],
             [10.001, 5.999, 4.5, 1.5, 41], [8, 8, 3, 3, 35]]
    driver = (
        "const DATA=" + m_data.group(1) + ";\n" + m_core.group(1) +
        "const PTS=" + json.dumps(pts) + ";\n"
        "const SN=" + json.dumps(snaps) + ";\n"
        "const TIES=" + json.dumps(ties) + ";\n"
        "const G=[XG,YG,LG,LG,FG];\n"
        "console.log(JSON.stringify({pts:PTS.map(([x,y,dl,ll,f])=>{const p=[x,y,dl,ll,f];"
        "const b=interpBand(p), e=estimate(x,y,dl,ll,f), s=sensitivity(p),"
        "  c=researchCheck(x,y,dl,ll,f);"
        "return {rate:e.rate, band:b.total, bay:e.bay, extrapolated:e.extrapolated,"
        "sx:s.sx, sy:s.sy, load:s.load, fcu:s.fcu,"
        "transpose:rateAt([y,x,dl,ll,f]), eq:screeningEq(x,y,dl,ll,f),"
        "t:e.t, tRule:thicknessRule(Math.max(x,y)),"
        "refuse:c.refuse, rel:Number.isFinite(c.rel)?c.rel:null, unc:Number.isFinite(c.unc)?c.unc:null,"
        "flagged:flaggedCell(x,y), flaggedT:flaggedCell(y,x), precomp:precompressionFlag(x,y),"
        "fmt:[sgn(s.sx),sgn(s.sy),sgn(s.load),sgn(s.fcu)],"
        "orientDiff:orientation(p,e.rate).diff};}),"
        "ties:TIES.map(thicknessRule),"
        "snaps:SN.map(v=>v.map((a,k)=>snap(a,G[k])))}));")
    out = subprocess.run([node, "-e", driver], capture_output=True, text=True, check=True)
    res = json.loads(out.stdout)
    js = res["pts"]

    from ptaid import (_interp_error_band, _slope, _rate_at, _screening_eq,  # noqa: E402
                       _extrapolated_rate, _thickness_rule, _snap, _in_grid,
                       _precompression_flag, _draws_on_flagged_cell, _sensitivity,
                       ExtrapolationDisagreementError, estimate_extended)
    grids = [[6.0, 7.0, 8.0, 9.0, 10.0]] * 2 + [[2.0, 3.0, 4.0]] * 2 + [[30.0, 35.0, 40.0]]
    for raw, j_snapped in zip(snaps, res["snaps"]):
        assert j_snapped == [_snap(v, g) for v, g in zip(raw, grids)], raw
    # the thickness rule agrees exactly, including at rounding ties
    assert res["ties"] == [_thickness_rule(v) for v in ties]

    def _ext(p):
        # the JS core intentionally mirrors the UNGATED clamp+scale semantics;
        # research-mode refusals live in Python estimate_extended / the web UI layer
        try:
            return estimate_extended(*p)
        except ValueError:
            return None

    for p, j in zip(pts, js):
        x, y, dl, ll, f = p
        band, _ = _interp_error_band(p)
        assert j["rate"] == pytest.approx(_extrapolated_rate(*p), abs=1e-6)
        assert j["bay"] == pytest.approx(_extrapolated_rate(*p) * x * y, abs=1e-6)
        assert j["extrapolated"] == (not _in_grid(*p))
        ext = _ext(p)
        if ext is not None:
            assert j["rate"] == pytest.approx(ext["rate_kg_m2"], abs=2e-3)
            assert j["bay"] == pytest.approx(ext["total_kg"], abs=0.06)
            assert isinstance(j["t"], int) and j["t"] == ext["thickness_mm"]
        assert j["t"] == j["tRule"] == _thickness_rule(max(x, y))
        assert j["band"] == pytest.approx(band, abs=1e-6)
        assert j["sx"] == pytest.approx(_slope(p, 0, 0.5), abs=1e-6)
        assert j["sy"] == pytest.approx(_slope(p, 1, 0.5), abs=1e-6)
        # UI-layer advisories mirror the Python triggers
        xc, yc = min(max(x, 6), 10), min(max(y, 6), 10)
        assert j["flagged"] == (xc > 9.0 and yc < 7.0) == _draws_on_flagged_cell(x, y)
        assert j["flaggedT"] == _draws_on_flagged_cell(y, x)
        assert j["precomp"] == _precompression_flag(x, y)
        # the DISPLAYED local sensitivity is identical digit for digit (the CLI prints
        # these dict values with :+.2f; the web prints sgn() = toFixed(2) of the raw
        # slope) — incl. exact binary halves such as 0.625 at (9.5, 6.5, 3, 3, 35)
        sens = _sensitivity(p)
        py_fmt = [f"{sens[k]:+.2f}" for k in
                  ("span_x_per_m", "span_y_per_m", "load_per_kn", "fcu_per_5mpa")]
        assert j["fmt"] == py_fmt, (p, j["fmt"], py_fmt)
        # the research-mode gate: JS refuses exactly where Python raises
        if not _in_grid(*p):
            try:
                py = estimate_extended(*p)
                py_refused = False
            except ExtrapolationDisagreementError:
                py_refused = True
            assert j["refuse"] == py_refused, p
            if not py_refused:
                assert j["unc"] * 100 == pytest.approx(py["uncertainty_pct"], abs=0.06)
        assert j["load"] == pytest.approx(0.5 * (_slope(p, 2, 0.5) + _slope(p, 3, 0.5)), abs=1e-6)
        assert j["fcu"] == pytest.approx(_slope(p, 4, 2.5) * 5, abs=1e-6)
        assert j["transpose"] == pytest.approx(_rate_at([y, x, dl, ll, f]), abs=1e-6)
        assert j["eq"] == pytest.approx(_screening_eq(*p), abs=1e-6)
        # orientation percentage must also match JS<->Python (transpose-invariant
        # magnitude); Python rounds diff_pct to 1 dp, so allow that tolerance
        py_diff = (_ext(p) or {}).get("orientation", {}).get("diff_pct")
        if py_diff is not None:
            assert j["orientDiff"] == pytest.approx(py_diff, abs=0.06)


def test_index_html_is_generated_from_template():
    """docs/index.html is GENERATED (template + data.json via software/build_web.py).
    A hand edit to index.html, or a template edit without a rebuild, fails here."""
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bw = os.path.join(root, "software", "build_web.py")
    idx = os.path.join(root, "docs", "index.html")
    tpl = os.path.join(root, "docs", "index.template.html")
    if not all(os.path.exists(f) for f in (bw, idx, tpl)):
        pytest.skip("web sources not present in this package")
    spec = importlib.util.spec_from_file_location("_build_web", bw)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with open(idx, encoding="utf-8") as f:
        assert f.read() == mod.render(), \
            "docs/index.html differs from the template render — run python3 software/build_web.py"


# ---------------- new derived-insight features ----------------

def test_uncertainty_band_zero_at_grid_node():
    r = estimate(8, 8, 3, 3, 35)
    assert r["uncertainty_kg_m2"] == 0.0
    assert r["uncertainty_pct"] == 0.0


def test_uncertainty_band_grows_off_node_and_near_kink():
    mid = estimate(8, 8.5, 3, 3, 35)["uncertainty_kg_m2"]
    kink = estimate(10, 6.5, 4, 4, 30)["uncertainty_kg_m2"]
    assert mid > 0
    assert kink > mid  # curvature is largest near the V-shaped curve minima


def test_kink_warning_keeps_inside_grid_true():
    # a query near a curve bend is still inside the grid — the warning is advisory
    r = estimate(10, 6.5, 4, 4, 30)
    assert r["inside_grid"]
    assert any("near a bend" in w for w in r["warnings"])


def test_sensitivity_matches_paper_magnitudes():
    s = estimate(9, 7, 4, 4, 40)["sensitivity"]
    assert set(s) == {"span_x_per_m", "span_y_per_m", "load_per_kn", "fcu_per_5mpa"}
    # paper: ~0.5-0.7 kg/m2 per kN/m2 of load; fcu weak and negative
    assert 0.3 < s["load_per_kn"] < 0.9
    assert -0.4 < s["fcu_per_5mpa"] < 0.0


def test_orientation_transpose_is_symmetric():
    r = estimate(9, 7, 4, 4, 40)
    o = r["orientation"]
    # transposing 9x7 must equal estimating 7x9 directly
    assert o["transpose_kg_m2"] == pytest.approx(estimate(7, 9, 4, 4, 40)["rate_kg_m2"], abs=5e-4)
    # square bay: no orientation effect
    assert estimate(8, 8, 3, 3, 35)["orientation"]["diff_pct"] == 0.0


def test_orientation_recommendation_is_regime_graded():
    # strongly rectangular 6x10: large one-directional effect -> band the longer span
    rect = estimate(6, 10, 4, 4, 30)["orientation"]
    assert rect["significant"] and rect["aspect_ratio"] == pytest.approx(1.67, abs=0.01)
    assert "longer" in rect["recommendation"]
    # square/mild bays: not flagged significant
    assert not estimate(8, 8, 3, 3, 35)["orientation"]["significant"]
    assert not estimate(9, 7, 4, 4, 40)["orientation"]["significant"]


def test_extended_flags_orientation_blind_spot_for_rectangular_bays():
    # both the proxy and the equation are orientation-symmetric, so a rectangular
    # extrapolation must warn that it cannot resolve which direction to band
    assert any("rectangular" in w for w in estimate_extended(6, 12, 4, 4, 30)["warnings"])
    # a square extrapolation must not raise that warning
    assert not any("rectangular" in w for w in estimate_extended(11, 11, 3, 3, 35)["warnings"])


def test_extended_ensemble_reports_second_estimate():
    r = estimate_extended(8, 12, 3, 3, 35)
    assert "equation_kg_m2" in r and r["equation_kg_m2"] > 0
    assert r["uncertainty_pct"] >= 12.0
    # central estimate is still the (continuous) proxy, unchanged by the equation
    assert r["mode"] == "extrapolated"


def test_extended_divergence_widens_band_and_warns():
    # a strongly rectangular extrapolation where proxy and equation disagree by
    # 15-35%: still returned, with a warning, and the band IS the spread
    r = estimate_extended(6, 12, 4, 4, 30)
    spread = abs(r["rate_kg_m2"] - r["equation_kg_m2"]) / r["rate_kg_m2"] * 100.0
    assert 15.0 < spread <= 35.0
    assert r["uncertainty_pct"] == pytest.approx(spread, abs=0.1)
    assert any("disagree" in w for w in r["warnings"])


def test_extended_refuses_when_estimators_disagree():
    # beyond 35% disagreement (or a non-positive equation value) no defensible
    # indication exists: no number is returned at all
    from ptaid import ExtrapolationDisagreementError
    with pytest.raises(ExtrapolationDisagreementError, match="no defensible indication"):
        estimate_extended(13, 4, 2, 2, 40)
    with pytest.raises(ExtrapolationDisagreementError, match="project-specific analysis"):
        estimate_extended(4, 4, 0, 0, 60)
    # it is a ValueError, so existing `except ValueError` callers still refuse cleanly
    assert issubclass(ExtrapolationDisagreementError, ValueError)
    try:
        estimate_extended(13, 4, 2, 2, 40)
    except ExtrapolationDisagreementError as e:
        msg = str(e)
        assert "kg/m2" in msg and "%" in msg   # both values and the disagreement


def test_extended_band_always_covers_the_disagreement():
    # whenever research mode returns a value, the reported band is at least the
    # proxy-vs-equation spread and never above the 35% refusal threshold
    from ptaid import ExtrapolationDisagreementError
    returned = refused = 0
    spans = (4, 5, 6, 8, 10, 11, 12, 13)
    for x in spans:
        for y in spans:
            for dl, ll in ((0, 0), (2, 3), (4, 4), (7, 7)):
                for f in (20, 35, 60):
                    try:
                        r = estimate_extended(x, y, dl, ll, f)
                    except ExtrapolationDisagreementError:
                        refused += 1
                        continue
                    if r["mode"] != "extrapolated":
                        continue
                    spread = 100.0 * abs(r["rate_kg_m2"] - r["equation_kg_m2"]) / r["rate_kg_m2"]
                    assert r["uncertainty_pct"] >= spread - 0.1
                    assert 12.0 <= r["uncertainty_pct"] <= 35.0
                    assert r["research_use_only"] is True
                    returned += 1
    assert returned > 100 and refused > 0


def test_large_span_flags_deflection_governing():
    # any span beyond the studied 10 m range: warn that deflection/punching
    # (not assessed) may govern — the threshold is the studied range, not an
    # invented ~11 m transition (round-12 correction)
    w12 = [w for w in estimate_extended(9, 12, 3, 3, 35)["warnings"] if "deflection" in w]
    assert w12 and "may govern" in w12[0]
    # the measured comparison replaces the bare "may understate" (Sadek 2022, x0.90)
    assert "Sadek" in w12[0] and "0.90" in w12[0] and "9%" in w12[0] and "30%" in w12[0]
    assert "may understate" not in w12[0]
    assert "understate" in estimate_extended(9, 12, 3, 3, 35)["uncertainty"]
    assert any("deflection" in w for w in estimate_extended(9, 10.5, 3, 3, 35)["warnings"])
    # in-grid spans (<=10 m) carry no such warning, even when another axis
    # is extrapolated (here the load is out of range, spans are in-grid)
    assert not any("deflection" in w for w in estimate_extended(9, 10, 3, 5, 35)["warnings"])


def test_recovered_banded_figure_data_is_consistent_with_the_grid():
    """Guard the values behind paper Fig. 7 (recovered from the thesis chart).

    The released grid holds only the TOTAL kg/m2 rate, so the banded-only masses
    plotted in Fig. 7 cannot be re-derived from it. They are recovered from the
    thesis chart's vector geometry by digitize_thesis_fig.py and shipped as
    thesis_fig_data.json. This pins the properties that make them credible, so a
    silent change to the recovery (or a hand-edit of the JSON) fails CI:
      * the load-case grid is complete (9 cases x 5 spans);
      * dead/live interchange pairs coincide exactly, as the source chart shows;
      * every value is a physically possible SUBSET of the total steel implied by
        data.json for the same case, on the thesis's 3x3-panel model;
      * the banded share rises with the banded (Y) span, which is why the banded
        tendons are the ones being plotted.
    """
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "thesis_fig_data.json")
    if not os.path.exists(path):
        pytest.skip("thesis_fig_data.json not present in this package")
    with open(path) as f:
        rec = json.load(f)
    x, fcu = rec["x_span_m"], rec["fcu_mpa"]
    ys = rec["y_spans_m"]
    by_case = {(s["sdl_kn_m2"], s["ll_kn_m2"]): s["kg"] for s in rec["series"]}
    assert len(by_case) == 9
    assert all(len(v) == len(ys) == 5 for v in by_case.values())

    # interchange pairs coincide exactly in this family
    for a, b in [(2, 3), (2, 4), (3, 4)]:
        assert by_case[(a, b)] == by_case[(b, a)], f"pair ({a},{b}) no longer coincides"

    # banded mass is a subset of the total, and its share grows with the Y span
    PANELS = 3 * 3
    for (sdl, ll), kgs in by_case.items():
        shares = []
        for y, kg in zip(ys, kgs):
            total = estimate(x, y, sdl, ll, fcu)["rate_kg_m2"] * PANELS * x * y
            assert 0 < kg < total, f"banded {kg} kg not a subset of total {total:.0f} kg"
            shares.append(kg / total)
        assert shares == sorted(shares), f"banded share not rising with Y for D{sdl}L{ll}"


def test_demo_locks_the_controls_it_drives():
    """Wiring guard for the web demo's ownership of the inputs.

    While the guided demo runs it drives every input itself, so a mid-demo edit is
    overwritten on the next frame. Two concrete failures came out of that: a reader
    could tick "Research mode" during the tour and have the click silently thrown
    away at the end, and unticking it during the tour's own out-of-grid sweep left
    the tour rendering an out-of-domain refusal instead of the extrapolation it was
    narrating. The fix locks the controls for the duration.

    This is a structural check on the template (the behaviour itself was verified in
    a headless browser); it fails if the lock/unlock wiring is dropped or the
    research checkbox stops being covered.
    """
    tpl = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "index.template.html")
    if not os.path.exists(tpl):
        pytest.skip("template not present in this package")
    with open(tpl, encoding="utf-8") as f:
        src = f.read()
    assert "function setControlsLocked(" in src
    # the research checkbox and both input flavours are covered by the lock
    body = src.split("function setControlsLocked(")[1].split("\n}")[0]
    for needed in ("inputs.forEach", "$(id+'r')", "$('research')", "demolock"):
        assert needed in body, f"setControlsLocked no longer covers {needed}"
    # engaged when the demo starts, released when it stops
    assert "setControlsLocked(true)" in src and "setControlsLocked(false)" in src
    stop = src.split("function stopDemo(")[1].split("\n}")[0]
    assert "setControlsLocked(false)" in stop, "stopDemo must release the lock"


def _css_rule(src, selector):
    """Declarations of the first top-level CSS rule for exactly `selector`."""
    m = _re.search(r"(?m)^\s*" + _re.escape(selector) + r"\{([^}]*)\}", src)
    assert m, f"no CSS rule for {selector}"
    return _re.sub(r"\s+", "", m.group(1))


def test_web_layout_never_squeezes_the_notes():
    """Structural guard for the desktop layout regression (the warnings box squeezed
    to a sliver and the Design basis list clipped at laptop heights).

    The dashboard used to pin .wrap to the viewport with overflow:hidden; once the
    chart reached its minimum height the column shrank #warns (an overflow:auto flex
    item has a zero automatic minimum) and clipped the rest. The fix: the page may
    grow and scroll (min-height, not a pinned height), the notes never shrink, and
    the svg sits out of flow so its aspect ratio cannot pin the chart's height.
    The rendered behaviour is checked in a headless browser by the next test.
    """
    tpl = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "index.template.html")
    if not os.path.exists(tpl):
        pytest.skip("template not present in this package")
    src = open(tpl, encoding="utf-8").read()
    wrap = _css_rule(src, ".wrap")
    assert "overflow:hidden" not in wrap and "height:100dvh" not in wrap.replace("min-height", "")
    assert "min-height:100dvh" in wrap
    assert "flex:none" in _css_rule(src, ".warns")
    chart = _css_rule(src, "#chart")
    assert "position:absolute" in chart


def test_web_notes_readable_at_laptop_height():
    """Headless-browser check (skipped where node + Playwright + a browser are not
    available): at 1280 x 720 every advisory note box shows its full content (up to
    its own max-height, beyond which it scrolls internally) and the opened Design
    basis list can be scrolled into view."""
    import shutil
    import subprocess
    node = shutil.which("node")
    idx = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "index.html")
    if not node or not os.path.exists(idx):
        pytest.skip("node or docs/index.html not available")
    env = dict(os.environ)
    try:
        groot = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True,
                               timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        groot = ""
    env["NODE_PATH"] = os.pathsep.join(p for p in (env.get("NODE_PATH", ""), groot) if p)
    driver = r"""
let pw; try { pw = require('playwright'); } catch (e) { console.log('SKIP no playwright'); process.exit(0); }
(async () => {
  let b; try { b = await pw.chromium.launch(); } catch (e) { console.log('SKIP no browser'); process.exit(0); }
  const page = await b.newPage({ viewport: { width: 1280, height: 720 } });
  const out = [];
  for (const [hash, research, basis] of [['#x=9.5&y=6.5&dl=3&ll=3&fcu=35', false, false],
                                         ['#x=12&y=6&dl=4&ll=4&fcu=40', true, false],
                                         ['#x=9.5&y=6.5&dl=3&ll=3&fcu=35', false, true]]) {
    await page.goto('file://' + process.argv[1] + hash);
    if (research) await page.check('#research');
    if (basis) await page.evaluate(() => { document.getElementById('basisnote').open = true; });
    await page.waitForTimeout(100);
    out.push(await page.evaluate(() => {
      const w = document.getElementById('warns');
      const cap = parseFloat(getComputedStyle(w).maxHeight) || Infinity;
      window.scrollTo(0, 1e6);
      return { h: w.getBoundingClientRect().height, need: Math.min(w.scrollHeight, cap),
               basisBottom: document.getElementById('basisnote').getBoundingClientRect().bottom,
               vh: innerHeight };
    }));
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""
    r = subprocess.run([node, "-e", driver, idx], capture_output=True, text=True, env=env,
                       timeout=120)
    if r.stdout.startswith("SKIP") or r.returncode != 0 and "Cannot find module" in r.stderr:
        pytest.skip("Playwright/browser not available: " + (r.stdout or r.stderr)[:80])
    assert r.returncode == 0, r.stderr[-500:]
    for m in json.loads(r.stdout):
        assert m["need"] > 40 and m["h"] >= m["need"] - 2, m       # not squeezed
        assert m["basisBottom"] <= m["vh"] + 1, m                   # reachable by scrolling


def test_reading_edition_cross_references_all_resolve():
    """The HTML reading edition (docs/paper) must have no dangling internal links.

    Its anchors are derived from the same numbering the PDF's named destinations
    use (render_html.anchor_for, shared with render_pdf.py), so a naming slip breaks
    silently: the cross-reference is simply rendered as plain
    text (that is how figure references were lost once — the fig_N anchors were
    emitted on the figures but never added to the resolution set, so every
    "Fig. N" in the body quietly stopped being a link).
    """
    page = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "paper", "index.html")
    if not os.path.exists(page):
        pytest.skip("reading edition not present in this package")
    with open(page, encoding="utf-8") as f:
        html = f.read()
    ids = set(_re.findall(r'id="([^"]+)"', html))
    targets = set(_re.findall(r'href="#([^"]+)"', html))
    assert targets, "no internal links at all — the linkifier is not running"
    assert not (targets - ids), f"dangling anchors: {sorted(targets - ids)[:8]}"
    # the numbered cross-reference families must each actually be linked somewhere
    for prefix in ("sec_", "fig_", "tbl_", "ref_"):
        assert any(t.startswith(prefix) for t in targets), f"nothing links to {prefix}*"
    # every relative href/src resolves to a file beside the page: the figures, the
    # typeset PDF linked from the masthead and footer, the calculator ("../")
    here = os.path.dirname(page)
    local = [u for u in _re.findall(r'(?:href|src)="([^"#][^"]*)"', html)
             if not _re.match(r"[a-z][a-z0-9+.-]*:", u)]          # not http:, mailto:, data:
    assert any(u.endswith(".pdf") for u in local), "the reading edition no longer links its PDF"
    assert any(u.startswith("figures/") for u in local), "no figures found"
    for u in set(local):
        path = os.path.normpath(os.path.join(here, u.split("?")[0]))
        if u.endswith("/"):
            path = os.path.join(path, "index.html")
        assert os.path.exists(path), f"docs/paper/index.html links to a missing file: {u}"


# ---------------- design basis, provenance, advisory notes ----------------

def test_design_basis_in_every_result():
    from ptaid import DESIGN_BASIS
    assert set(DESIGN_BASIS) == {"system", "thickness_rule", "concrete", "tendons",
                                 "rate_definition", "code_basis", "source"}
    assert "drop panels at all 16 columns" in DESIGN_BASIS["system"]
    assert "Lmax/3 x Lmax/3" in DESIGN_BASIS["system"]
    assert "to be confirmed" not in DESIGN_BASIS["system"]     # answered by the first author
    assert "500 x 500 mm" in DESIGN_BASIS["system"]
    assert "Lmax/45" in DESIGN_BASIS["thickness_rule"]
    assert "rounded up" in DESIGN_BASIS["thickness_rule"]
    assert "cube strength fcu" in DESIGN_BASIS["concrete"]
    assert "cylinder" in DESIGN_BASIS["concrete"]
    assert "12.7 mm unbonded" in DESIGN_BASIS["tendons"]
    assert "3 x 3" in DESIGN_BASIS["rate_definition"]
    assert "punching" in DESIGN_BASIS["code_basis"]
    for r in (estimate(8, 8, 3, 3, 35), estimate_extended(8, 8.5, 3, 3, 35),
              estimate_extended(12, 7, 4, 4, 40)):
        assert r["design_basis"] == DESIGN_BASIS


def test_design_basis_is_copied_not_shared():
    # editing one result's design_basis must not alter the constant or later results
    from ptaid import DESIGN_BASIS
    system0 = DESIGN_BASIS["system"]
    for r in (estimate(8, 8, 3, 3, 35), estimate_extended(12, 7, 4, 4, 40)):
        r["design_basis"]["system"] = "flat plate (no drop panels)"
    assert DESIGN_BASIS["system"] == system0
    assert estimate(9, 7, 4, 4, 40)["design_basis"]["system"] == system0
    with pytest.raises(TypeError):
        DESIGN_BASIS["system"] = "edited"          # the constant itself is read-only


def test_research_mode_fcu_note_is_not_contradicted():
    # fcu is HELD at the nearest grid value (the proxy has no fcu term), so no
    # "physics-scaled" line may be emitted for it — only the dedicated held note
    for q in [(8, 8, 3, 3, 45), (8, 8, 3, 3, 25), (12, 6, 4, 4, 45), (11, 8, 3, 3, 22)]:
        w = estimate_extended(*q)["warnings"]
        assert not any(x.startswith("fcu") and "physics-scaled" in x for x in w), q
        assert any(x.startswith("fcu is outside") and "not extrapolated" in x for x in w), q
    # spans/loads out of grid are still reported as physics-scaled
    w = estimate_extended(12, 6, 4, 4, 45)["warnings"]
    assert any(x.startswith("x is outside the studied grid — physics-scaled") for x in w)


def test_modelling_note_states_the_one_sided_cross_model_offset():
    note = estimate(8, 8, 3, 3, 35)["modelling_note"]
    assert "Sadek" in note and "12%" in note and "108" in note and "one-sided" in note
    # the superseded RAM-vs-ADAPT figures must not come back
    assert "-16%" not in note and "~5%" not in note and "5% LESS" not in note


def test_flagged_cell_warning_when_node_10_6_carries_weight():
    flagged = lambda r: any(w.startswith("this query draws on the X = 10 m / Y = 6 m")
                            for w in r["warnings"])
    for q in [(10, 6, 3, 3, 35), (9.5, 6.5, 3, 3, 35), (10, 6.9, 4, 4, 30), (9.01, 6, 2, 2, 40)]:
        r = estimate(*q)
        assert flagged(r), q
        assert r["inside_grid"], q          # advisory only, like the near-bend note
        assert any(w.endswith("treat as feasibility-grade") for w in r["warnings"]
                   if "X = 10 m / Y = 6 m" in w)
    for q in [(9, 6, 3, 3, 35), (10, 7, 3, 3, 35), (6, 10, 3, 3, 35), (8, 8, 3, 3, 35)]:
        assert not flagged(estimate(*q)), q


def test_orientation_advice_caveated_when_the_transpose_draws_on_the_flagged_cell():
    # 6 x 10 m: the query's own rate does not use node (10, 6), but its orientation
    # advice is a comparison with 10 x 6 m, which does — so the advice is caveated
    tnote = lambda r: [w for w in r["warnings"] if w.startswith("the orientation (transpose)")]
    r = estimate(6, 10, 4, 4, 30)
    assert tnote(r) and "X = 10 m / Y = 6 m" in tnote(r)[0]
    assert "feasibility-grade" in tnote(r)[0]
    assert "X = 10 m / Y = 6 m cell note" in r["orientation"]["recommendation"]
    # the mirror-image query carries the query-cell note instead, and the same caveat
    m = estimate(10, 6, 4, 4, 30)
    assert not tnote(m)
    assert "X = 10 m / Y = 6 m cell note" in m["orientation"]["recommendation"]
    # neither note where neither orientation touches the cell
    for q in [(8, 8, 3, 3, 35), (6, 9, 3, 3, 35), (9, 6, 3, 3, 35), (7, 10, 3, 3, 35)]:
        r = estimate(*q)
        assert not tnote(r), q
        assert "cell note" not in r["orientation"]["recommendation"], q
    # an extrapolated result has no orientation comparison, so no transpose note
    e = estimate_extended(6, 12, 4, 4, 30)
    assert e["mode"] == "extrapolated" and "orientation" not in e
    assert not tnote(e)


def test_precompression_note_for_rectangular_bays():
    note = lambda r: [w for w in r["warnings"] if "minimum-precompression" in w]
    r = estimate(9, 6, 3, 3, 40)
    assert note(r) and "provisional — may be understated" in note(r)[0]
    assert "0.9 N/mm2" in note(r)[0]
    # both facts are stated: the first author's report that the minimum was checked in
    # each direction, and the as-run per-direction masses that imply lower values
    assert "first author reports that this minimum was checked in each direction" in note(r)[0]
    assert "as-run" in note(r)[0] and "undocumented" not in note(r)[0]
    assert r["inside_grid"]
    assert note(estimate(7.5, 6, 3, 3, 35))            # |x - y| = 1.5 m triggers
    # the bay the note itself names (marginally below 0.9 N/mm2) and its transpose
    assert note(estimate(7, 6, 3, 3, 35)) and note(estimate(6, 7, 4, 4, 40))
    assert note(estimate(6.4, 7.4, 3, 3, 35))
    # other bays 1 m apart are clear in the per-direction record
    for q in [(8, 7), (7, 8), (9, 8), (10, 9), (6.5, 7.5)]:
        assert not note(estimate(*q, 3, 3, 35)), q
    assert not note(estimate(8, 8, 3, 3, 35))
    assert note(estimate_extended(6, 12, 4, 4, 30))    # extended mode too
    # a significant orientation recommendation on such a bay is marked provisional
    o = estimate(6, 10, 4, 4, 30)["orientation"]
    assert o["significant"]
    assert "(provisional: see the minimum-precompression note" in o["recommendation"]
    # the class token stays first, so transpose-invariance checks are unaffected
    assert o["recommendation"].startswith("significant")


def test_edge_values_are_snapped_not_clamped():
    eps = 1e-10
    a = estimate(10 + eps, 6 - eps, 4 + eps, 2 - eps, 40 + eps)
    b = estimate(10, 6, 4, 2, 40)
    assert a["rate_kg_m2"] == b["rate_kg_m2"]
    assert a["inside_grid"]
    assert not any("clamped" in w for w in a["warnings"])
    e = estimate_extended(10 + eps, 8, 3, 3, 35)
    assert e["mode"] == "interpolated" and e["inside_grid"]
    assert not any("clamped" in w or "outside" in w for w in e["warnings"])


def test_interpolated_label_is_not_called_exact():
    # not even a grid node is "exact": the one-sided cross-model offset still applies
    assert estimate_extended(8, 8, 3, 3, 35)["uncertainty"] == \
        "grid node (tabulated value, no interpolation)"
    off = estimate_extended(8, 8.5, 3, 3, 35)
    assert off["uncertainty_kg_m2"] > 0
    assert off["uncertainty"].startswith("interpolated inside the applicability domain")
    assert "exact" not in off["uncertainty"]


def test_total_kg_is_one_bay_at_the_model_average_rate():
    r = estimate(9, 7, 4, 4, 40)
    assert r["total_kg"] == pytest.approx(r["rate_kg_m2"] * 9 * 7, abs=0.1)


def test_provenance_hashes_the_bundled_grid():
    import hashlib
    from ptaid import provenance, __version__
    p = provenance()
    raw = open(os.path.join(os.path.dirname(__file__), "..", "ptaid", "data.json"), "rb").read()
    assert p == {"ptaid_version": __version__, "grid_sha256": hashlib.sha256(raw).hexdigest()}


def test_documented_corrections_are_the_only_departures_from_print():
    """The correction log in extract_data.py is complete and is what data.json holds.

    13 documented corrections (ptaid 1.1.0): the Jul 2026 4.58 -> 3.40 and the 12 cells the
    first author identified as as-run in his round-1 reply (Sheet1 = master record). Each
    corrected cell holds its as-run value, differs from its printed value, and keeps the
    per-cell fcu ordering. X=10, D2L4, Y=6, fcu=40 is deliberately NOT corrected: he named
    the printed 4.83 (Sheet1 4.92) as the as-run value there.
    """
    from extract_data import KNOWN_CORRECTIONS   # software/ is on sys.path (top of module)
    assert len(KNOWN_CORRECTIONS) == 13
    for (x, case, y, f), (printed, as_run) in KNOWN_CORRECTIONS.items():
        cell = DATA[x][case][y]
        assert cell[f] == as_run and printed != as_run, (x, case, y, f)
        assert cell["30"] >= cell["35"] >= cell["40"], (x, case, y)
    assert ("10", "D2L4", "6", "40") not in KNOWN_CORRECTIONS
    assert DATA["10"]["D2L4"]["6"]["40"] == 4.83


def test_per_direction_masses_cover_the_record_and_match_the_grid():
    """data/per_direction_masses_fcu40.json: the Sheet1 per-direction strand masses.

    180 cells (X = 7-10 m x Y = 6-10 m x 9 load cases, fcu = 40 MPa; no X = 6 m record).
    The area basis of the kg/m2 rate is re-derived here, independently of the stored
    metadata: (x + y) / (q x 3X x 3Y) has median ~1.001 against data.json, and the cells
    deviating by more than 5% are exactly those the metadata lists.
    """
    import statistics
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "per_direction_masses_fcu40.json")
    if not os.path.exists(path):
        pytest.skip("per-direction mass record not present in this package")
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    meta, masses = rec["_meta"], rec["masses"]
    assert meta["units"] == "kg" and meta["fcu_MPa"] == 40
    assert sorted(masses, key=int) == ["7", "8", "9", "10"]          # no X = 6 m record
    ratios, deviating = [], []
    for x, cases in masses.items():
        assert list(cases) == list(DATA[x])                            # same 9 load cases
        for case, ys in cases.items():
            assert sorted(ys, key=int) == ["6", "7", "8", "9", "10"]
            for y, m in ys.items():
                assert set(m) == {"x_uniform_kg", "y_banded_kg"}
                assert m["x_uniform_kg"] > 0 and m["y_banded_kg"] > 0
                r = (m["x_uniform_kg"] + m["y_banded_kg"]) / (DATA[x][case][y]["40"] * 9 * int(x) * int(y))
                ratios.append(r)
                if abs(r - 1) > 0.05:
                    deviating.append((int(x), int(y), case))
    assert len(ratios) == 180
    chk = meta["area_basis_check"]
    assert chk["n"] == 180
    assert statistics.median(ratios) == pytest.approx(1.001, abs=5e-4)
    assert statistics.median(ratios) == pytest.approx(chk["median"], abs=5e-5)
    assert statistics.mean(ratios) == pytest.approx(chk["mean"], abs=5e-5)
    listed = [(d["X_m"], d["Y_m"], d["case"]) for d in chk["cells_deviating_more_than_5_percent"]]
    assert sorted(deviating) == sorted(listed) and len(listed) == 9


# ---------------- CLI: exit codes, stderr refusals, --json ----------------

def _cli(*args):
    import subprocess
    sw = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONPATH=sw + os.pathsep + os.environ.get("PYTHONPATH", ""))
    return subprocess.run([sys.executable, "-m", "ptaid", *map(str, args)], cwd=sw, env=env,
                          capture_output=True, text=True, encoding="utf-8")


def _q(x, y, d, l, f):
    return ["--x", x, "--y", y, "--dead", d, "--live", l, "--fcu", f]


def test_cli_exit_codes_and_stderr():
    ok = _cli(*_q(9, 7, 4, 4, 40))
    assert ok.returncode == 0
    assert "Steel per bay (model average)" in ok.stdout and "Basis:" in ok.stdout
    assert "drop panels" in ok.stdout
    out = _cli(*_q(12, 7, 4, 4, 40))
    assert out.returncode == 2
    assert "OUTSIDE THE APPLICABILITY DOMAIN" in out.stderr and out.stdout == ""
    hard = _cli(*_q(15, 8, 3, 3, 35), "--extended")
    assert hard.returncode == 3 and "RESEARCH MODE REFUSED" in hard.stderr
    assert "Traceback" not in hard.stderr
    dis = _cli(*_q(13, 4, 2, 2, 40), "--extended")
    assert dis.returncode == 3 and "no defensible indication" in dis.stderr
    assert "Traceback" not in dis.stderr
    assert _cli(*_q(12, 7, 4, 4, 40), "--extended").returncode == 0


def test_cli_hard_limit_input_is_not_pointed_to_extended():
    # beyond the hard extrapolation limits --extended refuses too, so the default-mode
    # refusal must not suggest it (exit code stays 2)
    far = _cli(*_q(15, 8, 3, 3, 35))
    assert far.returncode == 2 and "OUTSIDE THE APPLICABILITY DOMAIN" in far.stderr
    assert "Re-run with --extended" not in far.stderr
    assert "beyond the hard extrapolation limits" in far.stderr
    near = _cli(*_q(12, 8, 3, 3, 35))
    assert near.returncode == 2 and "Re-run with --extended" in near.stderr


def test_cli_json_is_strict_for_non_finite_inputs():
    # NaN/Infinity are not JSON (RFC 8259): non-finite inputs are refused and echoed as
    # strings, so the documented one-object stdout parses with a strict parser
    def strict(s):
        def bad(c):
            raise ValueError(f"non-standard JSON constant {c}")
        return json.loads(s, parse_constant=bad)
    for args, code, echo in [(_q("nan", 8, 3, 3, 35), 2, "nan"),
                             (_q("inf", 8, 3, 3, 35) + ["--extended"], 3, "inf"),
                             (_q("1e400", 8, 3, 3, 35), 2, "inf"),
                             # "--fcu=-inf": argparse reads a bare "-inf" as an option
                             (_q(8, 8, 3, 3, 35)[:-2] + ["--fcu=-inf"], 2, "-inf")]:
        r = _cli(*args, "--json")
        assert r.returncode == code, args
        j = strict(r.stdout)
        assert j["refused"] is True and j["exit_code"] == code
        assert echo in (j["inputs"]["x"], j["inputs"]["fcu"])
        assert "Traceback" not in r.stderr


def test_cli_json_round_trip():
    import hashlib
    from ptaid import DESIGN_BASIS, __version__
    r = _cli(*_q(9, 7, 4, 4, 40), "--json")
    assert r.returncode == 0
    j = json.loads(r.stdout)
    assert set(j) == {"inputs", "result", "design_basis", "provenance"}
    assert j["inputs"] == {"x": 9.0, "y": 7.0, "dead": 4.0, "live": 4.0, "fcu": 40.0,
                           "extended": False}
    assert j["result"]["rate_kg_m2"] == estimate(9, 7, 4, 4, 40)["rate_kg_m2"]
    assert j["design_basis"] == DESIGN_BASIS
    raw = open(os.path.join(os.path.dirname(__file__), "..", "ptaid", "data.json"), "rb").read()
    assert j["provenance"] == {"ptaid_version": __version__,
                               "grid_sha256": hashlib.sha256(raw).hexdigest()}
    for args, code in [(_q(12, 7, 4, 4, 40), 2), (_q(13, 4, 2, 2, 40) + ["--extended"], 3)]:
        ref = _cli(*args, "--json")
        assert ref.returncode == code
        rj = json.loads(ref.stdout)
        assert rj["refused"] is True and rj["exit_code"] == code and rj["reason"]


def test_web_states_design_basis():
    """The web calculator must state the studied system (drop panels) and the
    thickness rule (Lmax/45) — the same design basis every Python result carries.
    Passes once the web stage adds them to docs/index.template.html."""
    from ptaid import DESIGN_BASIS
    tpl = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "docs", "index.template.html")
    if not os.path.exists(tpl):
        pytest.skip("template not present in this package")
    src = open(tpl, encoding="utf-8").read()
    for key, phrase in (("system", "drop panels"), ("system", "at all 16 columns"),
                        ("thickness_rule", "Lmax/45"), ("concrete", "cylinder strength")):
        assert phrase in DESIGN_BASIS[key]
        assert phrase in src, f"web calculator does not state '{phrase}'"


def test_advisory_note_texts_match_between_python_and_web():
    """The web calculator's advisory notes are the Python warnings word for word.

    Compared after normalising the presentation-only differences (the web capitalises
    the first letter, ends with a full stop and types ×, ², – where Python writes
    x, 2, -), so a wording or number change made on one side only fails here.
    """
    import re as _re
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available to evaluate the web notes")
    idx = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "index.html")
    html = open(idx, encoding="utf-8").read()
    m_core = _re.search(r"//\s*===PARITY-CORE-START.*?\n(.*?)//\s*===PARITY-CORE-END",
                        html, _re.S)
    m_notes = _re.search(r"(const FLAGGED_CELL_NOTE=.*?may be understated\.';)", html, _re.S)
    assert m_core and m_notes, "could not extract the core / the advisory notes"
    bays = [[9, 6], [7.5, 6], [6.4, 7.4], [6, 10]]
    driver = (m_core.group(1) + m_notes.group(1) + "\n"
              "console.log(JSON.stringify({flagged:FLAGGED_CELL_NOTE,"
              "transpose:TRANSPOSE_FLAGGED_NOTE,"
              "prec:" + json.dumps(bays) + ".map(([x,y])=>precompressionNote(x,y))}));")
    js = json.loads(subprocess.run([node, "-e", driver], capture_output=True, text=True,
                                   check=True).stdout)

    from ptaid import (_FLAGGED_CELL_WARNING, _TRANSPOSE_FLAGGED_WARNING,  # noqa: E402
                       _precompression_warning)

    def norm(t):
        t = t.replace("×", "x").replace("²", "2").replace("–", "-")
        t = t[:-1] if t.endswith(".") else t
        return t[:1].lower() + t[1:]

    assert norm(js["flagged"]) == _FLAGGED_CELL_WARNING
    assert norm(js["transpose"]) == _TRANSPOSE_FLAGGED_WARNING
    for (x, y), note in zip(bays, js["prec"]):
        assert norm(note) == _precompression_warning(x, y), (x, y)

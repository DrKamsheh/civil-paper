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


def test_out_of_range_warns_and_clamps():
    r = estimate(12, 7, 4, 4, 40)
    assert not r["inside_grid"]
    assert any("x=12" in w for w in r["warnings"])
    assert r["rate_kg_m2"] == estimate(10, 7, 4, 4, 40)["rate_kg_m2"]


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
    assert t >= 12 / 43 * 1000 - 1  # continued span/depth trend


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


def test_large_span_flags_deflection_governing():
    # spans past ~11 m: warn that deflection/punching likely govern
    assert any("deflection" in w for w in estimate_extended(9, 12, 3, 3, 35)["warnings"])
    # a 10.5 m span (extrapolated but modest) does not trip the deflection flag
    assert not any("deflection" in w for w in estimate_extended(9, 10.5, 3, 3, 35)["warnings"])
    # in-grid queries carry no such warning
    assert not any("deflection" in w for w in estimate_extended(9, 10, 3, 3, 35)["warnings"])

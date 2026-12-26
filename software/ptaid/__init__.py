"""ptaid — Post-Tensioned slab design AID estimator.

Estimates the prestressing steel rate (kg/m²) and a preliminary slab thickness
for two-way post-tensioned flat slabs designed to the Egyptian Code of Practice
(ECP 203-2020), by multilinear interpolation over the 675-case parametric grid
of Kotb, Kamsheh & Abdallah, "Design Aid Curves for Two-Way Post-Tensioned Flat
Slabs (ECP 203)" — the accompanying paper, whose extended edition tabulates
the complete grid in Appendix B. Cite that paper, not this docstring.

Scope (the applicability domain; estimate() refuses inputs outside it):
two-way flat slab WITH DROP PANELS (at all 16 columns, Lmax/3 x Lmax/3, t/3 below the soffit),
500 x 500 mm columns, 3 x 3 equal panels without overhangs; slab thickness
t = Lmax/45 rounded up to the next 10 mm (minimum 140 mm); 12.7 mm unbonded
strands, uniform in X and banded in Y; gravity loads only; spans 6.0–10.0 m in
both directions; superimposed dead and live loads 2.0–4.0 kN/m² each; concrete
cube strength fcu 30–40 MPa; regular column grids. The rate is the 3 x 3-model
average (total strand mass / model plan area) — see DESIGN_BASIS.
estimate_extended() is an opt-in, UNVALIDATED research mode (research use only).
Feasibility-stage estimates only — not a substitute for project-specific design.
"""
# Keep annotations lazy so the PEP 604 `X | None` syntax used below does not
# require Python 3.10 at runtime — the advertised >=3.9 floor stays honest.
from __future__ import annotations

import hashlib
import json
import math
import os
import types
from bisect import bisect_right
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable

__version__ = "1.1.0"

__all__ = ["estimate", "estimate_extended", "provenance", "DESIGN_BASIS",
           "OutOfDomainError", "ExtrapolationDisagreementError", "__version__"]

_DATA: dict | None = None
_DATA_PATH = os.path.join(os.path.dirname(__file__), "data.json")
_X_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_Y_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_L_GRID = [2.0, 3.0, 4.0]
_F_GRID = [30.0, 35.0, 40.0]

# Design basis of the source models (Kotb 2025 thesis §4.2-4.3). Every result
# dict carries a COPY of this under 'design_basis' so a number never travels
# without the system it belongs to. Read-only (a mappingproxy): editing one
# result's copy can never alter the constant or any later result.
DESIGN_BASIS = types.MappingProxyType({
    "system": ("two-way flat slab with drop panels at all 16 columns (Lmax/3 x Lmax/3 "
               "in plan, projecting t/3 below the soffit, trimmed at the slab edges; as "
               "reported by the first author), 500 x 500 mm columns, 3 x 3 equal panels "
               "without overhangs"),
    "thickness_rule": ("t = Lmax/45 rounded up to the next 10 mm (always up, as confirmed "
                       "by the first author), minimum 140 mm "
                       "(6/7/8/9/10 m -> 140/160/180/200/230 mm), outside the drop panels"),
    "concrete": ("grid and inputs in cube strength fcu (30/35/40 MPa); entered in "
                 "RAM Concept as the cylinder strength f'c converted from fcu, as reported "
                 "by the first author (conversion factor not recorded)"),
    "tendons": ("12.7 mm unbonded strand; uniform in X, banded in Y; passive steel "
                "fy 500 MPa (not included in the rate)"),
    "rate_definition": ("total strand mass of the 3 x 3-panel model / its plan area "
                        "(3X x 3Y): a model average over corner, edge and interior "
                        "panels, not an interior-panel value"),
    "code_basis": ("RAM Concept, ACI 318 analysis/strength basis with ECP 203-2020 "
                   "allowable stresses and deflection limit applied; ACI flexural "
                   "strength check reported satisfied; the first author reports that the "
                   "models were also checked for punching shear, but no punching or "
                   "one-way-shear checks or utilizations are documented in the released data"),
    "source": ("Kotb (2025) M.Sc. thesis §4.2-4.3, with details reported by the first "
               "author in reply to the author queries (Oct 2026); see the paper's "
               "extended edition, Table 2"),
})


def _data() -> dict:
    global _DATA
    if _DATA is None:
        with open(_DATA_PATH) as f:
            _DATA = json.load(f)
    return _DATA


def provenance() -> dict:
    """Version and grid fingerprint for traceable results.

    grid_sha256 is the SHA-256 of the raw bytes of the bundled data.json, so a
    stored result can be tied to the exact grid that produced it.
    """
    with open(_DATA_PATH, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    return {"ptaid_version": __version__, "grid_sha256": digest}


def _grid_rate(x: float, y: float, dl: float, ll: float, fcu: float) -> float:
    """Steel rate at an exact grid point (all args grid values)."""
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))][str(int(fcu))]


def _grid_thickness(x: float, y: float, dl: float, ll: float) -> int:
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))]["t_mm"]


# Engineering constants. Mirrored in docs/index.template.html (T_MIN_MM,
# SPAN_DEPTH, COVER_MM, CONC_UNIT_WT).
_T_MIN_MM = 140.0        # minimum slab thickness (mm), thesis rule
_SPAN_DEPTH = 45.0       # thesis rule: t = Lmax/45 (rounded up to 10 mm for the reported value)
_COVER_MM = 60.0         # tendon cover / drape offset from the soffit (mm)
_CONC_UNIT_WT = 25.0     # reinforced-concrete unit weight (kN/m3)


def _thickness_rule(lmax_m: float) -> int:
    """Slab thickness (mm) by the source study's rule (thesis §4.2).

    t = Lmax/45, rounded UP to the next 10 mm, minimum 140 mm. Reproduces all 225
    thickness entries of data.json (6/7/8/9/10 m -> 140/160/180/200/230 mm). A
    fixed 1e-6 mm is subtracted before the ceiling so float noise (e.g. 9 m ->
    200.00000000000003 mm) cannot bump an exact multiple of 10 mm up a step. The
    JS mirror (thicknessRule) performs the identical IEEE-754 operations, so the
    two agree bit for bit — including at values a hair above a 10 mm step, where
    the former 6-dp rounding tie-broke differently in Python (half-even on the
    binary value) and JS (Math.round, half-up).
    """
    t = math.ceil((lmax_m * 1000.0 / _SPAN_DEPTH - 1e-6) / 10.0) * 10
    return int(max(_T_MIN_MM, t))


_TOL = 1e-9   # input tolerance at the applicability-domain edges


def _snap(v: float, grid: list[float]) -> float:
    """Snap a value lying within _TOL outside the grid onto the grid edge.

    10.0000000001 must behave exactly like 10.0 (no 'clamped' warning, no
    research-mode switch) — only genuine out-of-grid values stay out of grid.
    """
    if grid[0] - _TOL <= v < grid[0]:
        return grid[0]
    if grid[-1] < v <= grid[-1] + _TOL:
        return grid[-1]
    return v


def _in_grid(x: float, y: float, dead: float, live: float, fcu: float) -> bool:
    return all(g[0] <= v <= g[-1] for v, g in
               zip((x, y, dead, live, fcu), (_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID)))


def _bracket(grid: list[float], v: float) -> tuple[int, int, float]:
    """Return (lo, hi, w) with grid[lo] <= v <= grid[hi] and interpolation weight w."""
    if v <= grid[0]:
        return 0, 0, 0.0
    if v >= grid[-1]:
        return len(grid) - 1, len(grid) - 1, 0.0
    i = bisect_right(grid, v) - 1
    if grid[i] == v:
        return i, i, 0.0
    w = (v - grid[i]) / (grid[i + 1] - grid[i])
    return i, i + 1, w


def _interp(axes: list[list[float]], values_fn: Callable, point: tuple) -> float:
    """Multilinear interpolation over the listed axes (recursive)."""
    if not axes:
        return values_fn(*point)
    grid, rest = axes[0], axes[1:]
    v, tail = point[0], point[1:]
    lo, hi, w = _bracket(grid, v)
    a = _interp(rest, lambda *t: values_fn(grid[lo], *t), tail)
    if lo == hi:
        return a
    b = _interp(rest, lambda *t: values_fn(grid[hi], *t), tail)
    return a * (1 - w) + b * w


_GRIDS = [_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID]


def _rate_at(point: tuple) -> float:
    """Interpolated rate at an arbitrary point (axes clamped to the grid)."""
    return _interp(_GRIDS, _grid_rate, tuple(point))


def _interp_error_band(point: list[float]) -> tuple[float, float]:
    """Local linear-interpolation error estimate at an in-grid query.

    Along each axis the query is interpolated on, the linear-interpolation error
    is w(1-w)/2 · |f''·h²|, with the curvature term |f''·h²| estimated by the
    local second difference of the grid values (the same quantity the paper's
    leave-one-out check measures, there across twice this step). The per-axis
    contributions are summed — the leading multilinear-interpolation error term
    is the sum of the 1-D errors — giving a total band in kg/m². Zero at a grid
    node. Returns (total_band, span_axis_band) so callers can flag proximity to
    a curve bend, where the span curvature (and hence the band) is largest.
    """
    total = 0.0
    span_band = 0.0
    for k, grid in enumerate(_GRIDS):
        lo, hi, w = _bracket(grid, point[k])
        if lo == hi:
            continue

        def g(node, k=k):
            p = list(point)
            p[k] = node
            return _rate_at(p)

        def d2(i, g=g, grid=grid):
            if i - 1 < 0 or i + 1 >= len(grid):
                return None
            return g(grid[i - 1]) - 2 * g(grid[i]) + g(grid[i + 1])

        curvs = [abs(c) for c in (d2(lo), d2(hi)) if c is not None]
        curv = sum(curvs) / len(curvs) if curvs else 0.0
        err = w * (1.0 - w) / 2.0 * curv
        total += err
        if k in (0, 1):
            span_band += err
    return total, span_band


def _slope(point: list[float], k: int, h: float) -> float:
    """Local finite-difference slope of the rate along axis k (grid-clamped)."""
    grid = _GRIDS[k]
    a = max(grid[0], point[k] - h)
    b = min(grid[-1], point[k] + h)
    if b <= a:
        return 0.0
    pa, pb = list(point), list(point)
    pa[k], pb[k] = a, b
    return (_rate_at(pb) - _rate_at(pa)) / (b - a)


def _round_half_up(v: float, nd: int = 2) -> float:
    """Round like JS Number.prototype.toFixed: correctly rounded on the exact
    binary value, ties away from zero. Python's round() ties to even, so an exact
    binary half (e.g. a slope of 0.625) displayed 0.62 here but 0.63 on the web."""
    return float(Decimal(v).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def _sensitivity(point: list[float]) -> dict:
    """Local 'what moves my number' readout at the query point (kg/m² per unit).

    Rounded to 2 dp with the web's tie rule (_round_half_up), so the CLI and the
    web calculator print the same digits.
    """
    return {
        "span_x_per_m": _round_half_up(_slope(point, 0, 0.5)),
        "span_y_per_m": _round_half_up(_slope(point, 1, 0.5)),
        "load_per_kn": _round_half_up(0.5 * (_slope(point, 2, 0.5) + _slope(point, 3, 0.5))),
        "fcu_per_5mpa": _round_half_up(_slope(point, 4, 2.5) * 5.0),
    }


def _orientation(point: list[float], rate: float) -> dict:
    """Compare the entered bay with its transpose (band the other direction).

    Tendons are banded in Y throughout the study, so swapping the X and Y spans
    is exactly the physical choice of which direction to band. Free to evaluate
    from the same grid; reports the rate the other way round and a graded
    recommendation. Per the parametric finding (paper Section 5.2) no direction
    is universally better — the favourable orientation even reverses between
    bay shapes (band-short wins in 25/27 of the 6x9 m cases, band-long in all
    27 of the 6x10 m cases) — so the advice is graded by the *actual* transpose
    difference at the query point, never by a blanket rule.
    """
    x, y, dead, live, fcu = point
    other = _rate_at((y, x, dead, live, fcu))
    # Transpose-invariant magnitude: percent the lower orientation sits BELOW the
    # higher, (high-low)/high. Using the lower rate as denominator (or the
    # as-entered rate) made both the percentage and its immaterial/minor/
    # significant class depend on which orientation was typed in.
    hi = max(rate, other)
    lo = min(rate, other)
    d = (hi - lo) / hi * 100.0 if hi else 0.0
    diff = d if other >= rate else -d    # sign only: + transpose higher, - lower
    aspect = max(x, y) / min(x, y) if min(x, y) else 1.0
    lower_entered = rate <= other
    # the banded (Y) span in the lower orientation: y as entered, x transposed
    banded_longer = (y if lower_entered else x) >= max(x, y) - 1e-9
    if d < 1.5:
        note = "orientation immaterial here"
    elif d < 6.0:
        note = f"minor ({d:.0f}%) — decide on deflection/constructability"
    else:
        note = (f"significant ({d:.0f}%) — band the "
                f"{'longer' if banded_longer else 'shorter'} span")
    provisos = []
    if d >= 6.0 and _precompression_flag(x, y):
        # the shorter-span direction of such bays may fall below the ECP
        # minimum precompression in the source models, so the rates compared
        # here (and hence the preference) are provisional
        provisos.append("the minimum-precompression note")
    if _draws_on_flagged_cell(x, y) or _draws_on_flagged_cell(y, x):
        # one side of the comparison (entered or transposed) rests on the
        # anomalous X = 10 / Y = 6 cell, so the magnitude and the advice do too
        provisos.append("the X = 10 m / Y = 6 m cell note")
    if provisos:
        note += f" (provisional: see {' and '.join(provisos)})"
    return {
        "transpose_kg_m2": round(other, 3),
        "diff_pct": round(diff, 1),
        "aspect_ratio": round(aspect, 2),
        "lower": "as-entered" if lower_entered else "transposed",
        "recommendation": note,
        "significant": d >= 6.0,
    }


class OutOfDomainError(ValueError):
    """Raised by estimate() for inputs outside the applicability domain (paper Table 3)."""


class ExtrapolationDisagreementError(ValueError):
    """Raised by estimate_extended() when no defensible research-mode indication exists.

    Out of grid, the research mode compares two structurally distinct estimators
    (load-balancing proxy and Lmax/Lmin screening equation, both fitted to the
    same grid). When the equation is non-positive or the two disagree by more than
    35% of the proxy value, any single number would be indefensible, so none is
    returned — a project-specific analysis is required.
    """


# Cross-model modelling context, independent of the interpolation band.
# Source: the present grid vs Sadek's (2022) independent ADAPT Builder study of the
# SAME slab system (3 x 3-panel drop-panel flat slab, same Lmax/45 thickness rule)
# over every overlapping cell (X, Y = 8-10 m; SDL/LL 2/2, 2/3, 3/2, 3/3; fcu 30-40):
# Sadek/present mean 111.7%, range 100.8-135.6% (n = 108, Sadek higher in all).
# (Replaces an earlier "RAM ~5% below ADAPT, -16..+2%" note, which came from thesis
# Table 3.5: its 'ADAPT' column is Sadek's published rates, and its 'RAM' column is
# this grid multiplied by 1.02-1.04, an adjustment the first author applied to put
# the two studies on a common basis — so it is not an independent cross-software
# comparison.) Even a grid-node value (interpolation band = 0) is therefore not exact.
_MODELLING_NOTE = (
    "grid values come from one analysis package and one modeller (RAM Concept on an "
    "ACI 318 basis, with ECP 203-2020 allowable stresses and deflection limit applied); "
    "for the same slab system (3 x 3-panel drop-panel flat slab, same Lmax/45 thickness "
    "rule) an independent ADAPT Builder study (Sadek, 2022) reported rates on average "
    "about 12% HIGHER than this grid over the 108 overlapping cases (X, Y = 8-10 m; "
    "SDL/LL 2/2, 2/3, 3/2, 3/3; fcu 30-40 MPa), higher in every case (by 1% to 36%) - "
    "equivalently, this grid is about 10% lower (1-26%). The offset is one-sided and "
    "combines software, modeller and code-edition (ECP 203-2007/2017 vs 2020) "
    "differences that cannot be apportioned, so treat every value as carrying "
    "modelling uncertainty of that order in addition to the interpolation band")


def _precompression_flag(x: float, y: float) -> bool:
    """True for the bays the minimum-precompression note covers.

    Grid evidence (per-direction masses at fcu = 40 MPa, fpe ~1200 MPa): every
    bay whose spans differ by 2 m or more has direction-cells below 0.9 N/mm2;
    of the bays 1 m apart only 7 x 6 m does (marginally). Hence: spans differing
    by 1.5 m or more (midway between 1 m and 2 m), plus spans at least 1 m apart
    whose shorter span is below 6.5 m — the 7 x 6 m bay and its transpose (the
    workbook records no per-direction masses for X = 6 m bays, so 6 x 7 m is
    flagged by symmetry rather than cleared).
    """
    d = abs(x - y)
    return d >= 1.5 - 1e-9 or (min(x, y) < 6.5 and d >= 1.0 - 1e-9)


def _precompression_warning(x: float, y: float) -> str:
    return (
        f"minimum-precompression note for this {x:g} x {y:g} m bay (provisional — may be "
        "understated): ECP 203, as reported in the source thesis, requires an average "
        "precompression of at least 0.9 N/mm2 on any section perpendicular to a tendon "
        "group. The first author reports that this minimum was checked in each direction "
        "in every model; the per-direction strand masses recorded at fcu = 40 MPa (as-run "
        "RAM output) nevertheless imply, for an assumed effective prestress of about "
        "1200 MPa, less than this in the shorter-span direction of bays whose spans differ "
        "by 2 m or more (as low as about 0.2 N/mm2 at 9 x 6 m), and marginally so at "
        "7 x 6 m. No per-direction precompression or effective prestress is recorded to "
        "reconcile the two, so rates for such bays are provisional and may be understated")


_FLAGGED_CELL_WARNING = (
    "this query draws on the X = 10 m / Y = 6 m grid cell, the one cell of the grid "
    "that departs markedly from load-balancing expectation and from its neighbours: "
    "lengthening Y from 6 to 7 m at constant 230 mm thickness LOWERS the rate in all "
    "27 of its cases (by 10.6-15.4%), and 38 of the 41 worst span-axis leave-one-out "
    "errors involve it; its cause has not been identified — treat as feasibility-grade")

# The orientation insight compares the query with its transpose; when only the
# TRANSPOSED bay draws on that cell (e.g. 6 x 10 m), the query's own rate is
# unaffected but the orientation advice rests on the anomalous cell.
_TRANSPOSE_FLAGGED_WARNING = (
    "the orientation (transpose) comparison for this bay is made against a transposed "
    "bay that draws on the X = 10 m / Y = 6 m grid cell, the one cell of the grid that "
    "departs markedly from load-balancing expectation and from its neighbours — treat "
    "the orientation advice as feasibility-grade")


def _draws_on_flagged_cell(x: float, y: float) -> bool:
    """True when node (X=10, Y=6) carries non-zero interpolation weight at (x, y)."""
    return min(max(x, _X_GRID[0]), _X_GRID[-1]) > 9.0 and \
        min(max(y, _Y_GRID[0]), _Y_GRID[-1]) < 7.0


def estimate(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Estimate the prestressing steel rate for a two-way PT flat slab.

    Inputs must lie inside the applicability domain (spans 6-10 m,
    superimposed dead and live loads 2-4 kN/m² each, fcu 30-40 MPa); outside it
    an OutOfDomainError is raised — per the paper's applicability box (Table 3),
    out-of-domain bays require project-specific analysis. estimate_extended()
    offers an opt-in, UNVALIDATED research-use-only screening extrapolation instead.
    Values within 1e-9 of a domain edge are snapped onto it.

    The studied system is a two-way flat slab with drop panels, 500 x 500 mm
    columns and 3 x 3 equal panels (see DESIGN_BASIS); results are not
    established for flat plates (no drop panels) or other systems.

    Parameters
    ----------
    x, y : float — span in metres in the X (uniform tendons) and Y (banded
        tendons) directions. The parametric study bands tendons along Y throughout;
        which orientation gives the lower rate depends on the bay shape and is
        reported per query by the orientation insight (no universal rule — the
        favourable direction reverses between bay shapes, paper Section 5.2).
    dead, live : float — superimposed dead and live load in kN/m²
        (slab self-weight is accounted for separately in the source models).
    fcu : float — concrete cube compressive strength in MPa (the source models were
        run with the cylinder strength converted from it; see DESIGN_BASIS['concrete']).

    Returns
    -------
    dict with keys:
        rate_kg_m2         — estimated prestressing steel rate (kg/m²): the 3 x 3-model
                             average (total strand mass / model plan area)
        thickness_mm       — preliminary slab thickness (int, mm) by the source rule
                             t = Lmax/45 rounded up to 10 mm, minimum 140 mm
        total_kg           — steel for ONE X-by-Y bay at the 3 x 3-model-average rate
                             (rate × X × Y); not an interior-panel take-off
        inside_grid        — True (guaranteed; out-of-domain inputs raise)
        warnings           — list of advisory notes (near a curve bend, the flagged
                             X = 10 m / Y = 6 m cell — drawn on by the query itself
                             or by its transpose — minimum precompression)
        uncertainty_kg_m2  — curvature-based interpolation-sensitivity indicator (± kg/m²); 0 at a grid node
        uncertainty_pct    — the same band as a percentage of the rate
        sensitivity        — local kg/m² change per unit of each parameter
        orientation        — rate with the bay transposed (band the other direction)
        modelling_note     — cross-model context (an independent ADAPT Builder study of the
                             same system reported ~12% higher rates, one-sided)
        design_basis       — a copy of DESIGN_BASIS (the studied system, rules and
                             code basis); editing it never alters the constant
    """
    offending = [
        f"{name}={v:g} outside the applicability range [{grid[0]:g}, {grid[-1]:g}]"
        for name, v, grid in [("x", x, _X_GRID), ("y", y, _Y_GRID),
                              ("dead", dead, _L_GRID), ("live", live, _L_GRID),
                              ("fcu", fcu, _F_GRID)]
        if not (grid[0] - _TOL <= v <= grid[-1] + _TOL)]
    if offending:
        tail = ("estimate_extended() provides an UNVALIDATED screening extrapolation "
                "for research use only." if _within_hard_limits(x, y, dead, live, fcu) else
                "The input is also beyond the hard extrapolation limits (spans 4-13 m, "
                "loads 0-7 kN/m2, fcu 20-60 MPa), so estimate_extended() refuses it too.")
        raise OutOfDomainError(
            "; ".join(offending) + " — the design aids cover spans of 6-10 m, "
            "superimposed dead/live loads of 2-4 kN/m2 each and fcu of 30-40 MPa "
            "(Table 3 of the paper's extended edition); outside this domain a project-specific analysis is "
            "required. " + tail)
    # inside the tolerance gate: snap edge values (e.g. 10.0000000001) onto the grid
    x, y, dead, live, fcu = (min(max(v, g[0]), g[-1]) for v, g in
                             zip((x, y, dead, live, fcu),
                                 (_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID)))
    return _estimate_clamped(x, y, dead, live, fcu)


def _estimate_clamped(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """estimate() body without the domain gate: clamps out-of-grid inputs.

    Internal anchor for estimate_extended(); not part of the public API.
    inside_grid is decided by the inputs alone — advisory warnings (curve bend,
    flagged cell, minimum precompression) never change it.
    """
    warnings: list[str] = []
    outside = False
    for name, v, grid in [("x", x, _X_GRID), ("y", y, _Y_GRID),
                          ("dead", dead, _L_GRID), ("live", live, _L_GRID),
                          ("fcu", fcu, _F_GRID)]:
        if not (grid[0] <= v <= grid[-1]):
            outside = True
            warnings.append(
                f"{name}={v} outside studied range [{grid[0]}, {grid[-1]}] — clamped; "
                "estimate is unreliable outside the parametric grid")

    point = [x, y, dead, live, fcu]
    rate = _interp([_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID],
                   _grid_rate, (x, y, dead, live, fcu))
    x_clamp = min(max(x, _X_GRID[0]), _X_GRID[-1])
    y_clamp = min(max(y, _Y_GRID[0]), _Y_GRID[-1])
    thick = _thickness_rule(max(x_clamp, y_clamp))

    band, span_band = _interp_error_band(point)
    if rate and span_band / rate > 0.03:
        warnings.append(
            "the query sits near a bend in the rate–span curve (a minimum or a peak), where "
            "interpolation between grid points is least accurate — treat as feasibility-grade")
    # node (X=10, Y=6) carries non-zero interpolation weight iff x > 9 and y < 7
    if _draws_on_flagged_cell(x, y):
        warnings.append(_FLAGGED_CELL_WARNING)
    elif _draws_on_flagged_cell(y, x):
        warnings.append(_TRANSPOSE_FLAGGED_WARNING)
    if _precompression_flag(x, y):
        warnings.append(_precompression_warning(x, y))

    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": thick,
        "total_kg": round(rate * x_clamp * y_clamp, 1),
        "inside_grid": not outside,
        "warnings": warnings,
        "uncertainty_kg_m2": round(band, 3),
        "uncertainty_pct": round(band / rate * 100.0, 1) if rate else 0.0,
        "sensitivity": _sensitivity(point),
        "orientation": _orientation(point, rate),
        "modelling_note": _MODELLING_NOTE,
        "design_basis": dict(DESIGN_BASIS),
    }

# ---------------------------------------------------------------------------
# Extended (research-mode) estimation beyond the studied grid
# ---------------------------------------------------------------------------
# Hard bounds for extrapolation. Beyond these the design regime changes
# (punching shear, deflection limits, tendon congestion) and no estimate is
# defensible without project-specific analysis.
_EXT_SPAN = (4.0, 13.0)     # m
_EXT_LOAD = (0.0, 7.0)      # kN/m2
_EXT_FCU = (20.0, 60.0)     # MPa


def _within_hard_limits(x: float, y: float, dead: float, live: float, fcu: float) -> bool:
    """True when every input lies within the research-mode hard limits (NaN never does)."""
    return all(lo <= v <= hi for v, (lo, hi) in
               zip((x, y, dead, live, fcu), (_EXT_SPAN, _EXT_SPAN, _EXT_LOAD, _EXT_LOAD, _EXT_FCU)))


# The load-balancing proxy models a service-stress balance. Beyond the studied
# span range deflection and punching shear — which this tool does not assess — may
# govern. Flagged, not barred.
_DEFLECTION_SPAN_M = 10.0   # the studied span range; beyond it deflection/punching are not assessed

# Research-mode refusal threshold: beyond this proxy-vs-equation disagreement (as a
# fraction of the proxy value) no single number is defensible.
_MAX_DISAGREEMENT = 0.35
_MIN_BAND = 0.12            # floor of the reported model-disagreement band


# Lmax/Lmin screening equation (paper Section 5.3, Eq. (1)), fitted to all 675 cases
# of the ptaid 1.1.0 grid (R^2 = 0.968); 4-dp coefficients, reproduced (and checked
# against a fresh fit) by analysis_extras.py section 3. Structurally distinct from
# the load-balancing proxy (though fitted to the same grid) — a polynomial trend in
# the longer/shorter span rather than a moment-balance argument — so the two
# disagree in different ways outside the grid. Their spread is used as an
# out-of-grid uncertainty signal, NOT to shift the central estimate (the proxy
# stays continuous with the interpolated interior at the grid boundary).
_EQ = {
    "const": -6.9631, "Lmax": 0.5576, "Lmax2": 0.0878, "Lmin": 1.0915,
    "Lmin2": 0.1668, "LmaxLmin": -0.3050, "w": 0.4921, "wLmax": 0.0200,
    "fcu": -0.0385,
}


def _screening_eq(x: float, y: float, dead: float, live: float, fcu: float) -> float:
    """Steel rate from the Lmax/Lmin screening regression (kg/m²); see paper Eq. in §5.3."""
    lmax, lmin, w, e = max(x, y), min(x, y), dead + live, _EQ
    return (e["const"] + e["Lmax"] * lmax + e["Lmax2"] * lmax ** 2
            + e["Lmin"] * lmin + e["Lmin2"] * lmin ** 2 + e["LmaxLmin"] * lmax * lmin
            + e["w"] * w + e["wLmax"] * w * lmax + e["fcu"] * fcu)


def _mech_proxy(x: float, y: float, dead: float, live: float) -> float:
    """Load-balancing physics proxy for the total prestress demand.

    P ~ w_total * L^2 / (8 * drape), summed over both directions, with slab
    thickness (and hence self-weight and drape) continued from the source
    study's span-to-depth rule t = Lmax/45. Only *ratios* of this proxy are used,
    to scale a grid boundary value outward — never absolute values.

    The proxy deliberately uses the SMOOTH, unrounded thickness
    max(_T_MIN_MM, Lmax/45): the reported thickness_mm applies the thesis's
    round-up-to-10-mm step, but feeding that step into the proxy would put 10 mm
    jumps into the extrapolated rate. The smooth form keeps extrapolated rates
    continuous in span.

    Dead and live load enter with equal weight — an empirical choice: in the
    675-case grid, interchanging dead and live leaves the rate unchanged in
    196 of the 225 swapped-load comparisons (paper Section 5.2; the residual
    is at most 3.2%, mechanism unconfirmed), so equal weighting reproduces the
    observed near-symmetry and the residual is immaterial for a rough
    extrapolation proxy.
    """
    span_max = max(x, y)
    t = max(_T_MIN_MM, span_max / _SPAN_DEPTH * 1000.0)   # slab thickness, mm (unrounded)
    sw = _CONC_UNIT_WT * t / 1000.0                       # self-weight, kN/m2
    w_total = sw + dead + live                            # total service load, kN/m2
    a = max(_COVER_MM, t - _COVER_MM) / 1000.0            # tendon drape, m
    return w_total * (x * x + y * y) / (8.0 * a)


def _clamp_to_grid(x: float, y: float, dead: float, live: float, fcu: float) -> tuple:
    return tuple(min(max(v, g[0]), g[-1]) for v, g in
                 zip((x, y, dead, live, fcu), (_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID)))


def _extrapolated_rate(x: float, y: float, dead: float, live: float, fcu: float) -> float:
    """Ungated clamp-and-scale research-mode rate (kg/m²).

    The grid value at the query clamped onto the grid, scaled by the ratio of the
    load-balancing proxy at the query vs at the clamped point (ratio 1 in grid).
    This is the quantity the web calculator's DOM-free core estimate() mirrors;
    the refusal gates live in estimate_extended() (and, on the web, the UI layer).
    """
    xc, yc, dc, lc, fc = _clamp_to_grid(x, y, dead, live, fcu)
    base = _rate_at((xc, yc, dc, lc, fc))
    return base * _mech_proxy(x, y, dead, live) / _mech_proxy(xc, yc, dc, lc)


def estimate_extended(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Like estimate(), but opts into an extrapolation beyond the studied grid.

    RESEARCH USE ONLY — the extrapolation is UNVALIDATED: no finite-element
    runs anchor it outside the 6-10 m / 2-4 kN/m2 / 30-40 MPa domain, and the
    paper's applicability box (Table 3) requires project-specific analysis
    there. This mode exists as an explicitly opted-into screening indication,
    never a design value.

    Inside the applicability domain: identical to estimate() (interpolation;
    values within 1e-9 of an edge are snapped onto it).
    Outside (within the hard bounds): the grid value at the query clamped onto
    the grid is scaled by the ratio of a load-balancing physics proxy at the
    requested point vs. at the clamped point, and the thickness follows the
    source rule t = Lmax/45 rounded up to 10 mm. A structurally distinct second
    estimate — the Lmax/Lmin screening equation (fitted to the same grid) — is
    computed alongside:

      * if that equation is non-positive, or the two disagree by more than 35%
        of the proxy value, NO value is returned: ExtrapolationDisagreementError
        is raised (no defensible indication exists; project-specific analysis
        is required);
      * otherwise the result is flagged mode='extrapolated' and
        research_use_only=True, with a model-disagreement band equal to the
        proxy-vs-equation spread, floored at 12% (so between 12% and 35%) —
        a disagreement indicator, not a confidence interval.

    Beyond the studied 10 m span range deflection and punching shear (not
    assessed here) may govern; against Sadek's (2022) 11-12 m results for the
    same slab system, scaled by the 8-10 m overlap ratio (0.90), this mode came
    out about 9% LOWER on average (up to about 30% lower), i.e. it has tended to
    understate there (see warnings). Inputs beyond the hard bounds raise
    ValueError.
    """
    for name, v, (lo, hi) in [("x", x, _EXT_SPAN), ("y", y, _EXT_SPAN),
                              ("dead", dead, _EXT_LOAD), ("live", live, _EXT_LOAD),
                              ("fcu", fcu, _EXT_FCU)]:
        if not (lo <= v <= hi):
            raise ValueError(
                f"{name}={v} is beyond the extrapolation limit [{lo}, {hi}] — "
                "the design regime changes (punching shear, deflection, tendon "
                "congestion); a project-specific analysis is required")

    # snap edge values (e.g. 10.0000000001) onto the grid BEFORE the in-grid test
    x, y, dead, live, fcu = (_snap(v, g) for v, g in
                             zip((x, y, dead, live, fcu),
                                 (_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID)))

    base = _estimate_clamped(x, y, dead, live, fcu)
    if _in_grid(x, y, dead, live, fcu):
        on_node = all(v in g for v, g in zip((x, y, dead, live, fcu),
                                             (_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID)))
        label = ("grid node (tabulated value, no interpolation)" if on_node else
                 "interpolated inside the applicability domain (see uncertainty_kg_m2)")
        return {**base, "mode": "interpolated", "uncertainty": label}

    rate = _extrapolated_rate(x, y, dead, live, fcu)
    span_max = max(x, y)
    thick = _thickness_rule(span_max)

    # Second, structurally distinct estimate. Refuse when no defensible single
    # indication exists; otherwise the spread (floored) is the reported band.
    eq = _screening_eq(x, y, dead, live, fcu)
    rel = abs(rate - eq) / rate if rate > 0 else float("inf")
    if eq <= 0 or rel > _MAX_DISAGREEMENT:
        why = ("the equation value is non-positive, i.e. physically meaningless"
               if eq <= 0 else
               f"more than the {_MAX_DISAGREEMENT * 100:.0f}% limit")
        raise ExtrapolationDisagreementError(
            f"no research-mode estimate for x={x:g} m, y={y:g} m, dead={dead:g}, live={live:g} "
            f"kN/m2, fcu={fcu:g} MPa: the load-balancing proxy gives {rate:.2f} kg/m2 and "
            f"the Lmax/Lmin screening equation gives {eq:.2f} kg/m2, a disagreement of "
            f"{rel * 100:.0f}% ({why}), so no defensible indication exists here; a "
            "project-specific analysis is required")
    unc = max(_MIN_BAND, rel)

    # The base (clamped) warnings describe clamping, which does NOT happen in
    # extended mode — here the out-of-grid axes are physics-scaled, not clamped.
    # Rewrite each such warning so an extrapolated result never says "clamped".
    # fcu is the exception: the proxy has no fcu term, so fcu is HELD at the
    # nearest grid value, not scaled — its own note below says so, and a
    # "physics-scaled" line for it would contradict that (the web core skips it too).
    # The transpose-cell note is dropped: an extrapolated result carries no
    # orientation comparison.
    warnings = []
    for w in base["warnings"]:
        if "clamped" in w and "outside studied range" in w:
            name = w.split("=", 1)[0]
            if name == "fcu":
                continue
            warnings.append(f"{name} is outside the studied grid — physics-scaled "
                            "extrapolation applied (unvalidated, research use only)")
        elif w == _TRANSPOSE_FLAGGED_WARNING:
            continue
        else:
            warnings.append(w)
    if fcu > _F_GRID[-1] or fcu < _F_GRID[0]:
        warnings.append("fcu is outside the studied 30-40 MPa range: its effect within "
                        "the grid is small (rates about 8% lower at 40 than at 30 MPa, "
                        "median) and is held at the nearest grid value, not extrapolated")
    if span_max > _DEFLECTION_SPAN_M:
        warnings.append(
            f"span {span_max:g} m is beyond the studied {_DEFLECTION_SPAN_M:g} m range: "
            "deflection and punching shear are not assessed here and may govern. "
            "Against Sadek's (2022) 11-12 m results for the same slab system, scaled by "
            "the 8-10 m overlap ratio (0.90), this research-mode estimate was about 9% "
            "LOWER on average (up to about 30% lower) — it has tended to understate "
            "beyond 10 m; confirm by project-specific analysis")

    # Orientation blind spot: both the load-balancing proxy (x^2+y^2) and the
    # Lmax/Lmin screening equation are orientation-symmetric, so out here the estimate
    # is the same either way you band the tendons. Inside the grid the two
    # orientations can differ by up to ~25% at the most rectangular bays (Section
    # 5.2), so flag this for strongly rectangular extrapolations.
    span_min = min(x, y)
    if span_min > 0 and span_max / span_min >= 1.4:
        warnings.append(
            f"strongly rectangular bay (aspect ratio {span_max / span_min:.1f}): the "
            "extrapolation is orientation-symmetric and does not capture which "
            "direction to band — inside the grid that choice reaches ~25% at the "
            "extreme and the favourable direction reverses between bay shapes, so "
            "evaluate both orientations — no universal preference exists")

    if rel > 0.15:
        warnings.append(
            f"the two estimators (structurally distinct, both grid-derived) disagree by about {rel * 100:.0f}% "
            f"(load-balancing proxy {rate:.2f} vs Lmax/Lmin screening equation {eq:.2f} kg/m²); "
            "the spread is reported as the model-disagreement band — confirm by project-specific analysis")

    understate = (f"; beyond the studied {_DEFLECTION_SPAN_M:g} m span range this mode has "
                  "tended to understate (see warnings)" if span_max > _DEFLECTION_SPAN_M else "")
    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": thick,
        "total_kg": round(rate * x * y, 1),
        "inside_grid": False,
        "mode": "extrapolated",
        "research_use_only": True,
        "equation_kg_m2": round(eq, 3),
        "uncertainty_kg_m2": round(unc * rate, 3),
        "uncertainty_pct": round(unc * 100.0, 1),
        "uncertainty": (f"UNVALIDATED screening extrapolation (research use only) — "
                        f"model-disagreement band ±{unc * 100:.0f}% (spread between the "
                        "load-balancing proxy and the Lmax/Lmin screening equation, "
                        f"floored at {_MIN_BAND * 100:.0f}%; no value is returned above "
                        f"{_MAX_DISAGREEMENT * 100:.0f}%) — a disagreement indicator, not "
                        f"a confidence interval{understate}"),
        "warnings": warnings,
        "modelling_note": _MODELLING_NOTE,
        "design_basis": dict(DESIGN_BASIS),
    }

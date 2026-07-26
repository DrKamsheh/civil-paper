"""ptaid — Post-Tensioned slab design AID estimator.

Estimates the prestressing steel rate (kg/m²) and a preliminary slab thickness
for two-way post-tensioned flat slabs designed to the Egyptian Code of Practice
(ECP 203-2020), by multilinear interpolation over the 675-case parametric grid
of Kotb, Kamsheh & Abdallah, "Design Aid Curves for Two-Way Post-Tensioned Flat
Slabs (ECP 203)" — the accompanying paper, which tabulates the complete grid in
its Appendix B. Cite that paper, not this docstring.

Scope (do not extrapolate): gravity loads only; uniform tendons in X, banded in
Y; spans 6.0–10.0 m in both directions; superimposed dead and live loads
2.0–4.0 kN/m² each; concrete cube strength fcu 30–40 MPa; regular column grids.
Feasibility-stage estimates only — not a substitute for project-specific design.
"""
# Keep annotations lazy so the PEP 604 `X | None` syntax used below does not
# require Python 3.10 at runtime — the advertised >=3.9 floor stays honest.
from __future__ import annotations

import json
import os
from bisect import bisect_right
from typing import Callable

__version__ = "1.0.0"

_DATA: dict | None = None
_X_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_Y_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_L_GRID = [2.0, 3.0, 4.0]
_F_GRID = [30.0, 35.0, 40.0]


def _data() -> dict:
    global _DATA
    if _DATA is None:
        with open(os.path.join(os.path.dirname(__file__), "data.json")) as f:
            _DATA = json.load(f)
    return _DATA


def _grid_rate(x: float, y: float, dl: float, ll: float, fcu: float) -> float:
    """Steel rate at an exact grid point (all args grid values)."""
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))][str(int(fcu))]


def _grid_thickness(x: float, y: float, dl: float, ll: float) -> int:
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))]["t_mm"]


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


def _sensitivity(point: list[float]) -> dict:
    """Local 'what moves my number' readout at the query point (kg/m² per unit)."""
    return {
        "span_x_per_m": round(_slope(point, 0, 0.5), 2),
        "span_y_per_m": round(_slope(point, 1, 0.5), 2),
        "load_per_kn": round(0.5 * (_slope(point, 2, 0.5) + _slope(point, 3, 0.5)), 2),
        "fcu_per_5mpa": round(_slope(point, 4, 2.5) * 5.0, 2),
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
    # significant class depend on which orientation was typed in (round-13 fix).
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


# Cross-software modelling uncertainty, independent of the interpolation band.
# From the paper's Section 3 cross-check: for identical bays RAM Concept returned
# on average ~95% (range 84-102%) of the ADAPT-Builder prestressing quantity, so
# even a grid-node value (interpolation band = 0) is not exact.
_MODELLING_NOTE = (
    "grid values were computed in a single package (RAM Concept, ACI-based "
    "analysis with ECP 203-2020 limits); a cross-software check against ADAPT "
    "Builder found RAM returned on average ~5% LESS steel (individual bays "
    "-16% to +2%), so treat every value as carrying cross-software modelling "
    "uncertainty of that order - mostly one-sided - in addition to the "
    "interpolation band")


def estimate(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Estimate the prestressing steel rate for a two-way PT flat slab.

    Inputs must lie inside the applicability domain (spans 6-10 m,
    superimposed dead and live loads 2-4 kN/m² each, fcu 30-40 MPa); outside it
    an OutOfDomainError is raised — per the paper's applicability box (Table 3),
    out-of-domain bays require project-specific analysis. estimate_extended()
    offers an UNVALIDATED research-grade screening extrapolation instead.

    Parameters
    ----------
    x, y : float — span in metres in the X (uniform tendons) and Y (banded
        tendons) directions. The parametric study bands tendons along Y throughout;
        which orientation gives the lower rate depends on the bay shape and is
        reported per query by the orientation insight (no universal rule — the
        favourable direction reverses between bay shapes, paper Section 5.2).
    dead, live : float — superimposed dead and live load in kN/m²
        (slab self-weight is accounted for separately in the source models).
    fcu : float — concrete cube compressive strength in MPa.

    Returns
    -------
    dict with keys:
        rate_kg_m2         — estimated prestressing steel rate (kg/m²)
        thickness_mm       — interpolated preliminary slab thickness (mm)
        total_kg           — rate × panel area x·y (kg per interior panel)
        inside_grid        — True (guaranteed; out-of-domain inputs raise)
        warnings           — list of advisory notes (e.g. near a curve bend)
        uncertainty_kg_m2  — curvature-based interpolation-sensitivity indicator (± kg/m²); 0 at a grid node
        uncertainty_pct    — the same band as a percentage of the rate
        sensitivity        — local kg/m² change per unit of each parameter
        orientation        — rate with the bay transposed (band the other direction)
        modelling_note     — cross-software offset context (RAM ~5% below ADAPT, −16%..+2%)
    """
    _TOL = 1e-9
    offending = [
        f"{name}={v:g} outside the applicability range [{grid[0]:g}, {grid[-1]:g}]"
        for name, v, grid in [("x", x, _X_GRID), ("y", y, _Y_GRID),
                              ("dead", dead, _L_GRID), ("live", live, _L_GRID),
                              ("fcu", fcu, _F_GRID)]
        if not (grid[0] - _TOL <= v <= grid[-1] + _TOL)]
    if offending:
        raise OutOfDomainError(
            "; ".join(offending) + " — the design aids cover spans of 6-10 m, "
            "superimposed dead/live loads of 2-4 kN/m2 each and fcu of 30-40 MPa "
            "(paper Table 3); outside this domain a project-specific analysis is "
            "required. estimate_extended() provides an UNVALIDATED screening "
            "extrapolation for research use only.")
    return _estimate_clamped(x, y, dead, live, fcu)


def _estimate_clamped(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """estimate() body without the domain gate: clamps out-of-grid inputs.

    Internal anchor for estimate_extended(); not part of the public API.
    """
    warnings: list[str] = []
    for name, v, grid in [("x", x, _X_GRID), ("y", y, _Y_GRID),
                          ("dead", dead, _L_GRID), ("live", live, _L_GRID),
                          ("fcu", fcu, _F_GRID)]:
        if not (grid[0] <= v <= grid[-1]):
            warnings.append(
                f"{name}={v} outside studied range [{grid[0]}, {grid[-1]}] — clamped; "
                "estimate is unreliable outside the parametric grid")

    point = [x, y, dead, live, fcu]
    rate = _interp([_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID],
                   _grid_rate, (x, y, dead, live, fcu))
    thick = _interp([_X_GRID, _Y_GRID, _L_GRID, _L_GRID],
                    _grid_thickness, (x, y, dead, live))
    x_clamp = min(max(x, _X_GRID[0]), _X_GRID[-1])
    y_clamp = min(max(y, _Y_GRID[0]), _Y_GRID[-1])

    band, span_band = _interp_error_band(point)
    if rate and span_band / rate > 0.03:
        warnings.append(
            "the query sits near a bend in the rate–span curve (its minimum), where "
            "interpolation between grid points is least accurate — treat as feasibility-grade")

    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": round(thick, 0),
        "total_kg": round(rate * x_clamp * y_clamp, 1),
        "inside_grid": not warnings or all("near a bend" in w for w in warnings),
        "warnings": warnings,
        "uncertainty_kg_m2": round(band, 3),
        "uncertainty_pct": round(band / rate * 100.0, 1) if rate else 0.0,
        "sensitivity": _sensitivity(point),
        "orientation": _orientation(point, rate),
        "modelling_note": _MODELLING_NOTE,
    }

# ---------------------------------------------------------------------------
# Extended (physics-scaled) estimation beyond the studied grid
# ---------------------------------------------------------------------------
# Hard bounds for extrapolation. Beyond these the design regime changes
# (punching shear, deflection limits, tendon congestion) and no estimate is
# defensible without project-specific analysis.
_EXT_SPAN = (4.0, 13.0)     # m
_EXT_LOAD = (0.0, 7.0)      # kN/m2
_EXT_FCU = (20.0, 60.0)     # MPa

# The load-balancing proxy models a service-stress balance. Beyond this span
# deflection and punching shear — which this tool does not assess — may dominate,
# so the estimate can understate the true demand. Flagged, not barred.
_DEFLECTION_SPAN_M = 10.0   # the studied span range; beyond it deflection/punching are not assessed

# Engineering constants used to continue the grid's trends when extrapolating.
# Mirrored in docs/index.template.html (T_MIN_MM, SPAN_DEPTH, COVER_MM, CONC_UNIT_WT).
_T_MIN_MM = 140.0        # minimum practical slab thickness (mm)
_SPAN_DEPTH = 43.0       # span-to-depth ratio for thickness continuation
_COVER_MM = 60.0         # tendon cover / drape offset from the soffit (mm)
_CONC_UNIT_WT = 25.0     # reinforced-concrete unit weight (kN/m3)


# Lmax/Lmin screening equation (paper Section 5.3), fitted to all 675 cases
# (R^2 = 0.968). Structurally distinct from the load-balancing proxy (though fitted
# to the same grid) — a polynomial trend in
# the longer/shorter span rather than a moment-balance argument — so the two
# disagree in different ways outside the grid. Their spread is used as an
# out-of-grid uncertainty signal, NOT to shift the central estimate (the proxy
# stays continuous with the interpolated interior at the grid boundary).
_EQ = {
    "const": -6.7534, "Lmax": 0.5376, "Lmax2": 0.0882, "Lmin": 1.0564,
    "Lmin2": 0.1677, "LmaxLmin": -0.3028, "w": 0.4959, "wLmax": 0.0195,
    "fcu": -0.0387,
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
    thickness (and hence self-weight and drape) continued from the grid's
    span-to-depth trend (t ~ Lmax/43). Only *ratios* of this proxy are used,
    to scale a grid boundary value outward — never absolute values.

    Dead and live load enter with equal weight — an empirical choice: in the
    675-case grid, interchanging dead and live leaves the rate unchanged in
    196 of the 225 swapped-load comparisons (paper Section 5.2; the residual
    is at most 3.2%, mechanism unconfirmed), so equal weighting reproduces the
    observed near-symmetry and the residual is immaterial for a rough
    extrapolation proxy.
    """
    span_max = max(x, y)
    t = max(_T_MIN_MM, span_max / _SPAN_DEPTH * 1000.0)   # slab thickness, mm
    sw = _CONC_UNIT_WT * t / 1000.0                       # self-weight, kN/m2
    w_total = sw + dead + live                            # total service load, kN/m2
    a = max(_COVER_MM, t - _COVER_MM) / 1000.0            # tendon drape, m
    return w_total * (x * x + y * y) / (8.0 * a)


def estimate_extended(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Like estimate(), but extrapolates beyond the studied grid.

    RESEARCH USE ONLY — the extrapolation is UNVALIDATED: no finite-element
    runs anchor it outside the 6-10 m / 2-4 kN/m2 / 30-40 MPa domain, and the
    paper's applicability box (Table 3) requires project-specific analysis
    there. This mode exists as an explicitly opted-into screening indication,
    never a design value.

    Inside the grid: identical to estimate() (exact interpolation).
    Outside (within hard bounds): the nearest grid value is scaled by the
    ratio of a load-balancing physics proxy at the requested point vs. at the
    grid boundary. Results are flagged mode='extrapolated' with an expected
    uncertainty reported as the proxy-vs-equation model-disagreement band
    (typically 12-35%, not a flat figure). The proxy grows sub-quadratically with span
    (the thicker slab's larger drape partly offsets the L^2 moment growth, so a
    10->13 m square bay rises ~1.4x, not the 1.7x of pure L^2), and the direction
    of the bias is not validated outside the grid — beyond the studied 10 m span
    range, deflection and punching shear (not assessed here) may govern and the
    load-balancing estimate may then understate the steel (see warnings). Far outside the hard bounds a
    ValueError is raised.
    """
    for name, v, (lo, hi) in [("x", x, _EXT_SPAN), ("y", y, _EXT_SPAN),
                              ("dead", dead, _EXT_LOAD), ("live", live, _EXT_LOAD),
                              ("fcu", fcu, _EXT_FCU)]:
        if not (lo <= v <= hi):
            raise ValueError(
                f"{name}={v} is beyond the extrapolation limit [{lo}, {hi}] — "
                "the design regime changes (punching shear, deflection, tendon "
                "congestion); a project-specific analysis is required")

    base = _estimate_clamped(x, y, dead, live, fcu)
    if base["inside_grid"]:
        return {**base, "mode": "interpolated", "uncertainty": "grid-exact"}

    # anchor: the same query clamped onto the grid
    x_clamp = min(max(x, _X_GRID[0]), _X_GRID[-1])
    y_clamp = min(max(y, _Y_GRID[0]), _Y_GRID[-1])
    dead_clamp = min(max(dead, _L_GRID[0]), _L_GRID[-1])
    live_clamp = min(max(live, _L_GRID[0]), _L_GRID[-1])

    scale = _mech_proxy(x, y, dead, live) / _mech_proxy(x_clamp, y_clamp, dead_clamp, live_clamp)
    rate = base["rate_kg_m2"] * scale

    # thickness continued from the span-to-depth trend where spans extrapolate
    span_max = max(x, y)
    thick = max(base["thickness_mm"], round(span_max / _SPAN_DEPTH * 1000.0, 0))

    # The base (clamped) warnings describe clamping, which does NOT happen in
    # extended mode — here the out-of-grid axes are physics-scaled, not clamped.
    # Rewrite each such warning so an extrapolated result never says "clamped".
    warnings = []
    for w in base["warnings"]:
        if "clamped" in w and "outside studied range" in w:
            name = w.split("=", 1)[0]
            warnings.append(f"{name} is outside the studied grid — physics-scaled "
                            "extrapolation applied (unvalidated, research use only)")
        else:
            warnings.append(w)
    if fcu > _F_GRID[-1] or fcu < _F_GRID[0]:
        warnings.append("fcu sensitivity is negligible in the studied grid; the "
                        "fcu effect is held at the nearest grid value")
    if span_max > _DEFLECTION_SPAN_M:
        warnings.append(
            f"span {span_max:g} m is beyond the studied {_DEFLECTION_SPAN_M:g} m range: deflection and "
            "punching shear are not assessed and may govern at this scale, "
            "so this load-balancing estimate may understate the required steel — "
            "treat as strongly indicative and confirm by detailed analysis")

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

    # Ensemble check: a second, structurally distinct estimate from the Lmax/Lmin
    # screening equation. When the two methods agree the reported model-disagreement band
    # is smaller; when they diverge, the spread itself becomes the band (12-35%).
    eq = _screening_eq(x, y, dead, live, fcu)
    spread = abs(rate - eq)
    rel = spread / rate if rate else 0.0
    unc_pct = min(0.35, max(0.12, rel))
    if rel > 0.15:
        warnings.append(
            f"the two estimators (structurally distinct, both grid-derived) disagree by about {rel * 100:.0f}% "
            f"(load-balancing proxy {rate:.2f} vs Lmax/Lmin screening equation {eq:.2f} kg/m²); "
            "the spread is reported as the uncertainty — confirm by project-specific analysis")
    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": thick,
        "total_kg": round(rate * x * y, 1),
        "inside_grid": False,
        "mode": "extrapolated",
        "research_use_only": True,
        "equation_kg_m2": round(eq, 3),
        "uncertainty_kg_m2": round(unc_pct * rate, 3),
        "uncertainty_pct": round(unc_pct * 100.0, 1),
        "uncertainty": (f"UNVALIDATED screening extrapolation (research use only) — "
                        f"expect roughly ±{unc_pct * 100:.0f}% (from agreement of the "
                        "load-balancing proxy and the Lmax/Lmin screening equation); bias "
                        "direction unvalidated outside the grid, and beyond the studied 10 m span range "
                        "deflection/punching may govern and this may understate"),
        "warnings": warnings,
        "modelling_note": _MODELLING_NOTE,
    }

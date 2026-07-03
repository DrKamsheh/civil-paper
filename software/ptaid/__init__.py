"""ptaid — Post-Tensioned slab design AID estimator.

Estimates the prestressing steel rate (kg/m²) and a preliminary slab thickness
for two-way post-tensioned flat slabs designed to the Egyptian Code of Practice
(ECP 203-2020), by multilinear interpolation over the 675-case parametric grid
of Kotb (2025), M.Sc. thesis, Cairo University.

Scope (do not extrapolate): gravity loads only; uniform tendons in X, banded in
Y; spans 6.0–10.0 m in both directions; superimposed dead and live loads
2.0–4.0 kN/m² each; concrete cube strength fcu 30–40 MPa; regular column grids.
Feasibility-stage estimates only — not a substitute for project-specific design.
"""
import json
import os
from bisect import bisect_right
from typing import Callable

__version__ = "0.1.0"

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


def estimate(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Estimate the prestressing steel rate for a two-way PT flat slab.

    Parameters
    ----------
    x, y : float — span in metres in the X (uniform tendons) and Y (banded
        tendons) directions. The parametric study places banded tendons along Y;
        for lowest steel rates the longer span should be Y.
    dead, live : float — superimposed dead and live load in kN/m²
        (slab self-weight is accounted for separately in the source models).
    fcu : float — concrete cube compressive strength in MPa.

    Returns
    -------
    dict with keys:
        rate_kg_m2       — estimated prestressing steel rate (kg/m²)
        thickness_mm     — interpolated preliminary slab thickness (mm)
        total_kg         — rate × panel area x·y (kg per interior panel)
        inside_grid      — True if every input lies within the studied ranges
        warnings         — list of range warnings (inputs are clamped to the grid)
    """
    warnings: list[str] = []
    for name, v, grid in [("x", x, _X_GRID), ("y", y, _Y_GRID),
                          ("dead", dead, _L_GRID), ("live", live, _L_GRID),
                          ("fcu", fcu, _F_GRID)]:
        if not (grid[0] <= v <= grid[-1]):
            warnings.append(
                f"{name}={v} outside studied range [{grid[0]}, {grid[-1]}] — clamped; "
                "estimate is unreliable outside the parametric grid")

    rate = _interp([_X_GRID, _Y_GRID, _L_GRID, _L_GRID, _F_GRID],
                   _grid_rate, (x, y, dead, live, fcu))
    thick = _interp([_X_GRID, _Y_GRID, _L_GRID, _L_GRID],
                    _grid_thickness, (x, y, dead, live))
    x_clamp = min(max(x, _X_GRID[0]), _X_GRID[-1])
    y_clamp = min(max(y, _Y_GRID[0]), _Y_GRID[-1])
    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": round(thick, 0),
        "total_kg": round(rate * x_clamp * y_clamp, 1),
        "inside_grid": not warnings,
        "warnings": warnings,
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

# Beyond this span the governing limit state typically shifts from service
# tensile stress (which the proxy models) to deflection and punching shear, so
# the load-balancing estimate can understate the true demand. Flagged, not barred.
_DEFLECTION_SPAN_M = 11.0

# Engineering constants used to continue the grid's trends when extrapolating.
# Mirrored in docs/index.template.html (T_MIN_MM, SPAN_DEPTH, COVER_MM, CONC_UNIT_WT).
_T_MIN_MM = 140.0        # minimum practical slab thickness (mm)
_SPAN_DEPTH = 43.0       # span-to-depth ratio for thickness continuation
_COVER_MM = 60.0         # tendon cover / drape offset from the soffit (mm)
_CONC_UNIT_WT = 25.0     # reinforced-concrete unit weight (kN/m3)


def _mech_proxy(x: float, y: float, dead: float, live: float) -> float:
    """Load-balancing physics proxy for the total prestress demand.

    P ~ w_total * L^2 / (8 * drape), summed over both directions, with slab
    thickness (and hence self-weight and drape) continued from the grid's
    span-to-depth trend (t ~ Lmax/43). Only *ratios* of this proxy are used,
    to scale a grid boundary value outward — never absolute values.

    Dead and live load enter with equal weight: the governing service-level
    tensile-stress check responds to the total unfactored load (self-weight +
    superimposed dead + live), which is why interchanging dead and live in the
    675-case grid leaves the steel rate essentially unchanged (Section 5.2 of
    the paper). Weighting them differently here would contradict that finding.
    """
    span_max = max(x, y)
    t = max(_T_MIN_MM, span_max / _SPAN_DEPTH * 1000.0)   # slab thickness, mm
    sw = _CONC_UNIT_WT * t / 1000.0                       # self-weight, kN/m2
    w_total = sw + dead + live                            # total service load, kN/m2
    a = max(_COVER_MM, t - _COVER_MM) / 1000.0            # tendon drape, m
    return w_total * (x * x + y * y) / (8.0 * a)


def estimate_extended(x: float, y: float, dead: float, live: float, fcu: float) -> dict:
    """Like estimate(), but extrapolates beyond the studied grid.

    Inside the grid: identical to estimate() (exact interpolation).
    Outside (within hard bounds): the nearest grid value is scaled by the
    ratio of a load-balancing physics proxy at the requested point vs. at the
    grid boundary. Results are flagged mode='extrapolated' with an expected
    uncertainty of roughly +/-20%. The proxy grows sub-quadratically with span
    (the thicker slab's larger drape partly offsets the L^2 moment growth, so a
    10->13 m square bay rises ~1.4x, not the 1.7x of pure L^2), and the direction
    of the bias is not validated outside the grid — beyond ~11 m span, deflection
    and punching shear typically govern and the load-balancing estimate may in
    fact understate the steel (see warnings). Far outside the hard bounds a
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

    base = estimate(x, y, dead, live, fcu)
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

    warnings = [w.replace("value clamped — estimate unreliable",
                          "physics-scaled extrapolation applied")
                for w in base["warnings"]]
    if fcu > _F_GRID[-1] or fcu < _F_GRID[0]:
        warnings.append("fcu sensitivity is negligible in the studied grid; the "
                        "fcu effect is held at the nearest grid value")
    if span_max > _DEFLECTION_SPAN_M:
        warnings.append(
            f"span {span_max:g} m exceeds ~{_DEFLECTION_SPAN_M:g} m: deflection and "
            "punching shear typically govern before service stresses at this scale, "
            "so this load-balancing estimate may understate the required steel — "
            "treat as strongly indicative and confirm by detailed analysis")
    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": thick,
        "total_kg": round(rate * x * y, 1),
        "inside_grid": False,
        "mode": "extrapolated",
        "uncertainty": "expect roughly +/-20%; bias direction unvalidated outside the grid "
                       "(beyond ~11 m span, deflection/punching may govern and this may understate)",
        "warnings": warnings,
    }

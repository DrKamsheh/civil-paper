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

__version__ = "0.1.0"

_DATA = None
_X_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_Y_GRID = [6.0, 7.0, 8.0, 9.0, 10.0]
_L_GRID = [2.0, 3.0, 4.0]
_F_GRID = [30.0, 35.0, 40.0]


def _data():
    global _DATA
    if _DATA is None:
        with open(os.path.join(os.path.dirname(__file__), "data.json")) as f:
            _DATA = json.load(f)
    return _DATA


def _grid_rate(x, y, dl, ll, fcu):
    """Steel rate at an exact grid point (all args grid values)."""
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))][str(int(fcu))]


def _grid_thickness(x, y, dl, ll):
    return _data()[str(int(x))][f"D{int(dl)}L{int(ll)}"][str(int(y))]["t_mm"]


def _bracket(grid, v):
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


def _interp(axes, values_fn, point):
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


def estimate(x, y, dead, live, fcu):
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
    warnings = []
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
    xc = min(max(x, _X_GRID[0]), _X_GRID[-1])
    yc = min(max(y, _Y_GRID[0]), _Y_GRID[-1])
    return {
        "rate_kg_m2": round(rate, 3),
        "thickness_mm": round(thick, 0),
        "total_kg": round(rate * xc * yc, 1),
        "inside_grid": not warnings,
        "warnings": warnings,
    }

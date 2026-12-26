"""CLI:  python -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40 [--extended] [--json]

Exit codes
  0  estimate returned
  2  outside the applicability domain (default mode; nothing returned — re-run
     with --extended to opt into the unvalidated research mode). argparse also
     exits 2 on a usage error.
  3  research mode refused (--extended): beyond the hard extrapolation limits,
     or no defensible indication (the two estimators disagree by more than 35%,
     or the screening equation is non-positive)

Refusal text goes to stderr. With --json, stdout carries one strict (RFC 8259)
JSON object: {inputs, result, design_basis, provenance} on success, or
{refused: true, reason, exit_code, inputs, provenance} on refusal. A non-finite
input (nan, inf, 1e400) is refused like any out-of-domain value and echoed in
`inputs` as a string ("nan", "inf", "-inf"), never as a bare NaN/Infinity token.
"""
import argparse
import json
import math
import sys

from . import (DESIGN_BASIS, OutOfDomainError, __version__, _within_hard_limits,
               estimate, estimate_extended, provenance)

EXIT_OK = 0
EXIT_OUT_OF_DOMAIN = 2
EXIT_RESEARCH_REFUSED = 3


def _dumps(obj) -> str:
    # allow_nan=False: any non-finite float that slips into the output fails loudly
    # here instead of emitting NaN/Infinity tokens that strict parsers reject
    return json.dumps(obj, indent=2, allow_nan=False)


def _json_safe(v):
    """A finite float as-is; a non-finite one as its string ("nan", "inf", "-inf")."""
    return v if isinstance(v, bool) or not isinstance(v, float) or math.isfinite(v) else str(v)


def _refuse(args, inputs, reason, code, headline, hint):
    print(f"{headline}: {reason}", file=sys.stderr)
    print(hint, file=sys.stderr)
    if args.json:
        print(_dumps({"refused": True, "reason": reason, "exit_code": code,
                      "inputs": inputs, "provenance": provenance()}))
    sys.exit(code)


def main():
    ap = argparse.ArgumentParser(
        prog="ptaid",
        description="Prestressing steel rate estimator for two-way PT flat slabs with "
                    "drop panels (ECP 203-2020 parametric design aids; cite Kotb, "
                    "Kamsheh & Abdallah, IOCCI 2026).",
        epilog="Exit codes: 0 estimate returned; 2 outside the applicability domain "
               "(default mode); 3 research mode refused (--extended).")
    ap.add_argument("--x", type=float, required=True, help="span in X direction, m (uniform tendons)")
    ap.add_argument("--y", type=float, required=True, help="span in Y direction, m (banded tendons)")
    ap.add_argument("--dead", type=float, required=True, help="superimposed dead load, kN/m2")
    ap.add_argument("--live", type=float, required=True, help="live load, kN/m2")
    ap.add_argument("--fcu", type=float, required=True, help="concrete cube strength, MPa")
    ap.add_argument("--extended", action="store_true",
                    help="UNVALIDATED, research use only: opt into a physics-scaled screening "
                         "extrapolation beyond the studied grid (the paper's Table 3 requires "
                         "project-specific analysis there)")
    ap.add_argument("--json", action="store_true",
                    help="print one JSON object (inputs, result, design_basis, provenance) "
                         "to stdout instead of the text report")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()
    inputs = {k: _json_safe(v) for k, v in
              (("x", args.x), ("y", args.y), ("dead", args.dead), ("live", args.live),
               ("fcu", args.fcu), ("extended", args.extended))}

    if args.extended:
        try:
            r = estimate_extended(args.x, args.y, args.dead, args.live, args.fcu)
        except ValueError as e:     # hard limits or ExtrapolationDisagreementError
            _refuse(args, inputs, str(e), EXIT_RESEARCH_REFUSED, "RESEARCH MODE REFUSED",
                    "No estimate returned; a project-specific analysis is required.")
    else:
        try:
            r = estimate(args.x, args.y, args.dead, args.live, args.fcu)
        except OutOfDomainError as e:
            # point to --extended only where research mode could answer: beyond the
            # hard extrapolation limits it refuses too (the web checks these first)
            if _within_hard_limits(args.x, args.y, args.dead, args.live, args.fcu):
                hint = ("No estimate returned. Re-run with --extended to opt into the "
                        "unvalidated, research-use-only screening extrapolation.")
            else:
                hint = ("No estimate returned, and --extended would refuse too: the input "
                        "is beyond the hard extrapolation limits (spans 4-13 m, loads "
                        "0-7 kN/m2, fcu 20-60 MPa). A project-specific analysis is required.")
            _refuse(args, inputs, str(e), EXIT_OUT_OF_DOMAIN,
                    "OUTSIDE THE APPLICABILITY DOMAIN", hint)

    if args.json:
        print(_dumps({"inputs": inputs, "result": r, "design_basis": dict(DESIGN_BASIS),
                      "provenance": provenance()}))
        return

    band = r.get("uncertainty_kg_m2")
    band_txt = f"  (+/- {band:.2f}, ~{r['uncertainty_pct']:.0f}%)" if band else ""
    print(f"Prestressing steel rate : {r['rate_kg_m2']:.2f} kg/m2{band_txt}")
    print(f"Preliminary thickness   : {r['thickness_mm']} mm  (Lmax/45, rounded up to 10 mm)")
    print(f"Steel per bay (model average): {r['total_kg']:.0f} kg  ({args.x:g} m x {args.y:g} m "
          "at the 3 x 3-model-average rate; not an interior-panel take-off)")
    if r.get("orientation"):
        o = r["orientation"]
        print(f"Orientation             : {o['transpose_kg_m2']:.2f} kg/m2 transposed "
              f"({o['diff_pct']:+.1f}%, aspect {o['aspect_ratio']}); {o['recommendation']}")
    if r.get("sensitivity"):
        s = r["sensitivity"]
        print(f"Local sensitivity       : {s['span_x_per_m']:+.2f}/m X-span, "
              f"{s['span_y_per_m']:+.2f}/m Y-span, {s['load_per_kn']:+.2f} per kN/m2 load, "
              f"{s['fcu_per_5mpa']:+.2f} per 5 MPa fcu")
    if r.get("mode") == "extrapolated":
        print(f"Mode                    : EXTRAPOLATED, RESEARCH USE ONLY — {r['uncertainty']}")
        print(f"Second estimate (eqn)   : {r['equation_kg_m2']:.2f} kg/m2 "
              "(Lmax/Lmin screening equation)")
    for w in r["warnings"]:
        print(f"WARNING: {w}")
    b = r.get("design_basis", DESIGN_BASIS)
    print("Basis:")
    print(f"  system    : {b['system']}")
    print(f"  thickness : {b['thickness_rule']}")
    print(f"  concrete  : {b['concrete']}")
    print(f"  tendons   : {b['tendons']}")
    print(f"  rate      : {b['rate_definition']}")
    print(f"  code      : {b['code_basis']}")
    print(f"  source    : {b['source']}")
    print("Note: feasibility estimate from the ECP 203-2020 parametric grid (gravity "
          "only). No punching or one-way-shear checks are documented in the source data, "
          "and neither is checked here. Verify by detailed design.")
    if r.get("modelling_note"):
        print(f"Note: {r['modelling_note']}.")


if __name__ == "__main__":
    main()

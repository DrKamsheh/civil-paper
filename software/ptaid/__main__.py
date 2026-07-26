"""CLI:  python -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40"""
import argparse
import sys
from . import estimate, estimate_extended, OutOfDomainError, __version__


def main():
    ap = argparse.ArgumentParser(
        prog="ptaid",
        description="Prestressing steel rate estimator for two-way PT flat slabs "
                    "(ECP 203-2020 parametric design aids; cite Kotb, Kamsheh & "
                    "Abdallah, IOCCI 2026).")
    ap.add_argument("--x", type=float, required=True, help="span in X direction, m (uniform tendons)")
    ap.add_argument("--y", type=float, required=True, help="span in Y direction, m (banded tendons)")
    ap.add_argument("--dead", type=float, required=True, help="superimposed dead load, kN/m2")
    ap.add_argument("--live", type=float, required=True, help="live load, kN/m2")
    ap.add_argument("--fcu", type=float, required=True, help="concrete cube strength, MPa")
    ap.add_argument("--extended", action="store_true",
                    help="UNVALIDATED, research use only: allow physics-scaled screening "
                         "extrapolation beyond the studied grid (the paper's Table 3 requires "
                         "project-specific analysis there)")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    if args.extended:
        r = estimate_extended(args.x, args.y, args.dead, args.live, args.fcu)
    else:
        try:
            r = estimate(args.x, args.y, args.dead, args.live, args.fcu)
        except OutOfDomainError as e:
            print(f"OUTSIDE THE APPLICABILITY DOMAIN: {e}")
            print("No estimate returned. Re-run with --extended to opt into the "
                  "unvalidated research-grade screening extrapolation.")
            sys.exit(2)
    band = r.get("uncertainty_kg_m2")
    band_txt = f"  (+/- {band:.2f}, ~{r['uncertainty_pct']:.0f}%)" if band else ""
    print(f"Prestressing steel rate : {r['rate_kg_m2']:.2f} kg/m2{band_txt}")
    print(f"Preliminary thickness   : {r['thickness_mm']:.0f} mm")
    print(f"Steel per interior panel: {r['total_kg']:.0f} kg  ({args.x:g} m x {args.y:g} m)")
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
              "(Lmax/Lmin screening regression)")
    for w in r["warnings"]:
        print(f"WARNING: {w}")
    print("Note: feasibility estimate per ECP 203-2020 parametric grid "
          "(gravity only, uniform-X/banded-Y tendons). Rates are those of the source study's "
          "service-check-sized models; ultimate strength/punching are not checked here. "
          "Verify by detailed design.")
    if r.get("modelling_note"):
        print(f"Note: {r['modelling_note']}.")


if __name__ == "__main__":
    main()

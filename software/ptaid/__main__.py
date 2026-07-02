"""CLI:  python -m ptaid --x 9 --y 7 --dead 4 --live 4 --fcu 40"""
import argparse
from . import estimate, estimate_extended, __version__


def main():
    ap = argparse.ArgumentParser(
        prog="ptaid",
        description="Prestressing steel rate estimator for two-way PT flat slabs "
                    "(ECP 203-2020 parametric design aids, Kotb 2025).")
    ap.add_argument("--x", type=float, required=True, help="span in X direction, m (uniform tendons)")
    ap.add_argument("--y", type=float, required=True, help="span in Y direction, m (banded tendons)")
    ap.add_argument("--dead", type=float, required=True, help="superimposed dead load, kN/m2")
    ap.add_argument("--live", type=float, required=True, help="live load, kN/m2")
    ap.add_argument("--fcu", type=float, required=True, help="concrete cube strength, MPa")
    ap.add_argument("--extended", action="store_true",
                    help="allow physics-scaled extrapolation moderately beyond the studied grid")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    if args.extended:
        r = estimate_extended(args.x, args.y, args.dead, args.live, args.fcu)
    else:
        r = estimate(args.x, args.y, args.dead, args.live, args.fcu)
    print(f"Prestressing steel rate : {r['rate_kg_m2']:.2f} kg/m2")
    print(f"Preliminary thickness   : {r['thickness_mm']:.0f} mm")
    print(f"Steel per interior panel: {r['total_kg']:.0f} kg  ({args.x:g} m x {args.y:g} m)")
    if r.get("mode") == "extrapolated":
        print(f"Mode                    : EXTRAPOLATED — {r['uncertainty']}")
    for w in r["warnings"]:
        print(f"WARNING: {w}")
    print("Note: feasibility estimate per ECP 203-2020 parametric grid "
          "(gravity only, uniform-X/banded-Y tendons). Verify by detailed design.")


if __name__ == "__main__":
    main()

"""Resize the armor for one person.

Usage:
    python tools/resize.py profiles/example.json [--out output] [--keep-cylinder]

Writes the resized STLs, with pin holes and a pins STL, to output/<profile name>/.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from armorfit import Profile, load_original, resize  # noqa: E402
from armorfit.pins import PIN_FITS, PinOptions, export_for_print, fits_bed  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("profile", help="measurement profile (.json)")
    ap.add_argument("--out", default=os.path.join(ROOT, "output"))
    ap.add_argument("--originals", default=os.path.join(ROOT, "models", "original"))
    ap.add_argument("--no-pins", action="store_true",
                    help="skip pin holes, pins and splitting for the P1P bed")
    ap.add_argument("--pin-size", type=float, default=5.0, choices=[4.0, 5.0, 6.0],
                    help="pin diameter in mm (default 5)")
    ap.add_argument("--pin-fit", default="glue", choices=sorted(PIN_FITS),
                    help="snug, standard, or glue (room for glue all round; default)")
    ap.add_argument("--no-glue-grooves", action="store_true",
                    help="plain pins without the glue vent groove and bevelled ends")
    ap.add_argument("--keep-cylinder", action="store_true",
                    help="keep the original round curve instead of a body-shaped one")
    args = ap.parse_args()

    profile = Profile.load(args.profile)
    parts = load_original(args.originals)
    out = resize(parts, profile, keep_cylinder=args.keep_cylinder)

    folder = os.path.join(args.out, profile.name)
    opts = PinOptions(args.pin_size, args.pin_fit, not args.no_glue_grooves)
    written = export_for_print(out, folder, pins=not args.no_pins, opts=opts)
    for name, mesh in written.items():
        w, h, d = mesh.extents
        warn = "" if fits_bed(mesh) else "  (too big for the P1P)"
        print(f"{name:28s} {w:6.1f} x {h:6.1f} x {d:6.1f} mm{warn}")
    print(f"Saved to {os.path.abspath(folder)}")


if __name__ == "__main__":
    main()

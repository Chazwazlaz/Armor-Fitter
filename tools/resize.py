"""Resize the armor for one person.

Usage:
    python tools/resize.py profiles/example.json [--out output] [--keep-cylinder]

Writes the four resized STLs to output/<profile name>/.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from armorfit import Profile, load_original, resize  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("profile", help="measurement profile (.json)")
    ap.add_argument("--out", default=os.path.join(ROOT, "output"))
    ap.add_argument("--originals", default=os.path.join(ROOT, "models", "original"))
    ap.add_argument("--keep-cylinder", action="store_true",
                    help="keep the original round curve instead of a body-shaped one")
    args = ap.parse_args()

    profile = Profile.load(args.profile)
    parts = load_original(args.originals)
    out = resize(parts, profile, keep_cylinder=args.keep_cylinder)

    folder = os.path.join(args.out, profile.name)
    os.makedirs(folder, exist_ok=True)
    for name, mesh in out.items():
        path = os.path.join(folder, name)
        mesh.export(path)
        w, h, d = mesh.extents
        print(f"{name:26s} {w:6.1f} x {h:6.1f} x {d:6.1f} mm  -> {path}")


if __name__ == "__main__":
    main()

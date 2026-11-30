"""Analyze the original armor STLs and print the numbers the resizer is built on.

Usage:
    python tools/analyze_stl.py [models/original]

Coordinate frame of the original files (they were exported in place on a
figure, in millimetres):
    X  left/right (the two halves meet at the seam plane X = 10)
    Y  height above the floor
    Z  front/back; the front of the armor is the smallest Z, the body is
       behind it (larger Z)
"""

import glob
import os
import sys

import numpy as np
import trimesh

SEAM_X = 10.0


def load_parts(folder):
    parts = {}
    for path in sorted(glob.glob(os.path.join(folder, "*.stl"))):
        parts[os.path.basename(path)] = trimesh.load(path)
    return parts


def fit_circle(points_2d):
    """Least-squares circle through 2D points. Returns (center, radius)."""
    a = np.c_[2 * points_2d, np.ones(len(points_2d))]
    b = (points_2d ** 2).sum(axis=1)
    cx, cz, k = np.linalg.lstsq(a, b, rcond=None)[0]
    return np.array([cx, cz]), float(np.sqrt(k + cx ** 2 + cz ** 2))


def shell_thickness(mesh, x, y):
    """Thickness along Z at (x, y), from the first front and back hits."""
    loc, _, _ = mesh.ray.intersects_location([[x, y, -1000.0]], [[0, 0, 1.0]])
    if len(loc) < 2:
        return None
    z = np.sort(loc[:, 2])
    return float(z[1] - z[0])


def inner_profile(mesh, y, center):
    """Body-side surface of a horizontal slice, as (chord width, radius, arc)."""
    section = mesh.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
    if section is None:
        return None
    pts = np.vstack(section.discrete)[:, [0, 2]]
    d = pts - center
    ang = np.arctan2(d[:, 0], -d[:, 1])
    r = np.linalg.norm(d, axis=1)
    radius = float(np.median(r[r < np.percentile(r, 30)]))
    half_left, half_right = ang.min(), ang.max()
    arc = radius * (half_right - half_left)
    chord = radius * (np.sin(half_right) - np.sin(half_left))
    return chord, radius, arc


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "models/original"
    parts = load_parts(folder)
    whole = trimesh.util.concatenate(list(parts.values()))

    print("== Parts ==")
    for name, m in parts.items():
        size = m.bounds[1] - m.bounds[0]
        genus = (2 - m.euler_number) // 2
        print(f"{name:28s} size {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:6.1f} mm"
              f"  watertight={m.is_watertight}  through-holes={genus}"
              f"  triangles={len(m.faces)}")

    lo, hi = whole.bounds
    print(f"\nWhole set spans X {lo[0]:.0f}..{hi[0]:.0f}, "
          f"height {lo[1]:.0f}..{hi[1]:.0f} mm above floor, Z {lo[2]:.0f}..{hi[2]:.0f}")

    pts = np.vstack([s.discrete[0][:, [0, 2]] for y in range(1150, 1480, 30)
                     if (s := whole.section(plane_origin=[0, y, 0],
                                            plane_normal=[0, 1, 0])) is not None])
    center, _ = fit_circle(pts)
    print(f"Shell is a cylinder section; axis at X={center[0]:.0f}, Z={center[1]:.0f}")

    print("\n== Horizontal profile (body side) ==")
    print(" height  chord  radius  arc   thickness@center")
    for y in range(1140, 1490, 20):
        prof = inner_profile(whole, y, center)
        t = shell_thickness(whole, center[0], y)
        if prof:
            c, r, a = prof
            ts = f"{t:5.1f}" if t else "  -  "
            print(f" {y:5d}  {c:5.0f}  {r:6.0f}  {a:4.0f}   {ts}")


if __name__ == "__main__":
    main()

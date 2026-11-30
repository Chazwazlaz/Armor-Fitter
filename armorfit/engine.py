"""Feature-preserving resize of the chest armor.

How it works
------------
The original plates are slices of a cylinder (see docs/original-analysis.md).
Every point of a plate is described by three numbers:

    s  distance around the curve, measured on the body-side surface
    y  height
    d  depth through the shell (0 on the body side, about 15 mm at the front)

Resizing happens in two stages.

1. Content-aware warp of (s, y). The plate is laid out flat on a grid. Cells
   that hold a detail (rivet, emblem, slot, hole, panel line, edge bevel) are
   marked rigid, and a sparse least-squares solve finds a smooth new layout in
   which the plate reaches its target width and height while the rigid cells
   keep their original size. The plain areas between details take up the
   stretch. Panel lines that run all the way across are only rigid in height,
   so they still get longer with the plate.

2. Wrap onto the new body. Each point's new (s, y) is placed on an elliptical
   body-side curve sized from the person's chest or belly circumference, then
   pushed out along the surface normal by its original depth d. The shell
   therefore keeps its thickness and every raised or recessed detail keeps its
   height.

The same warp is applied to both halves of a plate, and the seam is held in
place, so the halves still meet face to face.
"""

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
import trimesh
from scipy import ndimage
from scipy.sparse.linalg import spsolve

from .profile import ORIGINAL, Profile

# Geometry of the original files, from tools/analyze_stl.py.
AXIS_X = 13.0          # cylinder axis position
AXIS_Z = 466.0
R_INNER = 205.0        # body-side radius at the center line
SEAM_X = 10.0          # the halves are cut on this plane
GRID_MM = 2.0          # warp grid spacing
RIGID_WEIGHT = 60.0    # how hard details resist stretching vs plain areas
SHEAR_WEIGHT = 0.3

PLATES = {
    # name: (file names, original bottom, original top) heights in mm
    "upper": (("Upper Armor, Part 1.stl", "Upper Armor, Part 2.stl"), 1329.7, 1489.9),
    "lower": (("Lower Armor, Part 1.stl", "Lower Armor, Part 2.stl"), 1125.5, 1325.4),
}

# The cut between the halves of each plate: (part on the -X side, part on the
# +X side, a point on the cut plane, the plane normal pointing from first to second).
SEAMS = [
    ("Upper Armor, Part 2.stl", "Upper Armor, Part 1.stl", (SEAM_X, 0.0, 0.0), (1.0, 0.0, 0.0)),
    ("Lower Armor, Part 1.stl", "Lower Armor, Part 2.stl", (SEAM_X, 0.0, 0.0), (1.0, 0.0, 0.0)),
]

# Typical depth / width ratio of a torso cross-section.
CHEST_DEPTH_RATIO = 0.72
BELLY_DEPTH_RATIO = 0.80


# --------------------------------------------------------------------------
# Coordinates


def to_shell(points):
    """xyz -> (s, y, d) in the original cylinder frame."""
    dx = points[:, 0] - AXIS_X
    dz = AXIS_Z - points[:, 2]          # positive toward the front
    theta = np.arctan2(dx, dz)
    r = np.hypot(dx, dz)
    return np.c_[R_INNER * theta, points[:, 1], r - R_INNER]


def from_shell_cylinder(sdy, radius=R_INNER):
    """Inverse of to_shell for a cylinder of the given body-side radius."""
    theta = sdy[:, 0] / radius
    r = radius + sdy[:, 2]
    front_z = AXIS_Z - R_INNER          # keep the front center where it was
    z = front_z + radius - r * np.cos(theta)
    x = AXIS_X + r * np.sin(theta)
    return np.c_[x, sdy[:, 1], z]


@dataclass
class BodyCurve:
    """Body-side horizontal curve: half of an ellipse, front at the center."""

    a: float                     # half width
    b: float                     # half depth
    _t: np.ndarray = field(init=False, repr=False)
    _arc: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        self._t = np.linspace(-np.pi, np.pi, 4001)
        dx = self.a * np.cos(self._t)
        dz = self.b * np.sin(self._t)
        speed = np.hypot(dx, dz)
        arc = np.concatenate([[0], np.cumsum(0.5 * (speed[1:] + speed[:-1]) * np.diff(self._t))])
        self._arc = arc - np.interp(0.0, self._t, arc)

    @classmethod
    def from_circumference(cls, circumference, depth_ratio):
        # Ramanujan's ellipse perimeter, solved for a at a fixed b/a.
        q = depth_ratio
        h = ((1 - q) / (1 + q)) ** 2
        per_a = np.pi * (1 + q) * (1 + 3 * h / (10 + np.sqrt(4 - 3 * h)))
        a = circumference / per_a
        return cls(a=a, b=q * a)

    def place(self, s, d):
        """Point at arc length s from the front center, pushed out by d."""
        t = np.interp(s, self._arc, self._t)
        x = self.a * np.sin(t)
        z = -self.b * np.cos(t)         # front is -z, center of ellipse at 0
        nx, nz = np.sin(t) / self.a, -np.cos(t) / self.b
        n = np.hypot(nx, nz)
        x += d * nx / n
        z += d * nz / n
        front_z = AXIS_Z - R_INNER
        return AXIS_X + x, front_z + self.b + z


# --------------------------------------------------------------------------
# Detail detection


def _raster_triangles(tris2d, origin, shape):
    """Mark every grid cell touched by a set of 2D triangles."""
    mask = np.zeros(shape, bool)
    for tri in tris2d:
        g = (tri - origin) / GRID_MM
        lo = np.floor(g.min(0)).astype(int)
        hi = np.ceil(g.max(0)).astype(int)
        lo = np.clip(lo, 0, np.array(shape) - 1)
        hi = np.clip(hi, 0, np.array(shape) - 1)
        if (hi - lo).max() <= 1:
            mask[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1] = True
            continue
        ii, jj = np.mgrid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1]
        p = np.c_[ii.ravel() + 0.5, jj.ravel() + 0.5]
        a, b, c = g
        v0, v1 = b - a, c - a
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-9:
            # degenerate in the flat layout (a side wall): mark its edges
            for u, v in ((a, b), (b, c), (c, a)):
                n = int(np.ceil(np.abs(v - u).max())) + 1
                q = np.linspace(u, v, n + 1)
                q = np.clip(np.floor(q).astype(int), 0, np.array(shape) - 1)
                mask[q[:, 0], q[:, 1]] = True
            continue
        w = p - a
        l1 = (w[:, 0] * v1[1] - v1[0] * w[:, 1]) / den
        l2 = (v0[0] * w[:, 1] - w[:, 0] * v0[1]) / den
        inside = (l1 >= -0.7) & (l2 >= -0.7) & (l1 + l2 <= 1.7)
        mask[ii.ravel()[inside], jj.ravel()[inside]] = True
    return mask


@dataclass
class Layout:
    origin: np.ndarray           # (s, y) of grid cell [0, 0]
    shape: tuple
    coverage: np.ndarray         # cells the plate covers
    rigid_s: np.ndarray          # cells that must not stretch around the curve
    rigid_y: np.ndarray          # cells that must not stretch in height


def detect_details(meshes):
    """Find the cells of a plate's flat layout that hold details."""
    all_v = np.vstack([to_shell(m.vertices) for m in meshes])
    origin = all_v[:, :2].min(0) - GRID_MM
    shape = tuple((np.ceil((all_v[:, :2].max(0) - origin) / GRID_MM) + 2).astype(int))

    tris, normals = [], []
    for m in meshes:
        sdy = to_shell(m.vertices)
        tri = sdy[m.faces]
        theta = tri.mean(1)[:, 0] / R_INNER
        n = m.face_normals
        # face normal in the shell's own frame: around, up, out
        normals.append(np.c_[n[:, 0] * np.cos(theta) + n[:, 2] * np.sin(theta),
                             n[:, 1],
                             n[:, 0] * np.sin(theta) - n[:, 2] * np.cos(theta)])
        tris.append(tri[:, :, :2])
    tris = np.vstack(tris)
    n_around, n_up, n_out = np.vstack(normals).T

    coverage = _raster_triangles(tris, origin, shape)
    coverage = ndimage.binary_closing(coverage) | coverage
    holes = ndimage.binary_fill_holes(coverage) & ~coverage

    # The plain shell faces straight out (front) or straight in (body side).
    # Anything else is a wall, dome, bevel or groove side. A wall facing
    # sideways fixes the width of its detail; a wall facing up or down fixes
    # its height.
    sloped = np.abs(n_out) < 0.9
    faces_s = sloped & (np.abs(n_around) >= np.abs(n_up))
    faces_y = sloped & ~faces_s
    walls_s = _raster_triangles(tris[faces_s], origin, shape)
    walls_y = _raster_triangles(tris[faces_y], origin, shape)

    rigid_s = holes.copy()
    rigid_y = holes.copy()
    s_extent = coverage.any(1).sum()
    y_extent = coverage.any(0).sum()
    grown = ndimage.binary_dilation(walls_s | walls_y | holes, iterations=1)
    labels, count = ndimage.label(grown)
    for k in range(1, count + 1):
        comp = labels == k
        if comp.any(1).sum() < 0.25 * s_extent and comp.any(0).sum() < 0.6 * y_extent:
            # A compact detail (rivet, emblem, slot): keep all of it rigid.
            solid = ndimage.binary_fill_holes(comp)
            rigid_s |= solid
            rigid_y |= solid
        else:
            # A long line (panel line, raised frame, edge bevel): keep its
            # cross-section but let it get longer.
            rigid_s |= ndimage.binary_dilation(walls_s & comp, iterations=1)
            rigid_y |= ndimage.binary_dilation(walls_y & comp, iterations=1)
    rigid_s &= coverage | holes
    rigid_y &= coverage | holes
    return Layout(origin, shape, coverage, rigid_s, rigid_y)


# --------------------------------------------------------------------------
# Warp solve


def _solve_axis(rigid, target_scale, axis, fixed):
    """Solve for new coordinates u on the grid along one axis.

    rigid:        bool grid, cells that should keep scale 1
    target_scale: scale wanted for plain cells
    axis:         0 = around the curve (s), 1 = height (y)
    fixed:        dict {(i, j): value} of hard positions
    """
    ni, nj = rigid.shape
    idx = np.arange(ni * nj).reshape(ni, nj)
    blocks_a, blocks_b, targets, weights = [], [], [], []

    def pairs(along):
        if along == 0:
            return (idx[1:, :].ravel(), idx[:-1, :].ravel(),
                    (rigid[1:, :] | rigid[:-1, :]).ravel())
        return (idx[:, 1:].ravel(), idx[:, :-1].ravel(),
                (rigid[:, 1:] | rigid[:, :-1]).ravel())

    # Gradient along the axis: 1 in rigid cells, target_scale elsewhere.
    p, q, rg = pairs(axis)
    blocks_a.append(p); blocks_b.append(q)
    targets.append(np.where(rg, GRID_MM, GRID_MM * target_scale))
    weights.append(np.where(rg, RIGID_WEIGHT, 1.0))

    # Shear across the axis: neighbours stay level.
    p, q, rg = pairs(1 - axis)
    blocks_a.append(p); blocks_b.append(q)
    targets.append(np.zeros(len(p)))
    weights.append(np.where(rg, RIGID_WEIGHT, SHEAR_WEIGHT))

    pa, pb = np.concatenate(blocks_a), np.concatenate(blocks_b)
    w, tgt = np.concatenate(weights), np.concatenate(targets)
    r = len(pa)
    rows = np.r_[np.arange(r), np.arange(r)]
    cols = np.r_[pa, pb]
    vals = np.r_[w, -w]
    rhs = w * tgt

    A = sp.csr_matrix((vals, (rows, cols)), shape=(r, ni * nj))

    # Hard constraints by elimination.
    fixed_idx = np.array([idx[k] for k in fixed])
    fixed_val = np.array(list(fixed.values()))
    free = np.ones(ni * nj, bool)
    free[fixed_idx] = False
    rhs = rhs - A[:, fixed_idx] @ fixed_val
    Af = A[:, free].tocsc()
    sol = spsolve((Af.T @ Af).tocsc(), Af.T @ rhs)
    u = np.empty(ni * nj)
    u[free] = sol
    u[fixed_idx] = fixed_val
    return u.reshape(ni, nj)


def _sample(grid_u, origin, pts):
    """Bilinear sample of a node grid at (s, y) points."""
    g = (pts - origin) / GRID_MM
    return ndimage.map_coordinates(grid_u, [g[:, 0], g[:, 1]], order=1, mode="nearest")


@dataclass
class PlateWarp:
    layout: Layout
    s_new: np.ndarray
    y_new: np.ndarray
    curve: BodyCurve | None


def plan_plate(meshes, width_scale, old_top, old_bottom, new_top, new_bottom, curve):
    """Build the (s, y) warp for one plate."""
    lay = detect_details(meshes)
    ni, nj = lay.shape
    s_nodes = lay.origin[0] + np.arange(ni) * GRID_MM
    y_nodes = lay.origin[1] + np.arange(nj) * GRID_MM
    seam_s = to_shell(np.array([[SEAM_X, 0.0, AXIS_Z - R_INNER]]))[0, 0]

    # Around the curve: seam column stays put, outer columns scale.
    i_seam = int(np.argmin(np.abs(s_nodes - seam_s)))
    fixed_s = {}
    for j in range(nj):
        fixed_s[(i_seam, j)] = s_nodes[i_seam]
        fixed_s[(0, j)] = seam_s + width_scale * (s_nodes[0] - seam_s)
        fixed_s[(ni - 1, j)] = seam_s + width_scale * (s_nodes[-1] - seam_s)
    s_new = _solve_axis(lay.rigid_s, width_scale, 0, fixed_s)

    # Height: top and bottom rows go to their new heights.
    h_scale = (new_top - new_bottom) / (old_top - old_bottom)
    fixed_y = {}
    for i in range(ni):
        fixed_y[(i, nj - 1)] = new_top + (y_nodes[-1] - old_top)
        fixed_y[(i, 0)] = new_bottom - (old_bottom - y_nodes[0])
    y_new = _solve_axis(lay.rigid_y, h_scale, 1, fixed_y)
    return PlateWarp(lay, s_new, y_new, curve)


def apply_warp(mesh, warp):
    sdy = to_shell(mesh.vertices)
    s = _sample(warp.s_new, warp.layout.origin, sdy[:, :2])
    y = _sample(warp.y_new, warp.layout.origin, sdy[:, :2])
    d = sdy[:, 2]
    if warp.curve is None:
        out = from_shell_cylinder(np.c_[s, y, d])
    else:
        x, z = warp.curve.place(s, d)
        out = np.c_[x, y, z]
    result = mesh.copy()
    result.vertices = out
    return result


# --------------------------------------------------------------------------
# Public API


def load_original(folder):
    import os
    parts = {}
    for plate, (files, _, _) in PLATES.items():
        for f in files:
            parts[f] = trimesh.load(os.path.join(folder, f))
    return parts


def refine(mesh, max_edge=4.0):
    """Split long triangles so they can bend with the new curve."""
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=max_edge)
    return trimesh.Trimesh(v, f, process=True)


def plate_targets(profile: Profile, reference: Profile = ORIGINAL):
    """New width scale, height scale and body curve for each plate."""
    length_scale = profile.front_torso_length / reference.front_torso_length
    clear = 2 * np.pi * (profile.clearance_mm - reference.clearance_mm)
    return {
        "upper": dict(
            width_scale=profile.front_chest_width / reference.front_chest_width,
            curve=BodyCurve.from_circumference(profile.chest_around + clear, CHEST_DEPTH_RATIO),
        ),
        "lower": dict(
            width_scale=profile.front_belly_width / reference.front_belly_width,
            curve=BodyCurve.from_circumference(profile.belly_around + clear, BELLY_DEPTH_RATIO),
        ),
        "length_scale": length_scale,
    }


def resize(parts, profile: Profile, keep_cylinder=False, max_edge=4.0):
    """Resize all four parts for one person. Returns {file name: mesh}.

    keep_cylinder=True keeps the original round curve and only changes size,
    which is useful for comparing against the original.
    """
    t = plate_targets(profile)
    k = t["length_scale"]
    top = PLATES["upper"][2]
    upper_h = PLATES["upper"][2] - PLATES["upper"][1]
    lower_h = PLATES["lower"][2] - PLATES["lower"][1]
    gap = PLATES["upper"][1] - PLATES["lower"][2]
    heights = {
        "upper": (top, top - k * upper_h),
        "lower": (top - k * upper_h - gap, top - k * upper_h - gap - k * lower_h),
    }

    out = {}
    for plate, (files, old_bottom, old_top) in PLATES.items():
        originals = [parts[f] for f in files]
        new_top, new_bottom = heights[plate]
        curve = None if keep_cylinder else t[plate]["curve"]
        warp = plan_plate(originals, t[plate]["width_scale"], old_top, old_bottom,
                          new_top, new_bottom, curve)
        for f, m in zip(files, originals):
            out[f] = apply_warp(refine(m, max_edge), warp)
    return out

"""Alignment pins for the seams, and splitting parts to fit the P1P bed.

Every seam gets matching round holes in both faces. The pins are printed
separately (lying on a small flat so the layer lines run along the pin, which
makes them strong) and glued into the holes when the halves are bonded.
"""

import numpy as np
import trimesh
from shapely.geometry import Point

PIN_DIAMETER = 5.0
PIN_DEPTH = 8.0          # how far a pin goes into each side
HOLE_CLEARANCE = 0.15    # extra radius on the holes so pins slide in with glue
EDGE_WALL = 1.5          # material kept between a hole and the outside
PIN_SPACING = 45.0       # roughly one pin per this many mm of seam
BED_MM = 256.0


def fits_bed(mesh, bed=BED_MM):
    """True if the part fits the bed, allowing it to be laid on any side."""
    return all(d <= bed for d in mesh.extents)


# --------------------------------------------------------------------------
# Choosing pin positions


def _seam_polygons(mesh, origin, normal):
    """The cross-section of a part, just inside its cut face."""
    normal = np.asarray(normal, float) / np.linalg.norm(normal)
    section = mesh.section(plane_origin=np.asarray(origin) - 0.5 * normal, plane_normal=normal)
    if section is None:
        return [], None
    flat, to_3d = section.to_2D()
    return list(flat.polygons_full), to_3d


def pin_positions(mesh, origin, normal):
    """Pin centres (3D) on the cut face of `mesh` at plane (origin, normal).

    `normal` points out of `mesh` through the cut face.
    """
    polygons, to_3d = _seam_polygons(mesh, origin, normal)
    hole_r = PIN_DIAMETER / 2 + HOLE_CLEARANCE
    centres = []
    for poly in polygons:
        room = poly.buffer(-(hole_r + EDGE_WALL))
        if room.is_empty:
            continue
        minx, miny, maxx, maxy = room.bounds
        xs, ys = np.meshgrid(np.arange(minx, maxx + 1, 1.0), np.arange(miny, maxy + 1, 1.0))
        cand = np.c_[xs.ravel(), ys.ravel()]
        inside = np.array([room.contains(Point(p)) for p in cand])
        cand = cand[inside]
        if len(cand) == 0:
            continue
        # how far each candidate is from the outside of the part
        depth = np.array([poly.exterior.distance(Point(p)) for p in cand])
        length = max(maxx - minx, maxy - miny)
        count = max(2, int(np.ceil(length / PIN_SPACING)))
        count = min(count, len(cand))
        # spread the pins out: farthest-point sampling from one end
        axis = 0 if maxx - minx >= maxy - miny else 1
        chosen = [int(np.argmin(cand[:, axis]))]
        dist = np.linalg.norm(cand - cand[chosen[0]], axis=1)
        for _ in range(count - 1):
            nxt = int(np.argmax(dist))
            chosen.append(nxt)
            dist = np.minimum(dist, np.linalg.norm(cand - cand[nxt], axis=1))
        # nudge each pin to the thickest nearby spot
        for c in chosen:
            near = np.linalg.norm(cand - cand[c], axis=1) < 6.0
            best = np.flatnonzero(near)[np.argmax(depth[near])]
            centres.append(cand[best])
    if not centres:
        return np.zeros((0, 3))
    pts = np.c_[np.array(centres), np.zeros(len(centres)), np.ones(len(centres))]
    return (to_3d @ pts.T).T[:, :3]


# --------------------------------------------------------------------------
# Cutting holes and making pins


def _hole(centre, normal):
    hole_r = PIN_DIAMETER / 2 + HOLE_CLEARANCE
    length = 2 * (PIN_DEPTH + 0.5)
    cyl = trimesh.creation.cylinder(radius=hole_r, height=length, sections=32)
    align = trimesh.geometry.align_vectors([0, 0, 1], normal)
    cyl.apply_transform(align)
    cyl.apply_translation(centre)
    return cyl


def drill(mesh, centres, normal):
    """Cut a pin hole at each centre, along `normal`."""
    if len(centres) == 0:
        return mesh
    holes = [_hole(c, normal) for c in centres]
    holes = holes[0] if len(holes) == 1 else trimesh.boolean.union(holes)
    return mesh.difference(holes)


def make_pins(count):
    """`count` pins laid out flat, ready to print."""
    length = 2 * PIN_DEPTH - 1.0
    r = PIN_DIAMETER / 2
    pins = []
    for i in range(count):
        pin = trimesh.creation.cylinder(radius=r, height=length, sections=32)
        # lay it down and flatten one side so it prints without supports
        pin.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
        pin = pin.slice_plane([0, 0, -r + 0.6], [0, 0, 1], cap=True)
        row, col = divmod(i, 10)
        pin.apply_translation([row * (length + 5), col * (PIN_DIAMETER + 4), r - 0.6])
        pins.append(pin)
    return trimesh.util.concatenate(pins)


# --------------------------------------------------------------------------
# Splitting to fit the bed


def split_to_fit(name, mesh, bed=BED_MM):
    """Cut a part in two (repeatedly) until every piece fits the bed.

    Returns a list of (name, mesh, cuts) where cuts are the (origin, normal)
    planes that were cut, for adding pins.
    """
    if fits_bed(mesh, bed):
        return [(name, mesh)], []
    lo, hi = mesh.bounds
    size = hi - lo
    axis = 1 if size[1] >= size[0] else 0          # cut across height or width
    normal = np.zeros(3)
    normal[axis] = 1.0
    origin = (lo + hi) / 2
    lower = _half_space_cut(mesh, origin, normal, keep_above=False)
    upper = _half_space_cut(mesh, origin, normal, keep_above=True)
    stem = name[:-4] if name.lower().endswith(".stl") else name
    pieces, cuts = [], [(origin, normal, f"{stem}a.stl", f"{stem}b.stl")]
    for suffix, piece in (("a", lower), ("b", upper)):
        sub, sub_cuts = split_to_fit(f"{stem}{suffix}.stl", piece, bed)
        pieces += sub
        cuts += sub_cuts
    return pieces, cuts


def _half_space_cut(mesh, origin, normal, keep_above):
    """The part of `mesh` on one side of a plane, as a closed solid."""
    lo, hi = mesh.bounds
    size = (hi - lo) + 20.0
    box = trimesh.creation.box(extents=size)
    centre = (lo + hi) / 2
    axis = int(np.argmax(np.abs(normal)))
    offset = size[axis] / 2 if keep_above else -size[axis] / 2
    centre = centre.copy()
    centre[axis] = origin[axis] + offset
    box.apply_translation(centre)
    return mesh.intersection(box)


def prepare_for_print(meshes, seams, bed=BED_MM):
    """Split oversized parts, drill pin holes in every seam, and add the pins.

    meshes: {file name: mesh}
    seams:  list of (name_a, name_b, origin, normal) for seams that already
            exist between parts; normal points from a to b.
    Returns {file name: mesh}, including "Pins (N).stl".
    """
    out = dict(meshes)
    pin_count = 0

    # existing seams first, while the halves are still whole
    for a, b, origin, normal in seams:
        centres = pin_positions(out[a], origin, normal)
        out[a] = drill(out[a], centres, normal)
        out[b] = drill(out[b], centres, normal)
        pin_count += len(centres)

    # then split anything too big, with pins across each new cut
    for name in list(out):
        pieces, cuts = split_to_fit(name, out[name], bed)
        if not cuts:
            continue
        del out[name]
        out.update(dict(pieces))
        for origin, normal, a, b in cuts:
            # the cut may have been split again; pin whichever pieces touch it
            for pa in [n for n in out if n.startswith(a[:-4])]:
                for pb in [n for n in out if n.startswith(b[:-4])]:
                    centres = pin_positions(out[pa], origin, normal)
                    centres = [c for c in centres if _touches(out[pb], c, normal)]
                    if centres:
                        out[pa] = drill(out[pa], centres, normal)
                        out[pb] = drill(out[pb], centres, normal)
                        pin_count += len(centres)

    if pin_count:
        out[f"Pins ({pin_count}).stl"] = make_pins(pin_count)
    return out


def _touches(mesh, point, normal):
    """True if `mesh` has material just across the plane from `point`."""
    probe = np.asarray(point) + 0.5 * np.asarray(normal)
    return bool(mesh.contains([probe])[0])


def export_for_print(meshes, folder, pins=True, bed=BED_MM):
    """Write print-ready STLs to `folder`. Returns {file name: mesh} written.

    With pins=True every seam gets pin holes, oversized parts are split to fit
    the bed (with pins across the new cuts too), and a pins STL is added.
    """
    import os
    from .engine import SEAMS

    if pins:
        ready = prepare_for_print(meshes, SEAMS, bed)
    else:
        ready = dict(meshes)
    os.makedirs(folder, exist_ok=True)
    # clear STLs from an earlier export so split pieces don't linger
    for old in os.listdir(folder):
        if old.lower().endswith(".stl"):
            os.remove(os.path.join(folder, old))
    for name, mesh in ready.items():
        mesh.export(os.path.join(folder, name))
    return ready

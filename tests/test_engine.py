import os

import numpy as np
import pytest
import trimesh

from armorfit import ORIGINAL, Profile, load_original, resize
from armorfit import engine as E

ROOT = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture(scope="module")
def parts():
    return load_original(os.path.join(ROOT, "models", "original"))


BIG = Profile.from_dict(dict(units="in", height=74, chest_around=46, front_chest_width=17,
                             belly_around=42, front_belly_width=21, front_torso_length=16))
SMALL = Profile.from_dict(dict(units="in", height=64, chest_around=34, front_chest_width=12.5,
                               belly_around=30, front_belly_width=15.5, front_torso_length=13))


def test_original_size_gives_back_the_original(parts):
    out = resize(parts, ORIGINAL, keep_cylinder=True)
    for name, mesh in out.items():
        assert np.allclose(mesh.bounds, parts[name].bounds, atol=0.05)


@pytest.mark.parametrize("profile", [BIG, SMALL])
def test_output_is_printable(parts, profile):
    for name, mesh in resize(parts, profile).items():
        assert mesh.is_watertight, name
        assert mesh.volume > 0, name


@pytest.mark.parametrize("profile", [BIG, SMALL])
def test_halves_still_meet_at_the_seam(parts, profile):
    out = resize(parts, profile)
    for a, b in (("Upper Armor, Part 1.stl", "Upper Armor, Part 2.stl"),
                 ("Lower Armor, Part 1.stl", "Lower Armor, Part 2.stl")):
        orig = E.refine(parts[a])
        on_seam = np.abs(orig.vertices[:, 0] - E.SEAM_X) < 1e-3
        # every seam point of one half lies on the surface of the other half
        _, d, _ = trimesh.proximity.closest_point(out[b], out[a].vertices[on_seam])
        assert d.max() < 0.3


@pytest.mark.parametrize("profile", [BIG, SMALL])
def test_details_keep_their_size(parts, profile):
    t = E.plate_targets(profile)
    for plate, (files, bottom, top) in E.PLATES.items():
        warp = E.plan_plate([parts[f] for f in files], t[plate]["width_scale"],
                            top, bottom, top, top - (top - bottom) * t["length_scale"],
                            t[plate]["curve"])
        lay = warp.layout
        ds = np.gradient(warp.s_new, axis=0) / E.GRID_MM
        dy = np.gradient(warp.y_new, axis=1) / E.GRID_MM
        inner_s = lay.rigid_s & lay.coverage
        inner_y = lay.rigid_y & lay.coverage
        assert abs(np.median(ds[inner_s]) - 1) < 0.03
        assert abs(np.median(dy[inner_y]) - 1) < 0.03


def test_width_follows_measurements(parts):
    big = resize(parts, BIG)
    small = resize(parts, SMALL)
    for name in parts:
        assert big[name].extents[0] > parts[name].extents[0] > small[name].extents[0]
        assert big[name].extents[1] > parts[name].extents[1] > small[name].extents[1]


def test_profile_units():
    p = Profile.from_dict(dict(units="cm", height=180, chest_around=100, front_chest_width=36,
                               belly_around=90, front_belly_width=45, front_torso_length=37))
    assert p.chest_around == pytest.approx(1000)
    with pytest.raises(ValueError):
        Profile.from_dict(dict(units="ft", height=6))


def test_profile_saved_with_windows_bom(tmp_path):
    path = tmp_path / "p.json"
    path.write_bytes(b"\xef\xbb\xbf" + b'{"units": "in", "height": 70, "chest_around": 40, '
                     b'"front_chest_width": 14.5, "belly_around": 36, "front_belly_width": 18, '
                     b'"front_torso_length": 14.5}')
    assert Profile.load(path).height == pytest.approx(1778)

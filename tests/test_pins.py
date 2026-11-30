import os

import numpy as np
import pytest

from armorfit import Profile, load_original, resize
from armorfit import engine as E
from armorfit import pins as P

ROOT = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture(scope="module")
def parts():
    return load_original(os.path.join(ROOT, "models", "original"))


AVERAGE = Profile.from_dict(dict(units="in", height=70, chest_around=40, front_chest_width=14.5,
                                 belly_around=36, front_belly_width=18, front_torso_length=14.5))
HUGE = Profile.from_dict(dict(units="in", height=78, chest_around=54, front_chest_width=21,
                              belly_around=52, front_belly_width=26, front_torso_length=20))


def test_seams_get_matching_holes(parts):
    meshes = resize(parts, AVERAGE)
    ready = P.prepare_for_print(meshes, E.SEAMS)
    pin_files = [n for n in ready if n.startswith("Pins")]
    assert len(pin_files) == 1
    count = int(pin_files[0].split("(")[1].split(")")[0])
    assert count >= 4                         # at least two per seam
    for a, b, origin, normal in E.SEAMS:
        centres = P.pin_positions(meshes[a], origin, normal)
        assert len(centres) >= 2
        for c in centres:
            # the hole is empty on both sides of the seam
            for name, side in ((a, -1), (b, 1)):
                probe = c + side * 3.0 * np.asarray(normal)
                assert not ready[name].contains([probe])[0]
                assert meshes[name].contains([probe])[0]   # it was solid before
        assert ready[a].is_watertight and ready[b].is_watertight


def test_oversized_parts_are_split_to_fit(parts):
    meshes = resize(parts, HUGE)
    assert not all(P.fits_bed(m) for m in meshes.values())
    ready = P.prepare_for_print(meshes, E.SEAMS)
    for name, mesh in ready.items():
        assert P.fits_bed(mesh), name
        assert mesh.is_watertight, name
    # nothing is lost in the cut apart from the pin holes
    before = sum(m.volume for m in meshes.values())
    after = sum(m.volume for n, m in ready.items() if not n.startswith("Pins"))
    assert 0.97 * before < after <= before


def test_pins_fit_their_holes():
    pins = P.make_pins(3)
    assert pins.is_watertight
    assert len(pins.split()) == 3
    assert P.fits_bed(pins)


@pytest.mark.parametrize("opts", [P.PinOptions(4, "snug", False), P.PinOptions(6, "glue", True)])
def test_pin_options(opts):
    pin = P._pin(opts)
    assert pin.is_watertight
    assert pin.extents[1] == pytest.approx(opts.diameter, abs=0.05)
    assert opts.hole_radius > opts.diameter / 2
    if opts.glue_grooves:
        # the vent groove and bevels take material off a plain pin
        plain = P._pin(P.PinOptions(opts.diameter, opts.fit, False))
        assert pin.volume < plain.volume - 5


def test_glue_fit_makes_bigger_holes():
    assert P.PinOptions(fit="glue").hole_radius > P.PinOptions(fit="snug").hole_radius
    with pytest.raises(ValueError):
        P.PinOptions(fit="loose").hole_radius

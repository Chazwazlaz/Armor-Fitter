import pytest
import trimesh

pytest.importorskip("tkinter")
pytest.importorskip("matplotlib")

from armorfit.app import fits_p1p  # noqa: E402


def test_fits_p1p():
    assert fits_p1p(trimesh.creation.box((250, 200, 100)))
    assert not fits_p1p(trimesh.creation.box((300, 200, 100)))

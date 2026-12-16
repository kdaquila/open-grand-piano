"""The tests' way to a cage's applied mesh from the gate's bake (model/bake.py)."""

import pytest

from model import bake
from model.shapes import Mesh


def baked(mesh: Mesh) -> Mesh:
    """A cage's applied mesh from the bake's cache; the test is skipped where the bake was skipped."""
    if bake.skipped():
        pytest.skip(f"baked checks SKIPPED: {bake.state()['why']}")
    got = bake.applied(mesh)
    assert got is not None, "the bake ran but missed the cage"
    return got

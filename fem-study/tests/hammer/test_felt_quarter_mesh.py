import numpy as np

from fem_study.hammer.centred_midsides import centred_midsides
from fem_study.hammer.middle_c_felt_mesh import middle_c_felt_mesh
from fem_study.solid.lumped_masses import lumped_masses


def test_midside_nodes_sit_at_their_elements_middles() -> None:
    """A graded row keeps its element ends; its midside nodes move to the ends' mean."""
    row = np.linspace(0, 1, 5) ** 2
    centred = centred_midsides(row)
    assert np.allclose(centred[::2], row[::2])
    assert np.allclose(centred[1::2], [0.125, 0.625])


def test_every_felt_node_has_mass() -> None:
    """No node of the graded felt mesh is massless (quarter-point elements made some zero).

    On the gate's mesh the lightest node weighs about 1/400 of the median; a node more than
    a million times lighter than the median would be a degenerate element again.
    """
    masses = lumped_masses(middle_c_felt_mesh(8, 2, 4, 6, 2.0), 1000.0)
    assert np.min(masses) > 1e-6 * np.median(masses)

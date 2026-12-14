import numpy as np

from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy


def test_the_whole_hammer_is_four_quarters() -> None:
    """A quarter of 9 g in two unknowns at 1.3 m/s gives the whole 36 g hammer's ½·M·V²."""
    masses = np.array([4e-3, 5e-3, 1e-3])
    velocities = np.array([1.3, 1.3, 0.0])
    assert np.isclose(drop_kinetic_energy(masses, velocities), 0.5 * 0.036 * 1.3**2)

"""The fit of k, m and τ_d to Stulov's drop (runs/fit_felt_drop.py): its pure pieces."""

import dataclasses

import numpy as np

from fem_study.felt_gate.broyden_update import broyden_update
from fem_study.felt_gate.fit_law import fit_law
from fem_study.felt_gate.fit_misses import fit_misses
from fem_study.felt_gate.fit_settings import FIT_LARGEST_MOVES, FIT_LOWER, FIT_TOLERANCES
from fem_study.felt_gate.fit_variables import fit_variables
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gauss_newton_step import gauss_newton_step
from fem_study.felt_gate.types.stulov_targets import StulovTargets


def test_the_fit_variables_round_trip_through_the_law() -> None:
    """fit_law(fit_variables(law)) gives the law back (to rounding), design values untouched."""
    law = gate_felt_law()
    back = fit_law(fit_variables(law))
    assert dataclasses.replace(back, power_modulus_pa=0.0, damper_time_s=0.0) == (
        dataclasses.replace(law, power_modulus_pa=0.0, damper_time_s=0.0)
    )
    assert np.isclose(back.power_modulus_pa, law.power_modulus_pa, rtol=1e-12)
    assert np.isclose(back.damper_time_s, law.damper_time_s, rtol=1e-12)


def test_a_miss_at_its_tolerance_scores_one() -> None:
    """Ours ×(1 + tolerance)'s log over the tolerance is just under 1, per line; a hit is 0."""
    his = StulovTargets(1e-3, 57.0, 0.46e-3, 3.0, 0.3)
    assert np.allclose(fit_misses(his, his), 0)
    t = FIT_TOLERANCES
    ours = StulovTargets(1e-3 * (1 + t[0]), 57.0 * (1 + t[1]), 0.46e-3 * (1 + t[2]), 9.0, 0.9)
    misses = fit_misses(ours, his)
    assert np.all((misses > 0.97) & (misses < 1))


def test_gauss_newton_solves_a_linear_problem_in_one_step() -> None:
    """For misses linear in x, one step inside the trust region lands on the zero."""
    jacobian = np.array([[2.0, 0.5, 0.0], [0.0, 1.0, 0.3], [0.1, 0.0, 1.5]])
    x = fit_variables(gate_felt_law())
    answer = x + np.array([0.05, -0.1, 0.05])
    stepped, cut = gauss_newton_step(x, jacobian @ (x - answer), jacobian)
    assert not cut
    assert np.allclose(stepped, answer)


def test_a_long_step_is_shrunk_then_clamped_to_the_box() -> None:
    """A step past the trust region is shrunk as a whole; one past the box is clamped."""
    jacobian = np.eye(3)
    x = fit_variables(gate_felt_law())
    stepped, cut = gauss_newton_step(x, np.array([10.0, 0.0, 0.0]), jacobian)
    assert np.isclose(stepped[0], x[0] - FIT_LARGEST_MOVES[0])
    assert not cut
    low = np.array(FIT_LOWER) + np.array([0.01, 0.0, 0.0])
    stepped, cut = gauss_newton_step(low, np.array([1.0, 0.0, 0.0]), jacobian)
    assert cut
    assert np.isclose(stepped[0], FIT_LOWER[0])


def test_broyden_matches_the_secant_just_taken() -> None:
    """After the update, J·Δx equals the misses' change Δr."""
    jacobian = np.eye(3)
    step, change = np.array([0.1, -0.2, 0.05]), np.array([0.3, 0.1, -0.2])
    assert np.allclose(broyden_update(jacobian, step, change) @ step, change)
    assert np.array_equal(broyden_update(jacobian, np.zeros(3), change), jacobian)

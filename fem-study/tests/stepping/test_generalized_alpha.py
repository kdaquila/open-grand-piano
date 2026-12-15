import math

import numpy as np
import pytest

from fem_study.hammer.drop_integrator_loss import drop_integrator_loss
from fem_study.stepping.alpha_inertia import alpha_inertia
from fem_study.stepping.alpha_kinematics import alpha_kinematics
from fem_study.stepping.alpha_predictor import alpha_predictor
from fem_study.stepping.alpha_target import alpha_target
from fem_study.stepping.generalized_alpha_weights import generalized_alpha_weights


def oscillate(
    omega_dt: float, rho: float, steps: int, dt: float = 1.0
) -> tuple[np.ndarray, np.ndarray, float]:
    """A unit mass on a linear spring, stepped with the drop's generalized-α pieces.

    Each step minimises ½·k_s·q² + ½·k·(q - q̃)², solved exactly: q = k·q̃/(k + k_s).
    Returns the positions, the energies (½v² + ½k_s·q², per unit mass, as a quarter's
    whole-hammer bookkeeping divides out) and the integrator's tallied loss.
    """
    weights = generalized_alpha_weights(rho)
    spring = (omega_dt / dt) ** 2
    mass = np.array([1.0])
    inertia = alpha_inertia(mass, weights, dt)
    q, v, a, f = np.array([1.0]), np.array([0.0]), np.array([-spring]), np.array([spring])
    positions, energies, loss = [1.0], [0.5 * spring], 0.0
    for _ in range(steps):
        predicted = alpha_predictor(q, v, a, weights, dt)
        target = alpha_target(predicted, a, f, mass, inertia, weights)
        new_q = inertia * target / (inertia + spring)
        new_v, new_a = alpha_kinematics(new_q, predicted, v, a, weights, dt)
        new_f = spring * new_q
        loss += drop_integrator_loss(mass, v, new_v, new_q - q, f, new_f) / 4
        q, v, a, f = new_q, new_v, new_a, new_f
        positions.append(float(q[0]))
        energies.append(0.5 * float(v[0] ** 2 + spring * q[0] ** 2))
    return np.array(positions), np.array(energies), loss


def test_the_weights_follow_chung_and_hulbert() -> None:
    """ρ∞ = 1 is the trapezoidal rule; 0.8 gives α_m = 0.6/1.8, α_f = 0.8/1.8, γ, β to match."""
    trapezoidal = generalized_alpha_weights(1.0)
    assert (trapezoidal.alpha_m, trapezoidal.alpha_f) == pytest.approx((0.5, 0.5))
    assert (trapezoidal.gamma, trapezoidal.beta) == pytest.approx((0.5, 0.25))
    w = generalized_alpha_weights(0.8)
    assert (w.alpha_m, w.alpha_f) == pytest.approx((0.6 / 1.8, 0.8 / 1.8))
    assert w.gamma == pytest.approx(0.5 - w.alpha_m + w.alpha_f)
    assert w.beta == pytest.approx(0.25 * (1 - w.alpha_m + w.alpha_f) ** 2)
    with pytest.raises(ValueError):
        generalized_alpha_weights(1.2)


def test_the_trapezoidal_rule_keeps_every_mode() -> None:
    """With ρ∞ = 1 a mode far too fast for the step keeps its energy and flips nearly every step.

    Its phase per step is 2·atan(ω·Δt/2) = π - 0.13 at ω·Δt = 30, so the sign alternates
    with a slow beat: the drop's alternating Newton counts.
    """
    positions, energies, loss = oscillate(30.0, 1.0, 200)
    assert energies[-1] == pytest.approx(energies[0], rel=1e-9)
    assert loss == pytest.approx(0.0, abs=1e-9 * energies[0])
    assert np.mean(positions[1:] * positions[:-1] < 0) > 0.9


def test_an_unresolved_mode_shrinks_by_rho_each_step() -> None:
    """At ω·Δt = 10⁴ the mode's amplitude falls by about ρ∞ = 0.8 per step.

    Its two roots meet at -ρ∞ (Chung and Hulbert's optimum), so the amplitude falls as
    n·ρ∞ⁿ: over steps 200 to 400 the rate is 0.8·2^(1/200), about 0.803.
    """
    positions, _, _ = oscillate(1e4, 0.8, 400)
    rate = (abs(positions[400]) / abs(positions[200])) ** (1 / 200)
    assert rate == pytest.approx(0.8 * 2 ** (1 / 200), abs=0.005)


def test_the_tallied_loss_is_the_energy_lost() -> None:
    """For a linear spring the integrator's tally is exactly the energy that went missing."""
    _, energies, loss = oscillate(3.0, 0.8, 100)
    assert loss == pytest.approx(energies[0] - energies[-1], rel=1e-9)
    assert loss > 0


def test_a_resolved_mode_barely_loses_energy() -> None:
    """At ω·Δt = 0.3 (10 kHz at 5 µs) ρ∞ = 0.8 loses about 1e-4 of the energy per period.

    The fit ξ ≈ ½·((1 - ρ∞)/(1 + ρ∞))³·(ω·Δt)³ gives ξ ≈ 1.8e-5, and the energy falls by
    4π·ξ ≈ 2.3e-4 per period.
    """
    periods = 20
    steps = round(periods * 2 * math.pi / 0.3)
    _, energies, _ = oscillate(0.3, 0.8, steps)
    per_period = 1 - (energies[-1] / energies[0]) ** (1 / periods)
    xi = 0.5 * (0.2 / 1.8) ** 3 * 0.3**3
    assert per_period == pytest.approx(4 * math.pi * xi, rel=0.05)


def test_it_is_second_order_accurate() -> None:
    """Halving the step quarters the error against cos(ωt) at a quarter period (ρ∞ = 0.8).

    At a quarter period cos(ωt) crosses zero, so the error is the phase error itself; at a
    peak it would only show to fourth order.
    """
    errors = []
    for steps in (100, 200):
        positions, _, _ = oscillate(2 * math.pi / steps, 0.8, steps // 4, dt=1 / steps)
        errors.append(abs(positions[-1] - math.cos(math.pi / 2)))
    assert errors[0] / errors[1] == pytest.approx(4.0, rel=0.1)

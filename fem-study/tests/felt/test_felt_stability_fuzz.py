import jax
import jax.numpy as jnp
import numpy as np
from hypothesis import event, given, settings
from hypothesis import strategies as st

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.damper_share import damper_share
from fem_study.felt.deformation_energy_density import deformation_energy_density
from fem_study.felt.felt_moduli import felt_moduli
from fem_study.felt.squeeze_pk2_stress import squeeze_pk2_stress
from fem_study.felt.step_factor import step_factor
from fem_study.felt.stretch_tensor import stretch_tensor
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.weakest_wave_stiffness import weakest_wave_stiffness
from fem_study.felt_gate.gate_felt_law import gate_felt_law

# The gate's law, and a far steeper one (the limit of the steep Stulov law an early drop
# fit found, p ≈ 7.8), both with the small-strain modulus E₀.
STEEP = FeltLaw(0.00708 * 9.724e18, 7.817, 0.99292 * 2.064e-6 * 9.724e18, 10e6, 5e6, 0.6e6)
LAWS = (gate_felt_law(), STEEP)
# The step's squeeze stress the felt must stay stable up to, |a·S + B|: a loud blow is tens
# of MPa at the crown. Past a few hundred MPa the felt's fixed shear modulus (5 MPa) can't
# hold the squeeze's geometric softening (test_the_spring_alone_loses_ellipticity_past_13_percent).
CAP_PA = 100e6
# Time steps as shares of the damper's time η/E_r: about 0.3–300 µs for the gate's law.
STEP_SHARES = (0.001, 0.01, 0.1, 1.0)
unit = st.floats(-1.0, 1.0)


def deepest(law: FeltLaw, factor: float) -> float:
    """The deepest squeeze whose step stress from rest stays under the cap: (cap/(a·E_r))^(1/n)."""
    return (CAP_PA / (factor * law.relaxed_modulus_pa)) ** (1 / law.exponent)


def rotation(q: tuple[float, float, float, float]) -> np.ndarray:
    """The rotation matrix of a quaternion (normalised here)."""
    w, x, y, z = np.array(q) / np.linalg.norm(q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def deformation(
    shares: tuple[float, float, float],
    turn: tuple[float, float, float, float],
    spin: tuple[float, float, float, float],
    squeeze: float,
) -> np.ndarray:
    """F = R·diag(μ)·Qᵀ, each μ from 1 - squeeze to 1.15 by its share, then a turn R."""
    low = 1 - squeeze
    stretches = [low + share * (1.15 - low) for share in shares]
    return rotation(spin) @ np.diag(stretches) @ rotation(turn).T


def weakest(f: np.ndarray, carried: np.ndarray, factor: float, law: FeltLaw) -> float:
    """The weakest wave stiffness of the felt in this state, in pascals."""
    moduli = felt_moduli(jnp.asarray(f), jnp.eye(3), jnp.asarray(carried), law, factor)
    return weakest_wave_stiffness(np.asarray(moduli))[0]


share = st.floats(0.0, 1.0)
quaternion = st.tuples(unit, unit, unit, unit).filter(lambda q: np.linalg.norm(q) > 0.1)
law_index = st.sampled_from([0, 1])


@settings(max_examples=200, deadline=None)
@given(
    st.tuples(share, share, share),
    quaternion,
    quaternion,
    st.sampled_from(STEP_SHARES),
    law_index,
)
def test_the_felt_is_stable_from_rest(
    shares: tuple[float, float, float],
    turn: tuple[float, float, float, float],
    spin: tuple[float, float, float, float],
    step_share: float,
    which: int,
) -> None:
    """Any squeeze (under the cap), stretch and turn, taken in one step from rest, is stable."""
    law = LAWS[which]
    dt = step_share * law.viscosity_pa_s / law.relaxed_modulus_pa
    factor = step_factor(damper_share(law, dt))
    f = deformation(shares, turn, spin, deepest(law, factor))
    assert weakest(f, np.zeros((3, 3)), factor, law) > 0


step = st.tuples(
    st.tuples(share, share, share), quaternion, quaternion, st.sampled_from(STEP_SHARES)
)


def history_state(
    steps: list[tuple[tuple[float, float, float], tuple, tuple, float]], law: FeltLaw
) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    """The last deformation, its carried stress, step factor and stress, the damper's work.

    The felt starts at rest and goes through each step's deformation in turn, its time
    step a share of η/E_r, each squeeze within what its step could reach from rest under
    the cap; the carried stress follows the felt law's own update. The stress is the last
    step's largest |a·S + B| (Pa); the work Σ -r·(Sₙ₊₁ - Sₙ) : (Eₙ₊₁ - Eₙ) per unit
    volume, backward Euler's dissipation.
    """
    instant = jnp.zeros((3, 3))
    strain = np.zeros((3, 3))
    carried, factor, f, work, stress = np.zeros((3, 3)), 1.0, np.eye(3), 0.0, 0.0
    for shares, turn, spin, step_share in steps:
        r = damper_share(law, step_share * law.viscosity_pa_s / law.relaxed_modulus_pa)
        carried, factor = np.asarray(carried_stresses(instant, r)), step_factor(r)
        f = deformation(shares, turn, spin, deepest(law, factor))
        new_strain = 0.5 * (f.T @ f - np.eye(3))
        after = squeeze_pk2_stress(stretch_tensor(jnp.asarray(f.T @ f)), law)
        # S is -∂ψ/∂E, so -S is ψ's slope, monotone in E: (S₁ - S₀):(E₁ - E₀) ≤ 0.
        work -= r * float(np.sum(np.asarray(after - instant) * (new_strain - strain)))
        stress = float(np.max(np.abs(np.linalg.eigvalsh(factor * np.asarray(after) + carried))))
        instant, strain = after, new_strain
    return f, carried, factor, stress, work


@settings(max_examples=150, deadline=None)
@given(st.lists(step, min_size=2, max_size=6), law_index)
def test_the_felt_is_stable_and_dissipates_after_any_history(
    steps: list[tuple[tuple[float, float, float], tuple, tuple, float]], which: int
) -> None:
    """After any history of turning squeezes the damper took work, and the felt is stable.

    Each step's squeeze can point anywhere, so the carried stress needn't line up with the
    last squeeze. The damper's backward-Euler work is never negative (step_energy_density.py).
    Stability is asserted where the last step's stress is under the cap: a jump away from a
    deep squeeze in one short step can leave far more (the carried stress, r·Sₙ, isn't
    undone), which no drop reaches.
    """
    law = LAWS[which]
    f, carried, factor, stress, work = history_state(steps, law)
    assert work >= -1e-9 * law.relaxed_modulus_pa
    if stress <= CAP_PA:
        event("under the cap")
        assert weakest(f, carried, factor, law) > 0
    else:
        event("over the cap")


@settings(max_examples=100, deadline=None)
@given(st.tuples(share, share, share), quaternion, quaternion, st.tuples(share, share, share))
def test_each_steps_damper_work_is_never_negative(
    before: tuple[float, float, float],
    turn: tuple[float, float, float, float],
    spin: tuple[float, float, float, float],
    after: tuple[float, float, float],
) -> None:
    """(Sₙ - Sₙ₊₁) : (Eₙ₊₁ - Eₙ) ≥ 0 between any two states, turned or not: -S is monotone."""
    law = LAWS[0]
    f0 = deformation(before, turn, spin, deepest(law, 1.0))
    f1 = deformation(after, spin, turn, deepest(law, 1.0))
    e0, e1 = 0.5 * (f0.T @ f0 - np.eye(3)), 0.5 * (f1.T @ f1 - np.eye(3))
    s0 = np.asarray(squeeze_pk2_stress(stretch_tensor(jnp.asarray(f0.T @ f0)), law))
    s1 = np.asarray(squeeze_pk2_stress(stretch_tensor(jnp.asarray(f1.T @ f1)), law))
    scale = max(float(np.max(np.abs(s0))), float(np.max(np.abs(s1))), 1.0)
    assert float(np.sum((s0 - s1) * (e1 - e0))) >= -1e-12 * scale


def rotated(f: np.ndarray, spin: tuple[float, float, float, float]) -> np.ndarray:
    """R·F, the same deformation turned as a whole."""
    return rotation(spin) @ f


@settings(max_examples=40, deadline=None)
@given(st.tuples(share, share, share), quaternion, quaternion, quaternion)
def test_the_step_potential_ignores_a_turn_of_the_whole(
    shares: tuple[float, float, float],
    turn: tuple[float, float, float, float],
    spin: tuple[float, float, float, float],
    extra: tuple[float, float, float, float],
) -> None:
    """Π(R·F) = Π(F) with a carried stress: the carried stress is paired with E, not F."""
    law = LAWS[0]
    f = deformation(shares, turn, spin, deepest(law, 1.0))
    carried = jnp.asarray(np.diag([-3e5, 1e4, -5e4]))
    r = damper_share(law, 5e-6)
    one = deformation_energy_density(
        jnp.asarray(f).ravel(), jnp.eye(3), carried, law, step_factor(r)
    )
    two = deformation_energy_density(
        jnp.asarray(rotated(f, extra)).ravel(), jnp.eye(3), carried, law, step_factor(r)
    )
    assert abs(float(one) - float(two)) <= 1e-9 * max(abs(float(one)), 1.0)


def test_the_step_potentials_derivatives_match_finite_differences() -> None:
    """∂Π/∂F and its Hessian against central differences, generic and degenerate states.

    Degenerate: two squeezed stretches equal, and all three equal (squeezed a little).
    At rest only the gradient is checked: the tension spring ½·E_t·max(λ - 1, 0)² has a
    kink in its second derivative at λ = 1, where differences average its two sides.
    """
    law = LAWS[0]
    carried = jnp.asarray(np.diag([-3e5, 1e4, -5e4]) * 58)
    factor = step_factor(damper_share(law, 5e-6))
    rng = np.random.default_rng(3)
    generic = np.diag([0.93, 0.89, 0.97]) + 0.01 * rng.normal(size=(3, 3))
    states = (generic, np.diag([0.97, 0.97, 0.92]), 0.995 * np.eye(3), np.eye(3))
    for k, f in enumerate(states):

        def density(entries: jnp.ndarray) -> jnp.ndarray:
            """The step potential density at F's nine entries."""
            return deformation_energy_density(entries, jnp.eye(3), carried, law, factor)

        x = jnp.asarray(f).ravel()
        h = 1e-6
        steps = np.eye(9) * h
        gradient = np.asarray(jax.grad(density)(x))
        fd_gradient = np.array(
            [(float(density(x + s)) - float(density(x - s))) / (2 * h) for s in steps]
        )
        hessian = np.asarray(jax.hessian(density)(x))
        scale = np.max(np.abs(hessian)) + 1.0
        assert np.max(np.abs(gradient - fd_gradient)) <= 1e-5 * scale
        if k < len(states) - 1:
            grad = jax.grad(density)
            fd_hessian = np.array(
                [(np.asarray(grad(x + s)) - np.asarray(grad(x - s))) / (2 * h) for s in steps]
            )
            assert np.max(np.abs(hessian - fd_hessian)) <= 1e-5 * scale


def test_the_spring_alone_loses_ellipticity_past_13_percent() -> None:
    """A known limit: slowly squeezed along one axis, the felt stays elliptic at 12%, not 14%.

    The relaxed spring's compressive stress (195 MPa at 12%, 359 MPa at 14%) softens waves
    across the squeeze geometrically, and the fixed shear modulus (5 MPa) and E₀ can't hold
    it. Slow presses squeeze 11–14% under the wire. If the felt's shear is ever made to
    grow with squeeze, this is the test that should change.
    """
    law = LAWS[0]
    slow = step_factor(damper_share(law, 1.0))
    held = [
        weakest(np.diag([1.0, 1.0, 1.0 - c]), np.zeros((3, 3)), slow, law) for c in (0.12, 0.14)
    ]
    assert held[0] > 0
    assert held[1] < 0

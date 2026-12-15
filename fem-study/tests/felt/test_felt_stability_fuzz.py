"""The felt law's admission (.claude/rules/fem-study.md): fuzzed over the whole knob box.

The owner's rule (2026-12-14): every setting a listening test may choose must be stable by
construction, so Hypothesis draws the law (κ, E₀ and b over their admitted ranges, k, m and τ_d
over theirs; materials/hammer_felt.py) as well as the state. States are judged over a range
of squeeze (stretches 0.70–1.15: to 30% squeezed, 15% stretched), not a stress cap, in
three families: any three stretches; one squeeze with the sides at 1 ± δ (δ ≤ 3%, where
the old law's tension spring kinked); two squeezes with the third axis stretched (where a
sigmoid weight lost ellipticity). The fast bin samples a few dozen of each; the dormant bin
repeats them with ten times as many.
"""

import itertools
from collections.abc import Callable

import jax
import jax.numpy as jnp
import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from fem_study.felt.deformation_energy_density import deformation_energy_density
from fem_study.felt.felt_energy_density import felt_energy_density
from fem_study.felt.felt_pk2_stress import felt_pk2_stress
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.weakest_wave_stiffness import weakest_wave_stiffness
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.materials import hammer_felt as felt

GATE = gate_felt_law()
# The admitted stretches: 30% squeezed to 15% stretched.
LOWEST, HIGHEST = 0.70, 1.15
# How far the sides of a squeeze sit from 1 in the second family.
SIDE_OFFSET = 0.03
# The damper's share r = τ_d/Δt drawn: from steps ten times the damper's time to 1000 times
# shorter (the gate's step is r ≈ 58).
SHARES = (0.1, 1.0, 10.0, 58.0, 1000.0)
# The fastest strain rate a step may carry, in 1/s: about 7–10 times a loud blow's peak under
# the wire (an estimate: up to 15% squeeze in about 0.4 ms, 400–600/s, at the gate's 1.3 m/s).
RATE_PER_S = 4000.0
# Examples per fuzz test: the fast bin's and the dormant bin's.
FAST, DEEP = 20, 200


def log_uniform(low: float, high: float) -> st.SearchStrategy[float]:
    """A float spread evenly in its logarithm between low and high."""
    return st.floats(np.log10(low), np.log10(high)).map(lambda x: float(10**x))


laws = st.builds(
    FeltLaw,
    power_modulus_pa=log_uniform(*felt.POWER_MODULUS_RANGE_PA),
    power_exponent=st.floats(*felt.POWER_EXPONENT_RANGE),
    tension_share=log_uniform(*felt.TENSION_SHARE_RANGE),
    blend_width=st.just(felt.BLEND_WIDTH),
    base_modulus_pa=log_uniform(*felt.BASE_MODULUS_RANGE_PA),
    poisson_lever=st.floats(*felt.POISSON_LEVER_RANGE),
    damper_time_s=log_uniform(*felt.DAMPER_TIME_RANGE_S),
)
unit = st.floats(-1.0, 1.0)
quaternions = st.tuples(unit, unit, unit, unit).filter(lambda q: np.linalg.norm(q) > 0.1)
shares = st.floats(0.0, 1.0)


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


def stretches(family: int, a: float, b: float, c: float) -> np.ndarray:
    """Three principal stretches from three shares in [0, 1], by family (the module's note)."""
    squeezed = LOWEST + (1 - LOWEST) * np.array([a, b, c])
    if family == 0:
        return LOWEST + (HIGHEST - LOWEST) * np.array([a, b, c])
    if family == 1:
        sides = 1 + SIDE_OFFSET * (2 * np.array([a, b]) - 1)
        return np.array([sides[0], sides[1], squeezed[2]])
    return np.array([squeezed[0], squeezed[1], 1 + (HIGHEST - 1) * c])


states = st.builds(
    lambda family, abc, turn, spin: (
        rotation(spin) @ np.diag(stretches(family, *abc)) @ rotation(turn).T
    ),
    st.integers(0, 2),
    st.tuples(shares, shares, shares),
    quaternions,
    quaternions,
)


def green(f: np.ndarray) -> np.ndarray:
    """The Green strain E = ½(FᵀF - I)."""
    return 0.5 * (f.T @ f - np.eye(3))


def spring(f: np.ndarray, law: FeltLaw) -> np.ndarray:
    """The spring's stress S at deformation F, in pascals."""
    return np.asarray(felt_pk2_stress(jnp.asarray(green(f)), law))


def weakest(f: np.ndarray, carried: np.ndarray, factor: float, law: FeltLaw) -> float:
    """The weakest wave stiffness of the step potential a·W - B : E at F, in pascals."""
    moduli = jax.hessian(deformation_energy_density)(
        jnp.asarray(f).ravel(), jnp.asarray(carried), law, factor
    )
    return weakest_wave_stiffness(np.asarray(moduli).reshape(3, 3, 3, 3))[0]


def lowest_curvature(f: np.ndarray, law: FeltLaw) -> float:
    """W's Hessian in the Green strain at F: its lowest eigenvalue over its largest size.

    Taken over the six symmetric strain directions only (an orthonormal Mandel basis):
    W sees only sym(E), so the three antisymmetric directions are exact zeros.
    """
    hessian = np.asarray(jax.hessian(felt_energy_density)(jnp.asarray(green(f)), law))
    basis = []
    for i, j in ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2)):
        unit = np.zeros((3, 3))
        unit[i, j] = unit[j, i] = 1.0 if i == j else np.sqrt(0.5)
        basis.append(unit.ravel())
    symmetric = np.array(basis) @ hessian.reshape(9, 9) @ np.array(basis).T
    return float(np.linalg.eigvalsh(symmetric).min() / np.abs(symmetric).max())


def elliptic_from_rest(law: FeltLaw, f: np.ndarray) -> None:
    """From rest nothing is carried, so the step potential is a·W: elliptic for any a."""
    assert weakest(f, np.zeros((3, 3)), 1.0, law) > 0


def stable_after_history(
    law: FeltLaw, start: np.ndarray, moves: list[tuple[float, ...]], share: float
) -> None:
    """Stepped from start at damper share r, each step dissipates and stays elliptic.

    Each step's damper work r·ΔS : ΔE is ≥ 0, and each step's potential (carrying r·Sₙ
    from the step before) is elliptic at its end.

    The damper's stress r·(S - Sₙ) is τ_d·dS/dt, so one step can only carry what the strain
    rate allows: each step is F → (I + δ·G)·F with |G| = 1 and δ = min(0.3, RATE·τ_d/r) (for
    the gate's step, r ≈ 58, about 0.02). A step that would leave the admitted stretches is
    skipped, and an example with no step left is discarded. Arbitrary jumps (unphysical
    rates) aren't elliptic in general: the old law's fuzz kept them out with a stress cap.
    """
    size = min(0.3, RATE_PER_S * law.damper_time_s / share)
    f, before, taken = start, spring(start, law), 0
    for move in moves:
        g = np.array(move).reshape(3, 3)
        g = g / max(float(np.linalg.norm(g)), 1e-12)
        nxt = (np.eye(3) + size * g) @ f
        principal = np.linalg.svd(nxt, compute_uv=False)
        if principal.min() < LOWEST or principal.max() > HIGHEST or np.linalg.det(nxt) <= 0:
            continue
        after = spring(nxt, law)
        work = share * float(np.sum((after - before) * (green(nxt) - green(f))))
        assert work >= -1e-9 * share * max(float(np.max(np.abs(after))), 1.0)
        assert weakest(nxt, share * before, 1 + share, law) > 0
        f, before, taken = nxt, after, taken + 1
    assume(taken > 0)


def convex_in_green_strain(law: FeltLaw, f: np.ndarray) -> None:
    """W is convex in E at F: what keeps the damper's work non-negative over any step."""
    assert lowest_curvature(f, law) > -1e-9


def monotone_between(law: FeltLaw, f0: np.ndarray, f1: np.ndarray) -> None:
    """(S₁ - S₀) : (E₁ - E₀) ≥ 0 between any two states: the backward-Euler damper's work."""
    s0, s1 = spring(f0, law), spring(f1, law)
    scale = max(float(np.max(np.abs(s0))), float(np.max(np.abs(s1))), 1.0)
    assert float(np.sum((s1 - s0) * (green(f1) - green(f0)))) >= -1e-9 * scale


def blind_to_turns(law: FeltLaw, f: np.ndarray, turn: np.ndarray) -> None:
    """Π(R·F) = Π(F) with a carried stress (paired with E), and W(F·Q) = W(F): isotropic."""
    carried = jnp.asarray(58 * spring(np.diag([0.92, 1.01, 0.97]), law))

    def potential(g: np.ndarray, held: jax.Array) -> float:
        """The step potential density at G."""
        return float(deformation_energy_density(jnp.asarray(g).ravel(), held, law, 59.0))

    one, two = potential(f, carried), potential(turn @ f, carried)
    assert abs(one - two) <= 1e-9 * max(abs(one), 1.0)
    rest = jnp.zeros((3, 3))
    one, two = potential(f, rest), potential(f @ turn, rest)
    assert abs(one - two) <= 1e-9 * max(abs(one), 1.0)


moves = st.lists(st.tuples(*[unit] * 9), min_size=1, max_size=4)
CHECKS: list[tuple[str, Callable[..., None], tuple[st.SearchStrategy, ...]]] = [
    ("strongly_elliptic_from_rest", elliptic_from_rest, (laws, states)),
    (
        "stable_and_dissipative_after_any_history",
        stable_after_history,
        (laws, states, moves, st.sampled_from(SHARES)),
    ),
    ("convex_in_green_strain", convex_in_green_strain, (laws, states)),
    ("damper_work_never_negative_between_states", monotone_between, (laws, states, states)),
    ("blind_to_turns", blind_to_turns, (laws, states, quaternions.map(rotation))),
]


def fuzz(check: Callable[..., None], strategies: tuple, examples: int) -> Callable[..., None]:
    """The check as a Hypothesis test drawing its arguments from strategies."""
    return settings(max_examples=examples, deadline=None)(given(*strategies)(check))


@pytest.mark.parametrize("name", [name for name, _, _ in CHECKS])
def test_the_felt_law_over_the_knob_box(name: str) -> None:
    """Each admission check, fuzzed over laws in the box and states in the range (fast bin)."""
    _, check, strategies = next(entry for entry in CHECKS if entry[0] == name)
    fuzz(check, strategies, FAST)()


@pytest.mark.dormant
@pytest.mark.parametrize("name", [name for name, _, _ in CHECKS])
def test_the_felt_law_over_the_knob_box_deeply(name: str) -> None:
    """The same checks with ten times as many examples (dormant bin)."""
    _, check, strategies = next(entry for entry in CHECKS if entry[0] == name)
    fuzz(check, strategies, DEEP)()


# The box's corners: every extreme of k, m, κ, E₀ and b.
CORNERS = [
    FeltLaw(k, m, kappa, felt.BLEND_WIDTH, e0, b, GATE.damper_time_s)
    for k, m, kappa, e0, b in itertools.product(
        felt.POWER_MODULUS_RANGE_PA,
        felt.POWER_EXPONENT_RANGE,
        felt.TENSION_SHARE_RANGE,
        felt.BASE_MODULUS_RANGE_PA,
        felt.POISSON_LEVER_RANGE,
    )
]


# Sides a squeeze can have: at 1, just past the blend, and well stretched.
SIDES = ((1.0, 1.0), (1.0, 1.01), (1.0, 1.03), (1.03, 1.03), (0.99, 1.03), (1.1, 1.1))


def weakest_beside(c: float, law: FeltLaw) -> float:
    """The weakest wave, from rest, of a squeeze c with each of SIDES, in pascals."""
    return min(weakest(np.diag([s1, s2, 1.0 - c]), np.zeros((3, 3)), 1.0, law) for s1, s2 in SIDES)


# The corners where a squeeze beside a stretched side is weakest: κ lowest, b = 0, E₀
# lowest (the limit is set by κ and m, not k; 2026-12-14). The fast bin runs these; the
# dormant bin runs all 32.
WEAKEST_CORNERS = [
    law
    for law in CORNERS
    if law.tension_share == felt.TENSION_SHARE_RANGE[0]
    and law.poisson_lever == 0
    and law.base_modulus_pa == felt.BASE_MODULUS_RANGE_PA[0]
]


@pytest.mark.parametrize("law", WEAKEST_CORNERS)
def test_a_squeeze_stays_elliptic_past_30_percent_at_the_weakest_corners(law: FeltLaw) -> None:
    """The weakest corners of the box (fast bin); the dormant bin checks every corner."""
    squeeze_stays_elliptic(law)


@pytest.mark.dormant
@pytest.mark.parametrize("law", CORNERS)
def test_a_squeeze_stays_elliptic_past_30_percent_at_every_corner(law: FeltLaw) -> None:
    """Every corner of the box (dormant bin)."""
    squeeze_stays_elliptic(law)


def squeeze_stays_elliptic(law: FeltLaw) -> None:
    """At every corner of the box, a squeeze stays elliptic to 30% beside any of SIDES.

    Also to 50% with the sides at 1, and at strike rate (the gate's step, r ≈ 58, from
    27.5% to 30%, carrying the stress at 27.5%).

    Replaces the old law's pinned 12–14% limit (its tension spring's kink, not its squeeze).
    The scan of 2026-12-14 (runs/check_felt_ellipticity.py) found the box's first loss at
    36% (κ = 0.03, m = 2, b = 0, a side stretched); with the sides at 1, at 78%.
    """
    assert weakest_beside(0.3, law) > 0
    assert weakest(np.diag([1.0, 1.0, 0.5]), np.zeros((3, 3)), 1.0, law) > 0
    carried = 58 * spring(np.diag([1.0, 1.0, 0.725]), law)
    assert weakest(np.diag([1.0, 1.0, 0.7]), carried, 59.0, law) > 0


def test_a_known_limit_tension_softer_than_the_box_loses_a_squeeze_beside_a_stretched_side() -> (
    None
):
    """Below the box, κ = 0.01 (m = 2, b = 0): elliptic at 20% squeezed, not at 24%.

    A side stretched past the blend (more than about 2s) charges Q only κ·f, so its
    stiffness grows as k·|ε|^(m-1)·2κ while the squeeze's stress, which softens waves
    across it, grows as k·|ε|ᵐ: the limit is set by κ and m, not k. Why κ is admitted from
    0.03 (materials/hammer_felt.py); b > 0 lifts it.
    """
    law = FeltLaw(GATE.power_modulus_pa, 2.0, 0.01, felt.BLEND_WIDTH, 1e5, 0.0, GATE.damper_time_s)
    assert weakest_beside(0.20, law) > 0
    assert weakest_beside(0.24, law) < 0


@pytest.mark.parametrize("kappa", felt.TENSION_SHARE_RANGE)
def test_a_known_limit_the_poisson_lever_stretched_past_40_percent(kappa: float) -> None:
    """At b = 1 (the box's top), stretched along one axis: convex in E at 1.4, not at 1.5.

    Still elliptic at both: the felt can't buckle there, but the damper's work over a step
    there could dip below zero. Far outside the box's 1.15 and anything a strike reaches.
    If b's form or range changes, this is the test that should move.
    """
    law = FeltLaw(
        GATE.power_modulus_pa,
        GATE.power_exponent,
        kappa,
        felt.BLEND_WIDTH,
        GATE.base_modulus_pa,
        1.0,
        GATE.damper_time_s,
    )
    assert lowest_curvature(np.diag([1.0, 1.0, 1.4]), law) > 0
    assert lowest_curvature(np.diag([1.0, 1.0, 1.5]), law) < 0
    for t in (1.4, 1.5):
        assert weakest(np.diag([1.0, 1.0, t]), np.zeros((3, 3)), 1.0, law) > 0

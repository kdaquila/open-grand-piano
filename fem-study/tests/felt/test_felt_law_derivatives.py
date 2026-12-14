import jax
import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt.deformation_energy_density import deformation_energy_density
from fem_study.felt.felt_energy_density import felt_energy_density
from fem_study.felt.felt_pk2_stress import felt_pk2_stress
from fem_study.felt.principal_energy import principal_energy
from fem_study.felt.principal_stiffness import principal_stiffness
from fem_study.felt.principal_stresses import principal_stresses
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_felt_law import gate_felt_law

# The gate's law; one with the Poisson lever on and soft tension; one with m below 3,
# where the textbook stiffness is ∞·0 at rest.
LAWS = (
    gate_felt_law(),
    FeltLaw(5e11, 4.5, 0.01, 0.005, 3e6, 1.0, 2.9e-4),
    FeltLaw(3e10, 2.2, 0.3, 0.005, 1e5, 0.5, 2.9e-4),
)


def green(f: np.ndarray) -> jnp.ndarray:
    """The Green strain E = ½(FᵀF - I) of a deformation gradient."""
    return jnp.asarray(0.5 * (f.T @ f - np.eye(3)))


def turn(seed: int) -> np.ndarray:
    """A random rotation."""
    q, r = np.linalg.qr(np.random.default_rng(seed).normal(size=(3, 3)))
    return q * np.sign(np.diag(r))


# Degenerate states (two or three equal stretches, the felt at rest, ties closer than the
# tangent's switch to its limit), and a generic one.
STATES = {
    "rest": np.eye(3),
    "uniaxial squeeze": np.diag([1.0, 1.0, 0.85]),
    "uniaxial stretch": np.diag([1.0, 1.0, 1.1]),
    "biaxial squeeze": turn(1) @ np.diag([0.9, 0.9, 1.04]) @ turn(2).T,
    "hydrostatic": 0.93 * np.eye(3),
    "tie 1e-9": np.diag([0.95, 0.95 + 1e-9, 0.8]),
    "tie 1e-7": np.diag([0.95, 0.95 + 1e-7, 0.8]),
    "tie 1e-5": np.diag([0.95, 0.95 + 1e-5, 0.8]),
    "tie 1e-4": np.diag([0.95, 0.95 + 1e-4, 0.8]),
    "near rest": np.diag([1.0, 1.0 + 1e-6, 1.0 - 1e-6]),
    "generic": turn(3) @ np.diag([0.78, 1.06, 0.97]) @ turn(4).T,
}


def symmetric(seed: int) -> jnp.ndarray:
    """A random symmetric direction for the strain."""
    d = np.random.default_rng(seed).normal(size=(3, 3))
    return jnp.asarray(0.5 * (d + d.T))


@pytest.mark.parametrize("which", range(len(LAWS)))
@pytest.mark.parametrize("name", list(STATES))
def test_the_stress_and_its_tangent_match_finite_differences(which: int, name: str) -> None:
    """S·dE against W's central difference, and dS (the custom tangent) against S's.

    Where m < 3 the stiffness at rest grows as |ε|^(m-1), continuous but not smooth, so a
    difference there carries an error of h^(m-1); the step is chosen so that is small.
    """
    law, f = LAWS[which], STATES[name]
    e, d = green(f), symmetric(7)
    h = 1e-6
    stress = felt_pk2_stress(e, law)
    slope = (felt_energy_density(e + h * d, law) - felt_energy_density(e - h * d, law)) / (2 * h)
    stress_scale = float(jnp.max(jnp.abs(stress))) + law.base_modulus_pa * 1e-3
    assert abs(float(jnp.sum(stress * d)) - float(slope)) <= 1e-6 * stress_scale
    hessian = jax.hessian(felt_energy_density)(e, law)
    assert bool(jnp.all(jnp.isfinite(hessian)))
    change = jnp.einsum("ijkl,kl->ij", hessian, d)
    difference = (felt_pk2_stress(e + h * d, law) - felt_pk2_stress(e - h * d, law)) / (2 * h)
    scale = float(jnp.max(jnp.abs(difference))) + law.base_modulus_pa
    near_rest = name in ("rest", "near rest")
    tolerance = 1e-6 if law.power_exponent >= 3 or not near_rest else 1e-2
    assert float(jnp.max(jnp.abs(change - difference))) <= tolerance * scale


@pytest.mark.parametrize("which", range(len(LAWS)))
def test_the_hand_written_principal_derivatives_are_jax_s(which: int) -> None:
    """τ = ∂W/∂ε and ∂τ/∂ε (written by hand for m < 3) against jax, where nothing is equal."""
    law = LAWS[which]
    for eps in ([-0.12, 0.03, -0.05], [-0.3, 0.1, 0.12], [0.02, 0.05, -0.01]):
        e = jnp.asarray(eps)
        assert np.allclose(
            principal_stresses(e, law), jax.grad(principal_energy)(e, law), rtol=1e-10
        )
        assert np.allclose(
            principal_stiffness(e, law),
            jax.hessian(principal_energy)(e, law),
            rtol=1e-8,
            atol=1e-8 * law.base_modulus_pa,
        )


def test_the_step_potential_s_derivatives_in_f_match_finite_differences() -> None:
    """∂Π/∂F and its Hessian (the tangent moduli) against central differences, with history.

    Π = a·W - B : E with a carried stress, at a generic state, a uniaxial one and rest.
    """
    law = LAWS[1]
    r = 58.0
    carried = r * felt_pk2_stress(green(np.diag([0.92, 1.01, 0.97])), law)
    h = 1e-6
    for f in (STATES["generic"], STATES["uniaxial squeeze"], STATES["rest"]):
        x = jnp.asarray(f).ravel()

        def density(entries: jax.Array) -> jax.Array:
            """The step potential density at F's nine entries."""
            return deformation_energy_density(entries, carried, law, 1 + r)

        gradient = np.asarray(jax.grad(density)(x))
        hessian = np.asarray(jax.hessian(density)(x))
        steps = np.eye(9) * h
        fd_gradient = np.array(
            [(float(density(x + s)) - float(density(x - s))) / (2 * h) for s in steps]
        )
        grad = jax.grad(density)
        fd_hessian = np.array(
            [(np.asarray(grad(x + s)) - np.asarray(grad(x - s))) / (2 * h) for s in steps]
        )
        scale = float(np.max(np.abs(hessian))) + 1.0
        assert np.max(np.abs(gradient - fd_gradient)) <= 1e-6 * scale
        assert np.max(np.abs(hessian - fd_hessian)) <= 1e-6 * scale

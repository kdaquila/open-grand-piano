import jax
import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt.squeeze_measure import squeeze_measure
from fem_study.felt.types.felt_law import FeltLaw

jax.config.update("jax_enable_x64", True)


def law(kappa: float, s: float) -> FeltLaw:
    """A law with only κ and s mattering to f."""
    return FeltLaw(1e11, 3.5, kappa, s, 6e5, 0.0, 1e-4)


@pytest.mark.parametrize("kappa", [0.01, 0.05, 0.3])
@pytest.mark.parametrize("s", [0.002, 0.005, 0.02])
def test_f_is_convex_and_lowest_at_rest(kappa: float, s: float) -> None:
    """F ≥ 0, f(0) = f'(0) = 0 and f'' > 0 from 50% squeeze to 50% stretch."""
    eps = jnp.concatenate([jnp.linspace(-0.7, 0.4, 4001), jnp.array([0.0])])
    value, first, second = squeeze_measure(eps, law(kappa, s))
    assert float(value[-1]) == pytest.approx(0.0, abs=1e-18)
    assert float(first[-1]) == pytest.approx(0.0, abs=1e-15)
    assert float(jnp.min(value)) >= -1e-18
    assert float(jnp.min(second)) >= 2 * kappa * (1 - 1e-9)


def test_f_s_derivatives_are_its_slopes() -> None:
    """F' and f'' match jax's derivatives of f."""
    one = law(0.05, 0.005)
    eps = jnp.linspace(-0.3, 0.2, 101)
    _, first, second = squeeze_measure(eps, one)

    def f(e: jax.Array) -> jax.Array:
        """F at one log strain."""
        return squeeze_measure(e, one)[0]

    assert np.allclose(first, jax.vmap(jax.grad(f))(eps), rtol=1e-10, atol=1e-14)
    assert np.allclose(second, jax.vmap(jax.grad(jax.grad(f)))(eps), rtol=1e-8, atol=1e-10)


def test_f_is_the_squeeze_deep_in_squeeze_and_kappa_plus_a_tail_in_tension() -> None:
    """Far from the turn f is ε² or κ·ε², each plus (1 - κ)·(s·ln 2·ε - s²·ln² 2)."""
    kappa, s = 0.05, 0.005
    tail = (1 - kappa) * s * np.log(2)
    for eps, share in ((-0.2, 1.0), (0.2, kappa)):
        value = float(squeeze_measure(jnp.asarray(eps), law(kappa, s))[0])
        expected = share * eps**2 + tail * eps - (1 - kappa) * (s * np.log(2)) ** 2
        assert value == pytest.approx(expected, rel=1e-12)

import jax
import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def squeeze_measure(
    log_strains: Float[Array, "*shape"], law: FeltLaw
) -> tuple[Float[Array, "*shape"], Float[Array, "*shape"], Float[Array, "*shape"]]:
    """f(ε), f'(ε) and f''(ε) for each log strain ε: how much each one counts in Q (no unit).

    f = κ·ε² + (1 - κ)·(h² - h₀² - 2·h₀·h₀'·ε), with h(ε) = -s·softplus(-ε/s),
    h₀ = h(0) = -s·ln 2 and h₀' = h'(0) = ½. Deep in squeeze h ≈ ε, so f ≈ ε² + (1 - κ)·
    (s·ln 2·ε - s²·ln² 2): the squeeze, a little shifted. Deep in tension h → 0, so
    f ≈ κ·ε² + (1 - κ)·(s·ln 2·ε - s²·ln² 2): κ·ε² plus a linear tail. h is negative,
    rising and concave, so h² is convex, and subtracting its tangent at 0 leaves a convex
    f ≥ 0 with f(0) = f'(0) = 0: convex by construction, smooth everywhere. f'' lies
    between 2κ and about 2.4 whatever s is; s only sets where the turn happens. A sigmoid
    weight on ε² instead isn't convex, and lost strong ellipticity at 10% biaxial squeeze
    (.claude/rules/fem-felt-law.md, 2026-12-14).
    h' = sigmoid(-ε/s), h'' = -h'·(1 - h')/s.
    Source: our own design.
    """
    kappa, s = law.tension_share, law.blend_width
    x = -log_strains / s
    h = -s * jnp.logaddexp(0.0, x)
    slope = jax.nn.sigmoid(x)
    bend = -slope * (1 - slope) / s
    offset = s * jnp.log(2.0)
    value = kappa * log_strains**2 + (1 - kappa) * (h**2 - offset**2 + offset * log_strains)
    first = 2 * kappa * log_strains + (1 - kappa) * (2 * h * slope + offset)
    second = 2 * kappa + (1 - kappa) * (2 * slope**2 + 2 * h * bend)
    return value, first, second

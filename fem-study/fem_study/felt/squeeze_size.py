import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.squeeze_measure import squeeze_measure
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def squeeze_size(
    log_strains: Float[Array, "*points 3"], law: FeltLaw
) -> tuple[Float[Array, "*points"], Float[Array, "*points 3"], Float[Array, "*points 3 3"]]:
    """Q, how squeezed the felt is in all directions at once (no unit), with its derivatives.

    Q = Σᵢ f(εᵢ) + b·f(tr ε) (squeeze_measure.py for f), over the principal log strains;
    tr ε = ln J is the log of the volume ratio, so b charges a loss of volume as a squeeze
    and a gain softly, as tension. ∂Q/∂εᵢ = f'(εᵢ) + b·f'(tr ε) and
    ∂²Q/∂εᵢ∂εⱼ = f''(εᵢ)·δᵢⱼ + b·f''(tr ε). Q is convex with its minimum 0 at rest, since
    f is and b ≥ 0. At small strain b gives Poisson's ratio b/(1 + 2b). The admission found
    b·(tr ε)² instead, charging a gain of volume at full squeeze stiffness, not convex in
    the Green strain where the felt swells (28 of 400 sampled states; the plan, 2026-12-14).
    Clipped at 0, so roundoff in f near rest never makes Q negative (its power would be NaN).
    Source: our own design (.claude/rules/fem-felt-law.md, 2026-12-14).
    """
    value, first, second = squeeze_measure(log_strains, law)
    b = law.poisson_lever
    volume, volume_first, volume_second = squeeze_measure(jnp.sum(log_strains, axis=-1), law)
    size = jnp.maximum(jnp.sum(value, axis=-1) + b * volume, 0.0)
    gradient = first + b * volume_first[..., None]
    eye = jnp.eye(3, dtype=log_strains.dtype)
    hessian = second[..., :, None] * eye + b * volume_second[..., None, None]
    return size, gradient, hessian

import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.squeeze_size import squeeze_size
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def principal_stiffness(
    log_strains: Float[Array, "*points 3"], law: FeltLaw
) -> Float[Array, "*points 3 3"]:
    """How each principal Kirchhoff stress changes with each principal log strain, ∂τᵢ/∂εⱼ, in Pa.

    ∂τᵢ/∂εⱼ = (k/2)·Q^((m-1)/2)·[∂²Q/∂εᵢ∂εⱼ + (m - 1)/2·qᵢqⱼ/Q] + E₀·δᵢⱼ, with q = ∂Q/∂ε
    (principal_stresses.py's slope). Written by hand, not by jax: the textbook form has
    Q^((m-3)/2)·qᵢqⱼ, which jax would evaluate as ∞·0 = NaN at rest whenever m < 3. Here
    qᵢqⱼ/Q stays bounded (Q is convex with its minimum 0 at rest, so |q|² ≤ 2·max Q''·Q)
    and is taken as 0 where Q = 0, where Q^((m-1)/2) is 0 anyway. Needs m ≥ 1.
    Symmetric, since τ is a gradient.
    Source: our own derivation (the chain rule on principal_energy.py).
    """
    size, gradient, hessian = squeeze_size(log_strains, law)
    m = law.power_exponent
    scale = 0.5 * law.power_modulus_pa * size ** ((m - 1) / 2)
    positive = size > 0
    safe = jnp.where(positive, size, 1.0)
    outer = gradient[..., :, None] * gradient[..., None, :]
    ratio = jnp.where(positive[..., None, None], outer / safe[..., None, None], 0.0)
    eye = jnp.eye(3, dtype=log_strains.dtype)
    power = scale[..., None, None] * (hessian + 0.5 * (m - 1) * ratio)
    return power + law.base_modulus_pa * eye

import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.principal_stiffness import principal_stiffness
from fem_study.felt.principal_stresses import principal_stresses
from fem_study.felt.types.felt_law import FeltLaw

# Two of C's eigenvalues closer than this (no unit; C ≈ I) count as equal, and their
# divided difference is replaced by its limit, accurate to the gap squared.
EQUAL_GAP: float = 1e-6


@jaxtyped(typechecker=beartype)
def felt_pk2_stress_tangent(
    strains: Float[Array, "*points 3 3"],
    strains_change: Float[Array, "*points 3 3"],
    law: FeltLaw,
) -> Float[Array, "*points 3 3"]:
    """How the felt's stress S (felt_pk2_stress.py) changes when E changes by dE, in pascals.

    S = Σᵢ sᵢ·NᵢNᵢᵀ with sᵢ = τᵢ/λᵢ, λᵢ and Nᵢ C's eigenvalues and eigenvectors. S is the
    gradient 2·∂W/∂C of a symmetric function of C's eigenvalues, so in C's eigenbasis, with
    dC' = Nᵀ·(2dE)·N (Lewis and Sendov's Hessian of a spectral function):
        dS'ᵢᵢ = Σⱼ Jᵢⱼ·dC'ⱼⱼ,  Jᵢⱼ = ∂sᵢ/∂λⱼ = (∂τᵢ/∂εⱼ)/(2λᵢλⱼ) - δᵢⱼ·τᵢ/λᵢ²,
        dS'ᵢⱼ = Aᵢⱼ·dC'ᵢⱼ (i ≠ j),  Aᵢⱼ = (sᵢ - sⱼ)/(λᵢ - λⱼ),
    and where λᵢ = λⱼ, Aᵢⱼ's limit Jᵢᵢ - Jᵢⱼ. Every uniaxial state and the felt at rest have
    equal eigenvalues, where jax's own eigenvector derivatives are NaN; this formula needs
    no derivative of an eigenvector. Within EQUAL_GAP the limit is taken symmetrically,
    ½(Jᵢᵢ - Jᵢⱼ + Jⱼⱼ - Jⱼᵢ), which differs from the divided difference by O(gap²), while
    the divided difference there would lose digits to cancellation. dE is symmetrized
    first, as eigh symmetrizes E, so the tangent matches the stress for any dE.
    Sources: Lewis and Sendov, "Twice differentiable spectral functions", SIAM J. Matrix
    Anal. Appl. 23(2), 368–386 (2001), doi 10.1137/S089547980036838X (as restated by
    Sendov, arXiv math/0404349, section 7, eq. (37)).
    """
    eye = jnp.eye(3, dtype=strains.dtype)
    squares, directions = jnp.linalg.eigh(eye + 2 * strains)
    log_strains = 0.5 * jnp.log(squares)
    kirchhoff = principal_stresses(log_strains, law)
    stiffness = principal_stiffness(log_strains, law)
    values = kirchhoff / squares
    pairs = squares[..., :, None] * squares[..., None, :]
    jacobian = stiffness / (2 * pairs) - eye * (kirchhoff / squares**2)[..., None, :]
    gap = squares[..., :, None] - squares[..., None, :]
    close = jnp.abs(gap) < EQUAL_GAP
    own = jnp.diagonal(jacobian, axis1=-2, axis2=-1)
    limit = 0.5 * (own[..., :, None] + own[..., None, :] - 2 * jacobian)
    differences = (values[..., :, None] - values[..., None, :]) / jnp.where(close, 1.0, gap)
    weights = jnp.where(close, limit, differences) * (1 - eye)
    change = strains_change + jnp.swapaxes(strains_change, -1, -2)
    turned = jnp.einsum("...ki,...kl,...lj->...ij", directions, change, directions)
    along = jnp.einsum("...ij,...j->...i", jacobian, jnp.diagonal(turned, axis1=-2, axis2=-1))
    changed = weights * turned + eye * along[..., None, :]
    return jnp.einsum("...ik,...kl,...jl->...ij", directions, changed, directions)

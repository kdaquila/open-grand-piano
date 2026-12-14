import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def broyden_update(
    jacobian: Float[np.ndarray, "3 3"],
    step: Float[np.ndarray, "3"],
    change: Float[np.ndarray, "3"],
) -> Float[np.ndarray, "3 3"]:
    """Broyden's rank-one update of a Jacobian after a step and the misses' change over it.

    J₊ = J + (Δr - J·Δx)·Δxᵀ / (Δxᵀ·Δx): the smallest change to J that makes it match the
    secant just taken. Broyden, Math. Comp. 19, 577–593 (1965). A zero step leaves J as it is.
    """
    size = float(step @ step)
    if size == 0:
        return jacobian
    return jacobian + np.outer(change - jacobian @ step, step) / size

import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt_gate.fit_settings import FIT_LARGEST_MOVES, FIT_LOWER, FIT_UPPER


@jaxtyped(typechecker=beartype)
def gauss_newton_step(
    x: Float[np.ndarray, "3"],
    misses: Float[np.ndarray, "3"],
    jacobian: Float[np.ndarray, "3 3"],
) -> tuple[Float[np.ndarray, "3"], bool]:
    """The fit's next variables, and whether the admitted box cut the step short.

    The Gauss–Newton step solves J·Δx = -r in the least-squares sense (numpy's lstsq, so a
    near-singular J gives the smallest step), shrinks it as a whole until no variable moves
    further than FIT_LARGEST_MOVES (a trust region), then clamps it to the box
    (FIT_LOWER–FIT_UPPER, the admitted ranges in the fit's variables).
    """
    step = np.linalg.lstsq(jacobian, -misses, rcond=None)[0]
    largest = float(np.max(np.abs(step) / np.array(FIT_LARGEST_MOVES)))
    if largest > 1:
        step = step / largest
    wanted = x + step
    clamped = np.clip(wanted, np.array(FIT_LOWER), np.array(FIT_UPPER))
    return clamped, bool(np.any(clamped != wanted))

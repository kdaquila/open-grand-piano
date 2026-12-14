import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def mirror_overlaps(points_m: Float[Array, "surface 3"]) -> Float[Array, " surface"]:
    """How far each surface point has passed the y = 0 symmetry plane, in metres.

    g = max(-y, 0). The quarter model holds y only for nodes lying on y = 0
    (drop_model.py); any other node could cross it into the space its mirror image fills,
    and against a round wire it is then pushed further across, with nothing pushing back.
    A penalty ½·k·A·g² on each surface point stands in for the mirror half of the felt.
    A replay of a stalled drop step found nodes 384 µm across, in a false solution of the
    step's equations (2026-12-13).
    """
    return jnp.maximum(-points_m[:, 1], 0.0)

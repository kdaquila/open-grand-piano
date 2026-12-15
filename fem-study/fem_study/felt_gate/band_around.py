from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def band_around(centre: float, share: float) -> tuple[float, float]:
    """The band centre·(1 ± share), as (low, high)."""
    return centre * (1 - share), centre * (1 + share)

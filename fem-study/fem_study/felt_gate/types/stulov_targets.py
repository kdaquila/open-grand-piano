from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class StulovTargets:
    """What Stulov's key 40 drop does at the gate's speed and mass: the gate's targets."""

    # Contact above 1% of the peak force, in seconds.
    contact_s: float
    peak_force_n: float
    max_compression_m: float
    # The rising force's exponent, 10% to 90% of the peak (rising_exponent.py).
    exponent: float
    # The outgoing speed over the arriving one.
    rebound_ratio: float

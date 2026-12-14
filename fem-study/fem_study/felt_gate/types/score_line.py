from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class ScoreLine:
    """One line of the felt gate's scorecard: a measured value against its band.

    gating says whether the gate rests on it (the requirements page's gate table) or it
    is shown only (H1–H3, the instant tangent, R4, the extra exponents).
    """

    name: str
    value: float
    unit: str
    # The reference value (Stulov's), or None where the band has no centre.
    target: float | None
    low: float
    high: float
    gating: bool
    passes: bool
    # Within ±10% of the target (S3's "good" level), or None without a target.
    good: bool | None
    # Where the band comes from, or what the line means.
    note: str

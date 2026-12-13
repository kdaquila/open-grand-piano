import math

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def head_wood_mass(
    length_m: float, thickness_m: float, width_m: float, density_kg_per_m3: float
) -> float:
    """The wooden hammer head's mass, in kg: a block with a half-round striking end.

    m = ρ·W·[(L - R)·2R + π·R²/2], with R half the thickness and L the length from the
    rear face to the crown, as open-grand-piano's model has it (model/string_path.py,
    hammer_mass; the shank's tenon counted as head).
    """
    radius = thickness_m / 2
    area = (length_m - radius) * 2 * radius + math.pi * radius**2 / 2
    return density_kg_per_m3 * width_m * area

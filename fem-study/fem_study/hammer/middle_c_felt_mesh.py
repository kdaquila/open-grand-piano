import math

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.hammer.felt_quarter_mesh import felt_quarter_mesh
from fem_study.materials.middle_c_hammer import (
    FELT_LENGTH_M,
    FELT_THICKNESS_M,
    HEAD_THICKNESS_M,
    HEAD_WIDTH_M,
)
from fem_study.mesh.types.wire_mesh import WireMesh


@jaxtyped(typechecker=beartype)
def middle_c_felt_mesh(
    arc_elements: int,
    leg_elements: int,
    thickness_elements: int,
    width_elements: int,
    width_grading: float,
) -> WireMesh:
    """A quarter of middle C's hammer felt, meshed (felt_quarter_mesh.py).

    The head is open-grand-piano's (materials/middle_c_hammer.py): a half-round end of
    radius R = 4.75 mm, felt F = 9.5 mm thick, legs (L - π(R + F/2))/2 long down each side
    (the felt strip's middle is its cut length L), and half the head's width.
    """
    radius = HEAD_THICKNESS_M / 2
    leg = (FELT_LENGTH_M - math.pi * (radius + FELT_THICKNESS_M / 2)) / 2
    return felt_quarter_mesh(
        radius,
        FELT_THICKNESS_M,
        leg,
        HEAD_WIDTH_M / 2,
        arc_elements,
        leg_elements,
        thickness_elements,
        width_elements,
        width_grading,
    )

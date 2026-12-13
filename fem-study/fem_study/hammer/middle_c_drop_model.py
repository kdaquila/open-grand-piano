import math

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.drop_model import drop_model
from fem_study.hammer.felt_quarter_mesh import felt_quarter_mesh
from fem_study.hammer.types.drop_model import DropModel
from fem_study.materials.hammer_felt import DENSITY_KG_PER_M3
from fem_study.materials.middle_c_hammer import (
    FELT_LENGTH_M,
    FELT_THICKNESS_M,
    HEAD_THICKNESS_M,
    HEAD_WIDTH_M,
)


@jaxtyped(typechecker=beartype)
def middle_c_drop_model(
    law: FeltLaw,
    hammer_mass_kg: float,
    arc_elements: int,
    leg_elements: int,
    thickness_elements: int,
    width_elements: int,
    width_grading: float,
    penalty_pa_per_m: float,
    face_radius_m: float,
) -> DropModel:
    """Middle C's hammer felt, a quarter of it meshed, ready to press or drop on a face.

    The head is open-grand-piano's (materials/middle_c_hammer.py): a half-round end of
    radius R = 4.75 mm, felt F = 9.5 mm thick, legs (L - π(R + F/2))/2 long down each side
    (the felt strip's middle is its cut length L), and as wide as the head. hammer_mass_kg
    is the whole hammer's moving mass; the quarter carries a quarter of it. The crown's top
    sits at R + F, which is where the face goes. face_radius_m picks the face: 0 for flat,
    else a round wire along the string (face_overlaps.py); width_grading packs the mesh
    towards the head's middle, under the wire (felt_quarter_mesh.py).
    """
    radius = HEAD_THICKNESS_M / 2
    leg = (FELT_LENGTH_M - math.pi * (radius + FELT_THICKNESS_M / 2)) / 2
    mesh = felt_quarter_mesh(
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
    return drop_model(
        mesh,
        radius,
        FELT_THICKNESS_M,
        law,
        DENSITY_KG_PER_M3,
        hammer_mass_kg / 4,
        penalty_pa_per_m,
        face_radius_m,
    )

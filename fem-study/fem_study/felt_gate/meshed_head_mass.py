import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import MESH, WIDTH_GRADING
from fem_study.hammer.head_wood_mass import head_wood_mass
from fem_study.hammer.middle_c_felt_mesh import middle_c_felt_mesh
from fem_study.materials.middle_c_hammer import (
    HEAD_LENGTH_M,
    HEAD_THICKNESS_M,
    HEAD_WIDTH_M,
    MAPLE_DENSITY_KG_PER_M3,
)
from fem_study.solid.lumped_masses import lumped_masses


@jaxtyped(typechecker=beartype)
def meshed_head_mass(felt_density_kg_per_m3: float) -> float:
    """Middle C's whole head as the gate meshes it, in kg: the maple head and the felt.

    The felt's mass is the gate mesh's (4 × its quarter's lumped masses); the maple head's
    is from its geometry (hammer/head_wood_mass.py). H4 holds it within 10% of measured
    hammers (the requirements page). At 1000 kg/m³ it matches open-grand-piano's design,
    8.41 g (model/string_path.py, hammer_mass).
    """
    felt = 4 * float(
        np.sum(lumped_masses(middle_c_felt_mesh(*MESH, WIDTH_GRADING), felt_density_kg_per_m3))
    )
    wood = head_wood_mass(HEAD_LENGTH_M, HEAD_THICKNESS_M, HEAD_WIDTH_M, MAPLE_DENSITY_KG_PER_M3)
    return felt + wood

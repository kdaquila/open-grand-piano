from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.solid.displacement_gradients import displacement_gradients
from fem_study.solid.green_lagrange_strain import green_lagrange_strain
from fem_study.solid.types.reference_geometry import ReferenceGeometry


@jaxtyped(typechecker=beartype)
def felt_point_strains(
    displacements_m: Float[Array, "nodes 3"], geometry: ReferenceGeometry
) -> Float[Array, "elements points 3 3"]:
    """The felt's Green–Lagrange strain E at every Gauss point (no unit).

    Used after each time step converges: for the squeeze stress the next step's damper
    starts from (squeeze_pk2_stress.py, carried_stresses.py) and for the damper's work
    over the step (damper_step_work.py).
    """
    return green_lagrange_strain(displacement_gradients(displacements_m, geometry))

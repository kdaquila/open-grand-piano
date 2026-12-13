import dataclasses

import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import (
    MESH,
    PENALTY_PA_PER_M,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
)
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.press_curve import press_curve
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def wire_over_flat(law: FeltLaw, travel_m: float) -> float:
    """R4: the 1 mm wire's force over the flat face's, both pressed slowly to travel_m.

    Pressed at strike stiffness: E_d scaled by 1 - γ, about what the felt's memory leaves
    of its squeeze stiffness over a strike (the plan, Current state), so the rate-free
    sideways moduli weigh as they do in the drop. On the gate's mesh, in five travels up
    to travel_m (hammer/press_curve.py); about two minutes. Stulov measured about 1.
    """
    soft = dataclasses.replace(
        law, instant_modulus_pa=law.instant_modulus_pa * (1 - law.hereditary_amplitude)
    )
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    travels = np.linspace(travel_m / 5, travel_m, 5)
    forces = []
    for radius in (0.0, WIRE_RADIUS_M):
        model = middle_c_drop_model(
            soft, hammer.STULOV_MASS_KG, *MESH, WIDTH_GRADING, PENALTY_PA_PER_M, radius
        )
        forces.append(float(press_curve(model, travels, crown, 1e-6)[0][-1]))
    return forces[1] / forces[0]

import jax.numpy as jnp
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.damper_share import damper_share
from fem_study.felt.step_factor import step_factor
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.uniaxial_squeeze_stress import uniaxial_squeeze_stress
from fem_study.felt.uniaxial_squeeze_tangent import uniaxial_squeeze_tangent
from fem_study.felt_gate.gate_drop_settings import (
    BOUND_STRAIN,
    DENSITY_BAND_KG_PER_M3,
    HEAD_MASS_BAND_KG,
    MAPLE_ACROSS_MODULUS_PA,
    SLOW_STRESS_BAND_PA,
    STRIKE_RAMP_S,
    TIME_STEP_S,
)
from fem_study.felt_gate.meshed_head_mass import meshed_head_mass
from fem_study.felt_gate.ramp_stress import ramp_stress
from fem_study.felt_gate.score_line import score_line
from fem_study.felt_gate.strike_ramp_stress import strike_ramp_stress
from fem_study.felt_gate.types.score_line import ScoreLine


@jaxtyped(typechecker=beartype)
def material_scores(law: FeltLaw, density_kg_per_m3: float) -> list[ScoreLine]:
    """The lines read from the law alone, no drop needed: H4 gated, H1–H3 shown.

    At 5% strain (about the crown's squeeze at the gate's peak), squeezed along one axis
    with free sides: H1, the slow-press nominal stress (felt/uniaxial_squeeze_stress.py);
    H2, the stress after a strike-rate squeeze to 5% over 0.85 ms (ramp_stress.py),
    against felt pads' law (E_d 5–60 MPa, p 1.5–2.5, γ 0.99, τ₀ 20 µs; Kartofelev and
    Stulov 2014) put through the same squeeze (strike_ramp_stress.py), 10× either way;
    H3, the slow tangent dσ/dc (felt/uniaxial_squeeze_tangent.py) against soft maple across
    the grain: the material's own stiffness (the owner's choice, 2026-12-13). The
    Kelvin–Voigt law has no instant modulus (a sudden squeeze meets unbounded stress), and
    the step tangent a·dσ/dc the solver steps through grows as 1/Δt (a = 1 + τ_d/Δt,
    felt/step_factor.py), so it is shown in the line's note, as the solver's cost.
    H4: the density, and the whole head's mass.
    """
    e = BOUND_STRAIN
    slow = float(uniaxial_squeeze_stress(jnp.asarray(e), law))
    ramp = ramp_stress(law, e, STRIKE_RAMP_S)
    pads_low = strike_ramp_stress(5e6, 2.5, 0.99, 20e-6, e, STRIKE_RAMP_S)
    pads_high = strike_ramp_stress(60e6, 1.5, 0.99, 20e-6, e, STRIKE_RAMP_S)
    tangent = uniaxial_squeeze_tangent(e, law)
    step_tangent = step_factor(damper_share(law, TIME_STEP_S)) * tangent
    mpa = 1e-6
    low_head, high_head = HEAD_MASS_BAND_KG
    return [
        score_line(
            "H4 felt density",
            density_kg_per_m3,
            "kg/m³",
            None,
            DENSITY_BAND_KG_PER_M3,
            True,
            "pads 1000 (Stulov); about 510 from the fibre fraction",
        ),
        score_line(
            "H4 head mass",
            meshed_head_mass(density_kg_per_m3) * 1e3,
            "g",
            None,
            (low_head * 1e3, high_head * 1e3),
            True,
            "maple and felt; measured 8.27–8.71 g, ±10%",
        ),
        score_line(
            "H1 slow stress at 5%",
            slow * mpa,
            "MPa",
            None,
            (SLOW_STRESS_BAND_PA[0] * mpa, SLOW_STRESS_BAND_PA[1] * mpa),
            False,
            "measured felt 0.02–0.1 MPa, 10× either way",
        ),
        score_line(
            "H2 strike-rate stress at 5%",
            ramp * mpa,
            "MPa",
            None,
            (pads_low / 10 * mpa, pads_high * 10 * mpa),
            False,
            "felt pads' law through the same squeeze, 10× either way",
        ),
        score_line(
            "H3 relaxed tangent at 5%",
            tangent * mpa,
            "MPa",
            None,
            (0.0, MAPLE_ACROSS_MODULUS_PA * mpa),
            False,
            f"below soft maple across the grain; at the gate's step {step_tangent * mpa:.3g} MPa",
        ),
    ]

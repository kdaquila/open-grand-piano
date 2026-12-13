from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import (
    BOUND_STRAIN,
    DENSITY_BAND_KG_PER_M3,
    HEAD_MASS_BAND_KG,
    MAPLE_ACROSS_MODULUS_PA,
    SLOW_STRESS_BAND_PA,
    STRIKE_RAMP_S,
)
from fem_study.felt_gate.meshed_head_mass import meshed_head_mass
from fem_study.felt_gate.score_line import score_line
from fem_study.felt_gate.strike_ramp_stress import strike_ramp_stress
from fem_study.felt_gate.types.score_line import ScoreLine


@jaxtyped(typechecker=beartype)
def material_scores(law: FeltLaw, density_kg_per_m3: float) -> list[ScoreLine]:
    """The lines read from the law alone, no drop needed: H4 gated, H1–H3 shown.

    At 5% strain (about the crown's squeeze at the gate's peak): H1, the slow-press stress
    (1 - γ)·E_d·εⁿ; H2, the stress after a strike-rate squeeze to 5% over 0.85 ms
    (strike_ramp_stress.py), against felt pads' law (E_d 5–60 MPa, p 1.5–2.5, γ 0.99,
    τ₀ 20 µs; Kartofelev and Stulov 2014) put through the same squeeze, 10× either way;
    H3, the instant tangent n·E_d·εⁿ⁻¹ against soft maple across the grain, which is also
    the stiffness the solver steps through. H4: the density, and the whole head's mass.
    """
    e, n, gamma = BOUND_STRAIN, law.exponent, law.hereditary_amplitude
    slow = (1 - gamma) * law.instant_modulus_pa * e**n
    ramp = strike_ramp_stress(
        law.instant_modulus_pa, n, gamma, law.relaxation_time_s, e, STRIKE_RAMP_S
    )
    pads_low = strike_ramp_stress(5e6, 2.5, 0.99, 20e-6, e, STRIKE_RAMP_S)
    pads_high = strike_ramp_stress(60e6, 1.5, 0.99, 20e-6, e, STRIKE_RAMP_S)
    tangent = n * law.instant_modulus_pa * e ** (n - 1)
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
            "H3 instant tangent at 5%",
            tangent * mpa,
            "MPa",
            None,
            (0.0, MAPLE_ACROSS_MODULUS_PA * mpa),
            False,
            "below soft maple across the grain; also the solver's stiffest",
        ),
    ]

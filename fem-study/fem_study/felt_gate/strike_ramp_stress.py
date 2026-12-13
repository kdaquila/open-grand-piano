import math

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def strike_ramp_stress(
    instant_modulus_pa: float,
    exponent: float,
    hereditary_amplitude: float,
    relaxation_time_s: float,
    strain: float,
    duration_s: float,
) -> float:
    """Stulov's hereditary stress after squeezing at a steady rate to strain, in pascals.

    σ = (1 - γ)·q + H with q = E_d·εⁿ and τ₀·dH/dt + H = γ·τ₀·dq/dt, the strain rising in a
    straight line from 0 over duration_s, stepped with the felt law's exact update
    (felt/updated_memory.py) in 10,000 steps. Compares laws like for like at strike rate
    (H2): their instant stresses E_d·εⁿ alone aren't comparable when their γ and τ₀ differ.
    Source: Kartofelev and Stulov, Acta Mech. 225 (2014), eqs. (2)–(3).
    """
    steps = 10_000
    dt = duration_s / steps
    decay = math.exp(-dt / relaxation_time_s)
    half = math.exp(-dt / (2 * relaxation_time_s))
    memory, before = 0.0, 0.0
    for step in range(1, steps + 1):
        now = instant_modulus_pa * (strain * step / steps) ** exponent
        memory = decay * memory + hereditary_amplitude * half * (now - before)
        before = now
    return (1 - hereditary_amplitude) * before + memory

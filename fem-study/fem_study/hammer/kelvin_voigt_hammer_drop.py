import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.types.stulov_hammer import StulovHammer


@jaxtyped(typechecker=beartype)
def kelvin_voigt_hammer_drop(
    hammer: StulovHammer, velocity_m_per_s: float, time_step_s: float
) -> tuple[Float[np.ndarray, " steps"], Float[np.ndarray, " steps"], Float[np.ndarray, " steps"]]:
    """Stulov's hammer with its law's τ₀ → 0 limit, striking a rigid face: t (s), u (m), F (N).

    F = (1 - ε)·F₀·uᵖ + ε·τ₀·F₀·d(uᵖ)/dt, u in millimetres: the felt law's Kelvin–Voigt
    form (felt/types/felt_law.py) for the whole hammer, its rate stepped by backward
    Euler as the meshed felt's is (felt/carried_stresses.py), the mass by velocity Verlet
    as in stulov_hammer_drop.py. The face can't pull, so F ≥ 0. Runs until the felt lets
    go (the force falls to zero while the hammer moves away).
    Sources: Stulov, Acta Acust. 91 (2005), eqs. 6–8; Chabassier, Chaigne and Joly,
    ESAIM: M2AN 48 (2014), eq. (4.6).
    """
    eps, f0 = hammer.hereditary_amplitude, hammer.stiffness_n_per_mm_p
    spring = (1 - eps) * f0
    damper = eps * hammer.relaxation_time_s * f0 / time_step_s
    u, v, power, force = 0.0, velocity_m_per_s, 0.0, 0.0
    times, compressions, forces = [0.0], [0.0], [0.0]
    while len(times) < 10_000_000:
        u_next = u + v * time_step_s - 0.5 * force / hammer.mass_kg * time_step_s**2
        power_next = max(u_next * 1e3, 0.0) ** hammer.exponent
        pushed = spring * power_next + damper * (power_next - power)
        force_next = max(pushed, 0.0) if u_next > 0 else 0.0
        v -= 0.5 * (force + force_next) / hammer.mass_kg * time_step_s
        u, power, force = u_next, power_next, force_next
        times.append(times[-1] + time_step_s)
        compressions.append(u)
        forces.append(force)
        if force == 0.0 and v < 0:
            break
    return np.array(times), np.array(compressions), np.array(forces)

import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.felt_energy_density import felt_energy_density
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def step_energy_density(
    strains: Float[Array, "*points 3 3"],
    carried_pa: Float[Array, "*points 3 3"],
    law: FeltLaw,
    factor: float,
) -> Float[Array, "*points"]:
    """The felt's energy-like potential per unit of slack volume for one time step, in J/m³.

    Within one step the felt acts as an elastic material whose potential is
        Π = a·W(E) - B : E,
    W the spring's energy (felt_energy_density.py), a = 1 + r the step factor
    (step_factor.py) and B = r·Sₙ the carried stress (carried_stresses.py), r = τ_d/Δt. So
    ∂Π/∂E = S(Eₙ₊₁) + r·(S(Eₙ₊₁) - Sₙ): the Kelvin–Voigt stress S + τ_d·dS/dt with its
    rate stepped by backward Euler, on the whole energy, nothing left rate-free. Up to a
    constant, Π is W plus r·[W(E) - W(Eₙ) - Sₙ : (E - Eₙ)], Ortiz and Stainier's step
    potential: convex, and the damper's work r·(Sₙ₊₁ - Sₙ) : (Eₙ₊₁ - Eₙ) never negative,
    wherever W is convex in E along the step. That isn't given by the form (a nonlinear
    strain's viscosity can make the step non-convex: Mielke, Ortner and Şengül, SIAM J.
    Math. Anal. 46, 2014), so the admission checks it (tests/felt/). B is paired with E,
    as Simo (1987) does, so it acts like a real stress held fixed. The forces are -∂Π/∂u
    and the stiffness its Hessian.
    Sources: Ortiz and Stainier, CMAME 171 (1999); Simo, CMAME 60 (1987); Chabassier,
    Chaigne and Joly, ESAIM: M2AN 48 (2014), eqs. (4.6) and (4.12), for the 1D law and its
    energy balance.
    """
    spring = factor * felt_energy_density(strains, law)
    return spring - jnp.sum(carried_pa * strains, axis=(-2, -1))

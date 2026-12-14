import math


def winkler_instant_modulus(
    stiffness_n_per_mm_p: float,
    hammer_exponent: float,
    crown_radius_m: float,
    felt_thickness_m: float,
    head_width_m: float,
    column_integral: float,
) -> float:
    """The felt's E_d, in pascals, that makes a pressed crown match a whole-hammer F₀.

    Treat the felt as independent columns through its thickness T (a Winkler foundation,
    fair for a felt law with Poisson's ratio 0). A cylindrical crown of radius R, as wide
    as the head (W), pressed flat by δ, squeezes the column at x from its middle by
    c(x) ≈ (δ - x²/2R)/T, over a patch of half-width a = √(2Rδ). With stress E_d·cⁿ,
        F = W·∫ E_d·c(x)ⁿ dx = E_d·W·T⁻ⁿ·2√(2R)·I_n·δ^(n + 1/2),
    so the hammer's exponent is p = n + 1/2 and, matching F₀·(δ in mm)ᵖ,
        E_d = F₀·(10³)ᵖ / (W·T⁻ⁿ·2√(2R)·I_n),
    with I_n from column_integral.py. Only an estimate: it ignores shear between the
    columns and the crown's curvature through the thickness; the meshed hammer checks it.
    Source: our own estimate; Stulov's law, Acta Acust. 91, 1086–1097 (2005), eq. (6).
    """
    n = hammer_exponent - 0.5
    per_metre = stiffness_n_per_mm_p * 1e3**hammer_exponent
    shape = head_width_m * felt_thickness_m**-n * 2 * math.sqrt(2 * crown_radius_m)
    return per_metre / (shape * column_integral)

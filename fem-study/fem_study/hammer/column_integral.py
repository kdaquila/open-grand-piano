import math


def column_integral(exponent: float) -> float:
    """I_n = ∫₀¹ (1 - s²)ⁿ ds, the shape factor of a pressed crown's contact force.

    I_n = √π·Γ(n + 1) / (2·Γ(n + 3/2)), a Beta function, dimensionless: 1 at n = 0, 2/3 at
    n = 1, and falling slowly as n grows (about 0.40 at n = 3.8).
    Source: Abramowitz and Stegun, Handbook of Mathematical Functions (1964), 6.2.1, with
    s² = t.
    """
    return math.sqrt(math.pi) * math.gamma(exponent + 1) / (2 * math.gamma(exponent + 1.5))

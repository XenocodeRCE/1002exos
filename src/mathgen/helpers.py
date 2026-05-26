"""Helper functions callable from template formulas and Jinja2 text.

All functions that require randomness accept an optional ``rng`` parameter
(a ``random.Random`` instance) to ensure reproducibility when a seed is used.
When called from Jinja2 text (display-only context), ``rng`` is omitted and a
fresh ``random.Random()`` is used — but randomness in text is discouraged; all
random values should be resolved in the ``params`` / ``derived`` sections.
"""

from __future__ import annotations

import math
import random as _random_module
from fractions import Fraction


# ---------------------------------------------------------------------------
# Ordinal / linguistic helpers
# ---------------------------------------------------------------------------

_ORDINALS_FR: dict[int, str] = {
    2: "moitié",
    3: "tiers",
    4: "quart",
}


def ordinal_fr(n: int) -> str:
    """Return the French ordinal fraction name for *n*.

    Examples::

        ordinal_fr(2) -> 'moitié'
        ordinal_fr(3) -> 'tiers'
        ordinal_fr(4) -> 'quart'
        ordinal_fr(5) -> 'cinquième'
        ordinal_fr(10) -> 'dixième'
    """
    if n in _ORDINALS_FR:
        return _ORDINALS_FR[n]
    _SUFFIXES = {
        5: "cinquième",
        6: "sixième",
        7: "septième",
        8: "huitième",
        9: "neuvième",
        10: "dixième",
    }
    if n in _SUFFIXES:
        return _SUFFIXES[n]
    return f"{n}ème"


# ---------------------------------------------------------------------------
# Fraction helpers
# ---------------------------------------------------------------------------

def frac_latex(num: int, den: int) -> str:
    """Return a LaTeX fraction string, simplified if den==1.

    Examples::

        frac_latex(1, 2) -> '\\frac{1}{2}'
        frac_latex(4, 1) -> '4'
        frac_latex(6, 4) -> '\\frac{3}{2}'  (auto-simplified)
    """
    if den == 0:
        raise ValueError("frac_latex: denominator cannot be zero")
    f = Fraction(num, den)
    if f.denominator == 1:
        return str(f.numerator)
    return rf"\frac{{{f.numerator}}}{{{f.denominator}}}"


def simplify_frac(num: int, den: int) -> tuple[int, int]:
    """Return the simplified (numerator, denominator) of num/den.

    Examples::

        simplify_frac(6, 4) -> (3, 2)
        simplify_frac(5, 10) -> (1, 2)
    """
    if den == 0:
        raise ValueError("simplify_frac: denominator cannot be zero")
    f = Fraction(num, den)
    return f.numerator, f.denominator


# ---------------------------------------------------------------------------
# Arithmetic helpers
# ---------------------------------------------------------------------------

def pgcd(a: int, b: int) -> int:
    """Greatest common divisor of *a* and *b* (both > 0)."""
    return math.gcd(a, b)


def ppcm(a: int, b: int) -> int:
    """Least common multiple of *a* and *b* (both > 0)."""
    return math.lcm(a, b)


def round_to(x: float, decimals: int) -> float:
    """Round *x* to *decimals* decimal places."""
    return round(x, decimals)


def sqrt_latex(n: int) -> str:
    """Simplify √n and return a LaTeX string.

    Extracts the largest perfect-square factor.

    Examples::

        sqrt_latex(4)  -> '2'
        sqrt_latex(9)  -> '3'
        sqrt_latex(12) -> '2\\\\sqrt{3}'
        sqrt_latex(48) -> '4\\\\sqrt{3}'
        sqrt_latex(7)  -> '\\\\sqrt{7}'
    """
    if n < 0:
        raise ValueError("sqrt_latex: n must be non-negative")
    if n == 0:
        return "0"
    # Find the largest perfect-square factor
    a = 1
    remainder = n
    i = 2
    while i * i <= remainder:
        while remainder % (i * i) == 0:
            a *= i
            remainder //= i * i
        i += 1
    if remainder == 1:
        return str(a)
    if a == 1:
        return rf"\sqrt{{{n}}}"
    return rf"{a}\sqrt{{{remainder}}}"


# ---------------------------------------------------------------------------
# Random list helpers
# ---------------------------------------------------------------------------

def random_list(
    size: int,
    min_val: int,
    max_val: int,
    sorted: bool = False,
    rng: _random_module.Random | None = None,
) -> list[int]:
    """Generate a list of *size* random integers in [min_val, max_val].

    Uses *rng* for reproducibility.  Duplicates are allowed unless the
    caller adds a constraint ``len(set(values)) == size``.
    """
    _rng = rng or _random_module.Random()
    values = [_rng.randint(min_val, max_val) for _ in range(size)]
    if sorted:
        values.sort()
    return values


# ---------------------------------------------------------------------------
# Statistical helpers
# ---------------------------------------------------------------------------

def median(values: list[int | float]) -> float:
    """Return the median of a non-empty list."""
    if not values:
        raise ValueError("median: list must not be empty")
    s = list(values)
    s.sort()
    n = len(s)
    mid = n // 2
    if n % 2 == 0:
        return (s[mid - 1] + s[mid]) / 2
    return float(s[mid])


def mean(values: list[int | float]) -> float:
    """Return the arithmetic mean of a non-empty list."""
    if not values:
        raise ValueError("mean: list must not be empty")
    return sum(values) / len(values)

"""Tests for helper functions."""

import pytest
from mathgen.helpers import (
    frac_latex,
    mean,
    median,
    ordinal_fr,
    pgcd,
    ppcm,
    random_list,
    round_to,
    simplify_frac,
    sqrt_latex,
)
import random


# ---------------------------------------------------------------------------
# ordinal_fr
# ---------------------------------------------------------------------------

def test_ordinal_fr_known():
    assert ordinal_fr(2) == "moitié"
    assert ordinal_fr(3) == "tiers"
    assert ordinal_fr(4) == "quart"
    assert ordinal_fr(5) == "cinquième"
    assert ordinal_fr(10) == "dixième"


def test_ordinal_fr_generic():
    assert ordinal_fr(11) == "11ème"


# ---------------------------------------------------------------------------
# frac_latex
# ---------------------------------------------------------------------------

def test_frac_latex_proper():
    assert frac_latex(1, 2) == r"\frac{1}{2}"


def test_frac_latex_whole():
    assert frac_latex(4, 1) == "4"
    assert frac_latex(6, 3) == "2"


def test_frac_latex_simplifies():
    assert frac_latex(6, 4) == r"\frac{3}{2}"


def test_frac_latex_zero_denom():
    with pytest.raises(ValueError):
        frac_latex(1, 0)


# ---------------------------------------------------------------------------
# simplify_frac
# ---------------------------------------------------------------------------

def test_simplify_frac():
    assert simplify_frac(6, 4) == (3, 2)
    assert simplify_frac(5, 10) == (1, 2)
    assert simplify_frac(7, 7) == (1, 1)


# ---------------------------------------------------------------------------
# pgcd / ppcm
# ---------------------------------------------------------------------------

def test_pgcd():
    assert pgcd(12, 8) == 4
    assert pgcd(7, 5) == 1


def test_ppcm():
    assert ppcm(4, 6) == 12
    assert ppcm(5, 7) == 35


# ---------------------------------------------------------------------------
# sqrt_latex
# ---------------------------------------------------------------------------

def test_sqrt_latex_perfect_square():
    assert sqrt_latex(4) == "2"
    assert sqrt_latex(9) == "3"
    assert sqrt_latex(1) == "1"


def test_sqrt_latex_simplifies():
    assert sqrt_latex(12) == r"2\sqrt{3}"
    assert sqrt_latex(48) == r"4\sqrt{3}"


def test_sqrt_latex_prime():
    assert sqrt_latex(7) == r"\sqrt{7}"


def test_sqrt_latex_zero():
    assert sqrt_latex(0) == "0"


# ---------------------------------------------------------------------------
# random_list
# ---------------------------------------------------------------------------

def test_random_list_length():
    lst = random_list(5, 1, 10, rng=random.Random(0))
    assert len(lst) == 5


def test_random_list_bounds():
    lst = random_list(100, 3, 7, rng=random.Random(0))
    assert all(3 <= v <= 7 for v in lst)


def test_random_list_sorted():
    lst = random_list(5, 1, 20, sorted=True, rng=random.Random(0))
    assert lst == list(__import__("builtins").sorted(lst))


def test_random_list_reproducible():
    lst1 = random_list(5, 1, 100, rng=random.Random(42))
    lst2 = random_list(5, 1, 100, rng=random.Random(42))
    assert lst1 == lst2


# ---------------------------------------------------------------------------
# median
# ---------------------------------------------------------------------------

def test_median_odd():
    assert median([3, 1, 4, 1, 5]) == 3.0


def test_median_even():
    assert median([1, 2, 3, 4]) == 2.5


def test_median_single():
    assert median([7]) == 7.0


def test_median_empty():
    with pytest.raises(ValueError):
        median([])


# ---------------------------------------------------------------------------
# mean
# ---------------------------------------------------------------------------

def test_mean():
    assert mean([1, 2, 3, 4, 5]) == 3.0


def test_mean_empty():
    with pytest.raises(ValueError):
        mean([])


# ---------------------------------------------------------------------------
# round_to
# ---------------------------------------------------------------------------

def test_round_to():
    assert round_to(3.14159, 2) == 3.14
    assert round_to(2.5, 0) == 2.0  # Python banker's rounding

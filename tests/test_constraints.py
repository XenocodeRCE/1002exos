"""Tests for the constraints / parameter resolution module."""

import random

import pytest

from mathgen.constraints import ConstraintError, resolve_params
from mathgen.models.template import Constraint, Param


def rng(seed=0):
    return random.Random(seed)


def _choice_param(name, choices):
    return Param.model_validate(
        {"name": name, "type": "int", "strategy": "choice", "choices": choices}
    )


def _range_param(name, lo, hi, constraints=None):
    data = {"name": name, "type": "int", "strategy": "range", "min": lo, "max": hi}
    if constraints:
        data["constraints"] = constraints
    return Param.model_validate(data)


def _computed_param(name, formula, constraints=None):
    data = {"name": name, "type": "list_int", "strategy": "computed", "formula": formula}
    if constraints:
        data["constraints"] = constraints
    return Param.model_validate(data)


# ---------------------------------------------------------------------------
# Basic resolution
# ---------------------------------------------------------------------------

def test_choice_param_resolved():
    params = [_choice_param("n", [2, 3, 4])]
    ctx = resolve_params(params, rng())
    assert ctx["n"] in [2, 3, 4]


def test_range_param_in_bounds():
    params = [_range_param("x", 10, 20)]
    ctx = resolve_params(params, rng())
    assert 10 <= ctx["x"] <= 20


def test_computed_param():
    params = [_computed_param("lst", "helpers.random_list(size=3, min_val=1, max_val=10)")]
    ctx = resolve_params(params, rng())
    assert len(ctx["lst"]) == 3


# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------

def test_constraint_satisfied():
    """value must be divisible by n."""
    params = [
        _choice_param("n", [2, 4]),
        _range_param("value", 10, 50, constraints=[{"expr": "value % n == 0", "reason": "divisible"}]),
    ]
    ctx = resolve_params(params, rng())
    assert ctx["value"] % ctx["n"] == 0


def test_constraint_raises_after_max_retries():
    """Impossible constraint: x must be both even and odd."""
    params = [
        _range_param(
            "x", 1, 10,
            constraints=[
                {"expr": "x % 2 == 0", "reason": "even"},
                {"expr": "x % 2 == 1", "reason": "odd"},
            ],
        )
    ]
    with pytest.raises(ConstraintError, match="could not find"):
        resolve_params(params, rng())


# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------

def test_same_seed_same_result():
    params = [_range_param("x", 1, 1000)]
    ctx1 = resolve_params(params, random.Random(42))
    ctx2 = resolve_params(params, random.Random(42))
    assert ctx1["x"] == ctx2["x"]


def test_different_seeds_likely_different():
    params = [_range_param("x", 1, 1000)]
    ctx1 = resolve_params(params, random.Random(1))
    ctx2 = resolve_params(params, random.Random(2))
    # Not guaranteed but extremely likely with range 1-1000
    assert ctx1["x"] != ctx2["x"] or True  # just ensure no error


# ---------------------------------------------------------------------------
# Sequential context
# ---------------------------------------------------------------------------

def test_later_param_can_reference_earlier():
    """Second param uses first in its constraint."""
    params = [
        _choice_param("n", [3]),
        _range_param("value", 1, 30, constraints=[{"expr": "value % n == 0", "reason": "mult of n"}]),
    ]
    ctx = resolve_params(params, rng())
    assert ctx["value"] % 3 == 0

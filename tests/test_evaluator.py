"""Tests for the sandboxed evaluator."""

import random

import pytest

from mathgen.evaluator import EvaluationError, evaluate_constraint, evaluate_formula, render_text


def rng():
    return random.Random(0)


# ---------------------------------------------------------------------------
# evaluate_formula
# ---------------------------------------------------------------------------

def test_simple_arithmetic():
    assert evaluate_formula("2 + 3", {}, rng()) == 5


def test_formula_uses_context():
    assert evaluate_formula("x * 2", {"x": 7}, rng()) == 14


def test_formula_helpers_ordinal():
    result = evaluate_formula("helpers.ordinal_fr(4)", {}, rng())
    assert result == "quart"


def test_formula_helpers_frac_latex():
    result = evaluate_formula("helpers.frac_latex(1, 2)", {}, rng())
    assert result == r"\frac{1}{2}"


def test_formula_blocks_import():
    with pytest.raises(EvaluationError, match="Forbidden|Import"):
        evaluate_formula("__import__('os')", {}, rng())


def test_formula_blocks_forbidden_name():
    with pytest.raises(EvaluationError, match="Forbidden"):
        evaluate_formula("open('file')", {}, rng())


def test_formula_blocks_dunder_attr():
    with pytest.raises(EvaluationError, match="Dunder"):
        evaluate_formula("(1).__class__.__mro__", {}, rng())


def test_formula_syntax_error():
    with pytest.raises(EvaluationError, match="Syntax error"):
        evaluate_formula("2 +* 3", {}, rng())


# ---------------------------------------------------------------------------
# evaluate_constraint
# ---------------------------------------------------------------------------

def test_constraint_true():
    assert evaluate_constraint("x % 2 == 0", {"x": 4}, rng()) is True


def test_constraint_false():
    assert evaluate_constraint("x % 2 == 0", {"x": 3}, rng()) is False


# ---------------------------------------------------------------------------
# render_text
# ---------------------------------------------------------------------------

def test_render_interpolation():
    result = render_text("Bonjour {{ name }}~!", {"name": "Alice"})
    assert result == "Bonjour Alice~!"


def test_render_unknown_variable_raises():
    with pytest.raises(EvaluationError, match="Undefined"):
        render_text("{{ unknown_var }}", {})


def test_render_with_figure_renderer():
    result = render_text(
        'Voir {{ figure("f1") }}.',
        {},
        figure_renderer=lambda fid: f"[FIGURE:{fid}]",
    )
    assert result == "Voir [FIGURE:f1]."

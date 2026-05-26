"""Tests for Pydantic template models."""

import pytest
from pydantic import ValidationError

from mathgen.models.template import (
    Category,
    Constraint,
    Content,
    Derived,
    Figure,
    Level,
    Meta,
    Param,
    ParamStrategy,
    ParamType,
    Template,
)


# ---------------------------------------------------------------------------
# Meta
# ---------------------------------------------------------------------------

def _valid_meta(**overrides) -> dict:
    base = dict(
        id="auto_test",
        name="Test",
        level="3eme",
        theme="numeration",
        category="automatisme",
    )
    base.update(overrides)
    return base


def test_meta_valid():
    m = Meta.model_validate(_valid_meta())
    assert m.id == "auto_test"
    assert m.level == Level.TROISIEME
    assert m.category == Category.AUTOMATISME


def test_meta_id_must_be_snake_case():
    with pytest.raises(ValidationError, match="snake_case"):
        Meta.model_validate(_valid_meta(id="Bad-Id"))


def test_meta_difficulty_range():
    with pytest.raises(ValidationError):
        Meta.model_validate(_valid_meta(difficulty=6))
    with pytest.raises(ValidationError):
        Meta.model_validate(_valid_meta(difficulty=0))


# ---------------------------------------------------------------------------
# Param
# ---------------------------------------------------------------------------

def test_param_choice_valid():
    p = Param.model_validate(
        dict(name="n", type="int", strategy="choice", choices=[2, 3, 4])
    )
    assert p.choices == [2, 3, 4]


def test_param_choice_requires_choices():
    with pytest.raises(ValidationError, match="choices"):
        Param.model_validate(dict(name="n", type="int", strategy="choice"))


def test_param_range_requires_min_max():
    with pytest.raises(ValidationError, match="'min' and 'max'"):
        Param.model_validate(dict(name="n", type="int", strategy="range", min=1))


def test_param_range_max_gt_min():
    with pytest.raises(ValidationError, match="must be >"):
        Param.model_validate(dict(name="n", type="int", strategy="range", min=5, max=3))


def test_param_computed_requires_formula():
    with pytest.raises(ValidationError, match="formula"):
        Param.model_validate(dict(name="n", type="int", strategy="computed"))


def test_param_name_must_be_identifier():
    with pytest.raises(ValidationError, match="identifier"):
        Param.model_validate(
            dict(name="bad-name", type="int", strategy="choice", choices=[1])
        )


# ---------------------------------------------------------------------------
# Content — no Jinja2 control structures
# ---------------------------------------------------------------------------

def test_content_rejects_jinja_control():
    with pytest.raises(ValidationError, match="control structure"):
        Content.model_validate({"text": "{% if x > 0 %}yes{% endif %}"})


def test_content_allows_interpolation():
    c = Content.model_validate({"text": "Bonjour {{ name }}~!"})
    assert "{{ name }}" in c.text


# ---------------------------------------------------------------------------
# Template — duplicate names
# ---------------------------------------------------------------------------

def _minimal_template(**overrides) -> dict:
    base = dict(
        meta=_valid_meta(),
        params=[],
        derived=[],
        statement={"text": "Q", "figures": []},
        answer={"text": "A", "figures": []},
    )
    base.update(overrides)
    return base


def test_template_valid():
    t = Template.model_validate(_minimal_template())
    assert t.meta.id == "auto_test"


def test_template_duplicate_param_names():
    params = [
        {"name": "x", "type": "int", "strategy": "choice", "choices": [1]},
        {"name": "x", "type": "int", "strategy": "choice", "choices": [2]},
    ]
    with pytest.raises(ValidationError, match="Duplicate"):
        Template.model_validate(_minimal_template(params=params))


def test_template_derived_conflicts_with_param():
    params = [{"name": "x", "type": "int", "strategy": "choice", "choices": [1]}]
    derived = [{"name": "x", "formula": "1", "type": "int"}]
    with pytest.raises(ValidationError, match="conflicts"):
        Template.model_validate(_minimal_template(params=params, derived=derived))


def test_template_undeclared_figure_in_statement():
    """Referencing a figure not in statement.figures should raise."""
    with pytest.raises(ValidationError, match="not declared"):
        Template.model_validate(
            _minimal_template(
                statement={"text": '{{ figure("fig1") }}', "figures": []}
            )
        )

"""Tests for the engine (template loading and instantiation)."""

from pathlib import Path

import pytest

from mathgen.engine import TemplateLoadError, instantiate, load_template
from mathgen.models.instance import ExerciseInstance

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


# ---------------------------------------------------------------------------
# load_template
# ---------------------------------------------------------------------------

def test_load_fraction_de():
    t = load_template(TEMPLATES_DIR / "automatismes" / "fraction_de.yaml")
    assert t.meta.id == "auto_fraction_de"
    assert len(t.params) == 2
    assert len(t.derived) == 2


def test_load_nonexistent_raises():
    with pytest.raises(TemplateLoadError, match="not found"):
        load_template("nonexistent.yaml")


def test_load_invalid_yaml(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("meta: {id: bad-id!!!", encoding="utf-8")
    with pytest.raises(TemplateLoadError):
        load_template(bad)


# ---------------------------------------------------------------------------
# instantiate — fraction_de
# ---------------------------------------------------------------------------

def test_instantiate_fraction_de():
    t = load_template(TEMPLATES_DIR / "automatismes" / "fraction_de.yaml")
    inst = instantiate(t, seed=42)
    assert isinstance(inst, ExerciseInstance)
    assert inst.template_id == "auto_fraction_de"
    assert inst.seed == 42
    # Constraint: value % n == 0
    assert inst.params_values["value"] % inst.params_values["n"] == 0
    # Derived: result = value // n
    assert inst.derived_values["result"] == inst.params_values["value"] // inst.params_values["n"]


def test_instantiate_fraction_de_reproducible():
    t = load_template(TEMPLATES_DIR / "automatismes" / "fraction_de.yaml")
    i1 = instantiate(t, seed=7)
    i2 = instantiate(t, seed=7)
    assert i1.params_values == i2.params_values
    assert i1.rendered_statement == i2.rendered_statement


def test_instantiate_different_seeds_different():
    t = load_template(TEMPLATES_DIR / "automatismes" / "fraction_de.yaml")
    results = {instantiate(t, seed=s).params_values["value"] for s in range(20)}
    # Should have more than one distinct value across 20 seeds
    assert len(results) > 1


# ---------------------------------------------------------------------------
# instantiate — mediane
# ---------------------------------------------------------------------------

def test_instantiate_mediane():
    t = load_template(TEMPLATES_DIR / "automatismes" / "mediane.yaml")
    inst = instantiate(t, seed=0)
    notes = inst.params_values["notes"]
    assert len(notes) == 5
    assert len(set(notes)) == 5  # all distinct
    assert inst.derived_values["mediane"] == sorted(notes)[2]


# ---------------------------------------------------------------------------
# instantiate — rendered text contains variable values
# ---------------------------------------------------------------------------

def test_rendered_statement_contains_values():
    t = load_template(TEMPLATES_DIR / "automatismes" / "fraction_de.yaml")
    inst = instantiate(t, seed=0)
    assert str(inst.params_values["value"]) in inst.rendered_statement


# ---------------------------------------------------------------------------
# instantiate — programme_calcul (flowchart figure)
# ---------------------------------------------------------------------------

def test_instantiate_programme_calcul():
    t = load_template(TEMPLATES_DIR / "exercices" / "programme_calcul.yaml")
    inst = instantiate(t, seed=1)
    assert "tikzpicture" in inst.rendered_statement
    # Verify algebraic consistency
    a = inst.params_values["a"]
    x = inst.params_values["x_test"]
    assert inst.derived_values["result_test"] == (x + a) ** 2 - x ** 2
    assert inst.derived_values["coeff"] == 2 * a
    assert inst.derived_values["const"] == a ** 2

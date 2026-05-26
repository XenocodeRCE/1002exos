"""MathGen engine — orchestrates template loading, resolution, and rendering.

Usage
-----
::

    from mathgen.engine import instantiate, load_template

    template = load_template("templates/automatismes/fraction_de.yaml")
    instance = instantiate(template, seed=42)
    print(instance.rendered_statement)
    print(instance.rendered_answer)
"""

from __future__ import annotations

import random as _random_module
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from mathgen.constraints import ConstraintError, resolve_params
from mathgen.evaluator import EvaluationError, evaluate_formula, render_text
from mathgen.models.instance import ExerciseInstance
from mathgen.models.template import Template


# ---------------------------------------------------------------------------
# Template loading
# ---------------------------------------------------------------------------

class TemplateLoadError(Exception):
    """Raised when a YAML file cannot be loaded or fails Pydantic validation."""


def load_template(path: str | Path) -> Template:
    """Load and validate a template YAML file.

    Parameters
    ----------
    path:
        Path to the ``.yaml`` template file.

    Returns
    -------
    Template
        A fully validated :class:`~mathgen.models.template.Template` instance.

    Raises
    ------
    TemplateLoadError
        If the file is missing, malformed YAML, or fails Pydantic validation.
    """
    p = Path(path)
    if not p.exists():
        raise TemplateLoadError(f"Template file not found: {p}")

    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise TemplateLoadError(f"YAML parse error in {p}: {exc}") from exc

    if not isinstance(raw, dict):
        raise TemplateLoadError(f"Template {p} must be a YAML mapping, got {type(raw).__name__}")

    try:
        return Template.model_validate(raw)
    except ValidationError as exc:
        raise TemplateLoadError(
            f"Validation error in {p}:\n{exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Instantiation
# ---------------------------------------------------------------------------

def instantiate(
    template: Template,
    seed: int = 0,
) -> ExerciseInstance:
    """Resolve a template into a concrete exercise instance.

    Parameters
    ----------
    template:
        A validated :class:`~mathgen.models.template.Template`.
    seed:
        Integer seed for reproducibility.  The same seed always produces
        the same instance for a given template.

    Returns
    -------
    ExerciseInstance
        Fully resolved and rendered exercise.

    Raises
    ------
    ConstraintError
        If a param's constraints cannot be satisfied within MAX_RETRIES.
    EvaluationError
        If a formula or Jinja2 template raises an error.
    """
    rng = _random_module.Random(seed)

    # 1. Resolve params
    params_values = resolve_params(template.params, rng)

    # 2. Evaluate derived
    derived_values: dict[str, Any] = {}
    context: dict[str, Any] = dict(params_values)

    for derived in template.derived:
        try:
            value = evaluate_formula(derived.formula, context, rng)
        except EvaluationError as exc:
            raise EvaluationError(
                f"Error evaluating derived {derived.name!r}: {exc}"
            ) from exc
        derived_values[derived.name] = value
        context[derived.name] = value

    # 3. Build figure renderers (lazy import to avoid circular)
    from mathgen.renderer.tikz import render_figure

    def _make_figure_renderer(figures_map: dict[str, Any]) -> "Callable[[str], str]":
        def _renderer(fig_id: str) -> str:
            if fig_id not in figures_map:
                raise EvaluationError(
                    f"figure({fig_id!r}) called in text but figure is not declared"
                )
            fig = figures_map[fig_id]
            # Resolve Jinja2 in figure data values
            resolved_data = _resolve_figure_data(fig.data, context)
            return render_figure(fig.type, resolved_data)
        return _renderer

    # Build figure maps (id → Figure object)
    stmt_figs = {f.id: f for f in template.statement.figures}
    ans_figs = {f.id: f for f in template.answer.figures}

    stmt_renderer = _make_figure_renderer(stmt_figs)
    ans_renderer = _make_figure_renderer(ans_figs)

    # 4. Pre-render all figures to collect their LaTeX
    statement_figures: dict[str, str] = {}
    for fig in template.statement.figures:
        resolved_data = _resolve_figure_data(fig.data, context)
        statement_figures[fig.id] = render_figure(fig.type, resolved_data)

    answer_figures: dict[str, str] = {}
    for fig in template.answer.figures:
        resolved_data = _resolve_figure_data(fig.data, context)
        answer_figures[fig.id] = render_figure(fig.type, resolved_data)

    # 5. Render Jinja2 text
    rendered_statement = render_text(
        template.statement.text, context, figure_renderer=stmt_renderer
    )
    rendered_answer = render_text(
        template.answer.text, context, figure_renderer=ans_renderer
    )

    return ExerciseInstance(
        template_id=template.meta.id,
        seed=seed,
        params_values=params_values,
        derived_values=derived_values,
        rendered_statement=rendered_statement,
        rendered_answer=rendered_answer,
        statement_figures=statement_figures,
        answer_figures=answer_figures,
    )


def _resolve_figure_data(
    data: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    """Recursively resolve Jinja2 strings inside figure data dictionaries."""
    resolved: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str):
            resolved[key] = render_text(value, context)
        elif isinstance(value, dict):
            resolved[key] = _resolve_figure_data(value, context)
        elif isinstance(value, list):
            resolved[key] = [
                render_text(item, context) if isinstance(item, str)
                else _resolve_figure_data(item, context) if isinstance(item, dict)
                else item
                for item in value
            ]
        else:
            resolved[key] = value
    return resolved

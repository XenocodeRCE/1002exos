"""Instance model — a fully-resolved exercise ready for rendering."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExerciseInstance(BaseModel):
    """A MathGen template resolved with concrete parameter values.

    This is the output of :func:`mathgen.engine.instantiate`.
    """

    template_id: str = Field(description="meta.id of the source template")
    seed: int = Field(description="Random seed used to generate this instance")

    # Resolved values
    params_values: dict[str, Any] = Field(
        default_factory=dict,
        description="Resolved param values keyed by param.name",
    )
    derived_values: dict[str, Any] = Field(
        default_factory=dict,
        description="Evaluated derived values keyed by derived.name",
    )

    # Rendered text (Jinja2 → plain string with LaTeX markup)
    rendered_statement: str = Field(default="")
    rendered_answer: str = Field(default="")

    # Figures resolved to TikZ/LaTeX snippets
    statement_figures: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping figure_id → LaTeX/TikZ code for statement figures",
    )
    answer_figures: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping figure_id → LaTeX/TikZ code for answer figures",
    )

    # Full context (params + derived merged) for downstream use
    @property
    def context(self) -> dict[str, Any]:
        return {**self.params_values, **self.derived_values}

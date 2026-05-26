"""Pydantic models for validating MathGen template YAML files."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class Level(str, Enum):
    SIXIEME = "6eme"
    CINQUIEME = "5eme"
    QUATRIEME = "4eme"
    TROISIEME = "3eme"
    SECONDE = "2nde"


class Category(str, Enum):
    AUTOMATISME = "automatisme"
    EXERCICE = "exercice"
    PROBLEME = "probleme"


class ParamType(str, Enum):
    INT = "int"
    FLOAT = "float"
    STR = "str"
    LIST_INT = "list_int"
    LIST_FLOAT = "list_float"
    FRACTION = "Fraction"


class ParamStrategy(str, Enum):
    CHOICE = "choice"
    RANGE = "range"
    COMPUTED = "computed"


class Constraint(BaseModel):
    """A boolean Python expression that must be satisfied by a param value."""

    expr: str = Field(min_length=1, description="Boolean Python expression")
    reason: str = Field(default="", description="Human-readable explanation")


class Param(BaseModel):
    """A single parameter declaration in a template."""

    name: str = Field(min_length=1, description="Python-valid identifier")
    type: ParamType
    description: str = Field(default="")
    strategy: ParamStrategy
    choices: list[Any] | None = Field(default=None)
    min: int | float | None = Field(default=None)
    max: int | float | None = Field(default=None)
    step: int | float = Field(default=1)
    formula: str | None = Field(default=None)
    constraints: list[Constraint] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def name_is_identifier(cls, v: str) -> str:
        if not v.isidentifier():
            raise ValueError(f"param name {v!r} is not a valid Python identifier")
        return v

    @model_validator(mode="after")
    def strategy_fields_present(self) -> "Param":
        if self.strategy == ParamStrategy.CHOICE:
            if not self.choices:
                raise ValueError(
                    f"param {self.name!r}: strategy 'choice' requires non-empty 'choices'"
                )
        elif self.strategy == ParamStrategy.RANGE:
            if self.min is None or self.max is None:
                raise ValueError(
                    f"param {self.name!r}: strategy 'range' requires 'min' and 'max'"
                )
            if self.max <= self.min:
                raise ValueError(
                    f"param {self.name!r}: 'max' ({self.max}) must be > 'min' ({self.min})"
                )
        elif self.strategy == ParamStrategy.COMPUTED:
            if not self.formula:
                raise ValueError(
                    f"param {self.name!r}: strategy 'computed' requires 'formula'"
                )
        return self


class Derived(BaseModel):
    """A deterministic value computed from params and previously declared derived values."""

    name: str = Field(min_length=1)
    formula: str = Field(min_length=1, description="Python expression")
    type: ParamType

    @field_validator("name")
    @classmethod
    def name_is_identifier(cls, v: str) -> str:
        if not v.isidentifier():
            raise ValueError(f"derived name {v!r} is not a valid Python identifier")
        return v


class Figure(BaseModel):
    """A parametric figure embedded in a statement or answer."""

    id: str = Field(min_length=1)
    type: str = Field(min_length=1, description="Figure type key (e.g. 'number_line')")
    data: dict[str, Any] = Field(default_factory=dict)


class Content(BaseModel):
    """Text (Jinja2 + LaTeX) and optional figures for statement or answer."""

    text: str = Field(default="")
    figures: list[Figure] = Field(default_factory=list)

    @model_validator(mode="after")
    def no_control_structures(self) -> "Content":
        """Jinja2 control structures are forbidden; all logic belongs in derived."""
        forbidden = ["{%", "%}"]
        for tok in forbidden:
            if tok in self.text:
                raise ValueError(
                    f"Jinja2 control structure ({tok!r}) found in text. "
                    "Move all logic to 'params' or 'derived' sections."
                )
        return self


class Meta(BaseModel):
    """Descriptive metadata for a template."""

    id: str = Field(min_length=1, description="Unique snake_case identifier")
    version: int = Field(default=1, ge=1)
    name: str = Field(min_length=1)
    level: Level
    theme: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    duration_minutes: int = Field(default=5, ge=1)
    points: float = Field(default=1.0, ge=0.0)
    category: Category
    difficulty: int = Field(default=2, ge=1, le=5)
    source: str = Field(default="")

    @field_validator("id")
    @classmethod
    def id_is_snake_case(cls, v: str) -> str:
        import re
        if not re.match(r"^[a-z][a-z0-9_]*$", v):
            raise ValueError(
                f"meta.id {v!r} must be snake_case (lowercase letters, digits, underscores)"
            )
        return v


class Template(BaseModel):
    """Root model for a MathGen exercise template YAML file."""

    meta: Meta
    params: list[Param] = Field(default_factory=list)
    derived: list[Derived] = Field(default_factory=list)
    statement: Content
    answer: Content

    @model_validator(mode="after")
    def no_duplicate_names(self) -> "Template":
        seen: set[str] = set()
        for p in self.params:
            if p.name in seen:
                raise ValueError(f"Duplicate name {p.name!r} in params")
            seen.add(p.name)
        for d in self.derived:
            if d.name in seen:
                raise ValueError(
                    f"Derived name {d.name!r} conflicts with a param or earlier derived"
                )
            seen.add(d.name)
        return self

    @model_validator(mode="after")
    def figure_ids_consistent(self) -> "Template":
        """Every figure referenced via {{ figure('id') }} in text must be declared."""
        import re

        all_figures: dict[str, set[str]] = {
            "statement": {f.id for f in self.statement.figures},
            "answer": {f.id for f in self.answer.figures},
        }
        pattern = re.compile(r'\bfigure\(["\']([^"\']+)["\']\)')

        for section_name, content in [("statement", self.statement), ("answer", self.answer)]:
            for match in pattern.finditer(content.text):
                fig_id = match.group(1)
                if fig_id not in all_figures[section_name]:
                    raise ValueError(
                        f"{section_name}.text references figure {fig_id!r} "
                        f"which is not declared in {section_name}.figures"
                    )
        return self

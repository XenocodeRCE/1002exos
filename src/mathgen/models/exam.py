"""Exam assembly models — describe how to combine exercise instances into a full exam."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ExamExerciseRef(BaseModel):
    """Reference to a template to include in a part of the exam."""

    template_id: str = Field(description="meta.id of the template to use")
    points: float | None = Field(
        default=None,
        description="Override the template's default points; None = use template default",
    )


class ExamPart(BaseModel):
    """A named section of the exam (e.g. 'Automatismes', 'Exercices')."""

    name: str
    subtitle: str = Field(default="")
    points: float = Field(default=0.0, ge=0.0)
    duration_minutes: int = Field(default=0, ge=0)
    instructions: str = Field(default="")
    exercises: list[ExamExerciseRef] = Field(default_factory=list)


class ExamMeta(BaseModel):
    """Metadata for a full exam."""

    name: str
    level: str = Field(default="3eme")
    total_points: float = Field(default=20.0, ge=0.0)
    duration_minutes: int = Field(default=120, ge=1)
    variants: int = Field(default=1, ge=1, description="Number of distinct subjects to generate")
    seed_base: int = Field(default=0, description="Seed for variant 0; variant i uses seed_base + i")


class Exam(BaseModel):
    """Root model for an exam assembly YAML file."""

    meta: ExamMeta
    parts: list[ExamPart] = Field(default_factory=list)

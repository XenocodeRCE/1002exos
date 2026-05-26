"""Exam assembler — resolves an exam YAML into a list of ExerciseInstances.

An exam YAML (e.g. ``exams/brevet_blanc.yaml``) references templates by
``template_id``.  The assembler discovers template files by scanning the
``templates/`` directory tree, then instantiates each exercise using the
seed formula: ``seed = seed_base + variant_index``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from mathgen.engine import TemplateLoadError, instantiate, load_template
from mathgen.models.exam import Exam, ExamPart
from mathgen.models.instance import ExerciseInstance
from mathgen.models.template import Template


class AssemblyError(Exception):
    """Raised when the exam cannot be assembled (missing template, etc.)."""


# ---------------------------------------------------------------------------
# Index of available templates
# ---------------------------------------------------------------------------

def build_template_index(templates_root: str | Path) -> dict[str, Path]:
    """Walk *templates_root* and return a mapping ``{template_id: path}``."""
    root = Path(templates_root)
    index: dict[str, Path] = {}
    for yaml_path in root.rglob("*.yaml"):
        if yaml_path.stem.startswith("_"):
            continue  # skip schema/guide files
        try:
            raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("meta"), dict):
                tid = raw["meta"].get("id")
                if tid:
                    index[tid] = yaml_path
        except Exception:
            pass  # skip malformed files silently
    return index


# ---------------------------------------------------------------------------
# Assembled exam
# ---------------------------------------------------------------------------

@dataclass
class AssembledPart:
    """One assembled part of an exam."""
    meta: ExamPart
    exercises: list[ExerciseInstance] = field(default_factory=list)


@dataclass
class AssembledExam:
    """The result of assembling one variant of an exam."""
    exam: Exam
    variant: int
    seed: int
    parts: list[AssembledPart] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Main assembly function
# ---------------------------------------------------------------------------

def load_exam(path: str | Path) -> Exam:
    """Load and validate an exam assembly YAML."""
    p = Path(path)
    if not p.exists():
        raise AssemblyError(f"Exam file not found: {p}")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise AssemblyError(f"YAML parse error in {p}: {exc}") from exc
    try:
        return Exam.model_validate(raw)
    except ValidationError as exc:
        raise AssemblyError(f"Validation error in {p}:\n{exc}") from exc


def assemble_exam(
    exam: Exam,
    templates_root: str | Path,
    variant: int = 0,
) -> AssembledExam:
    """Instantiate all exercises for a single variant of *exam*.

    Parameters
    ----------
    exam:
        Validated :class:`~mathgen.models.exam.Exam`.
    templates_root:
        Directory containing the template YAML files.
    variant:
        Variant index (0-based).  The seed used is ``exam.meta.seed_base + variant``.

    Returns
    -------
    AssembledExam
    """
    if variant >= exam.meta.variants:
        raise AssemblyError(
            f"Variant {variant} requested but exam defines only "
            f"{exam.meta.variants} variant(s)"
        )

    seed = exam.meta.seed_base + variant
    index = build_template_index(templates_root)

    assembled_parts: list[AssembledPart] = []

    for part in exam.parts:
        assembled_exercises: list[ExerciseInstance] = []
        for ref in part.exercises:
            if ref.template_id not in index:
                raise AssemblyError(
                    f"Template {ref.template_id!r} not found in {templates_root}. "
                    f"Available ids: {sorted(index)}"
                )
            try:
                template = load_template(index[ref.template_id])
            except TemplateLoadError as exc:
                raise AssemblyError(
                    f"Failed to load template {ref.template_id!r}: {exc}"
                ) from exc

            # Use a deterministic per-exercise seed derived from the variant seed
            # so adding exercises doesn't change existing ones
            exercise_seed = seed + hash(ref.template_id) % (2**31)
            instance = instantiate(template, seed=exercise_seed)
            assembled_exercises.append(instance)

        assembled_parts.append(
            AssembledPart(meta=part, exercises=assembled_exercises)
        )

    return AssembledExam(
        exam=exam,
        variant=variant,
        seed=seed,
        parts=assembled_parts,
    )


def assemble_all_variants(
    exam: Exam,
    templates_root: str | Path,
) -> list[AssembledExam]:
    """Assemble all variants defined in *exam*."""
    return [
        assemble_exam(exam, templates_root, variant=i)
        for i in range(exam.meta.variants)
    ]

"""Builder — generate an Exam object from a programme YAML + page count.

Usage
-----
    programme = load_programme("programmes/4eme.yaml")
    exam = build_exam_from_programme(programme, n_questions=16, seed=42)
    # exam is a standard Exam that can be fed into assemble_exam()
"""

from __future__ import annotations

import random
from pathlib import Path

import yaml
from pydantic import ValidationError

from mathgen.models.exam import Exam, ExamExerciseRef, ExamMeta, ExamPart
from mathgen.models.programme import Programme


class BuildError(Exception):
    """Raised when building fails (missing programme file, bad YAML, etc.)."""


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------

def load_programme(path: str | Path) -> Programme:
    """Load and validate a programme YAML file."""
    p = Path(path)
    if not p.exists():
        raise BuildError(f"Programme file not found: {p}")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise BuildError(f"YAML parse error in {p}: {exc}") from exc
    try:
        return Programme.model_validate(raw)
    except ValidationError as exc:
        raise BuildError(f"Validation error in {p}:\n{exc}") from exc


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_exam_from_programme(
    programme: Programme,
    n_questions: int,
    seed: int = 0,
) -> Exam:
    """Sample *n_questions* templates from *programme* and return an :class:`Exam`.

    Sampling is without replacement when possible.  When more questions are
    requested than there are distinct templates, the pool is reshuffled and
    reused so every template appears roughly the same number of times.

    Parameters
    ----------
    programme:
        Validated :class:`~mathgen.models.programme.Programme`.
    n_questions:
        How many exercise slots to fill.
    seed:
        Random seed for reproducible sampling.
    """
    rng = random.Random(seed)

    pool = programme.all_template_ids()
    if not pool:
        raise BuildError(
            f"Programme '{programme.niveau}' has no templates defined."
        )

    sampled: list[str] = []
    if n_questions <= len(pool):
        sampled = rng.sample(pool, n_questions)
    else:
        # Fill by repeating shuffled pool until we have enough
        while len(sampled) < n_questions:
            batch = list(pool)
            rng.shuffle(batch)
            sampled.extend(batch)
        sampled = sampled[:n_questions]

    total_pts = float(n_questions)
    duration = max(30, n_questions * 5)

    return Exam(
        meta=ExamMeta(
            name="Exercices \u2014 Math\u00e9matiques",
            level=programme.niveau,
            total_points=total_pts,
            duration_minutes=duration,
            variants=1,
            seed_base=seed,
        ),
        parts=[
            ExamPart(
                name="Exercices",
                subtitle=f"Niveau {programme.niveau}",
                points=total_pts,
                duration_minutes=duration,
                instructions="",
                exercises=[
                    ExamExerciseRef(template_id=tid) for tid in sampled
                ],
            )
        ],
    )

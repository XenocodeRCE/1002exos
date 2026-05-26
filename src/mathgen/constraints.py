"""Parameter resolution with constraint satisfaction.

Algorithm
---------
For each ``Param`` in declaration order:

1. Draw a candidate value according to ``strategy``:
   - ``choice``   → ``rng.choice(choices)``
   - ``range``    → random sample from ``[min, max]`` with ``step``
   - ``computed`` → ``evaluate_formula(formula, context, rng)``

2. Check every ``Constraint`` on this param.

3. If any constraint fails, retry from step 1 (up to ``MAX_RETRIES``).

4. If ``MAX_RETRIES`` is exhausted, raise ``ConstraintError``.

The ``rng`` instance is **local** to each generation call (seeded with the
caller-supplied seed) so results are fully reproducible.
"""

from __future__ import annotations

import random as _random_module
from typing import Any

from mathgen.evaluator import EvaluationError, evaluate_constraint, evaluate_formula
from mathgen.models.template import Param, ParamStrategy, ParamType

MAX_RETRIES: int = 1000


class ConstraintError(Exception):
    """Raised when no valid value can be found for a param within MAX_RETRIES."""


def _draw_value(
    param: Param,
    context: dict[str, Any],
    rng: _random_module.Random,
) -> Any:
    """Draw a single candidate value for *param* (no constraint check)."""
    if param.strategy == ParamStrategy.CHOICE:
        return rng.choice(param.choices)  # type: ignore[arg-type]

    if param.strategy == ParamStrategy.RANGE:
        lo, hi, step = param.min, param.max, param.step
        if param.type == ParamType.INT:
            # Build integer range [lo, hi] with given step
            lo_int = int(lo)  # type: ignore[arg-type]
            hi_int = int(hi)  # type: ignore[arg-type]
            step_int = int(step)
            candidates = list(range(lo_int, hi_int + 1, step_int))
            if not candidates:
                raise ConstraintError(
                    f"param {param.name!r}: range [{lo}, {hi}] step {step} is empty"
                )
            return rng.choice(candidates)
        else:
            # Float range: pick uniformly then round to step precision
            raw = rng.uniform(float(lo), float(hi))  # type: ignore[arg-type]
            if step != 1:
                raw = round(raw / step) * step
            return raw

    if param.strategy == ParamStrategy.COMPUTED:
        return evaluate_formula(param.formula, context, rng)  # type: ignore[arg-type]

    raise ValueError(f"Unknown strategy {param.strategy!r} for param {param.name!r}")


def resolve_params(
    params: list[Param],
    rng: _random_module.Random,
) -> dict[str, Any]:
    """Resolve all params in order, satisfying their constraints.

    Parameters
    ----------
    params:
        Ordered list of param declarations from the template.
    rng:
        Seeded ``random.Random`` instance — **must not** be the global
        ``random`` module to ensure reproducibility.

    Returns
    -------
    dict[str, Any]
        Mapping ``{param_name: resolved_value}`` for every param.

    Raises
    ------
    ConstraintError
        If a param cannot be resolved within ``MAX_RETRIES`` attempts.
    EvaluationError
        If a formula or constraint expression is syntactically invalid.
    """
    context: dict[str, Any] = {}

    for param in params:
        resolved = False
        last_failure: str | None = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                value = _draw_value(param, context, rng)
            except EvaluationError:
                raise  # propagate formula errors immediately

            # Check all constraints
            all_ok = True
            for constraint in param.constraints:
                check_ctx = dict(context)
                check_ctx[param.name] = value
                try:
                    ok = evaluate_constraint(constraint.expr, check_ctx, rng)
                except EvaluationError as exc:
                    raise EvaluationError(
                        f"param {param.name!r} constraint {constraint.expr!r}: {exc}"
                    ) from exc
                if not ok:
                    last_failure = (
                        f"constraint {constraint.expr!r}"
                        + (f" ({constraint.reason})" if constraint.reason else "")
                        + f" failed on attempt {attempt}"
                    )
                    all_ok = False
                    break

            if all_ok:
                context[param.name] = value
                resolved = True
                break

        if not resolved:
            raise ConstraintError(
                f"param {param.name!r}: could not find a valid value after "
                f"{MAX_RETRIES} attempts. Last failure: {last_failure}"
            )

    return context

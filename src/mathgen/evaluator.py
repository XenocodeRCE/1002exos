"""Sandboxed expression evaluator and Jinja2 renderer.

Security model
--------------
All Python expressions coming from template YAML files (``formula`` and
``constraint.expr`` fields) are evaluated with :func:`eval` against a
**whitelist namespace**.  The namespace explicitly excludes dangerous
built-ins (``__import__``, ``open``, ``exec``, ``eval``, ``compile``,
``os``, ``sys``, ``subprocess``, etc.).

Jinja2 templates in ``statement.text`` / ``answer.text`` use the same
sandboxed context.  Control structures (``{% if %}``, ``{% for %}``) are
already rejected at Pydantic validation time.
"""

from __future__ import annotations

import ast
import random as _random_module
from typing import Any

from jinja2 import Environment, StrictUndefined, Undefined

import mathgen.helpers as _helpers_module

# ---------------------------------------------------------------------------
# Whitelist of safe built-ins exposed inside formula expressions
# ---------------------------------------------------------------------------

_SAFE_BUILTINS: dict[str, Any] = {
    # basic types
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "list": list,
    "tuple": tuple,
    "dict": dict,
    "set": set,
    "frozenset": frozenset,
    # common functions
    "abs": abs,
    "round": round,
    "len": len,
    "range": range,
    "sorted": sorted,
    "reversed": reversed,
    "enumerate": enumerate,
    "zip": zip,
    "map": map,
    "filter": filter,
    "min": min,
    "max": max,
    "sum": sum,
    "any": any,
    "all": all,
    "isinstance": isinstance,
    "print": print,  # harmless; useful for debug
    # math / fractions
    "Fraction": __import__("fractions").Fraction,
    # forbidden: __import__, open, exec, eval, compile, globals, locals,
    #            vars, getattr, setattr, delattr, __builtins__
}


def _make_namespace(
    context: dict[str, Any],
    rng: _random_module.Random,
) -> dict[str, Any]:
    """Build a safe evaluation namespace.

    Parameters
    ----------
    context:
        Variables already resolved (params + derived so far).
    rng:
        Seeded random instance; injected into helpers so that random
        functions (``random_list``, etc.) are reproducible.
    """

    class _BoundHelpers:
        """Proxy that injects *rng* into every helper call."""

        def ordinal_fr(self, n: int) -> str:
            return _helpers_module.ordinal_fr(n)

        def frac_latex(self, num: int, den: int) -> str:
            return _helpers_module.frac_latex(num, den)

        def simplify_frac(self, num: int, den: int) -> tuple[int, int]:
            return _helpers_module.simplify_frac(num, den)

        def pgcd(self, a: int, b: int) -> int:
            return _helpers_module.pgcd(a, b)

        def ppcm(self, a: int, b: int) -> int:
            return _helpers_module.ppcm(a, b)

        def round_to(self, x: float, decimals: int) -> float:
            return _helpers_module.round_to(x, decimals)

        def sqrt_latex(self, n: int) -> str:
            return _helpers_module.sqrt_latex(n)

        def random_list(
            self,
            size: int,
            min_val: int,
            max_val: int,
            sorted: bool = False,
        ) -> list[int]:
            return _helpers_module.random_list(size, min_val, max_val, sorted, rng=rng)

        def median(self, values: list) -> float:
            return _helpers_module.median(values)

        def mean(self, values: list) -> float:
            return _helpers_module.mean(values)

    ns: dict[str, Any] = {"__builtins__": _SAFE_BUILTINS}
    ns.update(context)
    ns["helpers"] = _BoundHelpers()
    return ns


# ---------------------------------------------------------------------------
# Expression evaluator
# ---------------------------------------------------------------------------

class EvaluationError(Exception):
    """Raised when a formula or constraint expression cannot be evaluated."""


def _check_no_dangerous_ast(source: str) -> None:
    """Raise if the AST contains dangerous nodes.

    Blocks: Import, ImportFrom, Call to dangerous names, Attribute access to
    private names (dunder attributes like ``__class__``).
    """
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise EvaluationError(f"Syntax error in expression {source!r}: {exc}") from exc

    _BLOCKED_NAMES = {
        "__import__", "open", "exec", "eval", "compile",
        "globals", "locals", "vars", "getattr", "setattr", "delattr",
        "breakpoint", "input",
    }

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise EvaluationError(f"Import statements are not allowed: {source!r}")
        if isinstance(node, ast.Name) and node.id in _BLOCKED_NAMES:
            raise EvaluationError(
                f"Forbidden name {node.id!r} in expression {source!r}"
            )
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                raise EvaluationError(
                    f"Dunder attribute access {node.attr!r} is not allowed: {source!r}"
                )


def evaluate_formula(
    formula: str,
    context: dict[str, Any],
    rng: _random_module.Random,
) -> Any:
    """Evaluate a *formula* string in a sandboxed namespace.

    Parameters
    ----------
    formula:
        A Python expression string (single expression, not a statement).
    context:
        Variables already resolved (params + derived evaluated so far).
    rng:
        Seeded ``random.Random`` instance for reproducible randomness.

    Returns
    -------
    Any
        The result of the expression.

    Raises
    ------
    EvaluationError
        On syntax errors, forbidden constructs, or runtime errors.
    """
    _check_no_dangerous_ast(formula)
    ns = _make_namespace(context, rng)
    try:
        return eval(formula, ns)  # noqa: S307 — namespace is whitelisted
    except Exception as exc:
        raise EvaluationError(
            f"Error evaluating formula {formula!r}: {exc}"
        ) from exc


def evaluate_constraint(
    expr: str,
    context: dict[str, Any],
    rng: _random_module.Random,
) -> bool:
    """Evaluate a boolean constraint expression.

    Same security rules as :func:`evaluate_formula`.

    Returns
    -------
    bool
        ``True`` if the constraint is satisfied.
    """
    result = evaluate_formula(expr, context, rng)
    if not isinstance(result, bool):
        # Accept truthy/falsy but warn via the bool cast
        return bool(result)
    return result


# ---------------------------------------------------------------------------
# Jinja2 renderer
# ---------------------------------------------------------------------------

def _make_jinja_env() -> Environment:
    env = Environment(
        undefined=StrictUndefined,
        autoescape=False,  # LaTeX content — HTML escaping is harmful
    )
    return env


_JINJA_ENV = _make_jinja_env()


def render_text(
    template_text: str,
    context: dict[str, Any],
    figure_renderer: "Callable[[str], str] | None" = None,
) -> str:
    """Render a Jinja2 template string with the given context.

    Parameters
    ----------
    template_text:
        A Jinja2 template (with ``{{ var }}`` interpolations).
    context:
        All resolved params + derived values.
    figure_renderer:
        Optional callable ``figure(id) -> str`` injected as ``figure`` in
        the Jinja2 namespace.  If ``None``, ``figure(...)`` calls will raise
        ``UndefinedError``.

    Returns
    -------
    str
        The rendered string.
    """
    from jinja2 import UndefinedError

    jinja_context: dict[str, Any] = dict(context)
    # Inject helpers proxy (display-only, rng not needed for rendering)
    jinja_context["helpers"] = _DisplayHelpers()
    if figure_renderer is not None:
        jinja_context["figure"] = figure_renderer

    try:
        tmpl = _JINJA_ENV.from_string(template_text)
        return tmpl.render(**jinja_context)
    except UndefinedError as exc:
        raise EvaluationError(f"Undefined variable in template text: {exc}") from exc
    except Exception as exc:
        raise EvaluationError(f"Error rendering template text: {exc}") from exc


class _DisplayHelpers:
    """Helpers proxy for Jinja2 rendering (no rng needed — display only)."""

    def ordinal_fr(self, n: int) -> str:
        return _helpers_module.ordinal_fr(n)

    def frac_latex(self, num: int, den: int) -> str:
        return _helpers_module.frac_latex(num, den)

    def simplify_frac(self, num: int, den: int) -> tuple[int, int]:
        return _helpers_module.simplify_frac(num, den)

    def pgcd(self, a: int, b: int) -> int:
        return _helpers_module.pgcd(a, b)

    def ppcm(self, a: int, b: int) -> int:
        return _helpers_module.ppcm(a, b)

    def round_to(self, x: float, decimals: int) -> float:
        return _helpers_module.round_to(x, decimals)

    def sqrt_latex(self, n: int) -> str:
        return _helpers_module.sqrt_latex(n)

    def median(self, values: list) -> float:
        return _helpers_module.median(values)

    def mean(self, values: list) -> float:
        return _helpers_module.mean(values)

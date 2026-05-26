"""LaTeX renderer — builds a complete .tex document from an AssembledExam.

The rendered document contains two parts:
1. Le sujet (questions only)
2. Le corrigé (answers, on a new page)

The document uses a minimal preamble compatible with both pdflatex and lualatex.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mathgen.assembler import AssembledExam

# ---------------------------------------------------------------------------
# LaTeX preamble
# ---------------------------------------------------------------------------

_PREAMBLE = r"""\documentclass[12pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[french]{babel}
\usepackage{amsmath,amssymb}
\usepackage{geometry}
\usepackage{enumitem}
\usepackage{tikz}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usetikzlibrary{arrows.meta,shapes,calc}
\usepackage{xcolor}
\usepackage{mdframed}
\usepackage{fancyhdr}
\geometry{margin=2cm}
\setlength{\headheight}{15pt}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\setlength{\parindent}{0pt}
\setlength{\parskip}{6pt}
"""


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_latex(assembled: "AssembledExam") -> str:
    """Render the full LaTeX source for one variant of an exam.

    Returns the complete .tex file content as a string.
    """
    exam = assembled.exam
    meta = exam.meta

    header_info = (
        f"\\fancyhead[L]{{\\textbf{{{_escape(meta.name)}}}}}\n"
        f"\\fancyhead[R]{{Sujet {assembled.variant + 1} / Variante {assembled.variant + 1}}}\n"
        f"\\fancyfoot[C]{{\\thepage}}\n"
    )

    body = _render_subject(assembled)
    answer_body = _render_answers(assembled)

    return (
        _PREAMBLE
        + header_info
        + "\\begin{document}\n\n"
        + _render_cover(meta, assembled.variant)
        + body
        + "\\newpage\n"
        + r"\fancyhead[L]{\textbf{CORRIGÉ — " + _escape(meta.name) + r"}}" + "\n"
        + answer_body
        + "\n\\end{document}\n"
    )


def _render_cover(meta, variant: int) -> str:
    """Title block at the top of the subject."""
    return (
        f"\\begin{{center}}\n"
        f"{{\\LARGE \\textbf{{{_escape(meta.name)}}}}}\\\\\n"
        f"{{\\large Classe : {_escape(meta.level)} \\hfill "
        f"Durée : {meta.duration_minutes} min \\hfill "
        f"Total : {meta.total_points} points}}\n"
        f"\\end{{center}}\n"
        f"\\vspace{{0.5cm}}\n\n"
    )


def _render_subject(assembled: "AssembledExam") -> str:
    parts_tex = ""
    ex_number = 1

    for part in assembled.parts:
        p = part.meta
        subtitle = f" \\hfill \\textit{{{_escape(p.subtitle)}}}" if p.subtitle else ""
        parts_tex += (
            f"\\section*{{{_escape(p.name)}{subtitle}}}\n"
        )
        if p.instructions:
            parts_tex += (
                f"\\begin{{mdframed}}\n"
                f"\\small {p.instructions}\n"
                f"\\end{{mdframed}}\n"
            )
        for inst in part.exercises:
            pts_label = ""
            # Try to retrieve template points from engine context — not stored; skip.
            statement = _normalize_rendered_text(inst.rendered_statement.strip())
            parts_tex += (
                f"\\medskip\n"
                f"\\textbf{{Question {ex_number}.}} "
                + statement
                + "\n\n"
            )
            ex_number += 1

    return parts_tex


def _render_answers(assembled: "AssembledExam") -> str:
    parts_tex = "\\section*{Corrigé}\n\n"
    ex_number = 1

    for part in assembled.parts:
        parts_tex += f"\\subsection*{{{_escape(part.meta.name)}}}\n"
        for inst in part.exercises:
            answer = _normalize_rendered_text(inst.rendered_answer.strip())
            parts_tex += (
                f"\\textbf{{Question {ex_number}.}} "
                + answer
                + "\n\n"
            )
            ex_number += 1

    return parts_tex


# ---------------------------------------------------------------------------
# File write helper
# ---------------------------------------------------------------------------

def write_latex(assembled: "AssembledExam", output_path: str | Path) -> Path:
    """Write the rendered LaTeX to *output_path* and return the path."""
    p = Path(output_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_latex(assembled), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

_LATEX_SPECIAL = {
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "\\": r"\textbackslash{}",
}


def _escape(text: str) -> str:
    """Escape special LaTeX characters in plain text (not in math mode)."""
    result = []
    for ch in text:
        result.append(_LATEX_SPECIAL.get(ch, ch))
    return "".join(result)


def _normalize_rendered_text(text: str) -> str:
    """Normalize rendered template text before inserting it into LaTeX.

    - Convert Markdown bold markers (``**...**``) to ``\textbf{...}``.
    - Fix doubled backslashes before LaTeX commands (``\\frac`` -> ``\frac``).
    """
    normalized = text
    normalized = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", normalized)
    normalized = re.sub(r"\\\\([A-Za-z]+)", r"\\\1", normalized)
    return normalized

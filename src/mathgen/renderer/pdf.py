"""PDF renderer — compiles a .tex file to PDF using pdflatex or lualatex."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class PDFCompileError(Exception):
    """Raised when LaTeX compilation fails."""


def compile_pdf(
    tex_source: str,
    output_pdf: str | Path,
    engine: str = "pdflatex",
    runs: int = 2,
) -> Path:
    """Compile *tex_source* string to a PDF file.

    Parameters
    ----------
    tex_source:
        Full LaTeX source as a string.
    output_pdf:
        Desired path for the output PDF file.
    engine:
        LaTeX engine to use (``"pdflatex"`` or ``"lualatex"``).
    runs:
        Number of compilation passes (2 ensures correct references).

    Returns
    -------
    Path
        Path to the generated PDF.

    Raises
    ------
    PDFCompileError
        If the LaTeX engine is not found or compilation fails.
    FileNotFoundError
        If the PDF was not produced despite a clean exit code.
    """
    if shutil.which(engine) is None:
        raise PDFCompileError(
            f"LaTeX engine {engine!r} not found in PATH. "
            "Install TeX Live or MiKTeX and ensure it is in PATH."
        )

    output_pdf = Path(output_pdf)
    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="mathgen_") as tmpdir:
        tmp = Path(tmpdir)
        tex_file = tmp / "document.tex"
        tex_file.write_text(tex_source, encoding="utf-8")

        for run_n in range(runs):
            result = subprocess.run(  # noqa: S603
                [
                    engine,
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "-output-directory", str(tmp),
                    str(tex_file),
                ],
                capture_output=True,
                text=True,
                cwd=str(tmp),
            )
            if result.returncode != 0:
                log_path = tmp / "document.log"
                log_content = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else result.stdout
                # Extract the most relevant error lines
                error_lines = [
                    line for line in log_content.splitlines()
                    if line.startswith("!") or "Error" in line
                ][:20]
                raise PDFCompileError(
                    f"LaTeX compilation failed (pass {run_n + 1}/{runs}):\n"
                    + "\n".join(error_lines)
                    + f"\n\nFull log:\n{log_content[-3000:]}"
                )

        produced_pdf = tmp / "document.pdf"
        if not produced_pdf.exists():
            raise FileNotFoundError(
                f"LaTeX compilation succeeded but no PDF was produced at {produced_pdf}"
            )

        import shutil as _shutil
        _shutil.copy2(str(produced_pdf), str(output_pdf))

    return output_pdf

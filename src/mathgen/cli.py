"""MathGen CLI — entry point for all command-line operations."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from mathgen.assembler import AssemblyError, assemble_exam, build_template_index, load_exam
from mathgen.builder import BuildError, build_exam_from_programme, load_programme
from mathgen.engine import TemplateLoadError, instantiate, load_template
from mathgen.renderer.latex import render_latex, write_latex
from mathgen.renderer.pdf import PDFCompileError, compile_pdf


@click.group()
def main():
    """MathGen — Générateur d'exercices de maths paramétriques."""


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------

@main.command()
@click.argument("template_path", type=click.Path(exists=True))
def validate(template_path: str):
    """Validate a TEMPLATE YAML file against the schema."""
    try:
        template = load_template(template_path)
        click.echo(
            click.style(f"✓ {template_path}", fg="green")
            + f"  [{template.meta.id} v{template.meta.version}]"
        )
    except TemplateLoadError as exc:
        click.echo(click.style(f"✗ {template_path}", fg="red"), err=True)
        click.echo(str(exc), err=True)
        sys.exit(1)


# ---------------------------------------------------------------------------
# preview
# ---------------------------------------------------------------------------

@main.command()
@click.argument("template_path", type=click.Path(exists=True))
@click.option("--seed", default=0, show_default=True, help="Random seed")
def preview(template_path: str, seed: int):
    """Instantiate a template and print the rendered statement + answer."""
    try:
        template = load_template(template_path)
        instance = instantiate(template, seed=seed)
    except (TemplateLoadError, Exception) as exc:
        click.echo(click.style(f"Error: {exc}", fg="red"), err=True)
        sys.exit(1)

    click.echo(click.style("─── STATEMENT ───", bold=True))
    click.echo(instance.rendered_statement.strip())
    click.echo()
    click.echo(click.style("─── ANSWER ───", bold=True))
    click.echo(instance.rendered_answer.strip())
    click.echo()
    click.echo(click.style("─── PARAMS ───", dim=True))
    for k, v in instance.params_values.items():
        click.echo(f"  {k} = {v!r}")
    click.echo(click.style("─── DERIVED ───", dim=True))
    for k, v in instance.derived_values.items():
        click.echo(f"  {k} = {v!r}")


# ---------------------------------------------------------------------------
# list-templates
# ---------------------------------------------------------------------------

@main.command("list-templates")
@click.option(
    "--templates-dir",
    default="templates",
    show_default=True,
    type=click.Path(),
    help="Root directory to scan for templates",
)
def list_templates(templates_dir: str):
    """List all available templates."""
    p = Path(templates_dir)
    if not p.exists():
        click.echo(f"Templates directory not found: {p}", err=True)
        sys.exit(1)

    index = build_template_index(p)
    if not index:
        click.echo("No templates found.")
        return

    click.echo(f"Found {len(index)} template(s) in {p}:\n")
    for tid, tpath in sorted(index.items()):
        relative = tpath.relative_to(p) if tpath.is_relative_to(p) else tpath
        click.echo(f"  {click.style(tid, fg='cyan'):<40}  {relative}")


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------

@main.command()
@click.argument("exam_path", type=click.Path(exists=True))
@click.option(
    "--variants",
    default=None,
    type=int,
    help="Number of variants to generate (overrides exam YAML)",
)
@click.option("--seed", default=None, type=int, help="Override the seed_base in the exam YAML")
@click.option(
    "--output",
    default="output",
    show_default=True,
    type=click.Path(),
    help="Output directory for PDF/LaTeX files",
)
@click.option(
    "--templates-dir",
    default="templates",
    show_default=True,
    type=click.Path(),
    help="Root directory for templates",
)
@click.option(
    "--engine",
    default="pdflatex",
    show_default=True,
    help="LaTeX engine (pdflatex or lualatex)",
)
@click.option("--tex-only", is_flag=True, default=False, help="Write .tex files only, skip PDF")
def generate(
    exam_path: str,
    variants: int | None,
    seed: int | None,
    output: str,
    templates_dir: str,
    engine: str,
    tex_only: bool,
):
    """Generate one or more exam variants from an EXAM YAML file."""
    try:
        exam = load_exam(exam_path)
    except AssemblyError as exc:
        click.echo(click.style(f"Error loading exam: {exc}", fg="red"), err=True)
        sys.exit(1)

    # CLI overrides
    if variants is not None:
        exam.meta.variants = variants
    if seed is not None:
        exam.meta.seed_base = seed

    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)

    exam_slug = Path(exam_path).stem

    for v in range(exam.meta.variants):
        try:
            assembled = assemble_exam(exam, templates_dir, variant=v)
        except AssemblyError as exc:
            click.echo(click.style(f"Error assembling variant {v}: {exc}", fg="red"), err=True)
            sys.exit(1)

        tex_source = render_latex(assembled)
        tex_path = output_dir / f"{exam_slug}_v{v + 1}.tex"
        write_latex(assembled, tex_path)
        click.echo(f"  [tex]  {tex_path}")

        if not tex_only:
            pdf_path = output_dir / f"{exam_slug}_v{v + 1}.pdf"
            try:
                compile_pdf(tex_source, pdf_path, engine=engine)
                click.echo(click.style(f"  [pdf]  {pdf_path}", fg="green"))
            except PDFCompileError as exc:
                click.echo(
                    click.style(f"  [pdf]  compilation failed for variant {v + 1}: {exc}", fg="red"),
                    err=True,
                )

    click.echo(f"\nDone. {exam.meta.variants} variant(s) written to {output_dir}/")


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

@main.command()
@click.option("--niveau", required=True,
              type=click.Choice(["5eme", "4eme", "3eme"], case_sensitive=False),
              help="Niveau scolaire cible.")
@click.option("--pages", default=4, show_default=True,
              help="Nombre de pages (estimation : 4 questions/page).")
@click.option("--seed", default=None, type=int,
              help="Graine aléatoire (défaut : aléatoire).")
@click.option("--output", default="output", show_default=True,
              help="Dossier de sortie.")
@click.option("--tex-only", is_flag=True,
              help="Générer uniquement le .tex (pas de compilation PDF).")
@click.option("--engine", default="pdflatex", show_default=True,
              help="Moteur LaTeX (pdflatex ou lualatex).")
@click.option("--programmes-dir", default="programmes", show_default=True,
              help="Dossier contenant les fichiers de programme.")
@click.option("--templates-dir", default="templates", show_default=True,
              help="Dossier contenant les templates d'exercices.")
def build(niveau, pages, seed, output, tex_only, engine, programmes_dir, templates_dir):
    """Generate a random exercise sheet from a school-level programme.

    Example: mathgen build --niveau 4eme --pages 4 --seed 42
    """
    import random as _random

    if seed is None:
        seed = _random.randint(0, 2**31 - 1)

    programme_path = Path(programmes_dir) / f"{niveau}.yaml"
    try:
        programme = load_programme(programme_path)
    except BuildError as exc:
        click.echo(click.style(f"Error: {exc}", fg="red"), err=True)
        sys.exit(1)

    n_questions = pages * 4
    try:
        exam = build_exam_from_programme(programme, n_questions=n_questions, seed=seed)
    except BuildError as exc:
        click.echo(click.style(f"Error: {exc}", fg="red"), err=True)
        sys.exit(1)

    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)

    slug = f"exercices_{niveau}_s{seed}"

    try:
        assembled = assemble_exam(exam, templates_dir, variant=0)
    except AssemblyError as exc:
        click.echo(click.style(f"Assembly error: {exc}", fg="red"), err=True)
        sys.exit(1)

    tex_path = output_dir / f"{slug}.tex"
    write_latex(assembled, tex_path)
    click.echo(f"  [tex]  {tex_path}")

    if not tex_only:
        pdf_path = output_dir / f"{slug}.pdf"
        try:
            compile_pdf(render_latex(assembled), pdf_path, engine=engine)
            click.echo(click.style(f"  [pdf]  {pdf_path}", fg="green"))
        except PDFCompileError as exc:
            click.echo(
                click.style(f"  [pdf]  compilation failed: {exc}", fg="red"),
                err=True,
            )

    click.echo(
        f"\nDone. {n_questions} questions ({pages} pages) — seed {seed} — {tex_path.name}"
    )


if __name__ == "__main__":
    main()

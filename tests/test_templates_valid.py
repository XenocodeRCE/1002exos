"""Validate every YAML template in the templates/ directory against the schema."""

from pathlib import Path

import pytest
import yaml

from mathgen.engine import TemplateLoadError, load_template

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

# Collect all non-schema YAML files
_ALL_TEMPLATES = [
    p for p in TEMPLATES_DIR.rglob("*.yaml")
    if not p.stem.startswith("_")
]


@pytest.mark.parametrize("template_path", _ALL_TEMPLATES, ids=lambda p: p.stem)
def test_template_is_valid(template_path: Path):
    """Each template YAML must load and pass Pydantic validation."""
    template = load_template(template_path)
    assert template.meta.id, f"meta.id is empty in {template_path}"
    assert template.meta.name, f"meta.name is empty in {template_path}"

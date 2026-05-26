"""Programme scolaire model — describes which templates belong to each theme."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ProgrammeTheme(BaseModel):
    """A thematic chapter within a school level programme."""

    nom: str
    templates: list[str] = Field(default_factory=list)


class Programme(BaseModel):
    """Root model for a programmes/{niveau}.yaml file."""

    niveau: str
    themes: list[ProgrammeTheme] = Field(default_factory=list)

    def all_template_ids(self) -> list[str]:
        """Flat list of all template IDs across every theme."""
        return [tid for theme in self.themes for tid in theme.templates]

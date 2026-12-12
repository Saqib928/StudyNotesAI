"""Pydantic schema for 1-click portable JSON workspace backup/restore."""

from pydantic import BaseModel, Field


class WorkspaceBackupBundle(BaseModel):
    """Portable JSON bundle mitigating ephemeral free-tier container resets."""

    version: str = "1.0"
    exported_at_utc: str
    sources: list[dict] = Field(default_factory=list)
    notes: list[dict] = Field(default_factory=list)
    flashcards: list[dict] = Field(default_factory=list)

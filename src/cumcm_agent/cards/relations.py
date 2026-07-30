"""Relationship models between papers and reusable methods."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import Field, field_validator

from cumcm_agent.cards.enums import MethodRole
from cumcm_agent.cards.schemas import CardModel, EvidenceLocation, utc_now


class PaperMethodLink(CardModel):
    """Persistent link from one paper to a future method card."""

    schema_version: Literal["1.0"] = "1.0"

    link_id: str = Field(
        default_factory=lambda: f"link_{uuid4().hex}",
        pattern=r"^link_[a-z0-9][a-z0-9._-]*$",
    )
    paper_card_id: str = Field(pattern=r"^paper_[a-z0-9][a-z0-9._-]*$")
    method_id: str = Field(pattern=r"^method_[a-z0-9][a-z0-9._-]*$")
    mention_id: str | None = Field(
        default=None,
        pattern=r"^mention_[a-z0-9][a-z0-9._-]*$",
    )

    role: MethodRole
    used_for: str = Field(min_length=1)
    evidence_locations: list[EvidenceLocation] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("used_for")
    @classmethod
    def normalize_used_for(cls, value: str) -> str:
        """Strip relationship descriptions."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("used_for cannot be empty")
        return normalized

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Require timezone-aware relationship timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include timezone information")
        return value

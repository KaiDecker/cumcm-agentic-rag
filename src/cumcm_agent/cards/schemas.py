"""Typed schemas for paper cards and source evidence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

from cumcm_agent.cards.enums import (
    EvidenceLevel,
    MethodRole,
    PaperKind,
    ReviewStatus,
    SourceType,
)

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]

PAPER_CARD_ID_PATTERN = r"^paper_[a-z0-9][a-z0-9._-]*$"
METHOD_MENTION_ID_PATTERN = r"^mention_[a-z0-9][a-z0-9._-]*$"
SOURCE_ID_PATTERN = r"^source_[a-z0-9][a-z0-9._-]*$"
SHA256_PATTERN = r"^[0-9a-fA-F]{64}$"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


class CardModel(BaseModel):
    """Base Pydantic configuration shared by card-domain models."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class EvidenceLocation(CardModel):
    """Location of supporting content inside a paper source."""

    source_id: NonEmptyText | None = None
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    section: NonEmptyText | None = None
    source_anchor: NonEmptyText | None = None
    fragment: str | None = Field(default=None, max_length=500)

    @field_validator("fragment")
    @classmethod
    def normalize_fragment(cls, value: str | None) -> str | None:
        """Strip evidence fragments and reject empty values."""

        if value is None:
            return None

        normalized = value.strip()
        if not normalized:
            raise ValueError("fragment cannot be empty")
        return normalized

    @model_validator(mode="after")
    def validate_location(self) -> Self:
        """Require a useful locator and validate page ranges."""

        has_locator = any(
            (
                self.page_start is not None,
                self.section is not None,
                self.source_anchor is not None,
                self.fragment is not None,
            )
        )
        if not has_locator:
            raise ValueError("evidence location requires a page, section, anchor, or fragment")

        if self.page_end is not None and self.page_start is None:
            raise ValueError("page_end requires page_start")

        if (
            self.page_start is not None
            and self.page_end is not None
            and self.page_end < self.page_start
        ):
            raise ValueError("page_end cannot be smaller than page_start")

        return self


class PaperSource(CardModel):
    """A concrete source used to construct a paper card."""

    source_id: str = Field(
        default_factory=lambda: f"source_{uuid4().hex}",
        pattern=SOURCE_ID_PATTERN,
    )
    source_type: SourceType
    evidence_level: EvidenceLevel

    source_url: HttpUrl | None = None
    doi: str | None = None
    external_id: NonEmptyText | None = None

    local_document_id: NonEmptyText | None = None
    file_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)

    retrieved_at: datetime = Field(default_factory=utc_now)
    warnings: list[NonEmptyText] = Field(default_factory=list)

    @field_validator("doi")
    @classmethod
    def normalize_doi(cls, value: str | None) -> str | None:
        """Normalize DOI forms into a lowercase bare DOI."""

        if value is None:
            return None

        normalized = value.strip()
        lowered = normalized.lower()
        prefixes = ("https://doi.org/", "http://doi.org/", "doi:")

        for prefix in prefixes:
            if lowered.startswith(prefix):
                normalized = normalized[len(prefix) :]
                break

        normalized = normalized.strip().lower()
        if not normalized.startswith("10.") or "/" not in normalized:
            raise ValueError("doi must look like 10.xxxx/identifier")
        return normalized

    @field_validator("file_sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        """Normalize hexadecimal hashes to lowercase."""

        return value.lower() if value is not None else None

    @field_validator("retrieved_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Reject ambiguous naive timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("retrieved_at must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_source_requirements(self) -> Self:
        """Require identifying information for each source type."""

        if self.source_type is SourceType.WEB_PAGE and self.source_url is None:
            raise ValueError("web_page sources require source_url")

        if self.source_type is SourceType.DOI and self.doi is None:
            raise ValueError("doi sources require doi")

        if (
            self.source_type is SourceType.UPLOADED_PDF
            and self.local_document_id is None
            and self.file_sha256 is None
        ):
            raise ValueError("uploaded_pdf sources require local_document_id or file_sha256")

        if (
            self.source_type is SourceType.ACADEMIC_API
            and self.external_id is None
            and self.doi is None
        ):
            raise ValueError("academic_api sources require external_id or doi")

        return self


class CompetitionMetadata(CardModel):
    """Metadata specific to a mathematical-modeling competition paper."""

    contest_name: NonEmptyText
    problem_code: str = Field(pattern=r"^[A-Z][A-Z0-9_-]*$")
    paper_code: str | None = Field(
        default=None,
        pattern=r"^[A-Z0-9][A-Z0-9_-]*$",
    )
    award_level: NonEmptyText | None = None
    subquestions: list[NonEmptyText] = Field(default_factory=list)


class AcademicMetadata(CardModel):
    """Metadata specific to an academic research paper."""

    venue: NonEmptyText | None = None
    research_contributions: list[NonEmptyText] = Field(default_factory=list)
    baselines: list[NonEmptyText] = Field(default_factory=list)
    theoretical_support: list[NonEmptyText] = Field(default_factory=list)
    code_url: HttpUrl | None = None
    data_url: HttpUrl | None = None


class MethodMention(CardModel):
    """One method as it was used in a particular paper."""

    mention_id: str = Field(
        default_factory=lambda: f"mention_{uuid4().hex}",
        pattern=METHOD_MENTION_ID_PATTERN,
    )
    name: NonEmptyText
    normalized_name: NonEmptyText | None = None
    role: MethodRole
    used_for: NonEmptyText
    evidence_locations: list[EvidenceLocation] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def populate_normalized_name(self) -> Self:
        """Create a comparison-friendly name when none was supplied."""

        if self.normalized_name is None:
            object.__setattr__(self, "normalized_name", self.name.casefold())
        return self


class PaperCard(CardModel):
    """Unified card for competition and academic papers."""

    schema_version: Literal["1.0"] = "1.0"
    card_kind: Literal["paper"] = "paper"

    card_id: str = Field(pattern=PAPER_CARD_ID_PATTERN)
    paper_kind: PaperKind

    title: NonEmptyText
    authors: list[NonEmptyText] = Field(default_factory=list)
    publication_year: int = Field(ge=1800, le=2100)
    available_for_simulation_from: int | None = Field(
        default=None,
        ge=1801,
        le=2101,
    )

    sources: list[PaperSource] = Field(min_length=1)

    summary: str = ""
    keywords: list[NonEmptyText] = Field(default_factory=list)
    problem_types: list[NonEmptyText] = Field(default_factory=list)
    task_types: list[NonEmptyText] = Field(default_factory=list)

    problem_context: str = ""
    research_objective: str = ""
    model_chain: list[NonEmptyText] = Field(default_factory=list)
    methods_used: list[MethodMention] = Field(default_factory=list)

    data_requirements: list[NonEmptyText] = Field(default_factory=list)
    assumptions: list[NonEmptyText] = Field(default_factory=list)
    actual_validation: list[NonEmptyText] = Field(default_factory=list)
    reported_limitations: list[NonEmptyText] = Field(default_factory=list)
    reusable_parts: list[NonEmptyText] = Field(default_factory=list)
    non_transferable_parts: list[NonEmptyText] = Field(default_factory=list)

    competition: CompetitionMetadata | None = None
    academic: AcademicMetadata | None = None
    review_status: ReviewStatus = ReviewStatus.DRAFT

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("summary", "problem_context", "research_objective")
    @classmethod
    def normalize_optional_text(cls, value: str) -> str:
        """Normalize optional free-text sections."""

        return value.strip()

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Require timezone-aware timestamps."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("card timestamps must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_card_consistency(self) -> Self:
        """Validate paper-specific metadata and historical availability."""

        minimum_available_year = self.publication_year + 1
        available_from = self.available_for_simulation_from

        if available_from is None:
            available_from = minimum_available_year
            object.__setattr__(
                self,
                "available_for_simulation_from",
                available_from,
            )

        if available_from < minimum_available_year:
            raise ValueError("available_for_simulation_from must be at least publication_year + 1")

        if self.paper_kind is PaperKind.COMPETITION_SOLUTION:
            if self.competition is None:
                raise ValueError("competition_solution papers require competition metadata")
            if self.academic is not None:
                raise ValueError("competition_solution papers cannot contain academic metadata")

        if self.paper_kind is PaperKind.ACADEMIC_RESEARCH:
            if self.academic is None:
                raise ValueError("academic_research papers require academic metadata")
            if self.competition is not None:
                raise ValueError("academic_research papers cannot contain competition metadata")

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        return self

    def is_available_for_simulation(self, competition_year: int) -> bool:
        """Return whether the card is legal under a historical cutoff."""

        available_from = self.available_for_simulation_from
        return available_from is not None and competition_year >= available_from

    def publication_issues(self) -> tuple[str, ...]:
        """Return missing information that should block formal publication."""

        issues: list[str] = []

        if not self.summary:
            issues.append("summary is missing")
        if not self.problem_types:
            issues.append("problem_types are missing")
        if not self.model_chain:
            issues.append("model_chain is missing")
        if not self.methods_used:
            issues.append("methods_used are missing")
        if not self.actual_validation:
            issues.append("actual_validation is missing")
        if not self.reusable_parts:
            issues.append("reusable_parts are missing")
        if all(source.evidence_level is EvidenceLevel.METADATA_ONLY for source in self.sources):
            issues.append("all sources are metadata_only")

        return tuple(issues)

    @property
    def is_publishable(self) -> bool:
        """Return whether all minimum publication fields are present."""

        return not self.publication_issues()

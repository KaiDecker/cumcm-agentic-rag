"""Paper-card domain models."""

from cumcm_agent.cards.enums import (
    EvidenceLevel,
    MethodRole,
    PaperKind,
    ReviewStatus,
    SourceType,
)
from cumcm_agent.cards.relations import PaperMethodLink
from cumcm_agent.cards.schemas import (
    AcademicMetadata,
    CompetitionMetadata,
    EvidenceLocation,
    MethodMention,
    PaperCard,
    PaperSource,
)

__all__ = [
    "AcademicMetadata",
    "CompetitionMetadata",
    "EvidenceLevel",
    "EvidenceLocation",
    "MethodMention",
    "MethodRole",
    "PaperCard",
    "PaperKind",
    "PaperMethodLink",
    "PaperSource",
    "ReviewStatus",
    "SourceType",
]

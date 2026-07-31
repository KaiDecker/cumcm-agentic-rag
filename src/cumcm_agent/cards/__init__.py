"""Paper-card domain models and persistence helpers."""

from cumcm_agent.cards.deduplication import (
    DuplicateMatch,
    DuplicateReason,
    DuplicateReport,
    find_duplicate_cards,
    normalize_title,
    normalize_url,
)
from cumcm_agent.cards.enums import (
    EvidenceLevel,
    MethodRole,
    PaperKind,
    ReviewStatus,
    SourceType,
)
from cumcm_agent.cards.exceptions import (
    CardAlreadyExistsError,
    CardDataError,
    CardNotFoundError,
    CardRepositoryError,
)
from cumcm_agent.cards.filters import CardQuery
from cumcm_agent.cards.relations import PaperMethodLink
from cumcm_agent.cards.repository import JsonPaperCardRepository, PaperCardRepository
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
    "CardAlreadyExistsError",
    "CardDataError",
    "CardNotFoundError",
    "CardQuery",
    "CardRepositoryError",
    "CompetitionMetadata",
    "DuplicateMatch",
    "DuplicateReason",
    "DuplicateReport",
    "EvidenceLevel",
    "EvidenceLocation",
    "JsonPaperCardRepository",
    "MethodMention",
    "MethodRole",
    "PaperCard",
    "PaperCardRepository",
    "PaperKind",
    "PaperMethodLink",
    "PaperSource",
    "ReviewStatus",
    "SourceType",
    "find_duplicate_cards",
    "normalize_title",
    "normalize_url",
]

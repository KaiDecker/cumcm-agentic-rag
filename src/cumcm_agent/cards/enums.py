"""Enumerations used by card-domain models."""

from __future__ import annotations

from enum import StrEnum


class PaperKind(StrEnum):
    """Origin and purpose of a paper."""

    COMPETITION_SOLUTION = "competition_solution"
    ACADEMIC_RESEARCH = "academic_research"


class SourceType(StrEnum):
    """How paper content entered the system."""

    UPLOADED_PDF = "uploaded_pdf"
    WEB_PAGE = "web_page"
    DOI = "doi"
    ACADEMIC_API = "academic_api"
    MANUAL = "manual"


class EvidenceLevel(StrEnum):
    """Amount of source material that was actually available."""

    METADATA_ONLY = "metadata_only"
    ABSTRACT_ONLY = "abstract_only"
    PARTIAL_TEXT = "partial_text"
    IMAGE_ONLY = "image_only"
    FULLTEXT = "fulltext"


class ReviewStatus(StrEnum):
    """Human-review lifecycle of a card."""

    DRAFT = "draft"
    REVIEWED = "reviewed"
    PUBLISHED = "published"
    TRUSTED = "trusted"
    ARCHIVED = "archived"


class MethodRole(StrEnum):
    """Role played by a method inside one paper."""

    PREPROCESSING = "preprocessing"
    DESCRIPTIVE_ANALYSIS = "descriptive_analysis"
    CORE_MODEL = "core_model"
    OPTIMIZER = "optimizer"
    SIMULATION = "simulation"
    UNCERTAINTY_ANALYSIS = "uncertainty_analysis"
    VALIDATION = "validation"
    BASELINE = "baseline"
    VISUALIZATION = "visualization"
    OTHER = "other"

"""Source-document ingestion, extraction, and orchestration."""

from cumcm_agent.ingestion.corpus_audit import PdfCorpusAuditService
from cumcm_agent.ingestion.corpus_audit_schemas import (
    PdfCorpusAuditItem,
    PdfCorpusAuditReport,
    PdfCorpusAuditSummary,
    PdfCorpusFileInventoryItem,
    PdfCorpusIssueCode,
    PdfCorpusReadiness,
)
from cumcm_agent.ingestion.corpus_audit_store import (
    JsonPdfCorpusAuditStore,
    PdfCorpusAuditCorruptedError,
    PdfCorpusAuditNotFoundError,
)
from cumcm_agent.ingestion.enums import (
    DocumentSourceType,
    DuplicateField,
    IngestionStatus,
)
from cumcm_agent.ingestion.exceptions import (
    DocumentAlreadyExistsError,
    DocumentCorruptedError,
    DocumentNotFoundError,
    DocumentRegistryError,
    DuplicateDocumentError,
    InvalidPrivatePathError,
    ManifestError,
    ManifestValidationError,
)
from cumcm_agent.ingestion.extraction_exceptions import (
    EncryptedPdfError,
    ExtractionAlreadyExistsError,
    ExtractionArtifactCorruptedError,
    ExtractionNotFoundError,
    PdfExtractionError,
    SourceFileChangedError,
    UnreadablePdfError,
    UnsupportedSourceDocumentError,
)
from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionMetrics,
    PdfExtractionPolicy,
    PdfExtractionResult,
    PdfPageExtraction,
    PdfPageStatus,
)
from cumcm_agent.ingestion.extraction_store import JsonPdfExtractionStore
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.manifest import load_jsonl_manifest, write_jsonl_manifest
from cumcm_agent.ingestion.manifest_generation import PdfManifestGenerator
from cumcm_agent.ingestion.manifest_generation_exceptions import (
    ManifestOutputExistsError,
    ManifestSourceValidationError,
    PdfManifestGenerationError,
)
from cumcm_agent.ingestion.manifest_generation_schemas import (
    PdfManifestCandidate,
    PdfManifestGenerationResult,
    PdfManifestIssue,
    PdfManifestIssueCode,
)
from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.pdf_extraction import PdfTextExtractor
from cumcm_agent.ingestion.pdf_page_renderer import PdfPageRenderer
from cumcm_agent.ingestion.pdf_pipeline import PdfIngestionService
from cumcm_agent.ingestion.pipeline_exceptions import (
    ExistingDocumentConflictError,
    PdfIngestionPipelineError,
    RetryRequiredError,
    StaleExtractionArtifactError,
    UnsupportedManifestSourceError,
)
from cumcm_agent.ingestion.pipeline_report_store import (
    JsonPdfIngestionReportStore,
    PdfIngestionReportCorruptedError,
    PdfIngestionReportNotFoundError,
)
from cumcm_agent.ingestion.pipeline_schemas import (
    PdfIngestionBatchReport,
    PdfIngestionItemResult,
    PdfIngestionOutcome,
    RegistrationAction,
)
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import (
    DocumentImportRecord,
    DuplicateMatch,
    SourceDocument,
    normalize_http_url,
    normalize_private_path,
)
from cumcm_agent.ingestion.segmentation_exceptions import (
    NoReadablePaperTextError,
    PaperSegmentationError,
    SegmentationAlreadyExistsError,
    SegmentationArtifactCorruptedError,
    SegmentationNotFoundError,
)
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperEvidenceChunk,
    PaperSection,
    PaperSectionType,
    PaperSegmentationMetrics,
    PaperSegmentationPolicy,
    PaperSegmentationResult,
    PaperTextFragment,
    SectionClassificationMethod,
)
from cumcm_agent.ingestion.segmentation_store import JsonPaperSegmentationStore
from cumcm_agent.ingestion.visual_enhancement_exceptions import (
    PdfPageRenderError,
    VisualEnhancementArtifactError,
    VisualEnhancementError,
    VisualEnhancementSourceChangedError,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    RenderedPdfPage,
    VisualConfidence,
    VisualEnhancementArtifact,
    VisualEnhancementRunSummary,
    VisualPageContent,
    VisualPageKind,
)
from cumcm_agent.ingestion.visual_enhancement_service import (
    VisualEnhancementService,
    select_visual_review_items,
)
from cumcm_agent.ingestion.visual_enhancement_store import JsonVisualEnhancementStore
from cumcm_agent.ingestion.visual_review_exceptions import (
    VisualReviewQueueCorruptedError,
    VisualReviewQueueError,
)
from cumcm_agent.ingestion.visual_review_queue import VisualReviewQueueGenerator
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewQueueSummary,
    VisualReviewResolution,
    VisualReviewStatus,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore

__all__ = [
    "DocumentAlreadyExistsError",
    "DocumentCorruptedError",
    "DocumentImportRecord",
    "DocumentNotFoundError",
    "DocumentRegistryError",
    "DocumentSourceType",
    "DuplicateDocumentError",
    "DuplicateField",
    "DuplicateMatch",
    "EncryptedPdfError",
    "ExistingDocumentConflictError",
    "ExtractionAlreadyExistsError",
    "ExtractionArtifactCorruptedError",
    "ExtractionNotFoundError",
    "IngestionStatus",
    "InvalidPrivatePathError",
    "JsonDocumentRegistry",
    "JsonPaperSegmentationStore",
    "JsonPdfCorpusAuditStore",
    "JsonPdfExtractionStore",
    "JsonPdfIngestionReportStore",
    "JsonVisualEnhancementStore",
    "JsonVisualReviewQueueStore",
    "ManifestError",
    "ManifestOutputExistsError",
    "ManifestSourceValidationError",
    "ManifestValidationError",
    "NoReadablePaperTextError",
    "PaperEvidenceChunk",
    "PaperSection",
    "PaperSectionType",
    "PaperSegmentationError",
    "PaperSegmentationMetrics",
    "PaperSegmentationPolicy",
    "PaperSegmentationResult",
    "PaperStructureSegmenter",
    "PaperTextFragment",
    "PdfCorpusAuditCorruptedError",
    "PdfCorpusAuditItem",
    "PdfCorpusAuditNotFoundError",
    "PdfCorpusAuditReport",
    "PdfCorpusAuditService",
    "PdfCorpusAuditSummary",
    "PdfCorpusFileInventoryItem",
    "PdfCorpusIssueCode",
    "PdfCorpusReadiness",
    "PdfExtractionError",
    "PdfExtractionMetrics",
    "PdfExtractionPolicy",
    "PdfExtractionResult",
    "PdfIngestionBatchReport",
    "PdfIngestionItemResult",
    "PdfIngestionOutcome",
    "PdfIngestionPipelineError",
    "PdfIngestionReportCorruptedError",
    "PdfIngestionReportNotFoundError",
    "PdfIngestionService",
    "PdfManifestCandidate",
    "PdfManifestGenerationError",
    "PdfManifestGenerationResult",
    "PdfManifestGenerator",
    "PdfManifestIssue",
    "PdfManifestIssueCode",
    "PdfPageExtraction",
    "PdfPageRenderError",
    "PdfPageRenderer",
    "PdfPageStatus",
    "PdfTextExtractor",
    "RegistrationAction",
    "RenderedPdfPage",
    "RetryRequiredError",
    "SectionClassificationMethod",
    "SegmentationAlreadyExistsError",
    "SegmentationArtifactCorruptedError",
    "SegmentationNotFoundError",
    "SourceDocument",
    "SourceFileChangedError",
    "StaleExtractionArtifactError",
    "UnreadablePdfError",
    "UnsupportedManifestSourceError",
    "UnsupportedSourceDocumentError",
    "VisualConfidence",
    "VisualEnhancementArtifact",
    "VisualEnhancementArtifactError",
    "VisualEnhancementError",
    "VisualEnhancementRunSummary",
    "VisualEnhancementService",
    "VisualEnhancementSourceChangedError",
    "VisualPageContent",
    "VisualPageKind",
    "VisualReviewIssueType",
    "VisualReviewQueueCorruptedError",
    "VisualReviewQueueError",
    "VisualReviewQueueGenerator",
    "VisualReviewQueueItem",
    "VisualReviewQueueSummary",
    "VisualReviewResolution",
    "VisualReviewStatus",
    "load_jsonl_manifest",
    "normalize_http_url",
    "normalize_private_path",
    "select_visual_review_items",
    "sha256_file",
    "write_jsonl_manifest",
]

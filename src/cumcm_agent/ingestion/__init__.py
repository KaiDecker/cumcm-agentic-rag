"""Source-document ingestion domain and private registry."""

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
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.manifest import load_jsonl_manifest, write_jsonl_manifest
from cumcm_agent.ingestion.registry import JsonDocumentRegistry
from cumcm_agent.ingestion.schemas import (
    DocumentImportRecord,
    DuplicateMatch,
    SourceDocument,
    normalize_http_url,
    normalize_private_path,
)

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
    "IngestionStatus",
    "InvalidPrivatePathError",
    "JsonDocumentRegistry",
    "ManifestError",
    "ManifestValidationError",
    "SourceDocument",
    "load_jsonl_manifest",
    "normalize_http_url",
    "normalize_private_path",
    "sha256_file",
    "write_jsonl_manifest",
]

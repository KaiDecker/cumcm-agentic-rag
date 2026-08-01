"""Exceptions raised by paper segmentation and persistence."""


class PaperSegmentationError(Exception):
    """Base exception for deterministic paper segmentation."""


class NoReadablePaperTextError(PaperSegmentationError):
    """Raised when an extraction artifact has no usable text pages."""


class SegmentationAlreadyExistsError(FileExistsError):
    """Raised when a segmentation artifact exists and overwrite is disabled."""


class SegmentationNotFoundError(KeyError):
    """Raised when a requested segmentation artifact does not exist."""


class SegmentationArtifactCorruptedError(ValueError):
    """Raised when a stored segmentation artifact cannot be validated."""

"""Typed failures for private visual-page enhancement workflows."""


class VisualEnhancementError(RuntimeError):
    """Base visual-enhancement failure."""


class VisualEnhancementArtifactError(VisualEnhancementError):
    """A derived visual-enhancement artifact is missing or corrupted."""


class PdfPageRenderError(VisualEnhancementError):
    """A selected source PDF page could not be rendered safely."""


class VisualEnhancementSourceChangedError(VisualEnhancementError):
    """Source or extraction identity no longer matches the review queue."""

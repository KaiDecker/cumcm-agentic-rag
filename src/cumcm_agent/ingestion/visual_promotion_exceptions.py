"""Typed failures for approved visual-page promotion."""


class VisualPromotionError(Exception):
    """Base failure for approved visual-page promotion."""


class VisualPromotionArtifactError(VisualPromotionError):
    """A promoted page artifact is missing, corrupt, or unsafe."""


class VisualPromotionIneligibleError(VisualPromotionError):
    """A queue item is not backed by a current approved review."""

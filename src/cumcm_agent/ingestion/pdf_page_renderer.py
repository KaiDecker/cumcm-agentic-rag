"""Safe selected-page PDF rendering for later multimodal requests."""

from __future__ import annotations

import importlib
import os
import tempfile
from pathlib import Path
from typing import Any

from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.schemas import normalize_private_path
from cumcm_agent.ingestion.visual_enhancement_exceptions import (
    PdfPageRenderError,
    VisualEnhancementSourceChangedError,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import RenderedPdfPage


class PdfPageRenderer:
    """Render only explicitly selected PDF pages to private PNG files."""

    def __init__(self, private_root: Path) -> None:
        self.private_root = private_root.resolve()
        self.render_root = self.private_root / "rendered_pages" / "pdf"

    def render(
        self,
        *,
        document_id: str,
        page_number: int,
        source_private_path: str,
        expected_source_sha256: str,
        dpi: int = 144,
        overwrite: bool = False,
    ) -> RenderedPdfPage:
        """Verify source identity and atomically render one one-based page."""

        normalized_source = normalize_private_path(source_private_path)
        source_path = (self.private_root / normalized_source).resolve()
        if not source_path.is_relative_to(self.private_root) or not source_path.is_file():
            raise PdfPageRenderError(f"source PDF is missing: {normalized_source}")
        actual_source_hash = sha256_file(source_path)
        if actual_source_hash != expected_source_sha256.lower():
            raise VisualEnhancementSourceChangedError(
                f"source PDF hash changed: {normalized_source}"
            )
        if not 72 <= dpi <= 300:
            raise ValueError("dpi must be between 72 and 300")

        target = self.render_root / document_id / f"page_{page_number:04d}.png"
        module = self._load_pymupdf()
        if target.is_file() and not overwrite:
            pixmap = module.Pixmap(str(target))
            return self._result(
                document_id=document_id,
                page_number=page_number,
                source_private_path=normalized_source,
                source_hash=actual_source_hash,
                target=target,
                width=int(pixmap.width),
                height=int(pixmap.height),
                dpi=dpi,
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with module.open(source_path) as document:
                if page_number < 1 or page_number > int(document.page_count):
                    raise PdfPageRenderError(
                        f"page {page_number} is outside PDF page count {document.page_count}"
                    )
                page = document.load_page(page_number - 1)
                scale = dpi / 72
                pixmap = page.get_pixmap(matrix=module.Matrix(scale, scale), alpha=False)
                png_bytes = pixmap.tobytes("png")
                width = int(pixmap.width)
                height = int(pixmap.height)
        except PdfPageRenderError:
            raise
        except Exception as exc:
            raise PdfPageRenderError(f"failed to render {document_id} page {page_number}") from exc

        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_file.write(png_bytes)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)
            os.replace(temp_path, target)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        return self._result(
            document_id=document_id,
            page_number=page_number,
            source_private_path=normalized_source,
            source_hash=actual_source_hash,
            target=target,
            width=width,
            height=height,
            dpi=dpi,
        )

    @staticmethod
    def _load_pymupdf() -> Any:
        try:
            return importlib.import_module("pymupdf")
        except ImportError:
            try:
                return importlib.import_module("fitz")
            except ImportError as exc:
                raise PdfPageRenderError("PyMuPDF is required for selected-page rendering") from exc

    def _result(
        self,
        *,
        document_id: str,
        page_number: int,
        source_private_path: str,
        source_hash: str,
        target: Path,
        width: int,
        height: int,
        dpi: int,
    ) -> RenderedPdfPage:
        return RenderedPdfPage(
            document_id=document_id,
            page_number=page_number,
            source_private_path=source_private_path,
            source_file_sha256=source_hash,
            image_private_path=target.relative_to(self.private_root).as_posix(),
            image_sha256=sha256_file(target),
            width_pixels=width,
            height_pixels=height,
            dpi=dpi,
        )

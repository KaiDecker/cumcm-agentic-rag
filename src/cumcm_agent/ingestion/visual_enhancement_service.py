"""Selected-page rendering and auditable multimodal evidence generation."""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from cumcm_agent.ingestion.extraction_schemas import PdfExtractionResult
from cumcm_agent.ingestion.hashing import sha256_file
from cumcm_agent.ingestion.visual_enhancement_exceptions import (
    VisualEnhancementError,
    VisualEnhancementSourceChangedError,
)
from cumcm_agent.ingestion.visual_enhancement_schemas import (
    RenderedPdfPage,
    VisualConfidence,
    VisualEnhancementArtifact,
    VisualEnhancementRunSummary,
    VisualPageContent,
)
from cumcm_agent.ingestion.visual_enhancement_store import JsonVisualEnhancementStore
from cumcm_agent.ingestion.visual_review_schemas import (
    VisualReviewIssueType,
    VisualReviewQueueItem,
    VisualReviewStatus,
    utc_now,
)
from cumcm_agent.ingestion.visual_review_store import JsonVisualReviewQueueStore
from cumcm_agent.llm.exceptions import LlmError
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.schemas import (
    LlmImageDetail,
    LlmImageInput,
    LlmImageMediaType,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
)
from cumcm_agent.llm.structured import generate_structured

PROMPT_VERSION = "visual-page-v2"
MAX_SELECTED_PAGES = 25
CHINESE_CHARACTER_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
NON_CHINESE_TRANSCRIPTION_WARNING = "页面提取文本包含中文,但视觉转录没有保留中文正文,需要人工复核。"
NON_CHINESE_SUMMARY_WARNING = "视觉摘要没有使用中文,需要人工复核。"
NON_CHINESE_WARNINGS_WARNING = "一个或多个视觉警告没有使用中文,需要人工复核。"


def _contains_chinese(value: str) -> bool:
    """Return whether text contains at least one CJK unified ideograph."""

    return CHINESE_CHARACTER_RE.search(value) is not None


def enforce_chinese_review_language(
    result: VisualPageContent,
    *,
    source_text: str,
) -> VisualPageContent:
    """Flag provider output that violates the shared Chinese review-language policy."""

    language_warnings: list[str] = []
    if _contains_chinese(source_text) and not _contains_chinese(result.transcription_markdown):
        language_warnings.append(NON_CHINESE_TRANSCRIPTION_WARNING)
    if not _contains_chinese(result.visual_summary):
        language_warnings.append(NON_CHINESE_SUMMARY_WARNING)
    if result.warnings and any(not _contains_chinese(warning) for warning in result.warnings):
        language_warnings.append(NON_CHINESE_WARNINGS_WARNING)

    if not language_warnings:
        return result

    warnings = list(result.warnings)
    for warning in language_warnings:
        if warning not in warnings:
            warnings.append(warning)
    return result.model_copy(
        update={
            "warnings": warnings,
            "review_required": True,
        }
    )


class SelectedPageRenderer(Protocol):
    """Injectable selected-page renderer used by the service and tests."""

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
        """Render one verified page."""

        ...


def select_visual_review_items(
    items: Iterable[VisualReviewQueueItem],
    *,
    document_ids: set[str] | None = None,
    queue_item_ids: set[str] | None = None,
    max_pages: int = 5,
    retry_failed: bool = False,
    retry_correction_requested: bool = False,
) -> tuple[VisualReviewQueueItem, ...]:
    """Select a deterministic, cost-bounded subset without changing the queue."""

    if not 1 <= max_pages <= MAX_SELECTED_PAGES:
        raise ValueError(f"max_pages must be between 1 and {MAX_SELECTED_PAGES}")
    eligible_statuses = {VisualReviewStatus.PENDING}
    if retry_failed:
        eligible_statuses.add(VisualReviewStatus.FAILED)
    if retry_correction_requested:
        eligible_statuses.add(VisualReviewStatus.CORRECTION_REQUESTED)
    selected = [
        item
        for item in items
        if item.status in eligible_statuses
        and (document_ids is None or item.document_id in document_ids)
        and (queue_item_ids is None or item.queue_item_id in queue_item_ids)
    ]

    def priority(item: VisualReviewQueueItem) -> tuple[int, int, str]:
        invalid_unicode = VisualReviewIssueType.INVALID_UNICODE in item.issue_types
        return (0 if invalid_unicode else 1, -item.replacement_character_count, item.queue_item_id)

    return tuple(sorted(selected, key=priority)[:max_pages])


class VisualEnhancementService:
    """Consume selected queue pages and store separate multimodal-derived evidence."""

    def __init__(
        self,
        private_root: Path,
        *,
        provider: LlmProvider,
        renderer: SelectedPageRenderer,
        queue_store: JsonVisualReviewQueueStore | None = None,
        artifact_store: JsonVisualEnhancementStore | None = None,
    ) -> None:
        if not provider.capabilities.image_input:
            raise ValueError("visual enhancement requires an image-capable provider")
        if not (
            provider.capabilities.json_schema_output or provider.capabilities.json_object_output
        ):
            raise ValueError("visual enhancement requires structured JSON output support")
        self.private_root = private_root.resolve()
        self.provider = provider
        self.renderer = renderer
        self.queue_store = queue_store or JsonVisualReviewQueueStore(self.private_root)
        self.artifact_store = artifact_store or JsonVisualEnhancementStore(self.private_root)

    def run(
        self,
        *,
        document_ids: set[str] | None = None,
        queue_item_ids: set[str] | None = None,
        max_pages: int = 5,
        retry_failed: bool = False,
        retry_correction_requested: bool = False,
        model: str | None = None,
        detail: LlmImageDetail = LlmImageDetail.HIGH,
        dpi: int = 144,
        max_output_tokens: int = 2048,
        overwrite: bool = False,
    ) -> VisualEnhancementRunSummary:
        """Process a bounded selected set and atomically update queue states."""

        queue = list(self.queue_store.load())
        selected = select_visual_review_items(
            queue,
            document_ids=document_ids,
            queue_item_ids=queue_item_ids,
            max_pages=max_pages,
            retry_failed=retry_failed,
            retry_correction_requested=retry_correction_requested,
        )
        by_id = {item.queue_item_id: index for index, item in enumerate(queue)}
        processed = reused = completed = needs_review = failed = rendered = 0
        input_tokens = output_tokens = 0
        failure_messages: list[str] = []

        for item in selected:
            try:
                artifact, was_reused = self._enhance_item(
                    item,
                    model=model,
                    detail=detail,
                    dpi=dpi,
                    max_output_tokens=max_output_tokens,
                    overwrite=overwrite,
                )
                if was_reused:
                    reused += 1
                else:
                    processed += 1
                    rendered += 1
                    input_tokens += artifact.usage.input_tokens
                    output_tokens += artifact.usage.output_tokens
                new_status = self._status_for_result(artifact.result)
                if new_status is VisualReviewStatus.COMPLETED:
                    completed += 1
                else:
                    needs_review += 1
                queue[by_id[item.queue_item_id]] = item.model_copy(
                    update={
                        "status": new_status,
                        "resolution": None,
                        "updated_at": utc_now(),
                    }
                )
            except (
                LlmError,
                VisualEnhancementError,
                OSError,
                UnicodeError,
                ValidationError,
            ) as exc:
                failed += 1
                failure_messages.append(
                    f"{item.queue_item_id}: {type(exc).__name__}: {str(exc)[:300]}"
                )
                queue[by_id[item.queue_item_id]] = item.model_copy(
                    update={
                        "status": VisualReviewStatus.FAILED,
                        "resolution": None,
                        "updated_at": utc_now(),
                    }
                )

        if selected:
            self.queue_store.save(queue)
        return VisualEnhancementRunSummary(
            selected_count=len(selected),
            processed_count=processed,
            reused_count=reused,
            completed_count=completed,
            needs_review_count=needs_review,
            failed_count=failed,
            rendered_count=rendered,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            failure_messages=failure_messages,
        )

    def _enhance_item(
        self,
        item: VisualReviewQueueItem,
        *,
        model: str | None,
        detail: LlmImageDetail,
        dpi: int,
        max_output_tokens: int,
        overwrite: bool,
    ) -> tuple[VisualEnhancementArtifact, bool]:
        requested_model = model or "provider-default"
        if self.artifact_store.exists(item.document_id, item.page_number) and not overwrite:
            existing = self.artifact_store.get(item.document_id, item.page_number)
            if self._artifact_matches(
                existing,
                item=item,
                model=requested_model,
                detail=detail,
                dpi=dpi,
            ):
                return existing, True

        extraction_path = (self.private_root / item.extraction_artifact_path).resolve()
        if not extraction_path.is_relative_to(self.private_root) or not extraction_path.is_file():
            raise VisualEnhancementError(
                f"extraction artifact is missing: {item.extraction_artifact_path}"
            )
        actual_extraction_hash = sha256_file(extraction_path)
        if actual_extraction_hash != item.extraction_artifact_sha256:
            raise VisualEnhancementSourceChangedError(
                f"extraction artifact changed: {item.extraction_artifact_path}"
            )
        try:
            extraction = PdfExtractionResult.model_validate_json(
                extraction_path.read_text(encoding="utf-8")
            )
        except (json.JSONDecodeError, ValidationError) as exc:
            raise VisualEnhancementError(
                f"invalid extraction artifact: {item.extraction_artifact_path}"
            ) from exc
        if extraction.document_id != item.document_id:
            raise VisualEnhancementSourceChangedError("extraction document identity changed")
        if extraction.source_file_sha256 != item.source_file_sha256:
            raise VisualEnhancementSourceChangedError("extraction source hash changed")
        if item.page_number > len(extraction.pages):
            raise VisualEnhancementSourceChangedError("queued page no longer exists")
        page = extraction.pages[item.page_number - 1]

        rendered = self.renderer.render(
            document_id=item.document_id,
            page_number=item.page_number,
            source_private_path=item.source_private_path,
            expected_source_sha256=item.source_file_sha256,
            dpi=dpi,
            overwrite=overwrite,
        )
        image_path = (self.private_root / rendered.image_private_path).resolve()
        image_bytes = image_path.read_bytes()
        image = LlmImageInput(
            media_type=LlmImageMediaType.PNG,
            data_base64=base64.b64encode(image_bytes).decode("ascii"),
            detail=detail,
            image_sha256=rendered.image_sha256,
            source_name=f"{item.document_id}-page-{item.page_number:04d}.png",
        )
        request = LlmRequest(
            messages=[
                LlmMessage(
                    role=LlmMessageRole.USER,
                    content=self._prompt(item, page.text),
                )
            ],
            images=[image],
            model=model,
            max_output_tokens=max_output_tokens,
            metadata={
                "document_id": item.document_id,
                "page_number": str(item.page_number),
                "prompt_version": PROMPT_VERSION,
                "queue_item_id": item.queue_item_id,
            },
        )
        structured = generate_structured(self.provider, request, VisualPageContent)
        result = enforce_chinese_review_language(
            structured.data,
            source_text=page.text,
        )
        raw = structured.raw_response
        artifact = VisualEnhancementArtifact(
            queue_item_id=item.queue_item_id,
            document_id=item.document_id,
            page_number=item.page_number,
            source_private_path=item.source_private_path,
            source_file_sha256=item.source_file_sha256,
            extraction_artifact_path=item.extraction_artifact_path,
            extraction_artifact_sha256=item.extraction_artifact_sha256,
            rendered_page=rendered,
            provider=raw.provider,
            model=raw.model,
            prompt_version=PROMPT_VERSION,
            image_detail=detail,
            request_id=str(raw.request_id),
            provider_request_id=raw.provider_request_id,
            usage=raw.usage,
            attempt_count=raw.attempt_count,
            latency_ms=raw.latency_ms,
            result=result,
        )
        self.artifact_store.save(
            artifact,
            overwrite=self.artifact_store.exists(item.document_id, item.page_number),
        )
        return artifact, False

    @staticmethod
    def _artifact_matches(
        artifact: VisualEnhancementArtifact,
        *,
        item: VisualReviewQueueItem,
        model: str,
        detail: LlmImageDetail,
        dpi: int,
    ) -> bool:
        model_matches = model == "provider-default" or artifact.model == model
        return (
            artifact.queue_item_id == item.queue_item_id
            and artifact.source_file_sha256 == item.source_file_sha256
            and artifact.extraction_artifact_sha256 == item.extraction_artifact_sha256
            and artifact.prompt_version == PROMPT_VERSION
            and artifact.image_detail is detail
            and artifact.rendered_page.dpi == dpi
            and model_matches
        )

    @staticmethod
    def _status_for_result(result: VisualPageContent) -> VisualReviewStatus:
        if (
            result.review_required
            or result.confidence is VisualConfidence.LOW
            or bool(result.warnings)
        ):
            return VisualReviewStatus.NEEDS_REVIEW
        return VisualReviewStatus.COMPLETED

    @staticmethod
    def _prompt(item: VisualReviewQueueItem, extracted_text: str) -> str:
        excerpt = extracted_text[:8000]
        issues = ", ".join(issue.value for issue in item.issue_types)
        return (
            "请把这张数学建模论文 PDF 页面作为可复核的派生证据进行分析。"
            "只转录图像中明确可见的内容,不要根据常识补写缺失字符。"
            "transcription_markdown 必须忠实保留页面原始语言:中文正文使用中文,"
            "英文正文保留英文;不得用页面概述代替可见正文。"
            "清晰公式使用 LaTeX,表格使用 Markdown,代码使用纯文本代码块。"
            "visual_summary 和 warnings 必须使用简体中文。"
            "原论文中的拼写错误、符号不一致、疑似小数点错误或不规范记号必须原样保留,"
            "不要擅自修正,只在 warnings 中用中文说明。"
            "所有模糊字符、无法辨认的上下标、裁切内容和不确定关系都必须写入 warnings,"
            "并设置 review_required=true。原始 PDF 页面始终是最高权威来源。\n\n"
            f"文档:{item.document_id}\n页码:{item.page_number}\n"
            f"队列问题:{issues}\n现有文本提取结果(可能包含 U+FFFD 乱码,也可能不完整):\n"
            f"{excerpt or '[没有可用的文本提取结果]'}"
        )

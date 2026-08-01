# ruff: noqa: RUF001
"""Tests for deterministic paper structure segmentation."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from segmentation_test_helpers import make_extraction

from cumcm_agent.ingestion.extraction_schemas import PdfPageStatus
from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.segmentation_exceptions import NoReadablePaperTextError
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperSectionType,
    PaperSegmentationPolicy,
    SectionClassificationMethod,
)


def test_segments_common_modeling_paper_sections_with_page_provenance() -> None:
    extraction = make_extraction(
        [
            "1\n基于优化模型的示例论文\n摘要\n本文建立优化模型并完成求解。\n"
            "关键词：优化；调度\n1 问题重述\n这里是问题重述正文。",
            "2\n2 问题分析\n这里是问题分析正文。\n3 模型假设\n假设数据真实可靠。",
        ]
    )

    result = PaperStructureSegmenter().segment(extraction)

    assert [section.section_type for section in result.sections] == [
        PaperSectionType.TITLE,
        PaperSectionType.ABSTRACT,
        PaperSectionType.KEYWORDS,
        PaperSectionType.PROBLEM_RESTATEMENT,
        PaperSectionType.PROBLEM_ANALYSIS,
        PaperSectionType.ASSUMPTIONS,
    ]
    assert result.sections[0].title == "基于优化模型的示例论文"
    assert result.sections[4].page_start == 2
    assert all(chunk.document_id == extraction.document_id for chunk in result.chunks)
    assert all(chunk.page_numbers for chunk in result.chunks)
    assert "1" not in result.chunks[0].text


def test_unclassified_numbered_subheading_inherits_parent_section_type() -> None:
    extraction = make_extraction(
        ["论文标题\n五、模型的建立与求解\n建立总体模型。\n5.1.1 任务 1\n给出任务一的模型细节。"]
    )

    result = PaperStructureSegmenter().segment(extraction)

    parent, child = result.sections[1:]
    assert parent.section_type is PaperSectionType.MODEL_ESTABLISHMENT
    assert parent.classification_method is SectionClassificationMethod.RULE
    assert child.section_type is PaperSectionType.MODEL_ESTABLISHMENT
    assert child.classification_method is SectionClassificationMethod.INHERITED


def test_repeated_page_margins_and_page_numbers_are_removed() -> None:
    extraction = make_extraction(
        [
            "共同页眉\n1\n论文标题\n摘要\n第一页正文。\n共同页脚",
            "共同页眉\n2\n1 问题重述\n第二页正文。\n共同页脚",
            "共同页眉\n3\n2 问题分析\n第三页正文。\n共同页脚",
        ]
    )

    result = PaperStructureSegmenter().segment(extraction)
    combined = "\n".join(chunk.text for chunk in result.chunks)

    assert "共同页眉" not in combined
    assert "共同页脚" not in combined
    assert result.metrics.repeated_margin_line_count == 6
    assert result.metrics.omitted_line_count >= 9


def test_long_section_is_split_into_bounded_overlapping_chunks() -> None:
    paragraphs = [f"第{index}段" + "模型分析内容。" * 18 for index in range(1, 8)]
    extraction = make_extraction(["论文标题\n1 问题分析\n" + "\n\n".join(paragraphs)])
    policy = PaperSegmentationPolicy(
        max_chunk_characters=300,
        min_chunk_characters=50,
        overlap_characters=90,
    )

    result = PaperStructureSegmenter(policy=policy).segment(extraction)
    analysis_chunks = [
        chunk for chunk in result.chunks if chunk.section_type is PaperSectionType.PROBLEM_ANALYSIS
    ]

    assert len(analysis_chunks) >= 3
    assert all(chunk.character_count <= policy.max_chunk_characters for chunk in analysis_chunks)
    assert any(chunk.overlap_from_previous for chunk in analysis_chunks[1:])
    assert len({chunk.content_sha256 for chunk in analysis_chunks}) == len(analysis_chunks)


def test_content_without_headings_uses_a_safe_fallback_section() -> None:
    extraction = make_extraction(["这是一篇没有标准标题层级的正文。\n仍然需要保留全部内容。"])

    result = PaperStructureSegmenter().segment(extraction)

    assert result.sections[0].section_type is PaperSectionType.TITLE
    assert result.metrics.detected_heading_count == 0
    assert "no structural headings" in result.warnings[0]


def test_sparse_pages_can_be_excluded_and_empty_input_is_rejected() -> None:
    extraction = make_extraction(
        ["少量文字", ""],
        statuses=[PdfPageStatus.SPARSE_TEXT, PdfPageStatus.EMPTY],
    )
    segmenter = PaperStructureSegmenter(
        policy=PaperSegmentationPolicy(include_sparse_text_pages=False)
    )

    with pytest.raises(NoReadablePaperTextError, match="no readable text"):
        segmenter.segment(extraction)


def test_extraction_digest_changes_when_source_text_changes() -> None:
    first = make_extraction(["论文标题\n摘要\n原始正文。"])
    second = make_extraction(["论文标题\n摘要\n更新正文。"])

    assert PaperStructureSegmenter.extraction_sha256(
        first
    ) != PaperStructureSegmenter.extraction_sha256(second)


def test_decimal_values_and_table_rows_are_not_promoted_to_sections() -> None:
    extraction = make_extraction(
        [
            "论文标题\n4.2.3 模型的求解与结果分析\n"
            "1.48%\n285763242.9 40.51% 194237180.6\n"
            "结果表明模型能够完成分类。"
        ]
    )

    result = PaperStructureSegmenter().segment(extraction)

    assert len(result.sections) == 2
    assert result.sections[1].section_type is PaperSectionType.RESULTS_ANALYSIS
    assert "1.48%" in result.chunks[-1].text
    assert "285763242.9" in result.chunks[-1].text


def test_extraction_digest_ignores_extraction_timestamp_only() -> None:
    first = make_extraction(["论文标题\n摘要\n正文。"])
    second = first.model_copy(update={"extracted_at": datetime(2026, 8, 2, tzinfo=UTC)})

    assert PaperStructureSegmenter.extraction_sha256(
        first
    ) == PaperStructureSegmenter.extraction_sha256(second)

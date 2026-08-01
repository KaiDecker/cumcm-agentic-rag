"""Tests for paper segmentation artifact schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from segmentation_test_helpers import make_extraction

from cumcm_agent.ingestion.paper_segmentation import PaperStructureSegmenter
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperSegmentationPolicy,
    PaperSegmentationResult,
    PaperTextFragment,
)


def make_result() -> PaperSegmentationResult:
    """Build a valid segmentation artifact through the public segmenter."""

    return PaperStructureSegmenter().segment(
        make_extraction(["论文标题\n摘要\n正文内容。\n1 问题重述\n问题正文。"])
    )


def test_result_json_round_trip() -> None:
    result = make_result()

    restored = PaperSegmentationResult.model_validate_json(result.model_dump_json())

    assert restored == result
    assert restored.source_file_sha256 == "a" * 64


def test_policy_rejects_invalid_chunk_thresholds() -> None:
    with pytest.raises(ValidationError, match="cannot exceed"):
        PaperSegmentationPolicy(
            max_chunk_characters=300,
            min_chunk_characters=301,
        )

    with pytest.raises(ValidationError, match="smaller"):
        PaperSegmentationPolicy(
            max_chunk_characters=300,
            overlap_characters=300,
        )


def test_fragment_rejects_wrong_character_count() -> None:
    with pytest.raises(ValidationError, match="character_count"):
        PaperTextFragment(page_number=1, text="abc", character_count=2)


def test_chunk_rejects_text_that_disagrees_with_fragments() -> None:
    values = make_result().model_dump()
    values["chunks"][0]["text"] = "changed"

    with pytest.raises(ValidationError, match="newline-joined"):
        PaperSegmentationResult.model_validate(values)


def test_result_rejects_unknown_section_chunk_reference() -> None:
    values = make_result().model_dump()
    values["sections"][0]["chunk_ids"] = ["chunk_2018_a001_9999"]

    with pytest.raises(ValidationError, match="unknown chunk"):
        PaperSegmentationResult.model_validate(values)


def test_result_rejects_non_contiguous_chunk_sequences() -> None:
    values = make_result().model_dump()
    values["chunks"][0]["sequence"] = 2

    with pytest.raises(ValidationError, match="contiguous"):
        PaperSegmentationResult.model_validate(values)

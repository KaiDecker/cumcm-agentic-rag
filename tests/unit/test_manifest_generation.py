# ruff: noqa: RUF001
"""Tests for convention-based private PDF manifest generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from cumcm_agent.ingestion import (
    ManifestOutputExistsError,
    ManifestSourceValidationError,
    PdfManifestGenerator,
    PdfManifestIssueCode,
    load_jsonl_manifest,
)


def write_pdf(private_root: Path, relative_path: str, content: bytes) -> Path:
    """Create one private test PDF placeholder."""

    path = private_root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_inspect_generates_records_and_preserves_titles(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(
        private_root,
        "uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf",
        b"pdf-d029",
    )
    write_pdf(
        private_root,
        "uploads/2018/A/（A440）高温作业服设计.pdf",
        b"pdf-a440",
    )

    result = PdfManifestGenerator(private_root).inspect(start_year=2018, end_year=2024)

    assert result.is_valid is True
    assert result.scanned_pdf_count == 2
    assert [record.paper_code for record in result.records] == ["A440", "D029"]
    assert result.records[1].title_hint == "确定汽车装配顺序问题的算法"
    assert result.records[1].pdf_path == ("uploads/2021/D/(D029)确定汽车装配顺序问题的算法.pdf")
    assert result.records[1].resolved_document_id == "document_2021_d029"


def test_inspect_sorts_paper_codes_naturally(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2022/A/(A10)十号.pdf", b"pdf-10")
    write_pdf(private_root, "uploads/2022/A/(A2)二号.pdf", b"pdf-2")

    result = PdfManifestGenerator(private_root).inspect(start_year=2022, end_year=2022)

    assert [record.paper_code for record in result.records] == ["A2", "A10"]


def test_inspect_reports_invalid_filename(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/A001-title.pdf", b"bad-name")

    result = PdfManifestGenerator(private_root).inspect(start_year=2018, end_year=2024)

    assert result.is_valid is False
    assert result.issues[0].code is PdfManifestIssueCode.INVALID_FILENAME


def test_inspect_reports_folder_code_mismatch(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/(D029)标题.pdf", b"mismatch")

    result = PdfManifestGenerator(private_root).inspect(start_year=2018, end_year=2024)

    assert result.issues[0].code is PdfManifestIssueCode.FOLDER_CODE_MISMATCH


def test_inspect_reports_invalid_layout(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/(A001)标题.pdf", b"bad-layout")

    result = PdfManifestGenerator(private_root).inspect(start_year=2018, end_year=2024)

    assert result.issues[0].code is PdfManifestIssueCode.INVALID_LAYOUT


def test_inspect_skips_pdfs_outside_requested_year_range(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2017/A/(A001)旧论文.pdf", b"old")
    write_pdf(private_root, "uploads/2018/A/(A002)目标论文.pdf", b"selected")

    result = PdfManifestGenerator(private_root).inspect(start_year=2018, end_year=2024)

    assert result.scanned_pdf_count == 2
    assert result.selected_pdf_count == 1
    assert result.skipped_out_of_range_count == 1
    assert [record.paper_code for record in result.records] == ["A002"]


def test_inspect_rejects_duplicate_document_ids(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/(A001)第一份.pdf", b"first")
    write_pdf(private_root, "uploads/2021/A/(A001)第二份.pdf", b"second")

    result = PdfManifestGenerator(private_root).inspect(start_year=2021, end_year=2021)

    assert result.is_valid is False
    assert not result.candidates
    assert {issue.code for issue in result.issues} == {PdfManifestIssueCode.DUPLICATE_DOCUMENT_ID}


def test_inspect_rejects_duplicate_pdf_bytes(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/(A001)第一份.pdf", b"same")
    write_pdf(private_root, "uploads/2021/B/(B002)第二份.pdf", b"same")

    result = PdfManifestGenerator(private_root).inspect(start_year=2021, end_year=2021)

    assert result.is_valid is False
    assert not result.candidates
    assert {issue.code for issue in result.issues} == {PdfManifestIssueCode.DUPLICATE_FILE_CONTENT}


def test_generate_writes_loadable_manifest_and_requires_overwrite(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/D/(D029)论文标题.pdf", b"pdf")
    generator = PdfManifestGenerator(private_root)
    output = Path("manifests/pdf-corpus-2021-2021.jsonl")

    result = generator.generate(
        start_year=2021,
        end_year=2021,
        output_path=output,
    )

    manifest_path = private_root / output
    assert load_jsonl_manifest(manifest_path) == result.records
    with pytest.raises(ManifestOutputExistsError):
        generator.generate(
            start_year=2021,
            end_year=2021,
            output_path=output,
        )

    generator.generate(
        start_year=2021,
        end_year=2021,
        output_path=output,
        overwrite=True,
    )


def test_generate_does_not_write_invalid_manifest(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/invalid.pdf", b"invalid")
    output = Path("manifests/invalid.jsonl")

    with pytest.raises(ManifestSourceValidationError):
        PdfManifestGenerator(private_root).generate(
            start_year=2021,
            end_year=2021,
            output_path=output,
        )

    assert not (private_root / output).exists()


def test_generate_rejects_output_outside_private_root(tmp_path: Path) -> None:
    private_root = tmp_path / "private"
    write_pdf(private_root, "uploads/2021/A/(A001)论文.pdf", b"pdf")

    with pytest.raises(ValueError, match="under private_root"):
        PdfManifestGenerator(private_root).generate(
            start_year=2021,
            end_year=2021,
            output_path=tmp_path / "outside.jsonl",
        )

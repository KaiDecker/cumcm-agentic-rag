"""Tests for streaming source-file hashing."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from cumcm_agent.ingestion import sha256_file


def test_sha256_file_matches_standard_library(tmp_path: Path) -> None:
    path = tmp_path / "paper.pdf"
    content = b"%PDF-1.7\nexample paper content\n"
    path.write_bytes(content)

    assert sha256_file(path, chunk_size=7) == sha256(content).hexdigest()


def test_sha256_file_rejects_invalid_chunk_size(tmp_path: Path) -> None:
    path = tmp_path / "paper.pdf"
    path.write_bytes(b"content")

    with pytest.raises(ValueError, match="positive"):
        sha256_file(path, chunk_size=0)


def test_sha256_file_requires_existing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        sha256_file(tmp_path / "missing.pdf")

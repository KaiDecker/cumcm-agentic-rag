"""Streaming file hashing utilities for ingestion."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path


def sha256_file(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    """Return a lowercase SHA-256 digest without loading the full file."""

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if not path.is_file():
        raise FileNotFoundError(path)

    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(chunk_size), b""):
            digest.update(chunk)

    return digest.hexdigest()

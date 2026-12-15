"""Unit tests for YouTube URL parsing, SHA-256 deduplication, and chunking."""

import pytest

from app.ai.youtube_crew import TranscriptSegment, extract_video_id, format_timestamp
from app.core.errors import SourceExtractionError
from app.services.ingest_service import build_chunks_from_segments, compute_content_hash


def test_extract_video_id_supports_standard_short_and_embed_urls() -> None:
    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("https://youtu.be/dQw4w9WgXcQ?t=42") == "dQw4w9WgXcQ"
    assert extract_video_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_extract_video_id_rejects_invalid_urls() -> None:
    with pytest.raises(SourceExtractionError):
        extract_video_id("https://example.com/not-youtube")


def test_compute_content_hash_normalizes_whitespace_and_case() -> None:
    h1 = compute_content_hash("Hello   World\nTest")
    h2 = compute_content_hash("hello world test")
    assert h1 == h2


def test_build_chunks_preserves_timestamps() -> None:
    segs = [
        TranscriptSegment(text="A" * 700, start_seconds=10),
        TranscriptSegment(text="B" * 700, start_seconds=95),
    ]
    chunks = build_chunks_from_segments(segs, max_chars_per_chunk=1000)
    assert len(chunks) == 2
    assert chunks[0]["citation_label"] == format_timestamp(10)
    assert chunks[1]["citation_label"] == format_timestamp(95)

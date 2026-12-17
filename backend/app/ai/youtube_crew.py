"""CrewAI 2-agent YouTube transcript retrieval and topic-structuring pipeline."""

import asyncio
import logging
import os
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)

from app.core.config import Settings
from app.core.errors import ErrorCode, SourceExtractionError

logger = logging.getLogger("studynote.youtube_crew")

_VIDEO_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{11}$")


@dataclass
class TranscriptSegment:
    """Normalized lecture segment with start timestamp in seconds."""

    text: str
    start_seconds: int


def extract_video_id(youtube_url: str) -> str:
    """Extract an 11-character YouTube video ID from standard, short, or embed URLs."""
    parsed = urlparse(youtube_url.strip())
    host = parsed.netloc.lower().replace("www.", "")
    video_id: str | None = None

    if host == "youtu.be":
        video_id = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "m.youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
            parts = [p for p in parsed.path.split("/") if p]
            video_id = parts[1] if len(parts) >= 2 else None

    if not video_id or not _VIDEO_ID_RE.match(video_id):
        raise SourceExtractionError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid YouTube URL. Please provide a valid youtube.com or youtu.be link.",
        )
    return video_id


def format_timestamp(seconds: int) -> str:
    """Format seconds into [MM:SS] or [HH:MM:SS]."""
    mins, secs = divmod(max(0, seconds), 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"[{hours:02d}:{mins:02d}:{secs:02d}]"
    return f"[{mins:02d}:{secs:02d}]"


def fetch_raw_transcript(video_id: str) -> list[TranscriptSegment]:
    """Fetch timestamped captions via youtube-transcript-api with clean 422 fallback errors."""
    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id)
        segments = [
            TranscriptSegment(text=snippet.text.strip(), start_seconds=int(snippet.start))
            for snippet in fetched
            if snippet.text and snippet.text.strip()
        ]
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable, RequestBlocked) as exc:
        raise SourceExtractionError(
            ErrorCode.YOUTUBE_TRANSCRIPT_UNAVAILABLE,
            "YouTube captions are unavailable or blocked for this video. Paste the transcript instead.",
            details={"fallback_action": "paste_transcript", "reason": type(exc).__name__},
        ) from exc
    except Exception as exc:
        raise SourceExtractionError(
            ErrorCode.YOUTUBE_TRANSCRIPT_UNAVAILABLE,
            "Could not fetch YouTube transcript. Use 1-click Paste Transcript to continue.",
            details={"fallback_action": "paste_transcript"},
        ) from exc

    if not segments:
        raise SourceExtractionError(
            ErrorCode.YOUTUBE_TRANSCRIPT_UNAVAILABLE,
            "Transcript was empty. Please paste the lecture transcript.",
            details={"fallback_action": "paste_transcript"},
        )
    return segments


class YouTubeTranscriptCrew:
    """2-agent CrewAI pipeline that retrieves captions and cleans ASR noise."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def run(self, youtube_url: str) -> tuple[str, list[TranscriptSegment], str]:
        """Return (video_id, segments, duration_label) using CrewAI with deterministic fallback."""
        video_id = extract_video_id(youtube_url)
        raw_segments = await asyncio.to_thread(fetch_raw_transcript, video_id)
        total_secs = raw_segments[-1].start_seconds if raw_segments else 0
        duration_label = format_timestamp(total_secs).strip("[]")

        if not self.settings.crewai_enabled or not self.settings.gemini_api_key:
            return video_id, raw_segments, duration_label

        try:
            cleaned = await asyncio.wait_for(
                asyncio.to_thread(self._run_crew_structuring, video_id, raw_segments),
                timeout=self.settings.crewai_timeout_seconds,
            )
            return video_id, cleaned, duration_label
        except Exception as exc:
            logger.warning("crewai_structuring_fallback video_id=%s error=%s", video_id, exc)
            return video_id, raw_segments, duration_label

    def _run_crew_structuring(
        self,
        video_id: str,
        raw_segments: list[TranscriptSegment],
    ) -> list[TranscriptSegment]:
        """Run CrewAI Agent 1 (Retriever) + Agent 2 (Structurer) using Gemini."""
        from crewai import LLM, Agent, Crew, Process, Task
        from crewai.tools import tool

        os.environ.setdefault("GEMINI_API_KEY", self.settings.gemini_api_key)
        llm = LLM(model=f"gemini/{self.settings.gemini_model}", api_key=self.settings.gemini_api_key)

        preview_limit = 60
        sample_preview = "\n".join(
            f"{format_timestamp(seg.start_seconds)} {seg.text}" for seg in raw_segments[:preview_limit]
        )

        @tool("read_transcript_preview")
        def read_transcript_preview(target_video_id: str) -> str:
            """Return timestamped transcript preview for the requested YouTube video."""
            return f"Video {target_video_id} transcript preview:\n<transcript_preview>\n{sample_preview}\n</transcript_preview>"

        retriever = Agent(
            role="Lecture Transcript Retriever",
            goal="Verify and inspect timestamped YouTube lecture captions.",
            backstory="Specialist in extracting clean educational lecture transcripts.",
            tools=[read_transcript_preview],
            llm=llm,
            verbose=False,
        )
        structurer = Agent(
            role="Academic Transcript Editor",
            goal="Clean ASR filler noise while preserving exact [MM:SS] timestamps.",
            backstory="Turns noisy auto-captions into crisp academic lecture paragraphs.",
            llm=llm,
            verbose=False,
        )

        t1 = Task(
            description=f"Read transcript preview for video {video_id} using read_transcript_preview.",
            expected_output="Verified timestamped transcript preview.",
            agent=retriever,
        )
        t2 = Task(
            description="Clean filler words and fix punctuation while keeping every [MM:SS] timestamp prefix intact.",
            expected_output="Cleaned lines formatted as '[MM:SS] sentence'.",
            agent=structurer,
            context=[t1],
        )

        crew = Crew(agents=[retriever, structurer], tasks=[t1, t2], process=Process.sequential, verbose=False)
        result = str(crew.kickoff()).strip()

        parsed_segments: list[TranscriptSegment] = []
        for line in result.splitlines():
            match = re.match(r"^\[(\d{1,2}):(\d{2})(?::(\d{2}))?\]\s*(.+)$", line.strip())
            if match:
                g1, g2, g3, text = match.groups()
                secs = (int(g1) * 3600 + int(g2) * 60 + int(g3)) if g3 else (int(g1) * 60 + int(g2))
                if text.strip():
                    parsed_segments.append(TranscriptSegment(text=text.strip(), start_seconds=secs))

        if len(parsed_segments) < 3:
            return raw_segments
        # Preserve remaining segments beyond preview_limit so long lectures are never truncated.
        return parsed_segments + raw_segments[preview_limit:]

"""Layer 04 Tools: tenant-scoped agentic study tools invoked by the Doubt Solver agent."""

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.study_repo import StudyRepository

_CROSS_LECTURE_RE = re.compile(
    r"\b(?:other\s+lectures?|another\s+lecture|previous\s+lecture|my\s+library|across\s+lectures?)\b",
    re.IGNORECASE,
)
_NOTES_TOOL_RE = re.compile(
    r"\b(?:my\s+notes|generated\s+notes|exam\s+tips?|note\s+summary|key\s+points?\s+in\s+notes)\b",
    re.IGNORECASE,
)
_FLASHCARD_TOOL_RE = re.compile(
    r"\b(?:flashcards?|due\s+cards?|spaced\s+repetition|sm-?2|review\s+backlog)\b",
    re.IGNORECASE,
)


@dataclass
class ToolExecutionResult:
    """Output from a Layer 04 tool call with audit metadata."""

    tool_name: str
    context_block: str
    citations: list[str]


def detect_requested_tools(question: str) -> list[str]:
    """Select which deterministic study tools the tutor agent should invoke for the query."""
    tools: list[str] = []
    if _CROSS_LECTURE_RE.search(question):
        tools.append("search_other_lectures")
    if _NOTES_TOOL_RE.search(question):
        tools.append("get_lecture_notes_summary")
    if _FLASHCARD_TOOL_RE.search(question):
        tools.append("get_due_flashcards_summary")
    return tools


async def run_tutor_tools(
    db: AsyncSession,
    *,
    study_repo: StudyRepository,
    user_key: str,
    source_id: str,
    question: str,
) -> list[ToolExecutionResult]:
    """Execute selected Layer 04 tools strictly scoped to user_key (Layer 05 Permissions)."""
    requested = detect_requested_tools(question)
    results: list[ToolExecutionResult] = []

    for tool_name in requested:
        if tool_name == "search_other_lectures":
            hits = await study_repo.search_lexical_chunks(
                db,
                user_key=user_key,
                query=question,
                exclude_source_id=source_id,
                top_k=3,
            )
            if hits:
                lines = "\n".join(f"{h.citation_label} [{h.source_title}] {h.text}" for h in hits)
                results.append(
                    ToolExecutionResult(
                        tool_name=tool_name,
                        context_block=f"[Tool: search_other_lectures]\n{lines}",
                        citations=[h.citation_label for h in hits if h.citation_label],
                    )
                )
            else:
                results.append(
                    ToolExecutionResult(
                        tool_name=tool_name,
                        context_block="[Tool: search_other_lectures]\nNo matching concepts found in other lectures.",
                        citations=[],
                    )
                )

        elif tool_name == "get_lecture_notes_summary":
            note = await study_repo.get_note(db, source_id=source_id, user_key=user_key)
            if note and isinstance(note.payload_json, dict):
                sections = note.payload_json.get("sections", [])[:4]
                summary_lines: list[str] = []
                cites: list[str] = []
                for sec in sections:
                    heading = sec.get("topic_heading", "")
                    ref = sec.get("time_ref", "")
                    pts = "; ".join(sec.get("key_points", [])[:2])
                    summary_lines.append(f"- {heading} {ref}: {pts}".strip())
                    if ref:
                        cites.append(ref)
                results.append(
                    ToolExecutionResult(
                        tool_name=tool_name,
                        context_block="[Tool: get_lecture_notes_summary]\n" + "\n".join(summary_lines),
                        citations=cites,
                    )
                )
            else:
                results.append(
                    ToolExecutionResult(
                        tool_name=tool_name,
                        context_block="[Tool: get_lecture_notes_summary]\nNo generated notes exist for this lecture yet.",
                        citations=[],
                    )
                )

        elif tool_name == "get_due_flashcards_summary":
            all_cards = await study_repo.list_flashcards(db, source_id=source_id, user_key=user_key)
            due_cards = await study_repo.list_due_flashcards(db, user_key=user_key, source_id=source_id)
            preview = "; ".join(c.question for c in due_cards[:3])
            block = (
                f"[Tool: get_due_flashcards_summary]\n"
                f"Total flashcards for lecture: {len(all_cards)}. Due for review now: {len(due_cards)}."
                + (f" Sample due questions: {preview}" if preview else "")
            )
            results.append(ToolExecutionResult(tool_name=tool_name, context_block=block, citations=[]))

    return results

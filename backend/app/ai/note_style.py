"""Deterministic post-processor that strips AI filler and polishes notes to real student style."""

import re

from app.schemas.note import NoteComparison, NoteSection, StudyNotesPayload

# Common stiff AI-generated openers stripped from bullet lines (zero LLM cost).
_AI_OPENERS_RE = re.compile(
    r"^(?:"
    r"it is (?:important|worth|essential|crucial) (?:to (?:note|remember|understand)|noting) that|"
    r"it should be noted that|"
    r"in this section,?\s*(?:we (?:explore|discuss|cover|learn)|the lecture covers)|"
    r"this section (?:explains|covers|discusses|highlights|focuses on)|"
    r"as mentioned (?:earlier|above|previously),?|"
    r"(?:furthermore|additionally|moreover|consequently|subsequently),|"
    r"in (?:conclusion|summary),|"
    r"to summarize,"
    r")\s*",
    re.IGNORECASE,
)

_EMPTY_PLACEHOLDERS = frozenset({"", "n/a", "na", "none", "null", "-", "—"})
_BACKTICK_SPLIT_RE = re.compile(r"(`[^`]*`)")


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[ \t]+", " ", value.strip())
    return "" if cleaned.lower() in _EMPTY_PLACEHOLDERS else cleaned


def _optional_text(value: str | None) -> str | None:
    cleaned = _clean_text(value)
    if not cleaned:
        return None
    return normalize_student_symbols(strip_ai_filler(cleaned))


def strip_ai_filler(text: str) -> str:
    """Remove robotic AI lead-in phrases while preserving original meaning and casing."""
    cleaned = _clean_text(text)
    if not cleaned:
        return ""
    # Apply up to twice in case two fillers stack ("Furthermore, it is important to note that...").
    for _ in range(2):
        updated = _AI_OPENERS_RE.sub("", cleaned).strip()
        if updated == cleaned:
            break
        cleaned = updated
    if cleaned and cleaned[0].islower() and not cleaned.startswith(("e.g.", "i.e.", "vs ", "w/")):
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def normalize_student_symbols(text: str) -> str:
    """Replace ASCII arrows outside inline backticks with crisp handwritten shorthand symbols."""
    parts = _BACKTICK_SPLIT_RE.split(text)
    for idx in range(0, len(parts), 2):
        segment = parts[idx]
        segment = segment.replace("<->", "↔").replace("-->", "→").replace("->", "→").replace("=>", "⇒")
        parts[idx] = segment
    return "".join(parts)


def _clean_line(text: str) -> str:
    return normalize_student_symbols(strip_ai_filler(text))


def _dedupe_preserve_order(items: list[str], *, limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = _clean_line(item)
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
            if len(result) >= limit:
                break
    return result


def _clean_comparison(comparison: NoteComparison | None) -> NoteComparison | None:
    if comparison is None:
        return None
    rows = [
        row.model_copy(
            update={
                "aspect": _clean_line(row.aspect),
                "left": _clean_line(row.left),
                "right": _clean_line(row.right),
            }
        )
        for row in comparison.rows
        if _clean_text(row.aspect) and (_clean_text(row.left) or _clean_text(row.right))
    ]
    if not rows:
        return None
    return NoteComparison(
        left_label=_clean_line(comparison.left_label) or "Option A",
        right_label=_clean_line(comparison.right_label) or "Option B",
        rows=rows[:8],
    )


def _filter_valid_highlights(phrases: list[str], key_points: list[str]) -> list[str]:
    haystack = "\n".join(key_points).lower()
    seen: set[str] = set()
    valid: list[str] = []
    for raw in phrases:
        phrase = normalize_student_symbols(_clean_text(raw))
        key = phrase.lower()
        if len(phrase) >= 2 and key not in seen and key in haystack:
            seen.add(key)
            valid.append(phrase)
            if len(valid) >= 6:
                break
    return valid


def humanize_notes_payload(notes: StudyNotesPayload) -> StudyNotesPayload:
    """Polish generated notes into authentic, filler-free student notebook format."""
    seen_tips: set[str] = set()
    cleaned_sections: list[NoteSection] = []

    for section in notes.sections:
        points = _dedupe_preserve_order(section.key_points, limit=25)
        if not points:
            continue

        tip_text = _clean_line(section.exam_tip)
        if tip_text.lower() in seen_tips or tip_text.lower() in _EMPTY_PLACEHOLDERS:
            tip_text = ""
        elif tip_text:
            seen_tips.add(tip_text.lower())

        cleaned_sections.append(
            section.model_copy(
                update={
                    "topic_heading": _clean_line(section.topic_heading) or "Topic Notes",
                    "cue_question": _clean_line(section.cue_question),
                    "time_ref": _clean_text(section.time_ref),
                    "key_points": points,
                    "highlighted_phrases": _filter_valid_highlights(section.highlighted_phrases, points),
                    "definition_or_formula": _optional_text(section.definition_or_formula),
                    "flow_steps": _dedupe_preserve_order(section.flow_steps, limit=8),
                    "comparison": _clean_comparison(section.comparison),
                    "worked_example": _optional_text(section.worked_example),
                    "memory_hook": _optional_text(section.memory_hook),
                    "common_mistake": _optional_text(section.common_mistake),
                    "exam_tip": tip_text,
                }
            )
        )

    return notes.model_copy(
        update={
            "big_picture": _clean_line(notes.big_picture),
            "key_symbols": _dedupe_preserve_order(notes.key_symbols, limit=10),
            "sections": cleaned_sections or notes.sections,
            "self_test_questions": _dedupe_preserve_order(notes.self_test_questions, limit=6),
        }
    )

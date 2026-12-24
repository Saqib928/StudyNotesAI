"""Unit tests for human-style study notes post-processing, backward compat, and Markdown export."""

from app.ai.note_style import humanize_notes_payload, normalize_student_symbols, strip_ai_filler
from app.core.config import Settings
from app.schemas.note import ComparisonRow, NoteComparison, NoteSection, StudyNotesPayload
from app.services.notes_service import NotesService


def test_strip_ai_filler_removes_stacked_robotic_openers() -> None:
    cleaned = strip_ai_filler("Furthermore, it is important to note that Raft uses majority quorums.")
    assert cleaned == "Raft uses majority quorums."
    assert strip_ai_filler("e.g. 5 nodes need 3 votes") == "e.g. 5 nodes need 3 votes"
    assert strip_ai_filler("N/A") == ""


def test_normalize_student_symbols_skips_inline_code() -> None:
    raw = "Heartbeat stops -> new leader, but keep `ptr->next => val` intact."
    out = normalize_student_symbols(raw)
    assert "Heartbeat stops → new leader" in out
    assert "`ptr->next => val`" in out


def test_humanize_notes_dedupes_tips_filters_highlights_and_drops_empty_boxes() -> None:
    payload = StudyNotesPayload(
        subject="OS",
        lecture_title="Deadlocks",
        exam_mode="quick_revision",
        big_picture="It is worth noting that deadlocks happen when processes wait forever.",
        sections=[
            NoteSection(
                topic_heading="Four Coffman Conditions",
                cue_question="What causes deadlock?",
                time_ref="[04:10]",
                key_points=[
                    "Additionally, circular wait forms a cycle -> deadlock.",
                    "Break any 1 condition to prevent it.",
                ],
                highlighted_phrases=["circular wait", "phrase not in bullets"],
                worked_example="N/A",
                memory_hook="None",
                common_mistake="Starvation != deadlock",
                exam_tip="Memorize all 4 names.",
            ),
            NoteSection(
                topic_heading="Banker's Algorithm",
                time_ref="[12:00]",
                key_points=["Checks if state stays safe before granting resources."],
                comparison=NoteComparison(left_label="Safe", right_label="Unsafe", rows=[]),
                exam_tip="memorize all 4 names.",
            ),
        ],
        self_test_questions=[f"Question {i}?" for i in range(8)],
    )

    cleaned = humanize_notes_payload(payload)
    assert cleaned.big_picture == "Deadlocks happen when processes wait forever."
    sec0, sec1 = cleaned.sections
    assert sec0.key_points[0] == "Circular wait forms a cycle → deadlock."
    assert sec0.highlighted_phrases == ["circular wait"]
    assert sec0.worked_example is None
    assert sec0.memory_hook is None
    assert sec0.exam_tip == "Memorize all 4 names."
    assert sec1.exam_tip == ""
    assert sec1.comparison is None
    assert len(cleaned.self_test_questions) == 6


def test_legacy_v1_notes_payload_stays_backward_compatible() -> None:
    legacy_json = {
        "subject": "DBMS",
        "lecture_title": "Normalization",
        "exam_mode": "quick_revision",
        "sections": [
            {
                "topic_heading": "1NF",
                "time_ref": "[Page 2]",
                "key_points": ["Atomic values only."],
                "highlighted_phrases": ["Atomic values"],
                "definition_or_formula": None,
                "exam_tip": "No repeating groups.",
            }
        ],
    }
    parsed = StudyNotesPayload.model_validate(legacy_json)
    assert parsed.big_picture == ""
    assert parsed.self_test_questions == []
    assert parsed.sections[0].flow_steps == []
    assert parsed.sections[0].comparison is None


def test_to_markdown_renders_all_cornell_and_student_blocks() -> None:
    notes = StudyNotesPayload(
        subject="CN",
        lecture_title="TCP Handshake",
        exam_mode="exam_detailed",
        big_picture="Both sides agree on starting sequence numbers before sending bytes.",
        key_symbols=["SYN = synchronize", "ACK = acknowledge"],
        sections=[
            NoteSection(
                topic_heading="3-Way Handshake",
                cue_question="Why 3 packets not 2?",
                time_ref="[03:20]",
                key_points=["Client picks ISN and sends SYN."],
                flow_steps=["SYN", "SYN-ACK", "ACK"],
                comparison=NoteComparison(
                    left_label="TCP",
                    right_label="UDP",
                    rows=[ComparisonRow(aspect="Handshake", left="Yes", right="No")],
                ),
                worked_example="seq=100 -> ack=101",
                memory_hook="SSA = See Same Address",
                common_mistake="ACK number is seq + 1, not seq.",
                exam_tip="Draw the ladder diagram for full marks.",
            )
        ],
        self_test_questions=["Why can't a 2-way handshake guarantee duplex sync?"],
    )
    svc = NotesService(settings=Settings(), cache=None, quota_service=None, gemini=None)  # type: ignore[arg-type]
    md = svc.to_markdown(notes)

    assert "> **Big Picture:**" in md
    assert "**Notation / Symbols:** SYN = synchronize · ACK = acknowledge" in md
    assert "*Cue: Why 3 packets not 2?*" in md
    assert "**Flow:** SYN → SYN-ACK → ACK" in md
    assert "| Aspect | TCP | UDP |" in md
    assert "> **Example / Dry Run:** seq=100 -> ack=101" in md
    assert "> **Memory Hook:** SSA = See Same Address" in md
    assert "> **Watch Out (Common Trap):** ACK number is seq + 1, not seq." in md
    assert "> **Exam Tip:** Draw the ladder diagram for full marks." in md
    assert "- [ ] Why can't a 2-way handshake guarantee duplex sync?" in md

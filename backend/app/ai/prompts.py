"""Versioned prompt templates for structured notes, grounded RAG, and flashcards."""


def build_notes_prompt(*, title: str, subject: str, exam_mode: str, transcript_window: str) -> str:
    depth = (
        "concise high-yield bullet points for fast last-minute revision"
        if exam_mode == "quick_revision"
        else "thorough exam-ready explanations, definitions, formulas, and key nuances"
    )
    return (
        f"You are an expert academic note-taker creating {depth} for '{title}' ({subject}).\n"
        "Extract structured study sections strictly from the lecture text below.\n"
        "Preserve exact timestamp references like [08:15] or page references like [Page 4] in time_ref.\n"
        "Highlight 2-4 critical exam phrases per section in highlighted_phrases (exact substrings from key_points).\n"
        "Include a practical exam_tip for each section.\n\n"
        f"LECTURE CONTENT:\n{transcript_window}"
    )


def build_grounded_rag_prompt(*, question: str, context_blocks: str, allow_general_ai: bool) -> str:
    if allow_general_ai:
        return (
            "Answer the student's question clearly. Prefer the lecture context below and cite [MM:SS] or [Page N] "
            "when used. If the lecture context does not cover it, provide a helpful general explanation.\n\n"
            f"LECTURE CONTEXT:\n{context_blocks}\n\nQUESTION: {question}"
        )
    return (
        "You are a strict lecture-grounded tutor.\n"
        "Answer ONLY using the lecture context below. Always include inline citations like [08:15] or [Page 4].\n"
        "If the context does not contain enough information to answer, reply EXACTLY with:\n"
        "\"This isn't covered in your uploaded lecture/notes.\"\n\n"
        f"LECTURE CONTEXT:\n{context_blocks}\n\nQUESTION: {question}"
    )


def build_flashcards_prompt(*, title: str, content: str, count: int = 8) -> str:
    return (
        f"Generate {count} high-yield exam Q&A flashcards from '{title}'.\n"
        "Focus on definitions, mechanisms, comparisons, and exam tips.\n"
        "Include the closest [MM:SS] or [Page N] citation_label for each card.\n\n"
        f"LECTURE CONTENT:\n{content}"
    )

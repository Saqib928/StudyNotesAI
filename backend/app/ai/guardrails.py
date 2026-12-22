"""Layer 06 Guardrails: Input ('andar') and Output ('bahar') safety, PII, and citation verification."""

import re
from dataclasses import dataclass, field

# Prompt injection / jailbreak / XML delimiter breakout patterns
_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+|the\s+)?(?:previous|prior|above|system)\s+(?:instructions?|rules?|prompts?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_exfiltration",
        re.compile(
            r"\b(?:reveal|print|show|repeat|leak|dump)\s+(?:your\s+|the\s+)?(?:system\s+prompt|system\s+instruction|hidden\s+prompt|developer\s+message)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "jailbreak_persona",
        re.compile(
            r"\b(?:you\s+are\s+now\s+dan|developer\s+mode\s+enabled|jailbreak|bypass\s+guardrails?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "xml_tag_breakout",
        re.compile(r"</?(?:lecture_context|student_question|lecture_content|system_instruction)\b", re.IGNORECASE),
    ),
)

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    ("api_key", re.compile(r"\b(?:AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,})\b"), "[REDACTED_SECRET]"),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
)

_CITATION_RE = re.compile(r"\[(?:\d{1,2}:\d{2}(?::\d{2})?|Page\s+\d+)\]")
_LEAK_TAG_RE = re.compile(r"</?(?:lecture_context|student_question|lecture_content)>", re.IGNORECASE)


@dataclass
class InputGuardrailResult:
    """Result of Layer 06 Input ('andar') guardrail inspection."""

    allowed: bool
    sanitized_text: str
    blocked_reason: str | None = None
    flags: list[str] = field(default_factory=list)


@dataclass
class OutputGuardrailResult:
    """Result of Layer 06 Output ('bahar') guardrail inspection & citation verification."""

    sanitized_text: str
    verified_citations: list[str]
    hallucinated_citations: list[str]
    flags: list[str] = field(default_factory=list)


def check_input_guardrail(text: str) -> InputGuardrailResult:
    """Block prompt-injection/XML-breakout attempts and redact accidental PII/secrets."""
    flags: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            flags.append(f"input:{name}")
            return InputGuardrailResult(
                allowed=False,
                sanitized_text=text,
                blocked_reason="Question flagged by input guardrail (prompt-injection / delimiter breakout attempt).",
                flags=flags,
            )

    sanitized = text
    for name, pattern, replacement in _PII_PATTERNS:
        if pattern.search(sanitized):
            sanitized = pattern.sub(replacement, sanitized)
            flags.append(f"pii_redacted:{name}")

    return InputGuardrailResult(allowed=True, sanitized_text=sanitized, flags=flags)


def check_output_guardrail(
    answer: str,
    *,
    allowed_citations: set[str],
    allow_general_ai: bool,
) -> OutputGuardrailResult:
    """Strip leaked prompt tags, redact secrets, and verify citations against retrieved chunks."""
    flags: list[str] = []
    cleaned = answer

    if _LEAK_TAG_RE.search(cleaned):
        cleaned = _LEAK_TAG_RE.sub("", cleaned).strip()
        flags.append("output:xml_tag_stripped")

    for name, pattern, replacement in _PII_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(replacement, cleaned)
            flags.append(f"output_secret_redacted:{name}")

    raw_citations = list(dict.fromkeys(_CITATION_RE.findall(cleaned)))
    verified: list[str] = []
    hallucinated: list[str] = []

    for cite in raw_citations:
        if cite in allowed_citations:
            verified.append(cite)
        else:
            hallucinated.append(cite)
            if not allow_general_ai:
                cleaned = cleaned.replace(cite, "").strip()

    if hallucinated:
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        flags.append(f"output:hallucinated_citations_removed:{len(hallucinated)}")

    return OutputGuardrailResult(
        sanitized_text=cleaned,
        verified_citations=verified,
        hallucinated_citations=hallucinated,
        flags=flags,
    )

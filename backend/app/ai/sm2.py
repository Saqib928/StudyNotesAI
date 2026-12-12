"""Pure deterministic SM-2 spaced repetition scheduling algorithm."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

ReviewRating = Literal["Again", "Hard", "Good", "Easy"]

_QUALITY_MAP: dict[ReviewRating, int] = {
    "Again": 1,
    "Hard": 3,
    "Good": 4,
    "Easy": 5,
}


@dataclass
class Sm2State:
    """Updated SM-2 scheduling state after a single recall review."""

    easiness_factor: float
    interval_days: int
    repetitions: int
    next_review_at: datetime


def calculate_sm2(
    *,
    rating: ReviewRating,
    easiness_factor: float,
    interval_days: int,
    repetitions: int,
    now: datetime | None = None,
) -> Sm2State:
    """Compute next SM-2 interval, repetitions, easiness factor (min 1.3), and due timestamp."""
    quality = _QUALITY_MAP[rating]
    current_time = now or datetime.now(UTC)

    new_ef = easiness_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ef = round(max(1.3, new_ef), 2)

    if quality < 3:
        new_reps = 0
        new_interval = 1 if rating == "Hard" else 0
    else:
        new_reps = repetitions + 1
        if new_reps == 1:
            new_interval = 1
        elif new_reps == 2:
            new_interval = 3 if rating == "Good" else 6
        else:
            new_interval = max(1, round(interval_days * new_ef))

        if rating == "Easy" and new_reps >= 2:
            new_interval = max(new_interval + 1, round(new_interval * 1.25))

    next_due = current_time + timedelta(days=new_interval)
    return Sm2State(
        easiness_factor=new_ef,
        interval_days=new_interval,
        repetitions=new_reps,
        next_review_at=next_due,
    )

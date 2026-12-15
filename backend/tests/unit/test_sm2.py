"""Unit tests for deterministic SM-2 spaced repetition math."""

from datetime import UTC, datetime

from app.ai.sm2 import calculate_sm2


def test_sm2_first_good_review_schedules_1_day() -> None:
    now = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
    res = calculate_sm2(rating="Good", easiness_factor=2.5, interval_days=0, repetitions=0, now=now)
    assert res.repetitions == 1
    assert res.interval_days == 1
    assert res.easiness_factor >= 1.3
    assert res.next_review_at > now


def test_sm2_again_resets_repetitions_and_keeps_min_ef() -> None:
    now = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
    res = calculate_sm2(rating="Again", easiness_factor=1.3, interval_days=6, repetitions=3, now=now)
    assert res.repetitions == 0
    assert res.interval_days == 0
    assert res.easiness_factor == 1.3
    assert res.next_review_at == now


def test_sm2_easy_grows_interval_faster_than_good() -> None:
    now = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
    good = calculate_sm2(rating="Good", easiness_factor=2.5, interval_days=3, repetitions=2, now=now)
    easy = calculate_sm2(rating="Easy", easiness_factor=2.5, interval_days=3, repetitions=2, now=now)
    assert easy.interval_days > good.interval_days

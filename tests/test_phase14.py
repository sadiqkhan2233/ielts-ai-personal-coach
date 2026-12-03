"""Offline tests for Phase 14 mistake-review scheduling."""
from datetime import datetime, timedelta, timezone

import pytest

from src.phase14 import is_error_due, review_due_at


@pytest.mark.parametrize(("rating", "days"), [
    ("Again", 1), ("Hard", 2), ("Good", 4), ("Easy", 7),
])
def test_review_rating_sets_expected_interval(rating, days):
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    assert review_due_at(rating, now) == now + timedelta(days=days)


def test_invalid_rating_is_rejected():
    with pytest.raises(ValueError):
        review_due_at("Maybe")


def test_unscheduled_error_is_due():
    assert is_error_due({"next_review_at": None})


def test_past_review_date_is_due():
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert is_error_due({"next_review_at": "2026-12-02T10:00:00+00:00"}, now)


def test_future_review_date_is_not_due():
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert not is_error_due({"next_review_at": "2026-12-05T10:00:00+00:00"}, now)


def test_invalid_timestamp_is_treated_as_due():
    assert is_error_due({"next_review_at": "not-a-date"})

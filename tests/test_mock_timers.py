"""Regression tests for persisted mock-test countdown calculations."""
from datetime import datetime, timedelta, timezone

from src.ui import _mock_timer_remaining


def test_mock_timer_remaining_counts_down_from_future_deadline():
    deadline = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    remaining = _mock_timer_remaining(deadline)
    assert remaining is not None
    assert 1 <= remaining <= 120


def test_mock_timer_remaining_returns_zero_after_deadline():
    deadline = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    assert _mock_timer_remaining(deadline) == 0


def test_mock_timer_remaining_handles_missing_or_invalid_deadline():
    assert _mock_timer_remaining(None) is None
    assert _mock_timer_remaining("not-a-date") is None

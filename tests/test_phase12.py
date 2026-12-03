"""Offline tests for Phase 12 exam-date study planning."""
from datetime import date, timedelta

import pytest

from src.phase12 import build_exam_schedule


TODAY = date(2026, 12, 3)


def test_schedule_has_seven_days_four_skills_and_exact_daily_minutes():
    result = build_exam_schedule(TODAY + timedelta(days=30), 60, 7.0, TODAY)
    assert result["days_remaining"] == 30
    assert len(result["weekly_schedule"]) == 7
    for day in result["weekly_schedule"]:
        assert len(day["activities"]) == 4
        assert {item["skill"] for item in day["activities"]} == {
            "Listening", "Reading", "Writing", "Speaking"
        }
        assert sum(item["minutes"] for item in day["activities"]) == 60


def test_short_window_limits_schedule_to_days_before_exam():
    result = build_exam_schedule(TODAY + timedelta(days=2), 45, 6.5, TODAY)
    assert len(result["weekly_schedule"]) == 2
    assert result["weeks_remaining"] == 1
    assert result["target_band"] == 6.5


@pytest.mark.parametrize("offset", [0, 366])
def test_rejects_exam_dates_outside_supported_window(offset):
    with pytest.raises(ValueError):
        build_exam_schedule(TODAY + timedelta(days=offset), 60, 7.0, TODAY)


def test_rejects_invalid_daily_goal():
    with pytest.raises(ValueError):
        build_exam_schedule(TODAY + timedelta(days=10), 5, 7.0, TODAY)


def test_milestones_include_exam_day_and_final_review():
    result = build_exam_schedule(TODAY + timedelta(days=30), 60, 7.0, TODAY)
    titles = [item["title"] for item in result["milestones"]]
    assert "IELTS test day" in titles
    assert "Final-week review" in titles

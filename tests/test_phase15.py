"""Offline tests for Phase 15 adaptive weak-skill recovery."""
from datetime import datetime, timedelta, timezone

import pytest

from src.phase15 import build_recovery_plan

NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


def row(skill, score, days=1, score_type="practice_percentage"):
    return {
        "skill": skill, "score": score, "score_type": score_type,
        "recorded_at": (NOW - timedelta(days=days)).isoformat(),
    }


def test_low_score_and_repeated_errors_receive_high_priority():
    result = build_recovery_plan(
        [row("reading", 45), row("reading", 55, 3)],
        [{"skill": "writing", "error_category": "Articles", "recurrence_count": 6}],
        60, NOW,
    )
    assert result["skills"]["reading"]["priority"] == "high priority"
    assert result["skills"]["writing"]["priority"] == "high priority"
    assert result["priority_order"][0] in {"reading", "writing"}


def test_non_percentage_or_null_scores_are_not_treated_as_numeric():
    result = build_recovery_plan([
        row("writing", None, score_type="criterion_feedback_completed"),
        row("speaking", 7.0, score_type="estimated_band"),
    ], [], 60, NOW)
    assert result["skills"]["writing"]["latest_percentage"] is None
    assert result["skills"]["speaking"]["latest_percentage"] is None
    assert result["skills"]["writing"]["priority"] == "insufficient evidence"


def test_old_and_out_of_range_scores_are_ignored():
    result = build_recovery_plan([
        row("listening", 20, days=60),
        row("reading", 120),
    ], [], 60, NOW)
    assert result["skills"]["listening"]["attempts_45_days"] == 0
    assert result["skills"]["reading"]["attempts_45_days"] == 0


@pytest.mark.parametrize("goal", [10, 30, 60, 90, 240])
def test_minutes_always_sum_to_daily_goal_and_every_skill_gets_time(goal):
    result = build_recovery_plan([], [], goal, NOW)
    minutes = [item["recommended_minutes"] for item in result["skills"].values()]
    assert sum(minutes) == goal
    assert all(value >= 5 for value in minutes)


def test_invalid_daily_goal_is_rejected():
    with pytest.raises(ValueError):
        build_recovery_plan([], [], 5, NOW)


def test_stronger_skill_is_maintenance_not_weak():
    result = build_recovery_plan(
        [row("listening", 88), row("listening", 82, 4)], [], 60, NOW
    )
    assert result["skills"]["listening"]["priority"] == "maintenance"
    assert result["skills"]["listening"]["latest_percentage"] == 88

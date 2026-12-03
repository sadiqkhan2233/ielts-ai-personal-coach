"""Offline tests for Phase 13 schedule progress tracking."""
import copy

import pytest

from src.phase13 import apply_schedule_progress, task_key


@pytest.fixture
def schedule():
    return {
        "weekly_schedule": [
            {
                "date": "2026-12-03",
                "activities": [
                    {"skill": "Listening", "minutes": 20},
                    {"skill": "Reading", "minutes": 15},
                ],
            },
            {
                "date": "2026-12-04",
                "activities": [
                    {"skill": "Writing", "minutes": 15},
                    {"skill": "Speaking", "minutes": 10},
                ],
            },
        ]
    }


def test_progress_calculates_completed_minutes_and_percentage(schedule):
    keys = {
        task_key(schedule["weekly_schedule"][0], schedule["weekly_schedule"][0]["activities"][0]),
        task_key(schedule["weekly_schedule"][1], schedule["weekly_schedule"][1]["activities"][1]),
    }
    result = apply_schedule_progress(schedule, keys)
    assert result["progress"] == {
        "completed_tasks": 2,
        "total_tasks": 4,
        "completed_minutes": 30,
        "total_minutes": 60,
        "completion_percent": 50,
    }
    assert result["weekly_schedule"][0]["activities"][0]["completed"] is True
    assert result["weekly_schedule"][0]["activities"][1]["completed"] is False


def test_progress_does_not_mutate_original_schedule(schedule):
    original = copy.deepcopy(schedule)
    apply_schedule_progress(schedule, set())
    assert schedule == original


def test_unknown_task_key_is_rejected(schedule):
    with pytest.raises(ValueError):
        apply_schedule_progress(schedule, {"2026-12-99::Unknown"})


def test_empty_progress_is_not_started(schedule):
    result = apply_schedule_progress(schedule, set())
    assert result["progress"]["completion_percent"] == 0
    assert result["progress"]["completed_minutes"] == 0


def test_all_tasks_complete_means_full_progress(schedule):
    keys = {
        task_key(day, activity)
        for day in schedule["weekly_schedule"]
        for activity in day["activities"]
    }
    result = apply_schedule_progress(schedule, keys)
    assert result["progress"]["completion_percent"] == 100
    assert result["progress"]["completed_minutes"] == 60

"""Offline tests for Phase 10 readiness and weekly reports."""
from datetime import datetime, timezone, timedelta

from src.phase10 import build_readiness_summary, build_weekly_report


NOW = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)


def stamp(days=0):
    return (NOW - timedelta(days=days)).isoformat()


def test_readiness_never_invents_band_and_marks_missing_skills():
    result = build_readiness_summary(
        [{"skill": "listening", "recorded_at": stamp()}], [], [], 7.0, NOW
    )
    assert result["target_band"] == 7.0
    assert result["covered_skills"] == 1
    assert result["skills"]["reading"]["evidence_status"] == "No recent evidence"
    assert result["status"] == "More evidence needed"
    assert "not an IELTS band estimate" in result["disclaimer"]


def test_readiness_requires_repeated_recent_evidence_for_established_status():
    scores = [
        {"skill": skill, "recorded_at": stamp(1)}
        for skill in ("listening", "reading")
    ] + [
        {"skill": skill, "recorded_at": stamp(3)}
        for skill in ("listening", "reading")
    ]
    writing = [{"created_at": stamp(1)}, {"created_at": stamp(4)}]
    speaking = [{"created_at": stamp(2)}, {"created_at": stamp(5)}]
    result = build_readiness_summary(scores, writing, speaking, 7.0, NOW)
    assert result["status"] == "Four-skill evidence established"
    assert result["coverage_percentage"] == 100


def test_old_records_do_not_count_as_recent_readiness():
    result = build_readiness_summary(
        [{"skill": "reading", "recorded_at": stamp(45)}], [], [], 7.0, NOW
    )
    assert result["covered_skills"] == 0


def test_weekly_report_counts_only_last_seven_days():
    result = build_weekly_report(
        [{"skill": "listening", "recorded_at": stamp(1)},
         {"skill": "reading", "recorded_at": stamp(9)}],
        [{"completed_minutes": 35, "status": "completed", "created_at": stamp(2)},
         {"completed_minutes": 60, "status": "not_started", "created_at": stamp(3)}],
        [{"created_at": stamp(2)}],
        [{"created_at": stamp(1)}],
        [{"status": "completed", "completed_at": stamp(3)},
         {"status": "in_progress", "completed_at": stamp(2)}],
        NOW,
    )
    assert result["practice_scores_saved"] == 1
    assert result["study_minutes_logged"] == 95
    assert result["completed_activities"] == 1
    assert result["writing_submissions"] == 1
    assert result["speaking_sessions"] == 1
    assert result["completed_mock_tests"] == 1
    assert result["skill_practice_records"]["listening"] == 1

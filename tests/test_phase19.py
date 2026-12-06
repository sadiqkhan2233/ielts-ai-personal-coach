"""Offline tests for Phase 19 revision reminders and weekly insights."""
from datetime import date, timedelta

from src.phase19 import build_revision_plan, build_weekly_insights


TODAY = date(2026, 12, 6)


def test_revision_plan_prioritises_due_errors_vocabulary_and_unfinished_mock():
    plan = build_revision_plan(
        [
            {"skill": "writing", "error_category": "Articles", "recurrence_count": 5,
             "next_review_at": "2026-12-05T10:00:00+00:00"},
            {"skill": "grammar", "error_category": "Tenses", "recurrence_count": 2,
             "next_review_at": "2026-12-10T10:00:00+00:00"},
        ],
        [{"word": "coherent", "meaning": "logical", "next_review_at": "2026-12-06T08:00:00+00:00"},
         {"word": "evidence", "meaning": "proof", "next_review_at": "2026-12-20T08:00:00+00:00"}],
        {"priority_order": ["writing", "reading", "listening", "speaking"],
         "skills": {"writing": {"recommended_minutes": 15, "practice_task": "Rewrite a paragraph."}}},
        [{"status": "in_progress", "test_type": "phase18_full_academic"}],
        60, TODAY,
    )
    assert plan["due_mistakes"] == 1
    assert plan["due_vocabulary"] == 1
    assert plan["unfinished_mocks"] == 1
    assert plan["focus_skill"] == "writing"
    assert plan["planned_minutes"] <= 60
    assert [item["kind"] for item in plan["tasks"]] == ["mistakes", "vocabulary", "mock", "skill"]
    assert len(plan["reminders"]) == 3


def test_revision_plan_has_a_baseline_task_when_no_items_are_due():
    plan = build_revision_plan([], [], {"priority_order": [], "skills": []}, [], 30, TODAY)
    assert len(plan["tasks"]) == 1
    assert plan["tasks"][0]["kind"] == "baseline"
    assert plan["planned_minutes"] <= 30
    assert not plan["reminders"]


def test_revision_plan_never_exceeds_daily_goal():
    plan = build_revision_plan(
        [{"recurrence_count": 20, "next_review_at": None}] * 20,
        [{"word": f"word{i}", "next_review_at": None} for i in range(20)],
        {"priority_order": ["reading"], "skills": {"reading": {"recommended_minutes": 20}}},
        [{"status": "in_progress"}], 10, TODAY,
    )
    assert plan["planned_minutes"] == 10
    assert sum(item["minutes"] for item in plan["tasks"]) == 10


def test_weekly_insights_compare_activity_and_show_only_percentage_averages():
    scores = [
        {"skill": "listening", "score": 80, "score_type": "practice_percentage",
         "recorded_at": "2026-12-06T10:00:00+00:00"},
        {"skill": "listening", "score": 60, "score_type": "practice_percentage",
         "recorded_at": "2026-12-04T10:00:00+00:00"},
        {"skill": "writing", "score": 7.0, "score_type": "estimated_band",
         "recorded_at": "2026-12-05T10:00:00+00:00"},
        {"skill": "reading", "score": 70, "score_type": "practice_percentage",
         "recorded_at": "2026-11-30T10:00:00+00:00"},
    ]
    activities = [{"completed_minutes": 35, "created_at": "2026-12-05T12:00:00+00:00"}]
    writing = [{"created_at": "2026-12-02T12:00:00+00:00"}]
    speaking = [{"created_at": "2026-12-03T12:00:00+00:00"}]
    mocks = [{"status": "completed", "created_at": "2026-12-01T12:00:00+00:00"}]
    insights = build_weekly_insights(scores, activities, writing, speaking, mocks, TODAY)

    assert insights["study_minutes"] == 35
    assert insights["active_days"] == 3
    assert insights["writing_submissions"] == 1
    assert insights["speaking_sessions"] == 1
    assert insights["completed_mocks"] == 1
    assert insights["skill_evidence"]["listening"]["practice_average"] == 70
    assert insights["skill_evidence"]["writing"]["practice_average"] is None
    assert insights["skills_needing_evidence"] == ["reading", "speaking"]
    assert "band" in insights["disclaimer"].lower()


def test_weekly_insights_report_no_comparison_without_previous_week():
    insights = build_weekly_insights([], [], [], [], [], TODAY)
    assert insights["score_attempt_change"] is None
    assert insights["active_days"] == 0
    assert insights["strongest_practice_skill"] is None

"""Phase 19: learner-owned revision reminders and weekly study insights.

All recommendations are deterministic summaries of existing Supabase records.
No email service, background scheduler, new API key, or schema migration is used.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any


SKILLS = ("listening", "reading", "writing", "speaking")


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.date()
    except (TypeError, ValueError):
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None


def _is_due(value: Any, today: date) -> bool:
    due = _parse_date(value)
    return due is None or due <= today


def build_revision_plan(
    error_items: list[dict] | None,
    vocabulary_items: list[dict] | None,
    recovery_plan: dict | None,
    unfinished_mocks: list[dict] | None,
    daily_goal_minutes: int = 60,
    today: date | None = None,
) -> dict:
    """Build a prioritised, time-bounded revision queue from saved learner data."""
    today = today or date.today()
    goal = max(10, min(240, int(daily_goal_minutes or 60)))
    tasks: list[dict] = []

    due_errors = [
        item for item in (error_items or [])
        if isinstance(item, dict) and (
            item.get("is_due") is True or _is_due(item.get("next_review_at"), today)
        )
    ]
    due_errors.sort(key=lambda item: (
        -max(1, int(item.get("recurrence_count") or 1)),
        str(item.get("next_review_at") or ""),
    ))
    if due_errors:
        tasks.append({
            "kind": "mistakes", "title": "Review saved language mistakes",
            "minutes": min(15, max(5, len(due_errors) * 2)),
            "count": len(due_errors),
            "detail": "Correct the original sentences, reveal the saved explanations, then rate your confidence.",
        })

    due_words = [
        item for item in (vocabulary_items or [])
        if isinstance(item, dict) and _is_due(item.get("next_review_at"), today)
    ]
    if due_words:
        tasks.append({
            "kind": "vocabulary", "title": "Revise due academic vocabulary",
            "minutes": min(10, max(5, len(due_words))),
            "count": len(due_words),
            "detail": "Recall each meaning before revealing it, then create one original sentence.",
        })

    active_mocks = [
        item for item in (unfinished_mocks or [])
        if isinstance(item, dict) and item.get("status") == "in_progress"
    ]
    if active_mocks:
        tasks.append({
            "kind": "mock", "title": "Continue your unfinished IELTS mock",
            "minutes": 10, "count": len(active_mocks),
            "detail": "Resume the saved mock rather than starting another one.",
        })

    skills = (recovery_plan or {}).get("skills") or {}
    priority_order = (recovery_plan or {}).get("priority_order") or []
    focus_skill = next((skill for skill in priority_order if skill in SKILLS), None)
    if focus_skill:
        skill_data = skills.get(focus_skill) or {}
        tasks.append({
            "kind": "skill", "title": f"Focused {focus_skill.title()} practice",
            "minutes": max(5, min(20, int(skill_data.get("recommended_minutes") or 10))),
            "count": 1,
            "detail": str(skill_data.get("practice_task") or skill_data.get("reason") or
                          "Complete one focused practice activity.")[:500],
            "skill": focus_skill,
        })

    if not tasks:
        tasks.append({
            "kind": "baseline", "title": "Build today's four-skill evidence",
            "minutes": min(20, goal), "count": 1,
            "detail": "Complete one short practice activity and save its result to refresh your revision priorities.",
        })

    # Keep the plan within the learner's daily target without silently dropping tasks.
    remaining = goal
    bounded = []
    for task in tasks:
        if remaining <= 0:
            break
        item = dict(task)
        item["minutes"] = min(int(item["minutes"]), remaining)
        if item["minutes"] > 0:
            bounded.append(item)
            remaining -= item["minutes"]

    reminders = []
    for item in due_errors[:5]:
        reminders.append({
            "type": "Mistake review", "priority": "High",
            "title": str(item.get("error_category") or "Saved language mistake"),
            "detail": f"{str(item.get('skill') or 'writing').title()} · recurrence {item.get('recurrence_count') or 1}",
        })
    for item in due_words[:5]:
        reminders.append({
            "type": "Vocabulary", "priority": "Normal",
            "title": str(item.get("word") or "Academic vocabulary"),
            "detail": str(item.get("meaning") or "Revise the saved meaning.")[:180],
        })
    for item in active_mocks[:3]:
        reminders.append({
            "type": "Unfinished mock", "priority": "High",
            "title": str(item.get("test_type") or "IELTS mock").replace("_", " ").title(),
            "detail": "Your saved exam is still in progress.",
        })

    return {
        "today": today.isoformat(),
        "daily_goal_minutes": goal,
        "planned_minutes": sum(item["minutes"] for item in bounded),
        "tasks": bounded,
        "reminders": reminders[:12],
        "due_mistakes": len(due_errors),
        "due_vocabulary": len(due_words),
        "unfinished_mocks": len(active_mocks),
        "focus_skill": focus_skill,
        "disclaimer": "These are in-app study prompts based on saved practice records. They are not push notifications or official IELTS assessments.",
    }


def build_weekly_insights(
    score_rows: list[dict] | None,
    activity_rows: list[dict] | None,
    writing_rows: list[dict] | None,
    speaking_rows: list[dict] | None,
    mock_rows: list[dict] | None,
    today: date | None = None,
) -> dict:
    """Compare the latest seven days with the preceding seven days."""
    today = today or date.today()
    current_start = today - timedelta(days=6)
    previous_start = current_start - timedelta(days=7)

    def in_window(row: dict, start: date) -> bool:
        stamp = _parse_date(row.get("recorded_at") or row.get("created_at"))
        return stamp is not None and start <= stamp <= today

    current_scores = [x for x in (score_rows or []) if in_window(x, current_start)]
    previous_scores = [
        x for x in (score_rows or [])
        if (_parse_date(x.get("recorded_at") or x.get("created_at")) is not None
            and previous_start <= _parse_date(x.get("recorded_at") or x.get("created_at")) < current_start)
    ]
    current_activities = [x for x in (activity_rows or []) if in_window(x, current_start)]
    current_writing = [x for x in (writing_rows or []) if in_window(x, current_start)]
    current_speaking = [x for x in (speaking_rows or []) if in_window(x, current_start)]
    current_mocks = [x for x in (mock_rows or []) if in_window(x, current_start)]

    by_skill = {}
    for skill in SKILLS:
        rows = [x for x in current_scores if x.get("skill") == skill]
        percentages = []
        for row in rows:
            if row.get("score_type") != "practice_percentage":
                continue
            try:
                value = float(row.get("score"))
                if 0 <= value <= 100:
                    percentages.append(value)
            except (TypeError, ValueError):
                continue
        by_skill[skill] = {
            "recorded_attempts": len(rows),
            "practice_average": round(sum(percentages) / len(percentages), 1) if percentages else None,
        }

    study_minutes = 0
    for row in current_activities:
        try:
            study_minutes += max(0, int(row.get("completed_minutes") or 0))
        except (TypeError, ValueError):
            continue

    active_dates = set()
    for row in current_activities + current_scores + current_writing + current_speaking:
        stamp = _parse_date(row.get("created_at") or row.get("recorded_at"))
        if stamp:
            active_dates.add(stamp.isoformat())

    current_score_count = len(current_scores)
    previous_score_count = len(previous_scores)
    if previous_score_count:
        score_change = current_score_count - previous_score_count
    else:
        score_change = None

    practice_averages = [
        (skill, item["practice_average"])
        for skill, item in by_skill.items() if item["practice_average"] is not None
    ]
    strongest = max(practice_averages, key=lambda x: x[1])[0] if practice_averages else None
    needs_evidence = [skill for skill, item in by_skill.items() if item["recorded_attempts"] == 0]

    return {
        "period_start": current_start.isoformat(),
        "period_end": today.isoformat(),
        "study_minutes": study_minutes,
        "active_days": len(active_dates),
        "skill_evidence": by_skill,
        "writing_submissions": len(current_writing),
        "speaking_sessions": len(current_speaking),
        "completed_mocks": sum(x.get("status") == "completed" for x in current_mocks),
        "score_attempts": current_score_count,
        "previous_week_score_attempts": previous_score_count,
        "score_attempt_change": score_change,
        "strongest_practice_skill": strongest,
        "skills_needing_evidence": needs_evidence,
        "insight": (
            f"{strongest.title()} has your strongest recorded practice percentage this week."
            if strongest else
            "Save more objective practice results to identify a reliable skill trend."
        ),
        "disclaimer": "Weekly insights describe saved activity and practice percentages only. They do not estimate an IELTS band or prove proficiency.",
    }


def load_phase19_data(client: Any, user_id: str) -> dict:
    """Fetch bounded records for the signed-in learner; Supabase RLS remains active."""
    since = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()

    def rows(table: str, columns: str, order: str = "created_at", limit: int = 300):
        response = (client.table(table).select(columns).eq("user_id", user_id)
                    .order(order, desc=True).limit(limit).execute())
        return response.data or []

    errors = rows("error_notebook",
                  "id,skill,error_category,recurrence_count,next_review_at,created_at",
                  limit=200)
    vocabulary = rows("vocabulary_bank",
                      "id,word,meaning,next_review_at,created_at", limit=200)
    scores = rows("skill_scores",
                  "skill,score,score_type,recorded_at", "recorded_at", 500)
    activities = rows("learning_activities",
                      "completed_minutes,status,created_at", limit=300)
    writing = rows("writing_submissions", "task_type,created_at", limit=200)
    speaking = rows("speaking_sessions", "part,created_at", limit=200)
    mocks = rows("mock_tests", "test_type,status,created_at,completed_at", limit=100)

    recent_scores = [x for x in scores if _parse_date(x.get("recorded_at")) and
                     _parse_date(x.get("recorded_at")) >= date.today() - timedelta(days=45)]
    recent_errors = [x for x in errors if _parse_date(x.get("created_at")) and
                     _parse_date(x.get("created_at")) >= date.today() - timedelta(days=45)]
    from src.phase15 import build_recovery_plan
    recovery = build_recovery_plan(recent_scores, recent_errors, 60)
    return {
        "errors": errors, "vocabulary": vocabulary, "scores": scores,
        "activities": activities, "writing": writing, "speaking": speaking,
        "mocks": mocks, "recovery": recovery,
    }

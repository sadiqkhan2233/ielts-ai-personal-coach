"""Phase 10: evidence-based IELTS readiness and weekly learner reports.

Readiness describes the freshness and coverage of practice evidence only. It
never converts practice percentages into IELTS band scores.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

SKILLS = ("listening", "reading", "writing", "speaking")


def _parse_date(value: Any):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _fetch(client: Any, table: str, columns: str, user_id: str,
           date_column: str, since: datetime, limit: int = 500) -> list[dict]:
    response = (
        client.table(table).select(columns).eq("user_id", user_id)
        .gte(date_column, since.isoformat()).order(date_column, desc=True)
        .limit(limit).execute()
    )
    return response.data or []


def build_readiness_summary(scores: list[dict], writing: list[dict],
                            speaking: list[dict], target_band: float,
                            now: datetime | None = None) -> dict:
    """Summarise recent four-skill evidence without estimating IELTS bands."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cutoff = now - timedelta(days=30)
    evidence = {skill: [] for skill in SKILLS}
    for row in scores or []:
        skill = row.get("skill")
        when = _parse_date(row.get("recorded_at") or row.get("created_at"))
        if skill in evidence and when and cutoff <= when <= now:
            evidence[skill].append(when)
    for skill, rows in (("writing", writing or []), ("speaking", speaking or [])):
        for row in rows:
            when = _parse_date(row.get("created_at"))
            if when and cutoff <= when <= now:
                evidence[skill].append(when)

    details = {}
    covered = 0
    for skill in SKILLS:
        dates = sorted(evidence[skill], reverse=True)
        count = len(dates)
        if count:
            covered += 1
        details[skill] = {
            "recent_practice_count": count,
            "last_practised": dates[0].date().isoformat() if dates else None,
            "evidence_status": "Repeated evidence" if count >= 2 else (
                "Some evidence" if count == 1 else "No recent evidence"
            ),
        }
    if covered == 4 and all(details[s]["recent_practice_count"] >= 2 for s in SKILLS):
        status = "Four-skill evidence established"
        guidance = "You have repeated recent practice evidence in all four skills. Continue full mock tests and review performance trends."
    elif covered == 4:
        status = "Four-skill evidence developing"
        guidance = "All four skills have recent practice evidence. Add more attempts in skills with only one recent record before drawing conclusions."
    else:
        status = "More evidence needed"
        missing = [s.title() for s in SKILLS if details[s]["recent_practice_count"] == 0]
        guidance = "Build recent practice evidence in: " + ", ".join(missing) + ". No IELTS readiness or band conclusion can be made yet."
    return {
        "target_band": round(float(target_band), 1),
        "status": status,
        "covered_skills": covered,
        "coverage_percentage": round(covered / 4 * 100),
        "skills": details,
        "guidance": guidance,
        "window_days": 30,
        "disclaimer": "This is a practice-evidence coverage indicator, not an IELTS band estimate, exam prediction or official assessment.",
    }


def build_weekly_report(scores: list[dict], activities: list[dict],
                        writing: list[dict], speaking: list[dict],
                        mocks: list[dict], now: datetime | None = None) -> dict:
    """Build a seven-day summary from records already owned by the learner."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cutoff = now - timedelta(days=7)

    def recent(rows, key):
        return [row for row in (rows or [])
                if (stamp := _parse_date(row.get(key))) and cutoff <= stamp <= now]

    weekly_scores = recent(scores, "recorded_at")
    weekly_activities = recent(activities, "created_at")
    weekly_writing = recent(writing, "created_at")
    weekly_speaking = recent(speaking, "created_at")
    weekly_mocks = [x for x in recent(mocks, "completed_at") if x.get("status") == "completed"]
    minutes = sum(max(0, int(x.get("completed_minutes") or 0)) for x in weekly_activities)
    completed_activities = sum(x.get("status") == "completed" for x in weekly_activities)
    skill_counts = {skill: sum(x.get("skill") == skill for x in weekly_scores) for skill in SKILLS}
    return {
        "practice_scores_saved": len(weekly_scores),
        "writing_submissions": len(weekly_writing),
        "speaking_sessions": len(weekly_speaking),
        "completed_activities": completed_activities,
        "study_minutes_logged": minutes,
        "completed_mock_tests": len(weekly_mocks),
        "skill_practice_records": skill_counts,
        "week_start": cutoff.date().isoformat(),
        "week_end": now.date().isoformat(),
    }


def get_personalised_readiness(client: Any, user_id: str,
                               target_band: float) -> dict:
    """Load only the signed-in learner's own recent records via Supabase RLS."""
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=30)
    scores = _fetch(client, "skill_scores", "skill,score,score_type,recorded_at",
                    user_id, "recorded_at", since)
    writing = _fetch(client, "writing_submissions", "task_type,word_count,created_at",
                     user_id, "created_at", since)
    speaking = _fetch(client, "speaking_sessions", "part,created_at",
                      user_id, "created_at", since)
    return build_readiness_summary(scores, writing, speaking, target_band, now)


def get_personalised_weekly_report(client: Any, user_id: str) -> dict:
    """Load seven-day progress data using the authenticated, RLS-scoped client."""
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=7)
    scores = _fetch(client, "skill_scores", "skill,score,recorded_at",
                    user_id, "recorded_at", since)
    activities = _fetch(client, "learning_activities",
                        "completed_minutes,status,created_at", user_id, "created_at", since)
    writing = _fetch(client, "writing_submissions", "created_at",
                     user_id, "created_at", since)
    speaking = _fetch(client, "speaking_sessions", "created_at",
                      user_id, "created_at", since)
    mocks = _fetch(client, "mock_tests", "status,completed_at",
                   user_id, "completed_at", since)
    return build_weekly_report(scores, activities, writing, speaking, mocks, now)

"""Phase 12: exam-date-aware IELTS study schedule and milestones."""
from datetime import date, timedelta
from typing import Any

SKILLS = ("Listening", "Reading", "Writing", "Speaking")


def build_exam_schedule(exam_date: date, daily_goal_minutes: int = 60,
                        target_band: float = 7.0,
                        today: date | None = None) -> dict[str, Any]:
    """Build a practical seven-day schedule and milestone timeline.

    The schedule is deterministic practice guidance; it does not predict an
    IELTS band or replace official preparation materials.
    """
    today = today or date.today()
    if not isinstance(exam_date, date):
        raise ValueError("Choose a valid IELTS test date.")
    days_remaining = (exam_date - today).days
    if not 1 <= days_remaining <= 365:
        raise ValueError("Choose a test date between tomorrow and 365 days from today.")
    daily_goal_minutes = int(daily_goal_minutes)
    if not 10 <= daily_goal_minutes <= 240:
        raise ValueError("Daily study time must be between 10 and 240 minutes.")
    target_band = float(target_band)
    if not 1.0 <= target_band <= 9.0:
        raise ValueError("Target band must be between 1.0 and 9.0.")

    focus_minutes = max(1, round(daily_goal_minutes * 0.4))
    remaining = daily_goal_minutes - focus_minutes
    base, remainder = divmod(remaining, 3)
    week = []
    for offset in range(min(7, days_remaining)):
        extra = remainder
        focus = SKILLS[offset % len(SKILLS)]
        activities = []
        for skill in SKILLS:
            minutes = focus_minutes if skill == focus else base
            if skill != focus and extra:
                minutes += 1
                extra -= 1
            activities.append({
                "skill": skill,
                "minutes": minutes,
                "task": {
                    "Listening": "Complete one audio practice and review wrong answers.",
                    "Reading": "Complete a timed passage and analyse evidence for each answer.",
                    "Writing": "Practise one task section and review grammar, coherence and vocabulary.",
                    "Speaking": "Record an answer, review fluency and improve unclear sentences.",
                }[skill],
            })
        # Recompute the small remainder per day, so every day sums exactly.
        assigned = sum(item["minutes"] for item in activities)
        if assigned < daily_goal_minutes:
            next(item for item in activities if item["skill"] != focus)["minutes"] += daily_goal_minutes - assigned
        week.append({
            "date": (today + timedelta(days=offset)).isoformat(),
            "focus_skill": focus,
            "activities": activities,
            "total_minutes": daily_goal_minutes,
        })

    milestone_offsets = sorted(set([0, days_remaining // 2, max(0, days_remaining - 7), days_remaining]))
    milestones = []
    for index, offset in enumerate(milestone_offsets):
        if offset == days_remaining:
            title = "IELTS test day"
            description = "Follow your test-provider instructions, arrive prepared and avoid last-minute cramming."
        elif offset == max(0, days_remaining - 7):
            title = "Final-week review"
            description = "Review recurring errors, practise under timed conditions and protect sleep."
        elif offset == days_remaining // 2 and offset > 0:
            title = "Midpoint full mock"
            description = "Complete a four-skill mock and use the saved report to choose your next priorities."
        else:
            title = "Preparation baseline"
            description = "Check all four skills, set a consistent routine and record your starting evidence."
        milestones.append({
            "date": (today + timedelta(days=offset)).isoformat(),
            "title": title,
            "description": description,
        })

    return {
        "exam_date": exam_date.isoformat(),
        "created_date": today.isoformat(),
        "days_remaining": days_remaining,
        "weeks_remaining": (days_remaining + 6) // 7,
        "target_band": round(target_band, 1),
        "daily_goal_minutes": daily_goal_minutes,
        "weekly_schedule": week,
        "milestones": milestones,
        "disclaimer": "This is a practice schedule, not an official IELTS timetable, band estimate or guarantee of a result.",
    }


def get_saved_exam_schedule(client: Any, user_id: str) -> dict | None:
    """Return the latest schedule belonging to the signed-in learner."""
    response = (
        client.table("learning_activities")
        .select("id,title,activity_data,created_at")
        .eq("user_id", user_id)
        .eq("module", "exam_planner")
        .eq("activity_type", "study_schedule")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def save_exam_schedule(client: Any, user_id: str, schedule: dict) -> dict:
    """Save the schedule as a learner-owned activity using existing RLS."""
    response = client.table("learning_activities").insert({
        "user_id": user_id,
        "module": "exam_planner",
        "activity_type": "study_schedule",
        "title": f"IELTS preparation plan · {schedule['exam_date']}",
        "allocated_minutes": int(schedule["daily_goal_minutes"]),
        "completed_minutes": 0,
        "status": "not_started",
        "activity_data": schedule,
    }).execute()
    if not response.data:
        raise RuntimeError("The study schedule could not be saved.")
    return response.data[0]

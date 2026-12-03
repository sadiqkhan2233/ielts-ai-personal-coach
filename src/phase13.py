"""Phase 13: saved completion tracking for the exam-date study schedule."""
from typing import Any


def task_key(day: dict, activity: dict) -> str:
    """Return a stable key for one scheduled skill task."""
    return f"{day.get('date', '')}::{activity.get('skill', '')}"


def apply_schedule_progress(schedule: dict, completed_task_keys: set[str]) -> dict[str, Any]:
    """Return a copy of a schedule with validated task completion states."""
    if not isinstance(schedule, dict):
        raise ValueError("A valid study schedule is required.")
    updated = dict(schedule)
    updated_days = []
    allowed_keys = set()
    completed_minutes = 0
    total_minutes = 0
    completed_count = 0

    for day in schedule.get("weekly_schedule", []):
        updated_day = dict(day)
        updated_activities = []
        for activity in day.get("activities", []):
            key = task_key(day, activity)
            allowed_keys.add(key)
            is_completed = key in completed_task_keys
            updated_activity = dict(activity)
            updated_activity["completed"] = is_completed
            updated_activities.append(updated_activity)
            minutes = max(0, int(activity.get("minutes", 0)))
            total_minutes += minutes
            if is_completed:
                completed_minutes += minutes
                completed_count += 1
        updated_day["activities"] = updated_activities
        updated_days.append(updated_day)

    unknown = set(completed_task_keys) - allowed_keys
    if unknown:
        raise ValueError("Progress included tasks that are not part of this study schedule.")

    updated["weekly_schedule"] = updated_days
    updated["progress"] = {
        "completed_tasks": completed_count,
        "total_tasks": len(allowed_keys),
        "completed_minutes": completed_minutes,
        "total_minutes": total_minutes,
        "completion_percent": round(completed_count / len(allowed_keys) * 100) if allowed_keys else 0,
    }
    return updated


def save_schedule_progress(client: Any, user_id: str, activity_id: str,
                           schedule: dict, completed_task_keys: set[str]) -> dict:
    """Persist learner-owned completion states in the existing activity JSON."""
    updated = apply_schedule_progress(schedule, completed_task_keys)
    total_minutes = int(updated["progress"]["total_minutes"])
    completed_minutes = int(updated["progress"]["completed_minutes"])
    total_tasks = int(updated["progress"]["total_tasks"])
    completed_tasks = int(updated["progress"]["completed_tasks"])
    status = "completed" if total_tasks and completed_tasks == total_tasks else (
        "in_progress" if completed_tasks else "not_started"
    )
    response = (
        client.table("learning_activities")
        .update({
            "activity_data": updated,
            "allocated_minutes": total_minutes,
            "completed_minutes": completed_minutes,
            "status": status,
        })
        .eq("id", activity_id)
        .eq("user_id", user_id)
        .eq("module", "exam_planner")
        .eq("activity_type", "study_schedule")
        .execute()
    )
    if not response.data:
        raise RuntimeError("Progress was not saved. Please reload your study plan and try again.")
    return updated

"""Phase 15: evidence-led adaptive practice and weak-skill recovery."""
from datetime import datetime, timedelta, timezone
from typing import Any

SKILLS = ("listening", "reading", "writing", "speaking")
SKILL_TASKS = {
    "listening": "Complete one listening section, then replay difficult parts and explain each incorrect answer.",
    "reading": "Complete one timed passage and underline the sentence that proves each answer.",
    "writing": "Write one focused Task 1 or Task 2 response, then revise task response, coherence and grammar.",
    "speaking": "Record a Part 2 response, listen again, and improve pauses, development and vocabulary.",
}


def _timestamp(value: Any):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _normalise_skill(value: Any) -> str | None:
    skill = str(value or "").strip().lower()
    return skill if skill in SKILLS else None


def build_recovery_plan(scores: list[dict], errors: list[dict],
                        daily_goal_minutes: int = 60,
                        now: datetime | None = None) -> dict:
    """Prioritise skills using percentage-based attempts and recurring errors.

    Non-percentage records (including qualitative writing feedback) are not
    treated as numeric scores. Missing evidence is labelled, never scored zero.
    """
    goal = int(daily_goal_minutes)
    if not 10 <= goal <= 240:
        raise ValueError("Daily study time must be between 10 and 240 minutes.")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    cutoff = current.astimezone(timezone.utc) - timedelta(days=45)

    numeric = {skill: [] for skill in SKILLS}
    for row in scores or []:
        skill = _normalise_skill(row.get("skill"))
        score_type = str(row.get("score_type") or "").lower()
        stamp = _timestamp(row.get("recorded_at") or row.get("created_at"))
        if skill and "percentage" in score_type and stamp and cutoff <= stamp <= current.astimezone(timezone.utc):
            try:
                value = float(row.get("score"))
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 100:
                numeric[skill].append((stamp, value))

    error_load = {skill: 0 for skill in SKILLS}
    error_categories = {skill: {} for skill in SKILLS}
    for row in errors or []:
        skill = _normalise_skill(row.get("skill"))
        if not skill:
            continue
        try:
            count = max(1, min(20, int(row.get("recurrence_count") or 1)))
        except (TypeError, ValueError):
            count = 1
        error_load[skill] += count
        category = str(row.get("error_category") or "General language").strip()[:80]
        error_categories[skill][category] = error_categories[skill].get(category, 0) + count

    details = {}
    weights = {}
    for skill in SKILLS:
        attempts = sorted(numeric[skill], key=lambda item: item[0], reverse=True)
        values = [value for _, value in attempts]
        latest = values[0] if values else None
        average = round(sum(values) / len(values), 1) if values else None
        if latest is None and error_load[skill] >= 5:
            level = "high priority"
            reason = "Repeated saved errors show this skill needs focused recovery; complete a percentage-based practice attempt to establish a baseline."
            weight = 2.0
        elif latest is None:
            level = "insufficient evidence"
            reason = "Complete a baseline practice attempt so this skill can be assessed."
            weight = 1.25 if error_load[skill] else 1.0
        else:
            indicator = 0.6 * latest + 0.4 * average
            if indicator < 60 or error_load[skill] >= 5:
                level = "high priority"
                reason = "Recent practice results or repeated saved errors indicate this skill needs focused recovery."
                weight = 2.0
            elif indicator < 75 or error_load[skill] >= 2:
                level = "developing"
                reason = "Build consistency with targeted practice and review of incorrect answers."
                weight = 1.4
            else:
                level = "maintenance"
                reason = "Recent percentage-based practice is comparatively stronger; maintain it with regular timed practice."
                weight = 0.8
        details[skill] = {
            "attempts_45_days": len(attempts),
            "latest_percentage": latest,
            "average_percentage": average,
            "recurring_error_weight": error_load[skill],
            "top_error_categories": [
                name for name, _ in sorted(error_categories[skill].items(),
                                           key=lambda item: item[1], reverse=True)[:3]
            ],
            "priority": level,
            "reason": reason,
            "practice_task": SKILL_TASKS[skill],
        }
        weights[skill] = weight

    # Reserve one minute for each skill, then distribute the remaining time
    # proportionally. This supports the allowed 10-minute minimum goal.
    remaining = goal - len(SKILLS)
    total_weight = sum(weights.values())
    allocations = {skill: 1 + int(remaining * weights[skill] / total_weight)
                   for skill in SKILLS}
    remainder = goal - sum(allocations.values())
    for skill in sorted(SKILLS, key=lambda item: weights[item], reverse=True)[:remainder]:
        allocations[skill] += 1
    for skill in SKILLS:
        details[skill]["recommended_minutes"] = allocations[skill]

    ranked = sorted(SKILLS, key=lambda skill: (
        {"high priority": 0, "developing": 1, "insufficient evidence": 2,
         "maintenance": 3}[details[skill]["priority"]],
        -(details[skill]["recurring_error_weight"]),
        details[skill]["latest_percentage"] if details[skill]["latest_percentage"] is not None else 101,
    ))
    return {
        "generated_at": current.astimezone(timezone.utc).isoformat(),
        "window_days": 45,
        "daily_goal_minutes": goal,
        "priority_order": ranked,
        "skills": details,
        "disclaimer": (
            "This is a practice-priority guide based on saved percentage-based practice "
            "and recurring language errors. It is not an IELTS band estimate or official assessment."
        ),
    }


def get_adaptive_recovery_plan(client: Any, user_id: str,
                               daily_goal_minutes: int = 60) -> dict:
    """Load only the signed-in learner's own recent scores and errors."""
    since = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    score_rows = (
        client.table("skill_scores")
        .select("skill,score,score_type,recorded_at")
        .eq("user_id", user_id)
        .gte("recorded_at", since)
        .order("recorded_at", desc=True)
        .limit(300)
        .execute()
    ).data or []
    error_rows = (
        client.table("error_notebook")
        .select("skill,error_category,recurrence_count,created_at")
        .eq("user_id", user_id)
        .gte("created_at", since)
        .order("created_at", desc=True)
        .limit(300)
        .execute()
    ).data or []
    return build_recovery_plan(score_rows, error_rows, daily_goal_minutes)

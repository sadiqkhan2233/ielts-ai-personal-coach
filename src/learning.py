"""Persistence helpers for daily adaptive IELTS learning."""
from datetime import date
from typing import Any

from src.llm import generate_daily_lesson


def get_today_plan(client: Any, user_id: str) -> dict | None:
    response = (
        client.table("learning_plans")
        .select("id, plan_date, total_minutes, plan_data, status")
        .eq("user_id", user_id)
        .eq("plan_date", date.today().isoformat())
        .maybe_single()
        .execute()
    )
    return response.data if response and response.data else None


def create_today_plan(client: Any, user_id: str, settings: Any,
                      target_band: float, daily_minutes: int,
                      explanation_language: str) -> dict:
    """Generate and persist one plan per learner per day."""
    existing = get_today_plan(client, user_id)
    if existing:
        return existing
    recent = (
        client.table("error_notebook")
        .select("skill, error_category, explanation, recurrence_count")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(8)
        .execute()
    )
    errors = recent.data if recent and recent.data else []
    plan = generate_daily_lesson(
        settings.groq_api_key, settings.groq_model, target_band,
        daily_minutes, explanation_language, errors,
    )
    response = client.table("learning_plans").insert({
        "user_id": user_id, "plan_date": date.today().isoformat(),
        "total_minutes": daily_minutes, "plan_data": plan, "status": "planned",
    }).execute()
    if not response.data:
        raise RuntimeError("The lesson was generated but could not be saved. Please try again.")
    return response.data[0]


def save_grammar_errors(client: Any, user_id: str,
                        original_text: str, feedback: dict) -> int:
    """Save detected writing errors to the learner's private error notebook."""
    rows = []
    for issue in feedback.get("issues", []):
        rows.append({
            "user_id": user_id, "skill": "writing",
            "error_category": str(issue.get("category") or "grammar")[:100],
            "original_text": str(issue.get("original") or original_text)[:2000],
            "corrected_text": str(issue.get("correction") or feedback.get("corrected_text", ""))[:2000],
            "explanation": str(issue.get("explanation") or "")[:3000],
        })
    if rows:
        client.table("error_notebook").insert(rows).execute()
    return len(rows)

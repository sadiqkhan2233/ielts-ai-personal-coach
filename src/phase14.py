"""Phase 14: spaced review for saved IELTS language mistakes."""
from datetime import datetime, timedelta, timezone
from typing import Any

REVIEW_INTERVAL_DAYS = {"Again": 1, "Hard": 2, "Good": 4, "Easy": 7}


def review_due_at(rating: str, now: datetime | None = None) -> datetime:
    """Return a UTC review deadline for a learner's confidence rating."""
    if rating not in REVIEW_INTERVAL_DAYS:
        raise ValueError("Choose Again, Hard, Good or Easy.")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc) + timedelta(
        days=REVIEW_INTERVAL_DAYS[rating]
    )


def is_error_due(item: dict, now: datetime | None = None) -> bool:
    """Treat unscheduled mistakes as due; safely parse stored timestamps."""
    value = item.get("next_review_at")
    if not value:
        return True
    try:
        due_at = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        return due_at <= current
    except (TypeError, ValueError):
        return True


def get_error_review_items(client: Any, user_id: str, limit: int = 100) -> list[dict]:
    """Fetch only the signed-in learner's saved mistakes and mark due items."""
    response = (
        client.table("error_notebook")
        .select("id,skill,error_category,original_text,corrected_text,explanation,"
                "recurrence_count,next_review_at,created_at")
        .eq("user_id", user_id)
        .order("next_review_at")
        .limit(max(1, min(int(limit), 200)))
        .execute()
    )
    rows = response.data or []
    now = datetime.now(timezone.utc)
    for item in rows:
        item["is_due"] = is_error_due(item, now)
    return sorted(rows, key=lambda item: (
        not item["is_due"], item.get("next_review_at") or "", item.get("created_at") or ""
    ))


def schedule_error_review(client: Any, user_id: str, item_id: str,
                          rating: str, now: datetime | None = None) -> dict:
    """Save the next review date using existing user-scoped RLS."""
    next_review = review_due_at(rating, now).isoformat()
    response = (
        client.table("error_notebook")
        .update({"next_review_at": next_review})
        .eq("id", item_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not response.data:
        raise RuntimeError("The mistake review could not be saved.")
    return response.data[0]

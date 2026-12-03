"""Phase 7: vocabulary revision, learner analytics and four-skill mock tests."""
from datetime import datetime, timedelta, timezone
from typing import Any


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _rows(client: Any, table: str, columns: str, user_id: str,
          order_column: str = "created_at", limit: int = 200) -> list[dict]:
    try:
        response = (client.table(table).select(columns).eq("user_id", user_id)
                    .order(order_column, desc=True).limit(limit).execute())
        return response.data or []
    except Exception:
        return []


def get_vocabulary(client: Any, user_id: str, due_only: bool = False,
                   limit: int = 100) -> list[dict]:
    query = (client.table("vocabulary_bank")
             .select("id,word,meaning,example_sentence,urdu_explanation,next_review_at,review_interval_days,created_at")
             .eq("user_id", user_id))
    if due_only:
        query = query.lte("next_review_at", _now().isoformat())
    response = query.order("next_review_at").limit(limit).execute()
    return response.data or []


def save_vocabulary(client: Any, user_id: str, word: str, meaning: str,
                    example_sentence: str = "", urdu_explanation: str = "") -> dict:
    word = " ".join((word or "").split()).strip()
    meaning = (meaning or "").strip()
    if not word or not meaning:
        raise ValueError("Please provide both a vocabulary word and its meaning.")
    if len(word) > 100 or len(meaning) > 1000:
        raise ValueError("The word or meaning is too long.")
    now = _now()
    payload = {
        "user_id": user_id, "word": word, "meaning": meaning,
        "example_sentence": (example_sentence or "").strip()[:1500],
        "urdu_explanation": (urdu_explanation or "").strip()[:1000],
        "next_review_at": now.isoformat(), "review_interval_days": 1,
    }
    response = (client.table("vocabulary_bank")
                .upsert(payload, on_conflict="user_id,word").execute())
    if not response.data:
        raise RuntimeError("The vocabulary item could not be saved.")
    return response.data[0]


def calculate_review_interval(rating: str, current_interval: int) -> int:
    current = max(1, int(current_interval))
    intervals = {"Again": 1, "Hard": current,
                 "Good": min(60, max(2, current * 2)),
                 "Easy": min(90, max(4, round(current * 2.5)))}
    if rating not in intervals:
        raise ValueError("Choose Again, Hard, Good or Easy.")
    return intervals[rating]


def review_vocabulary(client: Any, user_id: str, item_id: str,
                      rating: str, current_interval: int) -> dict:
    interval = calculate_review_interval(rating, current_interval)
    next_review = (_now() + timedelta(days=interval)).isoformat()
    response = (client.table("vocabulary_bank")
                .update({"review_interval_days": interval, "next_review_at": next_review})
                .eq("id", item_id).eq("user_id", user_id).execute())
    if not response.data:
        raise RuntimeError("The review schedule could not be updated.")
    return response.data[0]

def get_learning_analytics(client: Any, user_id: str) -> dict:
    scores = _rows(client, "skill_scores",
                   "skill,score,score_type,recorded_at", user_id, "recorded_at", 500)
    activities = _rows(client, "learning_activities",
                       "title,allocated_minutes,completed_minutes,status,created_at",
                       user_id, "created_at", 500)
    errors = _rows(client, "error_notebook",
                   "skill,error_category,recurrence_count,next_review_at,created_at",
                   user_id, "created_at", 200)
    words = _rows(client, "vocabulary_bank",
                  "word,next_review_at,review_interval_days,created_at",
                  user_id, "created_at", 500)
    mocks = _rows(client, "mock_tests",
                  "test_type,status,results,created_at,completed_at",
                  user_id, "created_at", 100)

    by_skill = {}
    for skill in ("listening", "reading", "writing", "speaking"):
        entries = [x for x in scores if x.get("skill") == skill and x.get("score") is not None]
        numeric = []
        for item in entries:
            try:
                numeric.append(float(item["score"]))
            except (TypeError, ValueError):
                pass
        by_skill[skill] = {
            "attempts": len(entries),
            "latest_score": numeric[0] if numeric else None,
            "average_score": round(sum(numeric) / len(numeric), 1) if numeric else None,
            "history": list(reversed([
                {"date": x.get("recorded_at", "")[:10], "score": float(x["score"])}
                for x in entries if x.get("score") is not None
            ])),
        }

    completed_minutes = sum(int(x.get("completed_minutes") or 0) for x in activities)
    allocated_minutes = sum(int(x.get("allocated_minutes") or 0) for x in activities)
    error_counts = {}
    for item in errors:
        key = f"{item.get('skill', 'general')} · {item.get('error_category', 'Other')}"
        error_counts[key] = error_counts.get(key, 0) + int(item.get("recurrence_count") or 1)
    due_words = 0
    now = _now()
    for item in words:
        try:
            if not item.get("next_review_at") or datetime.fromisoformat(
                    item["next_review_at"].replace("Z", "+00:00")) <= now:
                due_words += 1
        except (ValueError, TypeError):
            due_words += 1

    completed_mocks = [x for x in mocks if x.get("status") == "completed"]
    return {
        "skills": by_skill,
        "completed_minutes": completed_minutes,
        "allocated_minutes": allocated_minutes,
        "activities_total": len(activities),
        "activities_completed": sum(x.get("status") == "completed" for x in activities),
        "vocabulary_total": len(words),
        "vocabulary_due": due_words,
        "error_categories": sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:8],
        "mock_tests_total": len(mocks),
        "mock_tests_completed": len(completed_mocks),
        "mock_history": completed_mocks[:10],
    }


def build_full_mock_test(api_key: str, model: str) -> dict:
    """Compose an original four-skill mock using existing validated generators."""
    from src.speech import generate_listening_exercise
    from src.academic import generate_reading_practice

    listening = generate_listening_exercise(
        api_key, model, "Advanced", "IELTS Academic lecture and university discussion"
    )
    reading = generate_reading_practice(
        api_key, model, "Advanced", "Science, education and society"
    )
    return {
        "title": "IELTS Academic Full Practice Mock",
        "listening": listening,
        "reading": reading,
        "writing": {
            "task_type": "task_2",
            "prompt": "Some people believe that universities should focus mainly on preparing students for employment, while others argue that the main purpose of university is to develop knowledge and critical thinking. Discuss both views and give your own opinion.",
            "recommended_minutes": 40,
            "minimum_words": 250,
        },
        "speaking": {
            "part": 2,
            "prompt": "Describe an important skill you learned or would like to learn. You should say what the skill is, how you learned or would learn it, what challenges may be involved, and explain why this skill is important to you.",
            "recommended_minutes": 3,
        },
        "time_limits_minutes": {"listening": 15, "reading": 20, "writing": 40, "speaking": 3},
    }


def create_mock_record(client: Any, user_id: str, test: dict) -> dict:
    response = client.table("mock_tests").insert({
        "user_id": user_id, "test_type": "full_academic",
        "status": "in_progress", "started_at": _now().isoformat(),
        "results": {"test": test},
    }).execute()
    if not response.data:
        raise RuntimeError("The mock test was generated but could not be saved.")
    return response.data[0]


def save_mock_progress(client: Any, user_id: str, test_id: str,
                      test: dict, progress: dict) -> dict:
    response = (client.table("mock_tests")
                .update({"results": {"test": test, "progress": progress}})
                .eq("id", test_id).eq("user_id", user_id)
                .eq("status", "in_progress").execute())
    if not response.data:
        raise RuntimeError("Your mock section progress could not be saved.")
    return response.data[0]


def complete_mock_record(client: Any, user_id: str, test_id: str,
                         result: dict) -> dict:
    response = (client.table("mock_tests")
                .update({"status": "completed", "completed_at": _now().isoformat(),
                         "results": result})
                .eq("id", test_id).eq("user_id", user_id).execute())
    if not response.data:
        raise RuntimeError("Your mock result could not be saved.")
    return response.data[0]


def get_latest_in_progress_mock(client: Any, user_id: str) -> dict | None:
    response = (client.table("mock_tests")
                .select("id,test_type,status,started_at,results,created_at")
                .eq("user_id", user_id).eq("status", "in_progress")
                .order("created_at", desc=True).limit(1).execute())
    return response.data[0] if response.data else None


def get_mock_history(client: Any, user_id: str, limit: int = 10) -> list[dict]:
    response = (client.table("mock_tests")
                .select("id,test_type,status,started_at,completed_at,results,created_at")
                .eq("user_id", user_id).order("created_at", desc=True)
                .limit(limit).execute())
    return response.data or []




def summarise_mock_history(records: list[dict]) -> list[dict]:
    """Return safe, display-ready summaries for completed and unfinished mocks."""
    summaries = []
    for record in records or []:
        if not isinstance(record, dict):
            continue
        results = record.get("results") or {}
        progress = results.get("progress") or {}
        if record.get("status") == "completed":
            sections = {
                name: results.get(name) if isinstance(results.get(name), dict) else {}
                for name in ("listening", "reading", "writing", "speaking")
            }
            listening = sections["listening"]
            reading = sections["reading"]
            writing = sections["writing"]
            speaking = sections["speaking"]
            summaries.append({
                "id": record.get("id"),
                "status": "completed",
                "started_at": record.get("started_at") or record.get("created_at") or "",
                "completed_at": record.get("completed_at") or "",
                "objective_percentage": results.get("objective_percentage"),
                "listening_percentage": listening.get("percentage"),
                "reading_percentage": reading.get("percentage"),
                "writing_word_count": writing.get("word_count"),
                "writing_guidance": (writing.get("feedback") or {}).get("overall_guidance", ""),
                "speaking_transcript": speaking.get("transcript", ""),
                "speaking_guidance": (speaking.get("feedback") or {}).get("response_relevance", ""),
                "disclaimer": results.get("disclaimer", ""),
                "sections_completed": 4,
            })
        else:
            completed_sections = sum(
                isinstance(progress.get(key), dict) for key in ("l", "r", "w", "s")
            )
            summaries.append({
                "id": record.get("id"),
                "status": record.get("status") or "in_progress",
                "started_at": record.get("started_at") or record.get("created_at") or "",
                "completed_at": "",
                "objective_percentage": None,
                "listening_percentage": None,
                "reading_percentage": None,
                "writing_word_count": None,
                "writing_guidance": "",
                "speaking_transcript": "",
                "speaking_guidance": "",
                "disclaimer": "This mock is unfinished. Resume it to complete the remaining sections.",
                "sections_completed": completed_sections,
            })
    return summaries

def generate_vocabulary_pack(api_key: str, model: str, topic: str,
                             explanation_language: str = "Urdu",
                             count: int = 8) -> list[dict]:
    """Generate a validated, original academic vocabulary set."""
    import json
    from groq import Groq

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")
    count = max(5, min(10, int(count)))
    response = Groq(api_key=api_key, timeout=90.0, max_retries=1).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are an IELTS Academic vocabulary teacher. Return valid JSON only. Choose useful, natural, level-appropriate words. Avoid duplicates and obscure words."},
            {"role": "user", "content": f"""
Create exactly {count} useful IELTS Academic vocabulary items for topic: {topic}.
Explanation language: {explanation_language}. For each item provide:
word, meaning (clear English definition), example_sentence (original natural academic example),
urdu_explanation (brief Urdu meaning/explanation; if language is English, still provide a concise Urdu gloss).
Return JSON only: {{"words":[{{"word":"...","meaning":"...","example_sentence":"...","urdu_explanation":"..."}}]}}.
"""},
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=2200,
        reasoning_effort="low",
    )
    try:
        data = json.loads((response.choices[0].message.content or "").strip())
        words = data.get("words")
    except (ValueError, AttributeError, TypeError):
        raise ValueError("The AI vocabulary response was not valid JSON. Please try again.")
    if not isinstance(words, list) or len(words) != count:
        raise ValueError("The AI did not return the requested number of vocabulary words.")
    clean, seen = [], set()
    for item in words:
        if not isinstance(item, dict):
            continue
        word = " ".join(str(item.get("word") or "").split()).strip()
        meaning = str(item.get("meaning") or "").strip()
        example = str(item.get("example_sentence") or "").strip()
        urdu = str(item.get("urdu_explanation") or "").strip()
        key = word.casefold()
        if word and meaning and example and key not in seen:
            seen.add(key)
            clean.append({"word": word[:100], "meaning": meaning[:1000],
                          "example_sentence": example[:1500],
                          "urdu_explanation": urdu[:1000]})
    if len(clean) < 5:
        raise ValueError("The generated vocabulary set was incomplete. Please try again.")
    return clean

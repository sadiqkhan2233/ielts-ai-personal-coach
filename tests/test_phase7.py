"""Offline tests for Phase 7 vocabulary and spaced-repetition rules."""
import pytest

from src.phase7 import calculate_review_interval


def test_again_reschedules_for_one_day():
    assert calculate_review_interval("Again", 14) == 1


def test_hard_keeps_current_interval():
    assert calculate_review_interval("Hard", 7) == 7


def test_good_doubles_interval_with_minimum_two_days():
    assert calculate_review_interval("Good", 1) == 2
    assert calculate_review_interval("Good", 7) == 14


def test_easy_advances_interval_and_caps_at_ninety_days():
    assert calculate_review_interval("Easy", 1) == 4
    assert calculate_review_interval("Easy", 14) == 35
    assert calculate_review_interval("Easy", 90) == 90


def test_unknown_review_rating_is_rejected():
    with pytest.raises(ValueError, match="Choose Again"):
        calculate_review_interval("Maybe", 3)


def test_invalid_interval_is_safely_normalised():
    assert calculate_review_interval("Hard", 0) == 1


def test_mock_history_summaries_include_completed_skill_results():
    from src.phase7 import summarise_mock_history

    records = [{
        "id": "mock-1",
        "status": "completed",
        "started_at": "2026-12-01T10:00:00+00:00",
        "completed_at": "2026-12-01T11:00:00+00:00",
        "results": {
            "objective_percentage": 80,
            "listening": {"percentage": 90},
            "reading": {"percentage": 70},
            "writing": {"word_count": 280, "feedback": {"overall_guidance": "Develop examples."}},
            "speaking": {"transcript": "A spoken response.", "feedback": {"response_relevance": "Relevant response."}},
            "disclaimer": "Practice only.",
        },
    }]

    summary = summarise_mock_history(records)[0]
    assert summary["status"] == "completed"
    assert summary["objective_percentage"] == 80
    assert summary["listening_percentage"] == 90
    assert summary["reading_percentage"] == 70
    assert summary["writing_word_count"] == 280
    assert summary["speaking_transcript"] == "A spoken response."
    assert summary["sections_completed"] == 4


def test_mock_history_summaries_count_unfinished_sections_without_fake_scores():
    from src.phase7 import summarise_mock_history

    records = [{
        "id": "mock-2",
        "status": "in_progress",
        "results": {"progress": {"l": {"percentage": 60}, "r": {"percentage": 75}}},
    }]

    summary = summarise_mock_history(records)[0]
    assert summary["status"] == "in_progress"
    assert summary["sections_completed"] == 2
    assert summary["objective_percentage"] is None
    assert summary["listening_percentage"] is None

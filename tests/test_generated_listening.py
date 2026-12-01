"""Offline validation tests for generated listening practice."""
import pytest
from src.speech import _validate_listening_exercise, synthesize_listening_audio


def valid_exercise():
    return {
        "title": "Campus Research",
        "section": "University discussion",
        "script": " ".join(["A spoken English sentence about university research and academic planning."] * 22),
        "questions": [
            {"question": f"Question {i}?", "options": ["A", "B", "C", "D"],
             "correct_index": 0, "explanation": "The script states this clearly."}
            for i in range(5)
        ],
    }


def test_valid_listening_exercise_is_accepted():
    assert len(_validate_listening_exercise(valid_exercise())["questions"]) == 5


def test_listening_exercise_rejects_missing_questions():
    exercise = valid_exercise()
    exercise["questions"] = []
    with pytest.raises(ValueError):
        _validate_listening_exercise(exercise)


def test_listening_exercise_rejects_invalid_answer_index():
    exercise = valid_exercise()
    exercise["questions"][0]["correct_index"] = 4
    with pytest.raises(ValueError):
        _validate_listening_exercise(exercise)


def test_audio_synthesis_rejects_empty_script_before_network_call():
    with pytest.raises(ValueError, match="script"):
        synthesize_listening_audio("")

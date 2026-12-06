"""Offline validation and reporting tests for Phase 18."""
import pytest

from src.phase18 import (
    _parse_json_object,
    _validate_questions,
    score_objective_section,
    build_exam_performance_report,
    SECTION_MINUTES,
)


def _question(index=0):
    return {
        "question": "What is the main point?",
        "options": ["A", "B", "C", "D"],
        "correct_index": index,
        "explanation": "The passage states this clearly.",
    }


def test_validates_exact_question_count_and_distinct_options():
    result = _validate_questions([_question(2) for _ in range(10)], 10, "Listening")
    assert len(result) == 10
    assert result[0]["correct_index"] == 2


def test_rejects_missing_or_duplicate_question_options():
    with pytest.raises(ValueError, match="exactly 2"):
        _validate_questions([_question()], 2, "Reading")
    broken = _question()
    broken["options"] = ["same", "same", "C", "D"]
    with pytest.raises(ValueError, match="failed validation"):
        _validate_questions([broken], 1, "Reading")


def test_scores_answered_and_unanswered_questions_without_exposing_answer_key_early():
    groups = [{"questions": [_question(0), _question(1), _question(2)]}]
    result = score_objective_section(groups, ["A", "D", None])
    assert result["correct"] == 1
    assert result["total"] == 3
    assert result["percentage"] == 33.3
    assert result["answers"][0]["is_correct"] is True
    assert result["answers"][1]["correct_answer"] == "B"


def test_performance_report_uses_objective_percentages_not_ielts_band_scores():
    results = {
        "listening": {"correct": 30, "total": 40, "percentage": 75.0},
        "reading": {"correct": 24, "total": 40, "percentage": 60.0},
        "writing": {"task_1": {"word_count": 155}, "task_2": {"word_count": 260}},
        "speaking": {"parts": {"1": {}, "2": {}, "3": {}}},
    }
    report = build_exam_performance_report(results, [{"objective_average": 65.0}])
    assert report["objective_average"] == 67.5
    assert report["trend"]["change_percentage_points"] == 2.5
    assert report["writing_task_1_words"] == 155
    assert report["writing_task_2_words"] == 260
    assert report["speaking_parts_completed"] == 3
    assert "band" not in report
    assert "not IELTS band scores" in report["disclaimer"]


def test_full_format_practice_timing_matches_exam_sections():
    assert SECTION_MINUTES == {
        "listening": 40, "reading": 60, "writing": 60, "speaking": 14
    }



def test_full_exam_sections_must_be_completed_in_order():
    from src.phase18 import can_open_section

    assert can_open_section("listening", [])
    assert not can_open_section("reading", [])
    assert can_open_section("reading", ["listening"])
    assert not can_open_section("writing", ["listening"])
    assert can_open_section("writing", ["listening", "reading"])
    assert not can_open_section("speaking", ["listening", "reading"])
    assert can_open_section("speaking", ["listening", "reading", "writing"])



def test_repairs_unquoted_explanation_values_from_model_output():
    malformed = '''{
      "title": "Renewable energy storage",
      "passage": "A short passage about energy.",
      "questions": [{
        "question": "What is the main idea?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 1,
        "explanation": The passage identifies energy storage as essential.
      }]
    }'''
    repaired = _parse_json_object(malformed)
    assert repaired["title"] == "Renewable energy storage"
    assert repaired["questions"][0]["explanation"].startswith("The passage identifies")


def test_json_parser_accepts_valid_json_without_repair():
    valid = '{"title": "A valid title", "questions": []}'
    assert _parse_json_object(valid) == {"title": "A valid title", "questions": []}


def test_json_parser_rejects_non_object_json():
    with pytest.raises(ValueError, match="unexpected format"):
        _parse_json_object('["not", "an", "object"]')

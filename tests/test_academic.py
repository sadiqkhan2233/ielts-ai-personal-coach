"""Validation tests for academic practice output."""
import pytest
from src.academic import _parse, _normalise_reading_questions, _repair_reading_question


def test_parse_json_object():
    assert _parse('{"passage":"example"}') == {"passage": "example"}


def test_parse_rejects_non_object():
    with pytest.raises(ValueError):
        _parse('["not", "an", "object"]')


def test_normalise_accepts_three_option_true_false_not_given():
    questions = [{
        "type": "true_false_not_given",
        "question": "The passage mentions this.",
        "options": ["TRUE", "FALSE", "NOT GIVEN"],
        "correct_index": 2,
        "explanation": "The detail is not stated."
    }] * 8
    result = _normalise_reading_questions(questions)
    assert len(result) == 8
    assert result[0]["correct_index"] == 2


def test_normalise_accepts_text_answer_key():
    questions = [{
        "question": "Which option is correct?",
        "options": ["First", "Second", "Third", "Fourth"],
        "correct_answer": "Third",
        "explanation": "The passage supports the third option."
    }] * 8
    assert _normalise_reading_questions(questions)[0]["correct_index"] == 2


def test_normalise_rejects_missing_correct_answer():
    questions = [{
        "question": "Which option is correct?",
        "options": ["A", "B", "C", "D"],
        "explanation": "No key provided."
    }] * 8
    with pytest.raises(ValueError, match="correct answer"):
        _normalise_reading_questions(questions)


def test_normalise_deduplicates_options_and_remaps_correct_index():
    question = {
        "question": "Which option is supported?",
        "options": ["First", "Second", " second ", "Third", "Fourth"],
        "correct_index": 2,
        "explanation": "The second option is supported."
    }
    result = _normalise_reading_questions([question] * 8)
    assert result[0]["options"] == ["First", "Second", "Third", "Fourth"]
    # Original index 2 pointed to the duplicate of "Second".
    assert result[0]["correct_index"] == 1


def test_normalise_rejects_too_few_distinct_options():
    question = {
        "question": "Which option is supported?",
        "options": ["Same", " same ", "Other", "OTHER"],
        "correct_index": 0,
        "explanation": "Insufficient distinct options."
    }
    with pytest.raises(ValueError, match="distinct answer options"):
        _normalise_reading_questions([question] * 8)



def test_normalise_rejects_duplicate_options_even_when_raw_list_has_four():
    question = {
        "question": "Which option is supported?",
        "options": ["A", "A", "B", "B"],
        "correct_index": 0,
        "explanation": "Evidence is in the passage."
    }
    with pytest.raises(ValueError, match="distinct answer options"):
        _normalise_reading_questions([question] * 8)

def test_repair_reading_question_returns_valid_replacement():
    class FakeCompletions:
        def create(self, **kwargs):
            class Message:
                content = (
                    '{"type":"multiple_choice","question":"What changed?",'
                    '"options":["A clear change","A separate change","No change","An opposite change"],'
                    '"correct_index":0,"explanation":"The passage states the first change."}'
                )
            class Choice:
                message = Message()
            class Response:
                choices = [Choice()]
            return Response()

    class FakeClient:
        class Chat:
            completions = FakeCompletions()
        chat = Chat()

    original = {
        "type": "multiple_choice",
        "question": "Which option is supported?",
        "options": ["Same", "Same", "Other", "Other"],
        "correct_index": 0,
    }
    result = _repair_reading_question(
        FakeClient(), "test-model", "A passage with evidence.", original, 3
    )
    assert result["question"] == "What changed?"
    assert len(result["options"]) == 4
    assert result["correct_index"] == 0


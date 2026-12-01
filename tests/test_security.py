"""Security and input-validation regression tests."""
import pytest

from src.academic import review_academic_writing
from src.llm import review_grammar
from src.speech import transcribe_audio


def test_grammar_review_rejects_empty_text_before_api_call():
    with pytest.raises(ValueError, match="enter some writing"):
        review_grammar("not-used", "not-used", "   ")


def test_grammar_review_rejects_oversized_text_before_api_call():
    with pytest.raises(ValueError, match="10,000 characters"):
        review_grammar("not-used", "not-used", "x" * 10001)


def test_academic_review_rejects_unknown_task_type():
    with pytest.raises(ValueError, match="Task 1 or Task 2"):
        review_academic_writing("not-used", "not-used", "other", "prompt", "answer")


def test_academic_review_rejects_oversized_submission_before_api_call():
    with pytest.raises(ValueError, match="too long"):
        review_academic_writing("not-used", "not-used", "task_2", "prompt", "x" * 15001)


def test_transcription_rejects_unsupported_audio_mime_before_api_call():
    with pytest.raises(ValueError, match="Unsupported audio format"):
        transcribe_audio("not-used", "not-used", b"audio", "file.exe", "application/octet-stream")

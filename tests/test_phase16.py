"""Offline tests for Phase 16 speaking fluency indicators."""
import pytest

from src.phase16 import build_fluency_metrics


def test_fluency_metrics_count_words_sentences_and_fillers():
    result = build_fluency_metrics("Um, I think education is important. Like, it helps people learn.", 30)
    assert result["word_count"] == 11
    assert result["sentence_count"] == 2
    assert result["filler_word_count"] == 2
    assert result["words_per_minute"] == 22.0
    assert result["pronunciation_assessed"] is False


def test_metrics_work_without_duration():
    result = build_fluency_metrics("Learning improves opportunities")
    assert result["word_count"] == 3
    assert result["words_per_minute"] is None


def test_empty_transcript_is_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        build_fluency_metrics("  ")


@pytest.mark.parametrize("duration", [0, 901, -2])
def test_invalid_duration_is_rejected(duration):
    with pytest.raises(ValueError, match="duration"):
        build_fluency_metrics("A valid transcript.", duration)


def test_repeated_content_words_are_counted_but_common_words_are_ignored():
    result = build_fluency_metrics("Students need practice because practice helps students.")
    assert result["repeated_content_word_count"] == 2

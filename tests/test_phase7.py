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

"""Offline tests for audio practice helpers."""
import pytest
from src.speech import _json, transcribe_audio


def test_json_parses_object():
    assert _json('{"ok": true}') == {"ok": True}


def test_json_rejects_array():
    with pytest.raises(ValueError):
        _json('[1, 2]')


def test_empty_audio_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        transcribe_audio("test", "whisper-large-v3-turbo", b"", "empty.wav")


def test_missing_key_is_rejected():
    with pytest.raises(ValueError, match="not configured"):
        transcribe_audio("", "whisper-large-v3-turbo", b"audio", "clip.wav")

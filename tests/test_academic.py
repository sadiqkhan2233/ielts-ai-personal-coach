"""Basic validation tests for academic practice output."""
import pytest
from src.academic import _parse


def test_parse_json_object():
    assert _parse('{"passage":"example"}') == {"passage": "example"}


def test_parse_rejects_non_object():
    with pytest.raises(ValueError):
        _parse('["not", "an", "object"]')

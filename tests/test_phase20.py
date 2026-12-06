"""Final deployment-readiness and regression tests."""
from types import SimpleNamespace

from src.phase20 import build_readiness_report


def _settings(supabase_ready=True, groq_ready=True):
    return SimpleNamespace(
        supabase_ready=supabase_ready,
        groq_ready=groq_ready,
        supabase_anon_key="do-not-display-supabase-key",
        groq_api_key="do-not-display-groq-key",
    )


def test_readiness_report_marks_core_configuration_ready():
    report = build_readiness_report(
        _settings(), {"id": "learner-1"}, "3.12.8", crewai_available=True
    )
    assert report["required_ready"] is True
    assert report["status"] == "Ready for normal use"
    assert all(item["status"] == "Ready" for item in report["checks"])


def test_missing_required_configuration_needs_attention():
    report = build_readiness_report(
        _settings(supabase_ready=False, groq_ready=False), None,
        "3.12.8", crewai_available=False,
    )
    assert report["required_ready"] is False
    assert report["status"] == "Setup needs attention"
    assert [item["name"] for item in report["checks"] if item["status"] == "Action needed"] == [
        "Supabase configuration", "Groq AI configuration", "Learner profile"
    ]


def test_crewai_is_optional_for_core_ielts_practice():
    report = build_readiness_report(
        _settings(), {"id": "learner-1"}, "3.12.8", crewai_available=False
    )
    crew = next(item for item in report["checks"] if item["name"].startswith("CrewAI"))
    assert crew["status"] == "Optional"
    assert crew["required"] is False
    assert report["required_ready"] is True


def test_unsupported_python_runtime_is_flagged():
    report = build_readiness_report(
        _settings(), {"id": "learner-1"}, "3.14.0", crewai_available=False
    )
    runtime = next(item for item in report["checks"] if item["name"] == "Python runtime")
    assert runtime["status"] == "Review runtime"
    assert report["required_ready"] is False


def test_readiness_report_never_contains_credential_values():
    report = build_readiness_report(
        _settings(), {"id": "learner-1"}, "3.12.8", crewai_available=True
    )
    rendered = repr(report)
    assert "do-not-display-supabase-key" not in rendered
    assert "do-not-display-groq-key" not in rendered
    assert "learner-1" not in rendered

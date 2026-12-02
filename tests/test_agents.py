"""Offline validation tests for the CrewAI learning workflow."""
import pytest

from src.agents import _parse_result, validate_learning_result


def sample_result(minutes=60):
    return {
        "diagnostic_summary": "The learner has limited recent evidence.",
        "strengths": ["Completed recent Reading practice."],
        "priority_gaps": ["More Writing evidence is needed."],
        "focus_skill": "writing",
        "daily_plan": [
            {
                "skill": "writing",
                "title": "Plan an academic paragraph",
                "duration_minutes": 20,
                "instructions": "Plan a clear topic sentence and supporting ideas.",
                "practice": "Write one paragraph.",
                "success_criteria": "One clear main idea with relevant support.",
            },
            {
                "skill": "reading",
                "title": "Read for main ideas",
                "duration_minutes": 20,
                "instructions": "Read an original academic passage.",
                "practice": "Identify each paragraph's main idea.",
                "success_criteria": "Summarise the main idea accurately.",
            },
            {
                "skill": "grammar",
                "title": "Review complex sentences",
                "duration_minutes": minutes - 40,
                "instructions": "Practise clauses and connectors.",
                "practice": "Write five complex sentences.",
                "success_criteria": "Use clauses accurately.",
            },
        ],
        "skill_coaching": [
            {"skill": "Writing", "guidance": "Plan before writing.", "mini_exercise": "Write a topic sentence."}
        ],
        "adaptive_strategy": ["Increase task complexity after repeated successful practice."],
        "progress_summary": "There is not yet enough evidence for a reliable trend.",
        "next_review_recommendation": "Review after several saved attempts.",
    }


def test_parse_result_accepts_json_code_fence():
    parsed = _parse_result('```json\n{"ok": true}\n```')
    assert parsed == {"ok": True}


def test_validate_learning_result_accepts_exact_daily_goal():
    result = validate_learning_result(sample_result(), 60)
    assert sum(x["duration_minutes"] for x in result["daily_plan"]) == 60
    assert result["focus_skill"] == "writing"
    assert result["disclaimer"]


def test_validate_learning_result_rejects_wrong_daily_duration():
    with pytest.raises(ValueError, match="instead of 60"):
        validate_learning_result(sample_result(55), 60)


def test_validate_learning_result_rejects_missing_sections():
    result = sample_result()
    result.pop("priority_gaps")
    with pytest.raises(ValueError, match="incomplete learning plan"):
        validate_learning_result(result, 60)


def test_validate_learning_result_rejects_invalid_activity_duration():
    result = sample_result()
    result["daily_plan"][0]["duration_minutes"] = 0
    with pytest.raises(ValueError, match="invalid duration"):
        validate_learning_result(result, 60)


def test_groq_native_llm_configuration_uses_openai_compatible_endpoint():
    from src.agents import _build_groq_llm

    class FakeLLM:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    llm = _build_groq_llm(FakeLLM, "openai/gpt-oss-120b", "test-key")

    assert llm.kwargs["model"] == "openai/openai/gpt-oss-120b"
    assert llm.kwargs["custom_openai"] is True
    assert llm.kwargs["base_url"] == "https://api.groq.com/openai/v1"
    assert llm.kwargs["api_key"] == "test-key"



def test_parse_result_recovers_json_surrounded_by_explanation():
    parsed = _parse_result(
        'Here is your learning plan:\\n{"diagnostic_summary": "Ready", "strengths": []}\\nHope this helps.'
    )
    assert parsed["diagnostic_summary"] == "Ready"


def test_parse_result_prefers_crewai_structured_json_dict():
    class FakeCrewOutput:
        json_dict = {"diagnostic_summary": "Structured result"}

        @property
        def raw(self):
            return "This raw text is not JSON."

    assert _parse_result(FakeCrewOutput()) == {
        "diagnostic_summary": "Structured result"
    }


def test_parse_result_accepts_dict_directly():
    assert _parse_result({"diagnostic_summary": "Already parsed"}) == {
        "diagnostic_summary": "Already parsed"
    }
